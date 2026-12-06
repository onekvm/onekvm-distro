#!/usr/bin/env python3
"""Real HTTP and config tests; the daemon must send only local addresses."""
import http.server
import ipaddress
import json
import pathlib
import subprocess
import tempfile
import threading
import urllib.parse
from cli_fixture import cli_environment

seen = []
class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert set(body) == {'hosts'}
        assert len(body['hosts']) == 1
        ip = ipaddress.ip_address(body['hosts'][0])
        assert ip.is_private and not ip.is_loopback
        assert urllib.parse.unquote(self.path) == '/api/discovery-cache?cidr=' + str(ipaddress.ip_network(str(ip) + '/24', strict=False)), self.path
        assert self.headers['Origin'] == origin
        seen.append(body)
        self.send_response(204)
        self.end_headers()
    def log_message(self, *args):
        pass

server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
origin = f'http://127.0.0.1:{server.server_port}'
threading.Thread(target=server.serve_forever, daemon=True).start()
binary = str(pathlib.Path(__file__).resolve().parents[1] / 'files' / 'onekvm-discovery')
with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory) / 'config.json'
    env = cli_environment(directory, path)
    config = {'network': {'discovery_enabled': True, 'discovery_url': origin + '/page?ignored=1#finder', 'use_custom_discovery_url': True}, 'auth': {'password': 'must-not-be-sent'}}
    path.write_text(json.dumps(config))
    result = subprocess.run([binary, '--once'], env=env, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert seen, 'CLI addresses were not reported'
    count = len(seen)
    config['network']['discovery_enabled'] = False
    path.write_text(json.dumps(config))
    assert subprocess.run([binary, '--once'], env=env).returncode == 0
    assert len(seen) == count
    path.write_text('{invalid')
    assert subprocess.run([binary, '--once'], env=env).returncode == 1
    assert len(seen) == count
server.shutdown()
print('discovery protocol tests passed')
