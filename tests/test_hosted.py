"""Run in a child process to keep the hosted hooks out of the local app tests."""
import os
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Hosted(unittest.TestCase):
    def test_isolated_app(self):
        check = """
import os
from web import app
api = app.test_client()
auth = ('admin', os.environ['OMR_ADMIN_PASSWORD'])
assert api.get('/healthz').status_code == 200
for path in ['/', '/api/state', '/api/sheets/1/image', '/api/exams/1/results.csv', '/static/app.js']:
    assert api.get(path).status_code == 401
    assert api.get(path, auth=('admin', 'wrong')).status_code == 401
    res = api.get(path, auth=auth)
    assert res.status_code == 200 and res.headers['Cache-Control'] == 'no-store'
data = api.get('/api/state', auth=auth).json
assert len(data['exam']['answers']) == 80
sheet = data['sheets'][0]
assert [part['rows'] for part in sheet['grids']] == [20]*4
if sheet['version'] == 1:
    res = api.patch('/api/sheets/'+str(sheet['id']), auth=auth, headers={'X-OMR':'1'},
                    json={'marks':'CI'+'-'*78,'revision':1,'version':1})
    assert res.status_code == 200 and res.json['score'] == 3
else:
    assert len(data['exams']) == 2 and sheet['score'] == 3 and sheet['blank'] == 78
"""
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, OMR_DB=str(Path(tmp)/'test.db'),
                       OMR_ADMIN_PASSWORD=secrets.token_urlsafe(24), OMR_HOSTS='localhost')
            for _ in range(2):
                subprocess.run([sys.executable,'-c',check],env=env,check=True)
            missing = subprocess.run([sys.executable, '-c', 'import web'],
                                     env=dict(env, OMR_ADMIN_PASSWORD=''),capture_output=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(b'OMR_ADMIN_PASSWORD', missing.stderr)
