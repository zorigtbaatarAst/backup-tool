"""
web/app.py — Flask Web UI + REST API
"""
import logging
import os
import threading
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request

BASE_DIR = Path(__file__).parent.parent
LOG_DIR  = BASE_DIR / 'logs'
LOG_DIR.mkdir(exist_ok=True)

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)-8s  [%(name)s]  %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / 'app.log', encoding='utf-8'),
    ]
)
log = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Active backup threads
_active = {}

# ─────────────────────────────────────────────
# HTML Template
# ─────────────────────────────────────────────

HTML = '''<!DOCTYPE html>
<html lang="mn">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MongoDB Backup Manager</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
         background: #f0f2f5; color: #1a1a2e; min-height: 100vh; }

  .topbar { background: #1a1a2e; color: #fff; padding: 0 24px;
            display: flex; align-items: center; justify-content: space-between; height: 56px; }
  .topbar h1 { font-size: 16px; font-weight: 600; letter-spacing: .5px; }
  .topbar .badge { background: #22d3ee; color: #0e0e1f; font-size: 11px;
                   padding: 2px 8px; border-radius: 10px; font-weight: 600; }

  .main { max-width: 1100px; margin: 0 auto; padding: 24px 16px; }

  .card { background: #fff; border-radius: 12px; border: 1px solid #e5e7eb;
          padding: 20px 24px; margin-bottom: 16px; }
  .card h2 { font-size: 14px; font-weight: 600; color: #374151; margin-bottom: 16px;
             display: flex; align-items: center; gap: 8px; }

  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .grid3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; }

  label { display: block; font-size: 12px; font-weight: 500; color: #6b7280; margin-bottom: 4px; }
  input, select, textarea {
    width: 100%; padding: 8px 10px; border: 1px solid #d1d5db;
    border-radius: 7px; font-size: 13px; font-family: inherit;
    transition: border .15s; background: #fafafa;
  }
  textarea { font-family: monospace; font-size: 12px; resize: vertical; }
  input:focus, select:focus, textarea:focus {
    outline: none; border-color: #3b82f6; background: #fff; }

  .btn { display: inline-flex; align-items: center; gap: 6px; padding: 8px 16px;
         border: none; border-radius: 7px; font-size: 13px; font-weight: 500;
         cursor: pointer; transition: all .15s; white-space: nowrap; }
  .btn-primary  { background: #3b82f6; color: #fff; }
  .btn-primary:hover  { background: #2563eb; }
  .btn-success  { background: #10b981; color: #fff; }
  .btn-success:hover  { background: #059669; }
  .btn-danger   { background: #ef4444; color: #fff; }
  .btn-danger:hover   { background: #dc2626; }
  .btn-ghost    { background: #f3f4f6; color: #374151; border: 1px solid #e5e7eb; }
  .btn-ghost:hover    { background: #e5e7eb; }
  .btn:disabled { opacity: .5; cursor: not-allowed; }

  .projects-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 12px; }
  .project-card {
    background: #fff; border: 1px solid #e5e7eb; border-radius: 10px; padding: 16px;
    transition: box-shadow .15s;
  }
  .project-card:hover { box-shadow: 0 4px 12px rgba(0,0,0,.08); }
  .project-card .name { font-size: 14px; font-weight: 600; color: #111827; margin-bottom: 4px; }
  .project-card .meta { font-size: 11px; color: #9ca3af; margin-bottom: 12px;
                        display: flex; flex-wrap: wrap; gap: 8px; }
  .project-card .actions { display: flex; gap: 6px; flex-wrap: wrap; }

  .badge-ok  { background: #d1fae5; color: #065f46; padding: 2px 8px;
               border-radius: 10px; font-size: 11px; font-weight: 600; }
  .badge-err { background: #fee2e2; color: #991b1b; padding: 2px 8px;
               border-radius: 10px; font-size: 11px; font-weight: 600; }
  .badge-none{ background: #f3f4f6; color: #6b7280; padding: 2px 8px;
               border-radius: 10px; font-size: 11px; }
  .badge-run { background: #dbeafe; color: #1d4ed8; padding: 2px 8px;
               border-radius: 10px; font-size: 11px; font-weight: 600; animation: pulse 1.5s infinite; }
  @keyframes pulse { 0%,100% { opacity:1 } 50% { opacity:.5 } }

  .log-box { background: #0f172a; color: #94a3b8; font-family: monospace; font-size: 12px;
             padding: 14px; border-radius: 8px; height: 240px; overflow-y: auto;
             line-height: 1.6; white-space: pre-wrap; word-break: break-all; }
  .log-box .ok  { color: #4ade80; }
  .log-box .err { color: #f87171; }
  .log-box .warn{ color: #fbbf24; }

  .toggle { display: flex; align-items: center; gap: 8px; }
  .toggle input[type=checkbox] { width: 36px; height: 20px; accent-color: #3b82f6; cursor: pointer; }

  .sep { border: none; border-top: 1px solid #f3f4f6; margin: 16px 0; }
  .hint { font-size: 11px; color: #9ca3af; margin-top: 4px; }
  .form-row { margin-bottom: 12px; }

  #toast { position: fixed; bottom: 24px; right: 24px; z-index: 999;
           display: flex; flex-direction: column; gap: 8px; }
  .toast-item { background: #1e293b; color: #f1f5f9; padding: 10px 16px; border-radius: 8px;
                font-size: 13px; min-width: 220px; border-left: 3px solid #3b82f6;
                animation: slideIn .2s ease; }
  .toast-item.ok  { border-color: #10b981; }
  .toast-item.err { border-color: #ef4444; }
  @keyframes slideIn { from { opacity:0; transform:translateX(20px) } to { opacity:1; transform:none } }
</style>
</head>
<body>

<div class="topbar">
  <h1>🗄 MongoDB Backup Manager</h1>
  <span class="badge" id="scheduler-badge">Scheduler: Уншиж байна...</span>
</div>

<div class="main">

  <!-- Add project -->
  <div class="card">
    <h2>➕ Шинэ project нэмэх</h2>
    <div class="grid2">
      <div class="form-row">
        <label>Project нэр</label>
        <input id="proj-name" placeholder="statistic, hrms, erp ..." />
      </div>
      <div class="form-row">
        <label>Local DB нэр (optional)</label>
        <input id="proj-localdb" placeholder="statistic_backup" />
      </div>
    </div>
    <div class="form-row">
      <label>MongoDB Connection URI</label>
      <textarea id="proj-uri" rows="3"
        placeholder="mongodb://user:pass@host:port/db?authSource=admin&ext.ssh.server=1.2.3.4:22&ext.ssh.username=user&ext.ssh.password=pass"></textarea>
      <div class="hint">SSH extension: ext.ssh.server, ext.ssh.username, ext.ssh.password</div>
    </div>
    <div class="grid2">
      <div class="form-row">
        <label>Cron schedule</label>
        <input id="proj-schedule" placeholder="0 2 * * *" value="0 2 * * *" />
        <div class="hint">MIN HOUR DOM MON DOW — өдөр бүр 02:00 = "0 2 * * *"</div>
      </div>
      <div class="form-row">
        <label>Exclude collections (таслалаар)</label>
        <input id="proj-exclude" placeholder="logs,sessions,cache" />
      </div>
    </div>
    <button class="btn btn-primary" onclick="addProject()">➕ Нэмэх</button>
  </div>

  <!-- Projects list -->
  <div class="card">
    <h2>📋 Projects <span id="proj-count" style="font-weight:400;color:#9ca3af;font-size:12px"></span></h2>
    <div class="projects-grid" id="projects-grid">
      <div style="color:#9ca3af;font-size:13px">Уншиж байна...</div>
    </div>
  </div>

  <!-- Log viewer -->
  <div class="card">
    <h2>📜 Log
      <select id="log-project" style="width:180px;font-size:12px" onchange="loadLog()">
        <option value="">— project сонгох —</option>
      </select>
      <button class="btn btn-ghost" style="margin-left:auto;padding:4px 10px;font-size:12px" onclick="loadLog()">↻ Шинэчлэх</button>
    </h2>
    <div class="log-box" id="log-box">Project сонгоно уу...</div>
  </div>

</div>

<div id="toast"></div>

<script>
const API = '/api';
let projects = {};

// ── Helpers ──────────────────────────────────
function toast(msg, type='info') {
  const el = document.createElement('div');
  el.className = `toast-item ${type === 'success' ? 'ok' : type === 'error' ? 'err' : ''}`;
  el.textContent = msg;
  document.getElementById('toast').appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

async function api(path, opts={}) {
  const r = await fetch(API + path, {
    headers: {'Content-Type': 'application/json'},
    ...opts,
  });
  return r.json();
}

function statusBadge(p) {
  if (p._running) return '<span class="badge-run">● Ажиллаж байна</span>';
  if (!p.last_status) return '<span class="badge-none">Backup хийгдээгүй</span>';
  if (p.last_status === 'success') return '<span class="badge-ok">✓ Амжилттай</span>';
  return '<span class="badge-err">✗ Алдаа</span>';
}

function fmtDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  return d.toLocaleDateString('mn-MN') + ' ' + d.toTimeString().slice(0,5);
}

// ── Projects ─────────────────────────────────
async function loadProjects() {
  const data  = await api('/projects');
  const sched = await api('/scheduler/status');
  projects = {};

  const grid = document.getElementById('projects-grid');
  if (!data.projects || data.projects.length === 0) {
    grid.innerHTML = '<div style="color:#9ca3af;font-size:13px;padding:8px">Project байхгүй байна</div>';
    document.getElementById('proj-count').textContent = '';
    return;
  }

  document.getElementById('proj-count').textContent = `(${data.projects.length})`;

  // Log select sync
  const sel = document.getElementById('log-project');
  const cur = sel.value;
  sel.innerHTML = '<option value="">— project сонгох —</option>';

  grid.innerHTML = data.projects.map(p => {
    projects[p.name] = p;
    p._running = sched.running && sched.running[p.name] === 'running';
    sel.innerHTML += `<option value="${p.name}" ${cur === p.name ? 'selected' : ''}>${p.name}</option>`;

    const ssh = p.remote?.ssh;
    return `
    <div class="project-card" id="pc-${p.name}">
      <div style="display:flex;align-items:flex-start;justify-content:space-between">
        <div class="name">${p.name}</div>
        ${statusBadge(p)}
      </div>
      <div class="meta">
        <span>🗄 ${p.remote?.db}@${p.remote?.host}:${p.remote?.port}</span>
        <span>→ ${p.local?.db}</span>
        ${ssh ? `<span>🔒 ${ssh.host}</span>` : ''}
        <span>⏱ ${p.schedule || '0 2 * * *'}</span>
        <span>Сүүлийн: ${fmtDate(p.last_backup)}</span>
      </div>
      <div class="actions">
        <button class="btn btn-success" style="font-size:12px;padding:6px 12px"
          onclick="runBackup('${p.name}')" ${p._running ? 'disabled' : ''}>
          ▶ Backup хийх
        </button>
        <button class="btn btn-ghost" style="font-size:12px;padding:6px 12px"
          onclick="dryRun('${p.name}')">
          👁 Dry-run
        </button>
        <button class="btn btn-ghost" style="font-size:12px;padding:6px 12px"
          onclick="toggleProject('${p.name}', ${!p.enabled})">
          ${p.enabled ? '⏸ Унтраах' : '▶ Идэвхжүүлэх'}
        </button>
        <button class="btn btn-danger" style="font-size:12px;padding:6px 12px"
          onclick="deleteProject('${p.name}')">
          🗑
        </button>
      </div>
    </div>`;
  }).join('');
}

async function addProject() {
  const name     = document.getElementById('proj-name').value.trim();
  const uri      = document.getElementById('proj-uri').value.trim();
  const localDb  = document.getElementById('proj-localdb').value.trim();
  const schedule = document.getElementById('proj-schedule').value.trim();
  const exclude  = document.getElementById('proj-exclude').value.trim();

  if (!name || !uri) { toast('Нэр болон URI заавал шаардлагатай', 'error'); return; }

  const r = await api('/projects', {
    method: 'POST',
    body: JSON.stringify({ name, uri, local_db: localDb || null, schedule, exclude: exclude || null }),
  });

  if (r.success) {
    toast(`"${name}" амжилттай нэмэгдлээ`, 'success');
    document.getElementById('proj-name').value = '';
    document.getElementById('proj-uri').value  = '';
    document.getElementById('proj-localdb').value = '';
    document.getElementById('proj-exclude').value = '';
    loadProjects();
  } else {
    toast(r.error || 'Алдаа гарлаа', 'error');
  }
}

async function deleteProject(name) {
  if (!confirm(`"${name}" project-г устгах уу?`)) return;
  const r = await api(`/projects/${name}`, { method: 'DELETE' });
  if (r.success) { toast(`"${name}" устгагдлаа`); loadProjects(); }
  else toast(r.error, 'error');
}

async function toggleProject(name, enabled) {
  const r = await api(`/projects/${name}/toggle`, {
    method: 'POST',
    body: JSON.stringify({ enabled }),
  });
  if (r.success) { loadProjects(); }
  else toast(r.error, 'error');
}

// ── Backup ───────────────────────────────────
async function runBackup(name, dry=false) {
  toast(`"${name}" backup эхэллээ...`);
  const r = await api(`/projects/${name}/backup`, {
    method: 'POST',
    body: JSON.stringify({ dry_run: dry }),
  });
  if (r.success !== undefined) {
    if (r.success) toast(`✓ "${name}" backup дууслаа — ${r.total_docs} документ`, 'success');
    else toast(`✗ "${name}" backup алдаатай: ${r.message}`, 'error');
    loadProjects();
    if (document.getElementById('log-project').value === name) loadLog();
  } else {
    toast(r.error || 'Алдаа', 'error');
  }
}

function dryRun(name) { runBackup(name, true); }

// ── Logs ─────────────────────────────────────
async function loadLog() {
  const name = document.getElementById('log-project').value;
  if (!name) return;
  const r = await api(`/projects/${name}/log`);
  const box = document.getElementById('log-box');
  if (!r.log) { box.textContent = 'Log байхгүй байна'; return; }
  box.innerHTML = r.log
    .split('\n')
    .map(l => {
      if (l.includes('ERROR')) return `<span class="err">${l}</span>`;
      if (l.includes('WARNING') || l.includes('⚠')) return `<span class="warn">${l}</span>`;
      if (l.includes('✓') || l.includes('INFO')) return `<span class="ok">${l}</span>`;
      return l;
    })
    .join('\n');
  box.scrollTop = box.scrollHeight;
}

// ── Scheduler status ─────────────────────────
async function updateSchedulerBadge() {
  const r = await api('/scheduler/status');
  const running = Object.values(r.running || {}).filter(v => v === 'running').length;
  const badge = document.getElementById('scheduler-badge');
  badge.textContent = running > 0
    ? `Scheduler: ${running} ажиллаж байна`
    : `Scheduler: Идэвхтэй`;
}

// ── Init ─────────────────────────────────────
loadProjects();
setInterval(() => { loadProjects(); updateSchedulerBadge(); }, 10000);
</script>
</body>
</html>'''


# ─────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────

@app.route('/')
def index():
    return render_template_string(HTML)


@app.route('/api/projects', methods=['GET'])
def api_list_projects():
    from core.config_manager import list_projects, load_project
    result = []
    for name in list_projects():
        try:
            result.append(load_project(name))
        except Exception:
            pass
    return jsonify({'projects': result})


@app.route('/api/projects', methods=['POST'])
def api_add_project():
    from core.config_manager import add_project_from_uri
    data = request.json or {}
    name     = data.get('name', '').strip()
    uri      = data.get('uri', '').strip()
    local_db = data.get('local_db') or None
    schedule = data.get('schedule', '0 2 * * *')
    exclude  = data.get('exclude', '')

    if not name or not uri:
        return jsonify({'success': False, 'error': 'name болон uri шаардлагатай'})

    try:
        config = add_project_from_uri(name, uri, local_db=local_db, schedule=schedule)
        if exclude:
            config['options']['exclude'] = [e.strip() for e in exclude.split(',')]
            from core.config_manager import save_project
            save_project(name, config)
        return jsonify({'success': True, 'config': config})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/projects/<name>', methods=['DELETE'])
def api_delete_project(name):
    from core.config_manager import delete_project
    try:
        delete_project(name)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/projects/<name>/toggle', methods=['POST'])
def api_toggle_project(name):
    from core.config_manager import load_project, save_project
    data    = request.json or {}
    enabled = data.get('enabled', True)
    try:
        config = load_project(name)
        config['enabled'] = enabled
        save_project(name, config)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@app.route('/api/projects/<name>/backup', methods=['POST'])
def api_run_backup(name):
    from core.config_manager import load_project
    from core.backup_engine import run_backup

    data    = request.json or {}
    dry_run = data.get('dry_run', False)

    if name in _active and _active[name].is_alive():
        return jsonify({'success': False, 'error': 'Backup аль хэдийн ажиллаж байна'})

    try:
        config = load_project(name)
    except FileNotFoundError:
        return jsonify({'success': False, 'error': f'Project "{name}" олдсонгүй'})

    # Sync run (UI-д result буцаана)
    try:
        result = run_backup(config, dry_run=dry_run)
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'message': str(e), 'total_docs': 0})


@app.route('/api/projects/<name>/log', methods=['GET'])
def api_get_log(name):
    log_file = LOG_DIR / 'app.log'
    if not log_file.exists():
        return jsonify({'log': ''})
    lines = log_file.read_text(encoding='utf-8').splitlines()
    # Project нэрийг агуулсан мөрүүдийг шүүх
    filtered = [l for l in lines if name in l or 'Backup' in l or 'SSH' in l or 'MongoDB' in l]
    return jsonify({'log': '\n'.join(filtered[-200:])})


@app.route('/api/scheduler/status', methods=['GET'])
def api_scheduler_status():
    from core.scheduler import get_scheduler
    return jsonify({'running': get_scheduler().status()})


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

def main():
    from core.scheduler import get_scheduler
    scheduler = get_scheduler()
    scheduler.start()

    log.info('MongoDB Backup Manager эхэллээ → http://localhost:5055')
    app.run(host='0.0.0.0', port=5055, debug=False, use_reloader=False)


if __name__ == '__main__':
    main()
