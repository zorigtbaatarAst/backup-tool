"""
core/config_manager.py — Project config удирдах, MongoDB URI parse хийх
"""
import json
import re
import urllib.parse
from pathlib import Path

CONFIGS_DIR = Path(__file__).parent.parent / 'configs'
CONFIGS_DIR.mkdir(exist_ok=True)


def parse_mongo_uri(uri: str) -> dict:
    """
    MongoDB URI-г parse хийж dict болгоно.
    SSH extension params-ийг (ext.ssh.*) тусад нь авна.

    mongodb://user:pass@host:port/db?authSource=admin&ext.ssh.server=host:port&...
    """
    uri = uri.strip()

    # ext.ssh.* params-ийг URI-с тусгаарлан авах
    ssh_params = {}
    clean_uri  = uri

    def extract_ssh(match):
        key = match.group(1)
        val = urllib.parse.unquote(match.group(2))
        ssh_params[key] = val
        return ''

    clean_uri = re.sub(r'[&?]ext\.ssh\.(\w+)=([^&]+)', extract_ssh, clean_uri)
    clean_uri = re.sub(r'\?&', '?', clean_uri)
    clean_uri = re.sub(r'\?$', '', clean_uri)

    parsed = urllib.parse.urlparse(clean_uri)
    qs     = urllib.parse.parse_qs(parsed.query)

    # SSH config
    ssh = None
    if 'server' in ssh_params:
        ssh_host, ssh_port = ssh_params['server'].split(':') if ':' in ssh_params['server'] else (ssh_params['server'], '22')
        ssh = {
            'host':     ssh_host,
            'port':     int(ssh_port),
            'username': ssh_params.get('username', ''),
            'password': ssh_params.get('password', ''),
        }

    return {
        'host':     parsed.hostname or 'localhost',
        'port':     parsed.port or 27017,
        'db':       parsed.path.lstrip('/').split('?')[0] or 'test',
        'username': urllib.parse.unquote(parsed.username or ''),
        'password': urllib.parse.unquote(parsed.password or ''),
        'auth_src': qs.get('authSource', ['admin'])[0],
        'timeout':  int(qs.get('connectTimeoutMS', ['5000'])[0]),
        'ssh':      ssh,
    }


def list_projects() -> list:
    return sorted([p.stem for p in CONFIGS_DIR.glob('*.json')])


def load_project(name: str) -> dict:
    path = CONFIGS_DIR / f'{name}.json'
    if not path.exists():
        raise FileNotFoundError(f'Project "{name}" олдсонгүй')
    return json.loads(path.read_text(encoding='utf-8'))


def save_project(name: str, config: dict):
    path = CONFIGS_DIR / f'{name}.json'
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding='utf-8')


def delete_project(name: str):
    path = CONFIGS_DIR / f'{name}.json'
    if path.exists():
        path.unlink()


def add_project_from_uri(name: str, uri: str, local_db: str = None, schedule: str = None) -> dict:
    """
    URI-с project config үүсгэж хадгална

    schedule: cron string, жишээ: '0 2 * * *' (өдөр бүр 02:00)
    """
    remote = parse_mongo_uri(uri)
    config = {
        'name':    name,
        'remote':  remote,
        'local': {
            'host':     'localhost',
            'port':     27017,
            'db':       local_db or f'{remote["db"]}_backup',
            'username': None,
            'password': None,
        },
        'options': {
            'batch_size':  1000,
            'exclude':     [],
            'include':     [],
            'copy_indexes': True,
        },
        'schedule':    schedule or '0 2 * * *',
        'enabled':     True,
        'last_backup': None,
        'last_status': None,
    }
    save_project(name, config)
    return config
