"""
core/backup_engine.py — Backup гүйцэтгэх engine
"""
import logging
import time
from datetime import datetime

log = logging.getLogger(__name__)
LINE = '═' * 60


def section(title):
    log.info(LINE)
    log.info('  %s', title)
    log.info(LINE)


def connect_mongo(host, port, db, username, password, auth_src, timeout, direct=False):
    from pymongo import MongoClient
    kwargs = dict(
        host=host, port=port,
        serverSelectionTimeoutMS=timeout,
    )
    if username:
        kwargs['username']  = username
        kwargs['password']  = password
        kwargs['authSource'] = auth_src
    if direct:
        kwargs['directConnection'] = True
    client = MongoClient(**kwargs)
    client.admin.command('ping')
    return client


def copy_collection(src_col, dst_col, batch_size=1000, dry_run=False, progress_cb=None):
    total = src_col.count_documents({})
    if total == 0:
        log.info('  %-40s  0 документ', src_col.name)
        return 0, 0

    if dry_run:
        log.info('  %-40s  %6d документ  [dry-run]', src_col.name, total)
        return total, 0

    dst_col.drop()

    copied = 0
    errors = 0
    t0     = time.time()
    batch  = []

    for doc in src_col.find({}, batch_size=batch_size):
        batch.append(doc)
        if len(batch) >= batch_size:
            try:
                dst_col.insert_many(batch, ordered=False)
                copied += len(batch)
            except Exception as e:
                errors += len(batch)
                log.warning('    insert_many алдаа: %s', e)
            batch = []
            if progress_cb:
                progress_cb(copied, total, src_col.name)

    if batch:
        try:
            dst_col.insert_many(batch, ordered=False)
            copied += len(batch)
        except Exception as e:
            errors += len(batch)
            log.warning('    last batch алдаа: %s', e)

    elapsed = time.time() - t0
    speed   = int(copied / elapsed) if elapsed > 0 else 0
    status  = '✓' if errors == 0 else '⚠'
    log.info('  %s %-38s  %6d / %6d  %5.1fs  %d/s',
             status, src_col.name, copied, total, elapsed, speed)
    return copied, errors


def copy_indexes(src_col, dst_col):
    for name, idx in src_col.index_information().items():
        if name == '_id_':
            continue
        keys = idx['key']
        opts = {k: v for k, v in idx.items() if k not in ('v', 'key', 'ns', 'name')}
        try:
            dst_col.create_index(keys, **opts)
        except Exception as e:
            log.warning('    Index алдаа (%s): %s', name, e)


def run_backup(config: dict, dry_run=False, progress_cb=None) -> dict:
    """
    Нэг project-ийн backup хийнэ.

    Returns:
        {success, collections, total_docs, errors, elapsed, timestamp}
    """
    from core.tunnel import SSHTunnel
    from core.config_manager import save_project

    remote  = config['remote']
    local   = config['local']
    opts    = config.get('options', {})
    ssh_cfg = remote.get('ssh')

    result = {
        'success':     False,
        'collections': 0,
        'total_docs':  0,
        'errors':      0,
        'elapsed':     0,
        'timestamp':   datetime.now().isoformat(),
        'message':     '',
    }

    section(f'Backup: {config["name"]}')
    log.info('  Remote : %s@%s:%d/%s', remote['username'], remote['host'], remote['port'], remote['db'])
    log.info('  Local  : %s:%d/%s',    local['host'], local['port'], local['db'])
    log.info('  SSH    : %s', f'{ssh_cfg["host"]}:{ssh_cfg["port"]}' if ssh_cfg else 'байхгүй')
    log.info('  Dry run: %s', dry_run)

    t0 = time.time()
    tunnel = remote_client = local_client = None

    try:
        # SSH tunnel
        if ssh_cfg:
            tunnel = SSHTunnel(
                ssh_host=ssh_cfg['host'],    ssh_port=ssh_cfg['port'],
                ssh_user=ssh_cfg['username'], ssh_pass=ssh_cfg['password'],
                remote_host=remote['host'],  remote_port=remote['port'],
            )
            tunnel.start()
            mongo_host = '127.0.0.1'
            mongo_port = tunnel.local_port
        else:
            mongo_host = remote['host']
            mongo_port = remote['port']

        remote_client = connect_mongo(
            mongo_host, mongo_port,
            remote['db'], remote['username'], remote['password'],
            remote['auth_src'], remote['timeout'],
            direct=True,
        )
        log.info('✓ Remote MongoDB холбогдлоо')

        local_client = connect_mongo(
            local['host'], local['port'],
            local['db'],
            local.get('username'), local.get('password'),
            'admin', 5000,
        )
        log.info('✓ Local MongoDB холбогдлоо')

        src_db = remote_client[remote['db']]
        dst_db = local_client[local['db']]

        # Collections
        include = opts.get('include') or []
        exclude = set(opts.get('exclude') or [])
        all_cols = sorted(src_db.list_collection_names())

        if include:
            collections = [c for c in all_cols if c in include]
        elif exclude:
            collections = [c for c in all_cols if c not in exclude]
        else:
            collections = all_cols

        section(f'{len(collections)} collection хуулна')

        total_docs = total_errors = 0
        for col_name in collections:
            copied, errors = copy_collection(
                src_db[col_name], dst_db[col_name],
                batch_size=opts.get('batch_size', 1000),
                dry_run=dry_run,
                progress_cb=progress_cb,
            )
            if opts.get('copy_indexes', True) and not dry_run:
                copy_indexes(src_db[col_name], dst_db[col_name])
            total_docs   += copied
            total_errors += errors

        elapsed = time.time() - t0
        result.update({
            'success':     total_errors == 0,
            'collections': len(collections),
            'total_docs':  total_docs,
            'errors':      total_errors,
            'elapsed':     round(elapsed, 1),
            'message':     'OK' if total_errors == 0 else f'{total_errors} алдаа',
        })

        section('Дууслаа')
        log.info('  Collection  : %d',     len(collections))
        log.info('  Документ    : %d',     total_docs)
        log.info('  Алдаа       : %d',     total_errors)
        log.info('  Хугацаа     : %.1f s', elapsed)

    except Exception as e:
        elapsed = time.time() - t0
        result.update({'success': False, 'elapsed': round(elapsed, 1), 'message': str(e)})
        log.error('Backup алдаа: %s', e, exc_info=True)

    finally:
        for c in (remote_client, local_client):
            try:
                if c: c.close()
            except: pass
        if tunnel:
            try: tunnel.stop()
            except: pass

    # Config-д сүүлийн backup мэдээллийг хадгалах
    if not dry_run:
        config['last_backup'] = result['timestamp']
        config['last_status'] = 'success' if result['success'] else 'error'
        save_project(config['name'], config)

    return result
