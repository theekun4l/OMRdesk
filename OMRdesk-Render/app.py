import csv
import io
import json
import os
import hmac
import secrets
import sqlite3
from datetime import timedelta
from functools import cache
from threading import Lock
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Blueprint, Flask, Response, abort, g, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException

import omr
from answer_list import parse_answers

from storage import Database
from demo import DemoPool

app = Flask(__name__, template_folder='.', static_folder='public/static', static_url_path='/static')
app.config.update(
    MAX_CONTENT_LENGTH=26*1024*1024,
    SECRET_KEY=secrets.token_bytes(32),
    SESSION_COOKIE_NAME='__Host-omr-admin',
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Strict',
    PERMANENT_SESSION_LIFETIME=timedelta(hours=4),
)
api = Blueprint('private', __name__)
demos = DemoPool()
DEMO_COOKIE = '__Host-omr-demo'
PASSWORD = os.environ.get('OMR_ADMIN_PASSWORD', '').encode()
DATABASE = os.environ.get('DATABASE_URL')
ROOT = Path(__file__).parent
DEMO = ROOT / 'public/static/demo-80'
ready = False
init_lock = Lock()


def db():
    # The matched blueprint selects storage. Never fall back to Postgres.
    return g.db


@cache
def sample():
    with (DEMO/'answer-key-80.csv').open(encoding='utf-8-sig') as f:
        answers = [row['Answer'] for row in csv.DictReader(f)]
    scan = omr.read_scan(DEMO/'demo-omr-80.png')
    grids = omr.detect(scan, len(answers), 4)
    return (json.dumps(answers), scan_jpeg(scan), omr.jpeg(scan, True),
            json.dumps(grids), '-' * len(answers))


def seed(conn):
    answers, image, thumb, grids, marks = sample()
    eid = conn.insert("""INSERT INTO exams(name,answers,options,reward,penalty,sample)
                         VALUES(?,?,4,400,100,1)""", ('Maths Practice 01', answers))
    conn.insert("""INSERT INTO sheets(exam_id,name,image,thumb,grids,marks)
                   VALUES(?,?,?,?,?,?)""", (eid, 'demo-omr-80.png', image, thumb, grids, marks))


def initialize():
    global ready
    with init_lock:
        if ready:
            return
        with db() as conn:
            conn.lock_writes()
            conn.create_schema()
            if not conn.execute('SELECT id FROM exams LIMIT 1').fetchone():
                seed(conn)
        ready = True


def admin_enabled():
    return bool(DATABASE and len(PASSWORD) >= 16)


@app.get('/healthz')
def health():
    return 'ok'


@app.get('/admin')
def admin():
    if not admin_enabled():
        return 'Admin access is unavailable.', 503
    if not session.get('admin'):
        return render_template('login.html')
    return render_template('index.html', demo=False)


@app.post('/admin/login')
def login():
    if not admin_enabled():
        abort(503)
    request.max_content_length = 8192
    data = request.get_json()
    password = data.get('password') if isinstance(data, dict) else None
    if not isinstance(password, str) or not hmac.compare_digest(password.encode(), PASSWORD):
        abort(401, 'Incorrect admin password.')
    session.clear()
    session['admin'] = True
    return jsonify(ok=True)


@app.post('/admin/logout')
def logout():
    session.clear()
    return jsonify(ok=True)


@api.before_request
def select_storage():
    if request.blueprint == 'demo':
        # The browser compresses scans to at most 4.2 MB before upload.
        request.max_content_length = 5*1024*1024 if request.endpoint == 'demo.upload' else 512*1024
        token = request.cookies.get(DEMO_COOKIE)
        key, conn = demos.acquire(token, create=request.endpoint == 'demo.state')
        if conn is None:
            abort(409, 'Demo expired. Reload the page to start again.')
        g.db = conn
        g.demo = True
        if token != key:
            with conn:
                seed(conn)
            g.new_demo = key
        return

    if not admin_enabled() or not session.get('admin'):
        abort(401, 'Sign in at /admin to access student records.')
    g.db = Database(DATABASE)
    initialize()


def scan_jpeg(im):
    data = omr.jpeg(im)
    if len(data) < 4_200_000:
        return data
    for quality in (85,75,60):
        out = io.BytesIO()
        im.save(out, 'JPEG', quality=quality)
        if out.tell() < 4_200_000:
            return out.getvalue()
    raise ValueError('Use a smaller or clearer scan.')


@app.teardown_appcontext
def close_db(_):
    if conn := g.pop("db", None):
        if g.get('demo'):
            demos.release(conn)
        else:
            conn.close()


def insert_sheet(eid, name, im, grids, n, marks=None):
    return db().insert("""INSERT INTO sheets(exam_id,name,image,thumb,grids,marks)
                          VALUES(?,?,?,?,?,?)""",
                        (eid, name, scan_jpeg(im), omr.jpeg(im, True), json.dumps(grids),
                         marks or '-'*n))


@app.after_request
def protect(response):
    if 'new_demo' in g:
        response.set_cookie(DEMO_COOKIE, g.new_demo, secure=True, httponly=True, samesite='Strict')
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
    return response


@app.before_request
def same_origin():
    if request.method not in ("GET","HEAD") and request.headers.get("X-OMR") != "1":
        abort(403)


@app.errorhandler(HTTPException)
def http_error(ex):
    message = "Choose a smaller image or list file." if ex.code == 413 else ex.description
    return jsonify(error=message), ex.code


@app.errorhandler(sqlite3.OperationalError)
def demo_error(ex):
    if ex.sqlite_errorcode == sqlite3.SQLITE_FULL:
        return jsonify(error='Demo storage is full. Remove a sheet to make room.'), 413
    raise ex


@app.errorhandler(ValueError)
def input_error(ex):
    return jsonify(error=str(ex)), 400


@app.get("/")
def home():
    return render_template('index.html', demo=True)


def one(sql, params):
    row = db().execute(sql, params).fetchone()
    if row is None:
        abort(404, "Item no longer exists. Reload the page.")
    return dict(row)


def exam(eid):
    data = one("SELECT * FROM exams WHERE id=?", (eid,))
    data["answers"] = json.loads(data["answers"])
    data["layout"] = json.loads(data["layout"]) if data["layout"] else None
    return data


SHEET_COLUMNS = "id,exam_id,name,marks,grids,finished,version"


def sheet_result(row, test):
    sheet = dict(row)
    sheet['grids'] = json.loads(sheet['grids'])
    marks = sheet['marks']
    correct, incorrect = marks.count('C'), marks.count('I')
    sheet.update(correct=correct, incorrect=incorrect, blank=marks.count('-'),
                 score=(test['reward'] * correct - test['penalty'] * incorrect) / 100,
                 maximum=len(marks) * test['reward'] / 100)
    return sheet


def sheets(test):
    rows = db().execute(f"SELECT {SHEET_COLUMNS} FROM sheets WHERE exam_id=? ORDER BY id", (test['id'],))
    return [sheet_result(row, test) for row in rows]


@api.get("/state")
def state():
    exams = [dict(row) for row in db().execute("SELECT id,name,sample FROM exams ORDER BY id DESC")]
    eid = request.args.get('exam', type=int)
    test = exam(eid if any(e['id'] == eid for e in exams) else exams[0]['id'])
    return jsonify(exams=exams, exam=test, sheets=sheets(test))


def clean_name(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 150:
        raise ValueError("Enter a name of up to 150 characters.")
    return value.strip()


def money(value, minimum):
    try:
        amount = Decimal(str(value))*100
        if amount.is_finite() and minimum <= amount <= 100000 and amount == int(amount):
            return int(amount)
    except (InvalidOperation, OverflowError):
        pass
    raise ValueError("Use marks up to 1000 with at most two decimal places. Correct marks must be positive.")


def check_revision(test, revision):
    if test["revision"] != revision:
        abort(409, "This exam has changed. Reload the page before editing.")


@api.post("/answer-list")
def read_answers():
    file = request.files.get('file')
    if not file:
        raise ValueError("Select an answer list.")
    return jsonify(answers=parse_answers(file, demo=g.get('demo', False)))


@api.post("/exams")
def save_exam():
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    name = clean_name(data.get("name"))
    answers = data.get('answers')
    if g.get('demo') and isinstance(answers, list) and len(answers) > 2000:
        raise ValueError("Use up to 2000 questions in the public demo.")
    if not isinstance(answers, list) or not answers or not all(
            isinstance(a, str) and 1 <= len(a.strip()) <= 12 for a in answers):
        raise ValueError("Enter an answer for every question, up to 12 characters each.")
    answers = [a.strip().upper() for a in answers]
    options = data.get("options")
    if type(options) is not int or not 2 <= options <= 8:
        raise ValueError("Use 2 to 8 bubbles per row.")
    values = (name, json.dumps(answers), options, money(data.get("reward"), 1), money(data.get("penalty"), 0))
    eid = data.get("id")
    if eid is not None and (type(eid) is not int or not 0 < eid < 2**31):
        abort(400)
    with db() as conn:
        conn.lock_writes()
        if eid is None:
            eid = conn.insert("INSERT INTO exams(name,answers,options,reward,penalty) VALUES(?,?,?,?,?)",
                              values)
        else:
            prev = exam(eid)
            check_revision(prev, data.get("revision"))
            changed = [i for i, a in enumerate(answers) if i >= len(prev['answers']) or a != prev['answers'][i]]
            resized = (len(answers), options) != (len(prev["answers"]), prev["options"])
            if resized and conn.execute("SELECT 1 FROM sheets WHERE exam_id=?", (eid,)).fetchone():
                raise ValueError("Create a new exam to change the format when sheets are attached.")
            if changed:
                for row in conn.execute("SELECT id,marks FROM sheets WHERE exam_id=?", (eid,)).fetchall():
                    marks = list(row['marks'])
                    for i in changed:
                        marks[i] = '-'
                    conn.execute("UPDATE sheets SET marks=?, finished=0, version=version+1 WHERE id=?",
                                 (''.join(marks), row['id']))
            conn.execute("""UPDATE exams SET name=?,answers=?,options=?,reward=?,penalty=?,
                            revision=revision+1,layout=CASE WHEN ? THEN NULL ELSE layout END WHERE id=?""",
                         (*values, resized, eid))
    return jsonify(id=eid)


@api.post("/exams/<int:eid>/sheets")
def upload(eid):
    file = request.files.get("file")
    if not file:
        raise ValueError("Select a scan to upload.")
    name = clean_name(file.filename.replace('\\','/').split('/')[-1])
    test = exam(eid)
    check_revision(test, request.form.get("revision", type=int))
    im = omr.read_scan(file)
    n = len(test['answers'])
    grids = test['layout'] or omr.detect(im, n, test['options'])
    with db() as conn:
        conn.lock_writes()
        check_revision(exam(eid), test['revision'])
        sid = insert_sheet(eid, name, im, grids, n)
    return jsonify(id=sid)


@api.get("/sheets/<int:sid>/image")
def image(sid):
    field = "thumb" if "thumb" in request.args else "image"
    row = one(f"SELECT {field} FROM sheets WHERE id=?", (sid,))
    return Response(bytes(row[field]), mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


def validate_grids(items, n):
    if not isinstance(items, list) or not 1 <= len(items) <= n:
        raise ValueError("Draw at least one answer area.")
    grids = []
    for item in items:
        if not isinstance(item, dict) or any(type(item.get(k)) not in (int, float) for k in ('x','y','w','h')):
            raise ValueError("Invalid crop coordinates.")
        x,y,w,h,rows = (item.get(k) for k in ("x","y","w","h","rows"))
        if (type(rows) is not int or rows < 1 or not (0 <= x < x+w <= 1.000001 and
                0 <= y < y+h <= 1.000001 and w >= .005 and h >= .001)):
            raise ValueError("Keep every crop on the page and give it at least one row.")
        grids.append(dict(x=x,y=y,w=w,h=h,rows=rows))
    if sum(item['rows'] for item in grids) != n:
        raise ValueError(f"Set exactly {n} rows across all areas.")
    return grids


@api.route("/sheets/<int:sid>", methods=["PATCH", "DELETE"])
def update(sid):
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    with db() as conn:
        conn.lock_writes()
        row = one(f"SELECT {SHEET_COLUMNS} FROM sheets WHERE id=?", (sid,))
        test = exam(row['exam_id'])
        check_revision(test, data.get("revision"))
        if row['version'] != data.get('version'):
            abort(409, "This sheet changed elsewhere. Reload to see the latest marks.")
        if request.method == "DELETE":
            conn.execute("DELETE FROM sheets WHERE id=?", (sid,))
            return jsonify(deleted=True)
        n = len(test['answers'])
        if 'grids' in data:
            grids = validate_grids(data["grids"], n)
            row['grids'] = json.dumps(grids)
            row['finished'] = 0
            if data.get("reuse"):
                conn.execute("""UPDATE sheets SET grids=?,version=version+1
                                WHERE exam_id=? AND finished=0 AND marks=? AND id<>?""",
                             (row['grids'], test['id'], "-"*n, sid))
            conn.execute("UPDATE exams SET layout=? WHERE id=?",
                         (row['grids'] if data.get("reuse") else None, test['id']))
        elif 'name' in data:
            row['name'] = clean_name(data['name'])
        elif json.loads(row["grids"]):
            if type(data.get("finished")) is bool:
                row['finished'] = int(data["finished"])
            else:
                marks = data.get('marks')
                if not isinstance(marks,str) or len(marks)!=n or set(marks)-set("-CI") or row['finished']:
                    raise ValueError("Invalid marks or completed review. Reopen the sheet to make changes.")
                row['marks'] = marks
        else:
            raise ValueError("Set up the question crops first.")
        row['version'] += 1
        conn.execute("""UPDATE sheets SET marks=?, finished=?, name=?,
                        grids=?, version=? WHERE id=?""",
                     (row['marks'],row['finished'],row['name'],row['grids'],row['version'],row['id']))
    return jsonify(sheet_result(row, test))


@api.get("/exams/<int:eid>/results.csv")
def export(eid):
    test = exam(eid)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(['Sheet', 'Status', 'Correct', 'Incorrect', 'Blank', 'Marks', 'Maximum'] +
                    [f'Q{i+1}' for i in range(len(test['answers']))])
    for s in sheets(test):
        name = s["name"]
        if name.startswith(tuple('=+-@')):
            name = "'" + name
        writer.writerow([name, "Complete" if s["finished"] else "Draft", s["correct"], s["incorrect"],
                         s["blank"], s["score"], s["maximum"]] +
                        [{'C':'Correct','I':'Incorrect','-':'Blank'}[m] for m in s['marks']])
    return Response('\ufeff' + out.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="exam-{eid}-results.csv"'})


app.register_blueprint(api, url_prefix='/api')
app.register_blueprint(api, name='demo', url_prefix='/demo/api')
