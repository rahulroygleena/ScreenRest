"""Build the offline x64 installer on Linux with NSIS 3.11 and Python 3.10+."""
from pathlib import Path
from hashlib import sha256
import os
import shutil
import subprocess
import sys
import urllib.request
from zipfile import ZipFile

repo = Path(__file__).resolve().parents[1]
src = repo / 'installer'
out = repo / 'out'
runtime = out / 'payload'
cache = Path(os.environ.get('SCREENREST_CACHE', out / 'cache')).resolve()
cache.mkdir(parents=True, exist_ok=True)
if runtime.exists():
    shutil.rmtree(runtime)
runtime.mkdir(parents=True)
checks = {
    'python.zip': '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3',
    'PySide6_Essentials-6.8.3-cp39-abi3-win_amd64.whl': '3c0fae5550aff69f2166f46476c36e0ef56ce73d84829eac4559770b0c034b07',
    'shiboken6-6.8.3-cp39-abi3-win_amd64.whl': 'bca3a94513ce9242f7d4bbdca902072a1631888e0aa3a8711a52cc5dbe93588f',
}
if not (cache / 'python.zip').exists():
    urllib.request.urlretrieve('https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip',
                               cache / 'python.zip')
if not all((cache / f).exists() for f in checks):
    subprocess.run([sys.executable, '-m', 'pip', 'download', '--only-binary=:all:',
                    '--platform', 'win_amd64', '--python-version', '312', '--dest', str(cache),
                    'PySide6-Essentials==6.8.3', 'shiboken6==6.8.3'], check=True)
for name, digest in checks.items():
    archive = cache / name
    if sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError(f'Unexpected file digest for {name}')
    with ZipFile(archive) as z:
        if name == 'python.zip':
            z.extractall(runtime)
            continue
        for member in z.namelist():
            if member.endswith('/') or '.dist-info/' in member:
                continue
            path = Path(member)
            if member.startswith('shiboken6/') and path.suffix in ('.py', '.dll', '.pyd'):
                z.extract(member, runtime)
            if not member.startswith('PySide6/'):
                continue
            if (path.name in {'QtCore.pyd', 'QtGui.pyd', 'QtWidgets.pyd', 'QtTest.pyd',
                              'Qt6Core.dll', 'Qt6Gui.dll', 'Qt6Widgets.dll', 'Qt6Test.dll',
                              'pyside6.abi3.dll', 'concrt140.dll'}
                    or path.name.startswith(('msvcp140', 'vcruntime140'))
                    or member in ('PySide6/plugins/platforms/qwindows.dll',
                                  'PySide6/plugins/platforms/qoffscreen.dll')
                    or (path.suffix == '.py' and (len(path.parts) == 2 or path.parts[1] == 'support'))):
                z.extract(member, runtime)
(runtime / 'qt.conf').write_text('[Paths]\nPlugins=PySide6/plugins\n', encoding='ascii')
for name in ['screenrest.py', 'LICENSE', 'README.md']:
    shutil.copyfile(repo / name, runtime / name)
shutil.copyfile(src / 'check.py', runtime / 'check.py')
shutil.copytree(repo / 'assets', runtime / 'assets')
shutil.copytree(src / 'licenses', runtime / 'licenses')
for path in ('PySide6/plugins/platforms/qwindows.dll', 'PySide6/QtWidgets.pyd',
             'pythonw.exe', 'python312.dll', 'shiboken6/Shiboken.pyd'):
    if not (runtime / path).is_file():
        raise FileNotFoundError(path)

def compile_nsis(name):
    subprocess.run(['makensis', '-V2', name], cwd=src, check=True)

compile_nsis('launcher.nsi')
files = sorted(p.relative_to(runtime) for p in runtime.rglob('*') if p.is_file())
folders = sorted((p.relative_to(runtime) for p in runtime.rglob('*') if p.is_dir()),
                 key=lambda p: (-len(p.parts), str(p)))
with (out / 'remove.nsh').open('w', encoding='utf-8') as f:
    for command, paths in [('Delete', files), ('RMDir', folders)]:
        for path in paths:
            rel = str(path).replace('/', chr(92))
            print(f'{command} "$INSTDIR\\{rel}"', file=f)
for path in runtime.rglob('*'):
    os.utime(path, (1743575477, 1743575477))
compile_nsis('setup.nsi')
setup = out / 'ScreenRest_2.0.1_Setup_x64.exe'
digest = sha256(setup.read_bytes()).hexdigest()
(out / 'SHA256SUMS.txt').write_text(f'{digest}  {setup.name}\n', encoding='ascii')
print(setup.name, setup.stat().st_size, digest)
