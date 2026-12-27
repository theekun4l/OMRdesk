"""OMRdesk Windows launcher. Data belongs beside the executable, outside the bundle."""
import csv
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import traceback
import webbrowser

from werkzeug.serving import make_server, WSGIRequestHandler

import omr
from app import app, db, initialize, insert_sheet

HOME = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent


def prepare():
    database = Path(os.environ.get('OMR_DB', HOME / 'omr.sqlite3')).resolve()
    app.config['DATABASE'] = str(database)
    fresh = not database.exists()
    initialize()
    if fresh:
        assets = Path(app.static_folder) / 'demo-80'
        with (assets / 'answer-key-80.csv').open(encoding='utf-8-sig') as f:
            answers = [row['Answer'] for row in csv.DictReader(f)]
        scan = omr.read_scan(assets / 'demo-omr-80.png')
        grids = omr.detect(scan, len(answers), 4)
        with app.app_context(), db() as conn:
            eid = conn.execute("""INSERT INTO exams (name,answers,options,reward,penalty,sample)
                                  VALUES (?,?,4,400,100,1)""",
                               ('Maths Practice 01', json.dumps(answers))).lastrowid
            insert_sheet(eid, 'demo-omr-80.png', scan, grids, len(answers))
    return database


class Quiet(WSGIRequestHandler):
    def log(self, *args):
        pass


def main():
    database = prepare()
    server = make_server('127.0.0.1', 0, app, threaded=True, request_handler=Quiet)
    url = f'http://127.0.0.1:{server.server_port}/'
    stop = threading.Event()
    connected = threading.Event()
    closing = threading.Event()

    @app.post('/api/window/<event>')
    def window(event):
        if event == 'open':
            closing.clear()
            connected.set()
        elif event == 'close':
            closing.set()
        return '', 204

    @app.after_request
    def window_events(response):
        if response.mimetype == 'text/html' and response.status_code == 200:
            response.direct_passthrough = False
            events = b"""<script>
            function report(action) {
              fetch('/api/window/'+action,{method:'POST',headers:{'X-OMR':'1'},keepalive:true}).catch(()=>{})
            }
            addEventListener('pageshow',()=>report('open'))
            addEventListener('pagehide',()=>report('close'))
            </script>"""
            response.set_data(response.get_data().replace(b'</body>', events+b'</body>'))
        return response

    threading.Thread(target=server.serve_forever, daemon=True).start()
    # A separate browser profile gives the app a dedicated window and lifecycle.
    windows = [Path(os.environ[x]) for x in ('PROGRAMFILES(X86)', 'PROGRAMFILES', 'LOCALAPPDATA')
               if x in os.environ]
    exe = next((folder / name for name in ('Microsoft/Edge/Application/msedge.exe',
                                           'Google/Chrome/Application/chrome.exe')
                for folder in windows if (folder / name).is_file()), None)
    try:
        if '--smoke-test' in sys.argv:
            (database.parent / 'smoke-url.txt').write_text(url)
            connected.set()
        elif exe:
            opts = [str(exe), '--app='+url, '--no-first-run', '--no-default-browser-check',
                    '--disable-background-mode', '--disable-sync', '--window-size=1360,920',
                    '--user-data-dir='+str(database.parent / '.omrdesk-window')]
            subprocess.Popen(opts)
        elif not webbrowser.open(url):
            raise RuntimeError('Install Microsoft Edge or Google Chrome to open OMRdesk.')
        if not connected.wait(60):
            raise RuntimeError('Could not start the app window. Please close OMRdesk and try again.')
        while not stop.wait(.5):
            if closing.is_set():
                time.sleep(2)
                if closing.is_set():
                    break
            if '--smoke-test' in sys.argv and not (database.parent / 'smoke-url.txt').exists():
                break
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    try:
        main()
    except Exception as ex:
        details = traceback.format_exc()
        if '--smoke-test' in sys.argv:
            (Path(os.environ.get('OMR_DB', HOME/'omr.sqlite3')).parent/'smoke-error.txt').write_text(details)
        else:
            ctypes.windll.user32.MessageBoxW(0, f'Could not open OMRdesk.\n{ex}', 'OMRdesk', 16)
        sys.exit(1)
