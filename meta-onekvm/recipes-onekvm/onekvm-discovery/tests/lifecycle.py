#!/usr/bin/env python3
"""Real oneshot scheduling, runtime-state recovery, exclusion and cancellation."""
import http.server
import json
import pathlib
import stat
import subprocess
import tempfile
import threading
import time
from cli_fixture import cli_environment

binary = pathlib.Path(__file__).resolve().parents[1] / 'files' / 'onekvm-discovery'
seen = threading.Condition()
requests = 0
status = 204
block = False
release = threading.Event()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        global requests
        self.rfile.read(int(self.headers['Content-Length']))
        with seen:
            requests += 1
            seen.notify_all()
        if block:
            release.wait(12)
        self.send_response(status)
        self.end_headers()

    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    with tempfile.TemporaryDirectory() as directory:
        config = pathlib.Path(directory) / 'config.json'
        cache = pathlib.Path(directory) / 'schedule'
        env = cli_environment(directory, config)
        settings = {'network': {
            'discovery_url': f'http://127.0.0.1:{server.server_port}',
            'use_custom_discovery_url': True,
        }, 'auth': {'password': 'never-cache-credentials'}}

        def save():
            config.write_text(json.dumps(settings))

        def run():
            result = subprocess.run([str(binary), '--state', str(cache)],
                                    env=env, capture_output=True, timeout=5)
            assert result.returncode == 0, result.stderr

        save()
        run()
        assert requests > 0, 'no initial report'
        initial = requests
        run()
        assert requests == initial, 'oneshot exit lost the report deadline'
        assert stat.S_IMODE(cache.stat().st_mode) == 0o600
        assert cache.stat().st_size < 256
        assert 'never-cache-credentials' not in cache.read_text()
        assert settings['network']['discovery_url'] not in cache.read_text()

        settings['network']['discovery_enabled'] = False
        save()
        run()
        assert requests == initial
        settings['network']['discovery_enabled'] = True
        save()
        run()
        assert requests > initial, 're-enable did not report'

        status = 503
        settings['network']['discovery_url'] += '/failure'
        save()
        run()
        failed = requests
        run()
        assert requests == failed, 'failed request was retried before its deadline'

        status = 204
        cache.write_text('corrupt state')
        run()
        assert requests > failed, 'corrupt state did not recover'
        previous = requests
        fields = cache.read_text().split()
        fields[1] = '00000000-0000-0000-0000-000000000000'
        cache.write_text(' '.join(fields) + '\n')
        run()
        assert requests > previous, 'previous boot state did not reset'

        before = requests
        block = True
        settings['network']['discovery_url'] += '/blocking'
        save()
        with tempfile.TemporaryFile() as logs:
            process = subprocess.Popen([str(binary), '--state', str(cache)],
                                       env=env, stderr=logs)
            try:
                with seen:
                    assert seen.wait_for(lambda: requests > before, timeout=5), 'no blocking request'
                children = subprocess.check_output(
                    ['ps', '-o', 'pid=', '--ppid', str(process.pid)], text=True).split()
                assert len(children) == 1, 'expected only the active curl transfer'
                child = pathlib.Path('/proc') / children[0]
                assert (child / 'comm').read_text().strip() == 'curl'
                run()
                assert requests == before + 1, 'concurrent invocation bypassed the state lock'
                start = time.monotonic()
                process.terminate()
                process.wait(timeout=3)
                assert time.monotonic() - start < 3
                assert process.returncode == 1
                assert not child.exists(), 'cancellation left the curl process running'
            finally:
                release.set()
                if process.poll() is None:
                    process.kill()
                    process.wait()
finally:
    release.set()
    server.shutdown()
    server.server_close()
print('discovery oneshot lifecycle tests passed')
