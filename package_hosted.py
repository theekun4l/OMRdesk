"""Build an allowlisted deployment archive without local data and test that copy."""
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    archive = root / 'OMRdesk-Deploy.zip'
    files = [
        'web.py','app.py','omr.py','answer_list.py','Dockerfile','.dockerignore',
        'requirements-hosted.txt','HOSTING.md','tests/test_app.py','tests/test_hosted.py',
    ]
    assets = ['actions.js','app.js','icons.js','exams.js','crops.js','index.html','forms.css',
              'responsive.css','style.css','logo.svg','answer-key.csv','demo-80/answer-key-80.csv',
              'demo-80/answer-key-80.pdf','demo-80/demo-omr-80.png','demo-80/maths-demo-80.zip',
              'demo-80/questions-80.csv']
    files.extend('static/'+a for a in assets)
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name in files:
            z.write(root / name, name)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        assert z.testzip() is None and z.namelist() == files
        assert not any('sqlite' in p or '.env' in p or p.endswith('.exe') for p in z.namelist())
        z.extractall(tmp)
        subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=tmp,check=True)
    print(archive,archive.stat().st_size)


if __name__ == '__main__':
    main()
