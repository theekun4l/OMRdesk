$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:PYINSTALLER_CONFIG_DIR = Join-Path $PSScriptRoot '.build\cache'
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force -Path '.build' | Out-Null
python -m PyInstaller --onefile --windowed --noconfirm --name OMRdesk --icon "packaging/omr.ico" --add-data "static:static" --distpath . --workpath ".build/output" --specpath . --exclude-module scipy --exclude-module torch --exclude-module matplotlib --exclude-module pandas --exclude-module IPython --exclude-module tkinter --exclude-module skimage --exclude-module pytest --exclude-module pyarrow --exclude-module django --exclude-module jupyter --exclude-module PyQt5 --exclude-module lxml --exclude-module cryptography --exclude-module sqlalchemy --exclude-module PIL.ImageQt desktop.py
exit $LASTEXITCODE
