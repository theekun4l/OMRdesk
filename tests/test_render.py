"""Run the Render entry point separately from the desktop app of the same name."""
import io
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1] / 'OMRdesk-Render'


class Render(unittest.TestCase):
    def test_render(self):
        env = dict(os.environ, DATABASE_URL='', OMR_ADMIN_PASSWORD='')
        subprocess.run([sys.executable, __file__], cwd=ROOT, env=env, check=True)


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    import app as web
    from demo import DemoDatabase
    from server import app

    class TestStore(DemoDatabase):
        def __init__(self, path):
            self.conn = sqlite3.connect(path)
            self.conn.row_factory = sqlite3.Row

    class Routes(unittest.TestCase):
        def setUp(self):
            app.testing = True
            self.client = app.test_client()
            self.client.environ_base['HTTP_X_OMR'] = '1'
            self.password = secrets.token_urlsafe(24)
            self.tmp = tempfile.TemporaryDirectory()
            self.addCleanup(self.tmp.cleanup)
            self.enterContext(patch.multiple(
                web, PASSWORD=self.password.encode(), ready=False,
                DATABASE=str(Path(self.tmp.name) / 'private.db'), Database=TestStore))

        def test_public_without_configuration(self):
            with patch.multiple(web, DATABASE=None, PASSWORD=b''), patch.object(web, 'Database') as db:
                for path in ('/', '/static/app.js', '/healthz', '/demo/api/state',
                             '/demo/api/sheets/1/image', '/demo/api/exams/1/results.csv'):
                    res = self.client.get(path)
                    self.assertEqual(res.status_code, 200, path)
                    self.assertNotIn('WWW-Authenticate', res.headers)
                    self.assertEqual(res.headers['Cache-Control'], 'no-store')
                    res.close()
                self.assertEqual(self.client.get('/admin').status_code, 503)
                self.assertEqual(self.client.post('/admin/login', json={'password': ''}).status_code, 503)
                self.assertEqual(self.client.get('/api/state').status_code, 401)
                db.assert_not_called()

        def test_private_routes(self):
            self.assertIn('Admin sign in', self.client.get('/admin').text)
            self.client.get('/demo/api/state')
            with patch.object(web, 'Database') as db:
                for method, path in [('GET', 'state'), ('GET', 'sheets/1/image?thumb'),
                                     ('GET', 'exams/1/results.csv'), ('POST', 'answer-list'),
                                     ('POST', 'exams'), ('POST', 'exams/1/sheets'),
                                     ('PATCH', 'sheets/1'), ('DELETE', 'sheets/1')]:
                    res = self.client.open('/api/'+path, method=method, auth=('admin', self.password))
                    self.assertEqual(res.status_code, 401, path)
                    self.assertNotIn('WWW-Authenticate', res.headers)
                db.assert_not_called()
            login = '/admin/login'
            self.assertEqual(app.test_client().post(login, json={'password': self.password}).status_code, 403)
            bad = self.client.post(login, json={'password': 'wrong'})
            self.assertEqual(bad.status_code, 401)
            self.assertNotIn('WWW-Authenticate', bad.headers)
            res = self.client.post(login, json={'password': self.password})
            self.assertEqual(res.status_code, 200)
            for flag in ('Secure', 'HttpOnly', 'SameSite=Strict'):
                self.assertIn(flag, res.headers['Set-Cookie'])
            self.assertIn('data-api="/api/"', self.client.get('/admin').text)
            self.assertIn('data-api="/demo/api/"', self.client.get('/').text)
            edit = dict(revision=1, version=1, name='Private Student')
            self.assertEqual(self.client.patch('/api/sheets/1', json=edit).status_code, 200)
            self.assertNotIn('Private Student', self.client.get('/demo/api/state').text)
            self.assertNotIn('Private Student', self.client.get('/demo/api/exams/1/results.csv').text)
            self.client.delete('/demo/api/sheets/1', json=edit)
            self.assertIn('Private Student', self.client.get('/api/exams/1/results.csv').text)
            self.assertEqual(self.client.post('/admin/logout').status_code, 200)
            self.assertEqual(self.client.get('/api/state').status_code, 401)

        def test_demo_isolation_and_marking(self):
            api = self.client
            state = api.get('/demo/api/state').json
            self.assertEqual(len(state['exam']['answers']), 80)
            self.assertEqual([g['rows'] for g in state['sheets'][0]['grids']], [20]*4)
            other = app.test_client()
            other.get('/demo/api/state')
            key = api.post('/demo/api/answer-list', data={'file': (io.BytesIO(b'A,B,C,D'), 'key.csv')})
            test = dict(name='Practice', answers=key.json['answers'], options=4, reward=2.25, penalty=.5)
            self.assertEqual(api.post('/demo/api/exams', json=test).json['id'], 2)
            with (web.DEMO/'demo-omr-80.png').open('rb') as scan:
                upload = api.post('/demo/api/exams/2/sheets', data={'file': scan, 'revision': '1'})
            self.assertEqual(upload.json['id'], 2)
            url = '/demo/api/sheets/2'
            self.assertEqual(other.get(url+'/image').status_code, 404)
            self.assertEqual(other.get('/demo/api/exams/2/results.csv').status_code, 404)
            self.assertEqual(len(other.get('/demo/api/state').json['exams']), 1)
            crop = dict(x=0, y=0, w=1, h=1, rows=4)
            self.assertEqual(api.patch(url, json=dict(revision=1, version=1, grids=[crop], reuse=True)).status_code, 200)
            marks = dict(revision=1, version=2, marks='CCI-')
            result = api.patch(url, json=marks).json
            self.assertEqual((result['score'], result['maximum'], result['blank']), (4, 9, 1))
            self.assertEqual(api.patch(url, json=marks).status_code, 409)
            self.assertTrue(api.patch(url, json=dict(revision=1, version=3, finished=True)).json['finished'])
            self.assertIn('Complete,2,1,1,4.0,9.0', api.get('/demo/api/exams/2/results.csv').text)
            with patch.object(web.demos, 'idle_seconds', 0):
                self.assertIn('Demo expired', api.patch(url, json=marks).json['error'])
                self.assertEqual(len(api.get('/demo/api/state').json['exams']), 1)

        def test_demo_limits_leave_private_imports_unchanged(self):
            from openpyxl import Workbook
            book = Workbook()
            book.active.append(['Question', 'Answer'])
            for i in range(1, 521):
                book.active.append([i, 'A'])
            stream = io.BytesIO()
            book.save(stream)
            stream.seek(0)
            api = self.client
            api.get('/demo/api/state')
            result = api.post('/demo/api/answer-list', data={'file': (stream, 'key.xlsx')})
            self.assertEqual(result.json['answers'], ['A']*520)
            large = b'B\n'*2001
            def upload(prefix):
                return api.post(prefix+'/api/answer-list', data={'file': (io.BytesIO(large), 'key.txt')})
            self.assertEqual(upload('/demo').status_code, 400)
            api.post('/admin/login', json={'password': self.password})
            self.assertEqual(len(upload('').json['answers']), 2001)

    unittest.main(defaultTest='Routes', verbosity=2)
