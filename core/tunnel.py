"""
core/tunnel.py — SSH Tunnel (paramiko шууд)
"""
import select
import socket
import threading
import time
import logging

log = logging.getLogger(__name__)


class _ForwardHandler(threading.Thread):
    def __init__(self, local_sock, transport, remote_host, remote_port):
        super().__init__(daemon=True)
        self.local_sock  = local_sock
        self.transport   = transport
        self.remote_host = remote_host
        self.remote_port = remote_port

    def run(self):
        try:
            channel = self.transport.open_channel(
                'direct-tcpip',
                (self.remote_host, self.remote_port),
                self.local_sock.getpeername(),
            )
        except Exception as e:
            log.debug('Channel нээж чадсангүй: %s', e)
            self.local_sock.close()
            return
        try:
            while True:
                r, _, _ = select.select([self.local_sock, channel], [], [], 1.0)
                if self.local_sock in r:
                    data = self.local_sock.recv(4096)
                    if not data: break
                    channel.send(data)
                if channel in r:
                    data = channel.recv(4096)
                    if not data: break
                    self.local_sock.send(data)
        except Exception:
            pass
        finally:
            self.local_sock.close()
            channel.close()


class _ForwardServer(threading.Thread):
    def __init__(self, local_port, transport, remote_host, remote_port):
        super().__init__(daemon=True)
        self.local_port   = local_port
        self.transport    = transport
        self.remote_host  = remote_host
        self.remote_port  = remote_port
        self._stop        = threading.Event()
        self.server_sock  = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind(('127.0.0.1', self.local_port))
        self.server_sock.listen(10)
        self.server_sock.settimeout(1.0)

    def run(self):
        while not self._stop.is_set():
            try:
                client_sock, _ = self.server_sock.accept()
            except socket.timeout:
                continue
            except Exception:
                break
            _ForwardHandler(client_sock, self.transport, self.remote_host, self.remote_port).start()

    def stop(self):
        self._stop.set()
        try: self.server_sock.close()
        except: pass


class SSHTunnel:
    def __init__(self, ssh_host, ssh_port, ssh_user, ssh_pass, remote_host, remote_port):
        self.ssh_host    = ssh_host
        self.ssh_port    = ssh_port
        self.ssh_user    = ssh_user
        self.ssh_pass    = ssh_pass
        self.remote_host = remote_host
        self.remote_port = remote_port
        self.local_port  = None
        self._client     = None
        self._server     = None

    def _free_port(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            return s.getsockname()[1]

    def start(self):
        import paramiko
        self._client = paramiko.SSHClient()
        self._client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self._client.connect(
            self.ssh_host, port=self.ssh_port,
            username=self.ssh_user, password=self.ssh_pass,
            timeout=15, look_for_keys=False, allow_agent=False,
        )
        transport = self._client.get_transport()
        transport.set_keepalive(30)
        self.local_port = self._free_port()
        self._server = _ForwardServer(self.local_port, transport, self.remote_host, self.remote_port)
        self._server.start()
        time.sleep(0.3)
        log.info('SSH tunnel нээгдлээ → local:%d → %s:%d', self.local_port, self.remote_host, self.remote_port)

    def stop(self):
        if self._server: self._server.stop()
        if self._client: self._client.close()
        log.info('SSH tunnel хаагдлаа')

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *_):
        self.stop()
