"""Render entry point. Verify configuration and database before serving traffic."""
from app import app, initialize, DATABASE, PASSWORD

if not DATABASE:
    raise RuntimeError("Connect a Postgres database to DATABASE_URL.")
if len(PASSWORD) < 16:
    raise RuntimeError("Set OMR_ADMIN_PASSWORD to a private password of at least 16 characters.")

with app.app_context():
    initialize()
