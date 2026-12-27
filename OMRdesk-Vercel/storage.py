"""One Postgres connection per Flask request. Use a pooled database URL."""
import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.extensions import make_dsn


class Database:
    def __init__(self, url):
        self.conn = psycopg2.connect(make_dsn(url,connect_timeout=10),cursor_factory=RealDictCursor)

    def __enter__(self):
        return self

    def __exit__(self, kind, exc, tb):
        if kind:
            self.conn.rollback()
        else:
            self.conn.commit()

    def close(self):
        self.conn.close()

    def execute(self, sql, values=()):
        cur = self.conn.cursor()
        cur.execute(sql.replace('?', '%s'), values)
        return cur

    def insert(self, sql, values):
        return self.execute(sql+' RETURNING id', values).fetchone()['id']

    def lock_writes(self):
        # Concurrent requests may use different serverless instances.
        self.execute('SELECT pg_advisory_xact_lock(80428105)')

    def create_schema(self):
        self.execute("""CREATE TABLE IF NOT EXISTS exams (
            id SERIAL PRIMARY KEY, name TEXT NOT NULL, answers TEXT NOT NULL, options INTEGER NOT NULL,
            reward INTEGER NOT NULL, penalty INTEGER NOT NULL, sample INTEGER DEFAULT 0,
            revision INTEGER DEFAULT 1, layout TEXT)""")
        self.execute("""CREATE TABLE IF NOT EXISTS sheets (
            id SERIAL PRIMARY KEY, exam_id INTEGER REFERENCES exams(id) ON DELETE CASCADE,
            name TEXT, image BYTEA, thumb BYTEA, grids TEXT, marks TEXT, finished INTEGER DEFAULT 0,
            version INTEGER DEFAULT 1)""")
        self.execute('CREATE INDEX IF NOT EXISTS exam_sheets ON sheets(exam_id)')
