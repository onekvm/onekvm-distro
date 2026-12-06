#!/usr/bin/env python3
"""Exercise CLI failure recovery, URL origins, LAN filtering and proxy isolation."""
import base64
import copy
import http.server
import json
import pathlib
import subprocess
import tempfile
import threading
from cli_fixture import cli_environment

binary = pathlib.Path(__file__).resolve().parents[1] / 'files' / 'onekvm-discovery'
seen = []


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        seen.append((self.path, dict(self.headers), body))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
origin = f'http://127.0.0.1:{server.server_port}'
try:
    with tempfile.TemporaryDirectory() as directory:
        root = pathlib.Path(directory)
        config = root / 'config.json'
        addresses = root / 'addresses.json'
        env = cli_environment(root, config)
        # curl ignores user defaults and uses the system proxy environment.
        (root / '.curlrc').write_text('header = "X-Injected: from-curlrc"\n')
        env['CURL_HOME'] = str(root)

        addresses.write_text(json.dumps({'ipv4_addresses': [
            '192.168.2.9', '10.0.0.2', '172.16.0.3',
            '172.31.255.254', '172.32.0.1', '8.8.8.8', '169.254.1.2', '100.78.78.113',
        ]}))
        normal = {'network': {'discovery_url': origin + '/ignored?q=1#section',
                              'use_custom_discovery_url': True}}

        def run(value, expected=0, state=None):
            config.write_text(value if isinstance(value, str) else json.dumps(value))
            args = [str(binary)]
            if state is not None:
                args += ['--state', str(state)]
            result = subprocess.run(args, env=env, capture_output=True, timeout=5)
            assert result.returncode == expected, result.stderr
            return result

        run(normal)
        assert [request[2]['hosts'][0] for request in seen] == [
            '192.168.2.9', '10.0.0.2', '172.16.0.3', '172.31.255.254']
        assert all(headers['Origin'] == origin and 'X-Injected' not in headers
                   for _, headers, _ in seen)
        assert all(path.startswith('/api/discovery-cache?cidr=') for path, _, _ in seen)
        before = len(seen)
        for url in ['invalid', 'file:///etc/passwd', 'ftp://host/',
                    'https://user:secret@host/', 'https://host/\ninjected',
                    'https://host\\other/']:
            item = copy.deepcopy(normal)
            item['network']['discovery_url'] = url
            run(item, expected=1)
        assert len(seen) == before, 'invalid configuration sent a request'
        state = root / 'schedule'
        env['DISCOVERY_TEST_CLI_FAIL'] = '1'
        first = run(normal, state=state)
        second = run(normal, state=state)
        assert b'paused' in first.stderr and second.stderr == b''
        assert len(state.read_text().split()) == 6
        assert len(seen) == before, 'CLI failure sent a request'
        del env['DISCOVERY_TEST_CLI_FAIL']
        run(normal, state=state)
        assert len(seen) > before, 'Core recovery did not resume reporting'
        addresses.write_text('{invalid')
        run(normal, expected=1)

        addresses.write_text('{"ipv4_addresses": ["10.0.0.1"]}')
        disabled = copy.deepcopy(normal)
        disabled['network']['discovery_enabled'] = False
        before = len(seen)
        run(disabled)
        addresses.write_text('{"ipv4_addresses": []}')
        run(normal)
        assert len(seen) == before
        addresses.write_text(json.dumps({'ipv4_addresses': [f'10.0.0.{n}' for n in range(1, 25)]}))
        run(normal)
        assert len(seen) == before + 16, 'address cap did not apply'

        # A real HTTP proxy checks escaping, credentials and proxy selection.
        addresses.write_text('{"ipv4_addresses": ["10.0.0.1"]}')
        proxied = {'network': {'discovery_url': 'http://finder.invalid/page',
                              'use_custom_discovery_url': True}}
        env['http_proxy'] = f'http://u%22ser:pa%5Css@127.0.0.1:{server.server_port}'
        env['no_proxy'] = '\"\nheader = \"X-Injected: via-config\"\n#'
        run(proxied)
        path, headers, body = seen[-1]
        assert path == 'http://finder.invalid/api/discovery-cache?cidr=10.0.0.0%2F24'
        assert base64.b64decode(headers['Proxy-Authorization'].split()[1]) == b'u"ser:pa\\ss'
        assert 'X-Injected' not in headers
        assert body == {'hosts': ['10.0.0.1']}
        env.update(http_proxy='http://127.0.0.1:1', no_proxy='127.0.0.1')
        proxied['network']['discovery_url'] = origin
        run(proxied)
finally:
    server.shutdown()
    server.server_close()
print('discovery settings tests passed')
