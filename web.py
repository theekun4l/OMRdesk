"""Hosted entry point, separate from the local and Windows launchers."""
import csv
import hmac
import json
import os
from pathlib import Path

from flask import Response, request

import omr
from app import app, db, initialize, insert_sheet


def configure():
    secret = os.environ.get("OMR_ADMIN_PASSWORD", "")
    if len(secret) < 16:
        raise RuntimeError("Set OMR_ADMIN_PASSWORD to a private password of at least 16 characters.")
    password = secret.encode()
    allowed = [s.strip() for s in os.environ.get("OMR_HOSTS", "").split(",") if s.strip()]
    app.config.update(TRUSTED_HOSTS=allowed or None)

    @app.before_request
    def require_admin():
        if request.path == "/healthz" and request.method == "GET":
            return Response("ok", mimetype="text/plain")
        auth = request.authorization
        if not (auth and auth.type == "basic" and auth.username == "admin" and
                hmac.compare_digest((auth.password or "").encode(), password)):
            return Response("Sign in to OMRdesk.", status=401, headers={
                "WWW-Authenticate": 'Basic realm="OMRdesk", charset="UTF-8"'})

    @app.after_request
    def protect(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
        return response

    database = Path(app.config["DATABASE"])
    database.parent.mkdir(parents=True, exist_ok=True)
    initialize()
    with app.app_context(), db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT COUNT(*) FROM exams").fetchone()[0] != 1:
            return
        if not conn.execute("SELECT id FROM exams WHERE sample=1 AND id=1").fetchone():
            return
        demo = Path(app.static_folder) / "demo-80"
        with (demo / "answer-key-80.csv").open(encoding="utf-8-sig") as key:
            answers = [row["Answer"] for row in csv.DictReader(key)]
        scan = omr.read_scan(demo / "demo-omr-80.png")
        grids = omr.detect(scan, len(answers), 4)
        eid = conn.execute("""INSERT INTO exams(name,answers,options,reward,penalty,sample)
                              VALUES(?,?,4,400,100,1)""",
                           ("Maths Practice 01", json.dumps(answers))).lastrowid
        insert_sheet(eid, "demo-omr-80.png", scan, grids, len(answers))


configure()
