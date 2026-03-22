"""
core/scheduler.py — Cron-д суурилсан автомат backup scheduler
"""
import logging
import threading
import time
from datetime import datetime

log = logging.getLogger(__name__)


def _parse_cron(cron_str: str, now: datetime) -> bool:
    """Энгийн cron expression шалгах: 'MIN HOUR DOM MON DOW'"""
    try:
        parts = cron_str.strip().split()
        if len(parts) != 5:
            return False
        minute, hour, dom, month, dow = parts

        def match(field, value):
            if field == '*':
                return True
            if ',' in field:
                return any(match(f.strip(), value) for f in field.split(','))
            if '-' in field:
                a, b = field.split('-')
                return int(a) <= value <= int(b)
            if '/' in field:
                base, step = field.split('/')
                start = 0 if base == '*' else int(base)
                return (value - start) % int(step) == 0
            return int(field) == value

        return (match(minute, now.minute) and
                match(hour, now.hour) and
                match(dom, now.day) and
                match(month, now.month) and
                match(dow, now.weekday()))
    except Exception:
        return False


class BackupScheduler:
    """
    Background thread-д cron schedule-г шалгаж backup ажиллуулна

    Хэрэглээ:
        scheduler = BackupScheduler()
        scheduler.start()
        scheduler.stop()
    """

    def __init__(self):
        self._thread   = None
        self._stop     = threading.Event()
        self._running  = {}   # project_name -> thread

    def start(self):
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name='BackupScheduler')
        self._thread.start()
        log.info('BackupScheduler эхэллээ')

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        log.info('BackupScheduler зогслоо')

    def _loop(self):
        last_check = None
        while not self._stop.is_set():
            now = datetime.now().replace(second=0, microsecond=0)

            if now != last_check:
                last_check = now
                self._tick(now)

            self._stop.wait(timeout=10)

    def _tick(self, now: datetime):
        from core.config_manager import list_projects, load_project
        from core.backup_engine import run_backup

        for name in list_projects():
            try:
                config = load_project(name)
            except Exception:
                continue

            if not config.get('enabled', True):
                continue

            schedule = config.get('schedule', '0 2 * * *')
            if not _parse_cron(schedule, now):
                continue

            # Давхардсан ажил байвал алгасах
            if name in self._running and self._running[name].is_alive():
                log.warning('Scheduler: %s аль хэдийн ажиллаж байна — алгасав', name)
                continue

            log.info('Scheduler: %s backup эхэлж байна (%s)', name, now.strftime('%H:%M'))
            t = threading.Thread(
                target=self._run_one,
                args=(name, config),
                daemon=True,
                name=f'backup-{name}',
            )
            self._running[name] = t
            t.start()

    def _run_one(self, name, config):
        from core.backup_engine import run_backup
        try:
            result = run_backup(config)
            status = '✓' if result['success'] else '✗'
            log.info('Scheduler: %s %s  docs=%d  time=%.1fs',
                     name, status, result['total_docs'], result['elapsed'])
        except Exception as e:
            log.error('Scheduler: %s алдаа: %s', name, e)

    def status(self) -> dict:
        return {
            name: 'running' if t.is_alive() else 'idle'
            for name, t in self._running.items()
        }


# Global scheduler instance
_scheduler = BackupScheduler()


def get_scheduler() -> BackupScheduler:
    return _scheduler
