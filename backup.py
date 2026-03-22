#!/usr/bin/env python3
"""
backup.py — CLI entry point

Хэрэглээ:
    # Web UI (scheduler + browser)
    python3 backup.py ui

    # Project нэмэх
    python3 backup.py add statistic "mongodb://user:pass@host:port/db?..." --local-db mydb

    # Нэг project backup хийх
    python3 backup.py run statistic

    # Бүх project backup хийх
    python3 backup.py run-all

    # Project жагсаалт
    python3 backup.py list

    # Dry-run
    python3 backup.py run statistic --dry-run
"""

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)-8s  %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('logs/backup.log', encoding='utf-8'),
    ]
)
log = logging.getLogger(__name__)

Path('logs').mkdir(exist_ok=True)


def cmd_ui(args):
    from web.app import main
    main()


def cmd_add(args):
    from core.config_manager import add_project_from_uri
    config = add_project_from_uri(
        name=args.name,
        uri=args.uri,
        local_db=args.local_db,
        schedule=args.schedule,
    )
    if args.exclude:
        config['options']['exclude'] = [e.strip() for e in args.exclude.split(',')]
        from core.config_manager import save_project
        save_project(args.name, config)

    log.info('✓ Project "%s" нэмэгдлээ', args.name)
    log.info('  Remote : %s@%s:%d/%s', config['remote']['username'],
             config['remote']['host'], config['remote']['port'], config['remote']['db'])
    log.info('  Local  : %s:%d/%s', config['local']['host'],
             config['local']['port'], config['local']['db'])
    log.info('  Schedule: %s', config['schedule'])


def cmd_run(args):
    from core.config_manager import load_project
    from core.backup_engine import run_backup

    try:
        config = load_project(args.name)
    except FileNotFoundError:
        log.error('Project "%s" олдсонгүй', args.name)
        sys.exit(1)

    result = run_backup(config, dry_run=args.dry_run)
    sys.exit(0 if result['success'] else 1)


def cmd_run_all(args):
    from core.config_manager import list_projects, load_project
    from core.backup_engine import run_backup

    projects = list_projects()
    if not projects:
        log.info('Project байхгүй байна')
        return

    failed = 0
    for name in projects:
        config = load_project(name)
        if not config.get('enabled', True):
            log.info('"%s" идэвхгүй — алгасав', name)
            continue
        result = run_backup(config, dry_run=args.dry_run)
        if not result['success']:
            failed += 1

    log.info('Бүгд дууслаа — %d/%d амжилттай', len(projects) - failed, len(projects))
    sys.exit(0 if failed == 0 else 1)


def cmd_list(args):
    from core.config_manager import list_projects, load_project

    projects = list_projects()
    if not projects:
        print('Project байхгүй байна')
        return

    print(f'\n{"Нэр":<20} {"Remote DB":<25} {"Local DB":<25} {"Schedule":<15} {"Статус"}')
    print('─' * 100)
    for name in projects:
        try:
            c = load_project(name)
            r = c['remote']
            l = c['local']
            status = c.get('last_status') or '—'
            enabled = '' if c.get('enabled', True) else ' [идэвхгүй]'
            print(f'{name:<20} {r["db"]+"@"+r["host"]:<25} {l["db"]:<25} {c.get("schedule",""):<15} {status}{enabled}')
        except Exception as e:
            print(f'{name:<20} [алдаа: {e}]')
    print()


def cmd_delete(args):
    from core.config_manager import delete_project
    delete_project(args.name)
    log.info('"%s" устгагдлаа', args.name)


def main():
    parser = argparse.ArgumentParser(description='MongoDB Backup Manager CLI')
    sub = parser.add_subparsers(dest='cmd')

    # ui
    sub.add_parser('ui', help='Web UI эхлүүлэх (http://localhost:5055)')

    # add
    p_add = sub.add_parser('add', help='Project нэмэх')
    p_add.add_argument('name', help='Project нэр')
    p_add.add_argument('uri',  help='MongoDB connection URI')
    p_add.add_argument('--local-db',  default=None)
    p_add.add_argument('--schedule',  default='0 2 * * *')
    p_add.add_argument('--exclude',   default=None, help='Хасах collection-үүд')

    # run
    p_run = sub.add_parser('run', help='Нэг project backup хийх')
    p_run.add_argument('name')
    p_run.add_argument('--dry-run', action='store_true')

    # run-all
    p_all = sub.add_parser('run-all', help='Бүх project backup хийх')
    p_all.add_argument('--dry-run', action='store_true')

    # list
    sub.add_parser('list', help='Project жагсаалт')

    # delete
    p_del = sub.add_parser('delete', help='Project устгах')
    p_del.add_argument('name')

    args = parser.parse_args()

    dispatch = {
        'ui':      cmd_ui,
        'add':     cmd_add,
        'run':     cmd_run,
        'run-all': cmd_run_all,
        'list':    cmd_list,
        'delete':  cmd_delete,
    }

    if not args.cmd or args.cmd not in dispatch:
        parser.print_help()
        return

    try:
        dispatch[args.cmd](args)
    except KeyboardInterrupt:
        log.info('Цуцлагдлаа')


if __name__ == '__main__':
    main()
