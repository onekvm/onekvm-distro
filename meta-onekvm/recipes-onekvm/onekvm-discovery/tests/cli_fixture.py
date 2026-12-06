"""Fixture for the CLI text commands, with output checked on both test devices."""
import json
import os
import pathlib


def cli_environment(directory, config):
    root = pathlib.Path(directory)
    tools = root / 'bin'
    tools.mkdir()
    cli = tools / 'onekvm-cli'
    cli.write_text('''#!/usr/bin/env python3
import json, os, pathlib, sys
if os.environ.get('DISCOVERY_TEST_CLI_FAIL') == '1':
    sys.exit(1)
if sys.argv[1:] == ['show configuration network | display set']:
    network = json.loads(pathlib.Path(os.environ['DISCOVERY_TEST_CONFIG']).read_text())['network']
    defaults = {'discovery_enabled': True, 'discovery_url': 'https://find.onekvm.org'}
    for key, value in (defaults | network).items():
        if key not in ('discovery_enabled', 'discovery_url', 'use_custom_discovery_url') or value is None:
            continue
        if isinstance(value, bool):
            value = str(value).lower()
        elif not all(c.isalnum() or c in '._:/@+-' for c in value):
            value = json.dumps(value, ensure_ascii=False)
        print('set network', key.replace('_', '-'), value)
elif sys.argv[1:] == ['show', 'system', 'network']:
    status = json.loads(pathlib.Path(os.environ['DISCOVERY_TEST_ADDRESSES']).read_text())
    print('Network\\n-------')
    print('IP                  ' + status.get('ip', '-'))
    print('Ipv4 Addresses      ' + ', '.join(status['ipv4_addresses']))
else:
    sys.exit(2)
''')
    cli.chmod(0o755)
    addresses = root / 'addresses.json'
    addresses.write_text(json.dumps({'ip': '10.20.30.40', 'ipv4_addresses': ['10.20.30.40']}))
    env = {key: value for key, value in os.environ.items()
           if key.lower() not in ('http_proxy', 'https_proxy', 'no_proxy', 'all_proxy')}
    return dict(env, PATH=str(tools) + ':' + os.environ['PATH'],
                DISCOVERY_TEST_CONFIG=str(config), DISCOVERY_TEST_ADDRESSES=str(addresses))
