"""Local OMRdesk server. Run with python app.py."""
import csv
import io
import json
import os
import sqlite3
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, request
from werkzeug.exceptions import HTTPException

import omr
from answer_list import parse_answers

app = Flask(__name__)
app.config.update(DATABASE=os.environ.get("OMR_DB", str(Path(__file__).with_name("omr.sqlite3"))),
                  MAX_CONTENT_LENGTH=25*1024*1024, TRUSTED_HOSTS=["localhost", "127.0.0.1"])


def db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'], timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(_):
    if conn := g.pop("db", None):
        conn.close()


def insert_sheet(eid, name, im, grids, n, marks=None):
    return db().execute("""INSERT INTO sheets(exam_id,name,image,thumb,grids,marks)
                          VALUES(?,?,?,?,?,?)""",
                        (eid, name, omr.jpeg(im), omr.jpeg(im, True), json.dumps(grids),
                         marks or '-'*n)).lastrowid


def initialize():
    with app.app_context(), db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, answers TEXT,
            options INTEGER, reward INTEGER, penalty INTEGER, sample INTEGER DEFAULT 0,
            revision INTEGER DEFAULT 1, layout TEXT);
        CREATE TABLE IF NOT EXISTS sheets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, exam_id INTEGER REFERENCES exams(id) ON DELETE CASCADE,
            name TEXT, image BLOB, thumb BLOB, grids TEXT, marks TEXT, finished INTEGER DEFAULT 0,
            version INTEGER DEFAULT 1);
        CREATE INDEX IF NOT EXISTS exam_sheets ON sheets(exam_id);
        """)
        if conn.execute("SELECT 1 FROM exams").fetchone() is None:
            eid = conn.execute("""INSERT INTO exams (name, answers, options, reward, penalty, sample)
                                 VALUES(?,?,4,400,100,1)""",
                               ("Physics Mock Test 01", json.dumps(omr.SAMPLE_KEY))).lastrowid
            for i in range(1, 4):
                im, grids = omr.example(i)
                marks = "CCIC-ICC" + "-"*12 if i == 1 else None
                insert_sheet(eid, f"OMR_{i:03}.jpg", im, grids, 20, marks)


@app.before_request
def same_origin():
    if request.method != "GET" and request.headers.get("X-OMR") != "1":
        abort(403)


@app.errorhandler(HTTPException)
def http_error(ex):
    message = "Each image must be smaller than 25 MB." if ex.code == 413 else ex.description
    return jsonify(error=message), ex.code


@app.errorhandler(ValueError)
def input_error(ex):
    return jsonify(error=str(ex)), 400


@app.get("/")
def home():
    return app.send_static_file("index.html")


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


@app.get("/api/state")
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


@app.post("/api/answer-list")
def read_answers():
    file = request.files.get('file')
    if not file:
        raise ValueError("Select an answer list.")
    return jsonify(answers=parse_answers(file))


@app.post("/api/exams")
def save_exam():
    data = request.get_json()
    name = clean_name(data.get("name"))
    answers = data.get('answers')
    if not isinstance(answers, list) or not answers or not all(
            isinstance(a, str) and 1 <= len(a.strip()) <= 12 for a in answers):
        raise ValueError("Enter an answer for every question, up to 12 characters each.")
    answers = [a.strip().upper() for a in answers]
    options = data.get("options")
    if type(options) is not int or not 2 <= options <= 8:
        raise ValueError("Use 2 to 8 bubbles per row.")
    values = (name, json.dumps(answers), options, money(data.get("reward"), 1), money(data.get("penalty"), 0))
    eid = data.get("id")
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if eid is None:
            eid = conn.execute("INSERT INTO exams(name,answers,options,reward,penalty) VALUES(?,?,?,?,?)",
                               values).lastrowid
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


@app.post("/api/exams/<int:eid>/sheets")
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
        conn.execute("BEGIN IMMEDIATE")
        check_revision(exam(eid), test['revision'])
        sid = insert_sheet(eid, name, im, grids, n)
    return jsonify(id=sid)


@app.get("/api/sheets/<int:sid>/image")
def image(sid):
    field = "thumb" if "thumb" in request.args else "image"
    row = one(f"SELECT {field} FROM sheets WHERE id=?", (sid,))
    return Response(row[field], mimetype="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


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


@app.route("/api/sheets/<int:sid>", methods=["PATCH", "DELETE"])
def update(sid):
    data = request.get_json()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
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
        conn.execute("""UPDATE sheets SET marks=:marks, finished=:finished, name=:name,
                        grids=:grids, version=:version WHERE id=:id""", row)
    return jsonify(sheet_result(row, test))


@app.get("/api/exams/<int:eid>/results.csv")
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


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    if "--open" in sys.argv:
        import webbrowser
        from threading import Timer
        from urllib.request import urlopen

        url = f"http://127.0.0.1:{port}/"
        try:
            with urlopen(url, timeout=1) as response:
                if b'OMRdesk' in response.read(4096):
                    webbrowser.open(url)
                    sys.exit(0)
        except OSError:
            pass
    initialize()
    if "--open" in sys.argv:
        Timer(1, webbrowser.open, args=(url,)).start()
    app.run(host='127.0.0.1', port=port, debug=False)

