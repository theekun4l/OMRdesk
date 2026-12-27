"""Temporary visitor workspaces for the single Render worker."""
import os
import secrets
import sqlite3
from threading import Lock
from time import monotonic

from storage import Database


class DemoDatabase(Database):
    primary_key = "INTEGER PRIMARY KEY AUTOINCREMENT"

    def __init__(self):
        # An empty filename creates a private temporary DB, deleted on close.
        self.conn = sqlite3.connect("", check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.execute("PRAGMA foreign_keys=ON")
        self.execute("PRAGMA cache_size=-512")
        self.execute("PRAGMA max_page_count=4096")  # 16 MiB with 4 KiB pages
        self.create_schema()
        self.lock = Lock()
        self.users = 0
        self.last_used = monotonic()

    def execute(self, sql, values=()):
        return self.conn.execute(sql, values)

    def lock_writes(self):
        self.execute("BEGIN IMMEDIATE")


class DemoPool:
    def __init__(self):
        self.limit = 64
        self.idle_seconds = int(os.getenv("OMR_DEMO_IDLE_MINUTES", "30")) * 60
        self.entries = {}
        self.lock = Lock()

    def acquire(self, token, create):
        with self.lock:
            cutoff = monotonic() - self.idle_seconds
            for key, db in list(self.entries.items()):
                if not db.users and db.last_used <= cutoff:
                    self.entries.pop(key).close()
            db = self.entries.get(token)
            if db is None:
                if not create:
                    return None, None
                if len(self.entries) >= self.limit:
                    idle = (k for k, v in self.entries.items() if not v.users)
                    oldest = min(idle, key=lambda k: self.entries[k].last_used)
                    self.entries.pop(oldest).close()
                token = secrets.token_urlsafe(32)
                db = self.entries[token] = DemoDatabase()
            db.users += 1
        # Serialize only requests sharing this visitor's SQLite connection.
        db.lock.acquire()
        return token, db

    def release(self, db):
        db.conn.rollback()
        db.lock.release()
        with self.lock:
            db.last_used = monotonic()
            db.users -= 1
