#!/usr/bin/env python3
"""
setup.py — Universal setup script
Mac, Linux, Windows бүгдэд ажилладаг
"""
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).parent
VENV_DIR = BASE_DIR / '.venv'

REQUIRED = ['pymongo', 'paramiko', 'flask', 'click', 'werkzeug', 'itsdangerous', 'jinja2']

OS   = platform.system()   # 'Darwin', 'Linux', 'Windows'
ARCH = platform.machine()

GREEN  = '\033[92m'
YELLOW = '\033[93m'
RED    = '\033[91m'
BLUE   = '\033[94m'
RESET  = '\033[0m'
BOLD   = '\033[1m'

def c(color, text): return f'{color}{text}{RESET}' if OS != 'Windows' else text
def ok(msg):   print(c(GREEN,  f'  ✓ {msg}'))
def warn(msg): print(c(YELLOW, f'  ⚠ {msg}'))
def err(msg):  print(c(RED,    f'  ✗ {msg}'))
def info(msg): print(c(BLUE,   f'  → {msg}'))
def head(msg): print(f'\n{c(BOLD, msg)}')
def line():    print('─' * 50)


def run(cmd, capture=True, check=True):
    return subprocess.run(
        cmd, shell=True, capture_output=capture,
        text=True, check=check
    )


def get_python():
    """Python executable олох"""
    for py in ('python3.12', 'python3.11', 'python3.10', 'python3', 'python'):
        path = shutil.which(py)
        if path:
            try:
                r = run(f'"{path}" --version')
                ver = r.stdout.strip() or r.stderr.strip()
                major, minor = [int(x) for x in ver.split()[1].split('.')[:2]]
                if major >= 3 and minor >= 9:
                    return path, ver
            except Exception:
                continue
    return None, None


def create_venv(python):
    head('Virtual environment үүсгэж байна...')
    if VENV_DIR.exists():
        warn(f'.venv аль хэдийн байна — алгасав')
        return True
    try:
        run(f'"{python}" -m venv "{VENV_DIR}"')
        ok(f'.venv үүсгэгдлээ: {VENV_DIR}')
        return True
    except Exception as e:
        err(f'venv үүсгэж чадсангүй: {e}')
        return False


def get_venv_python():
    if OS == 'Windows':
        return str(VENV_DIR / 'Scripts' / 'python.exe')
    return str(VENV_DIR / 'bin' / 'python3')


def get_venv_pip():
    if OS == 'Windows':
        return str(VENV_DIR / 'Scripts' / 'pip.exe')
    return str(VENV_DIR / 'bin' / 'pip')


def install_packages():
    head('Package суулгаж байна...')
    pip = get_venv_pip()
    try:
        run(f'"{pip}" install --upgrade pip', capture=True)
        pkgs = ' '.join(REQUIRED)
        result = run(f'"{pip}" install {pkgs}', capture=False)
        ok('Бүх package суулгагдлаа')
        return True
    except Exception as e:
        err(f'Package суулгахад алдаа: {e}')
        return False


def verify_packages():
    head('Package шалгаж байна...')
    py = get_venv_python()
    all_ok = True
    for pkg in REQUIRED:
        try:
            run(f'"{py}" -c "import {pkg.replace(\"-\", \"_\")}"')
            ok(pkg)
        except Exception:
            err(f'{pkg} суулгагдаагүй байна')
            all_ok = False
    return all_ok


def create_dirs():
    head('Директор үүсгэж байна...')
    for d in ('configs', 'logs'):
        p = BASE_DIR / d
        p.mkdir(exist_ok=True)
        ok(d)


def create_launcher():
    head('Launcher script үүсгэж байна...')

    if OS == 'Windows':
        # .bat файл
        bat = BASE_DIR / 'start.bat'
        bat.write_text(f'''@echo off
cd /d "%~dp0"
call ".venv\\Scripts\\activate.bat"
python backup.py %*
''', encoding='utf-8')
        ok(f'start.bat үүсгэгдлээ')

        ui_bat = BASE_DIR / 'start-ui.bat'
        ui_bat.write_text(f'''@echo off
cd /d "%~dp0"
call ".venv\\Scripts\\activate.bat"
start "" http://localhost:5055
python backup.py ui
''', encoding='utf-8')
        ok('start-ui.bat үүсгэгдлээ')

    else:
        # .sh файл
        sh = BASE_DIR / 'start.sh'
        sh.write_text(f'''#!/bin/bash
cd "$(dirname "$0")"
source .venv/bin/activate
python3 backup.py "$@"
''', encoding='utf-8')
        sh.chmod(0o755)
        ok('start.sh үүсгэгдлээ')

        ui_sh = BASE_DIR / 'start-ui.sh'
        ui_sh.write_text(f'''#!/bin/bash
cd "$(dirname "$0")"
source .venv/bin/activate

# Browser нээх
if command -v xdg-open &>/dev/null; then
    (sleep 2 && xdg-open http://localhost:5055) &
elif command -v open &>/dev/null; then
    (sleep 2 && open http://localhost:5055) &
fi

python3 backup.py ui
''', encoding='utf-8')
        ui_sh.chmod(0o755)
        ok('start-ui.sh үүсгэгдлээ')


def print_summary(python_ver):
    head('Setup дууслаа!')
    line()
    print()
    print(c(GREEN, '  MongoDB Backup Manager бэлэн боллоо'))
    print()
    print(f'  Python  : {python_ver}')
    print(f'  OS      : {OS} {ARCH}')
    print(f'  Location: {BASE_DIR}')
    print()

    if OS == 'Windows':
        print(c(BOLD, '  Ажиллуулах:'))
        print('    start-ui.bat            — Web UI нээх')
        print('    start.bat ui            — Web UI (browser нээхгүй)')
        print('    start.bat add <name> <uri>  — Project нэмэх')
        print('    start.bat run <name>        — Backup хийх')
        print('    start.bat list              — Жагсаалт')
    else:
        print(c(BOLD, '  Ажиллуулах:'))
        print('    ./start-ui.sh           — Web UI нээх → http://localhost:5055')
        print('    ./start.sh ui           — Web UI (browser нээхгүй)')
        print('    ./start.sh add <name> <uri>  — Project нэмэх')
        print('    ./start.sh run <name>        — Backup хийх')
        print('    ./start.sh list              — Жагсаалт')

    print()
    print('  URI жишээ:')
    print(c(YELLOW,
        '    mongodb://user:pass@host:27017/db?authSource=admin'
        '&ext.ssh.server=1.2.3.4:22&ext.ssh.username=u&ext.ssh.password=p'
    ))
    print()
    line()


def main():
    print()
    print(c(BOLD, '╔══════════════════════════════════════════════════╗'))
    print(c(BOLD, '║     MongoDB Backup Manager — Setup               ║'))
    print(c(BOLD, '╚══════════════════════════════════════════════════╝'))
    print(f'  OS: {OS} {ARCH}  |  Python: {sys.version.split()[0]}')
    line()

    # 1. Python олох
    head('Python шалгаж байна...')
    python, python_ver = get_python()
    if not python:
        err('Python 3.9+ олдсонгүй')
        if OS == 'Darwin':
            info('Суулгах: brew install python3')
        elif OS == 'Linux':
            info('Суулгах: sudo apt install python3  эсвэл  sudo dnf install python3')
        elif OS == 'Windows':
            info('Татаж авах: https://www.python.org/downloads/')
        sys.exit(1)
    ok(f'{python_ver} олдлоо: {python}')

    # 2. venv
    if not create_venv(python):
        sys.exit(1)

    # 3. Packages
    if not install_packages():
        sys.exit(1)

    # 4. Verify
    if not verify_packages():
        err('Зарим package суулгагдаагүй байна')
        sys.exit(1)

    # 5. Dirs
    create_dirs()

    # 6. Launchers
    create_launcher()

    # Done
    print_summary(python_ver)


if __name__ == '__main__':
    main()
