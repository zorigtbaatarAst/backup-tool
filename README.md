# MongoDB Backup Manager

## Суулгах
pip install -r requirements.txt

## Web UI
python3 backup.py ui
# → http://localhost:5055

## CLI
python3 backup.py add statistic "mongodb://user:pass@host:port/db?authSource=admin&ext.ssh.server=1.2.3.4:22&ext.ssh.username=user&ext.ssh.password=pass"
python3 backup.py run statistic
python3 backup.py run-all
python3 backup.py list
python3 backup.py delete statistic
