from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
with ZipFile('tray.pyz','w',ZIP_STORED) as out:
    out.write('tray.py','__main__.py')
    for f in Path('py_modules/dbus_next').rglob('*.py'):
        out.write(f,f.relative_to('py_modules'))
    out.write(next(Path('py_modules').glob('*.dist-info/LICENSE')),'LICENSE')
