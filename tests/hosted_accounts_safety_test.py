"""Synthetic transport fault tests for the opt-in account acceptance runner.

No network is used and every account is fictional. Reports live in a temporary
directory and cannot be mistaken for real hosted-account acceptance artifacts.
These cases protect cleanup of disposable fixtures; they do not test Supabase.
"""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
import io
import json
import os
import runpy

ROOT = Path(__file__).resolve().parents[1]
IDS = {'A': '11111111-1111-4111-8111-111111111111',
       'B': '22222222-2222-4222-8222-222222222222'}


class Response:
    def __init__(self, status, value):
        self.status = status
        self.raw = json.dumps(value).encode()

    def read(self):
        return self.raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class Transport:
    def __init__(self, mode):
        self.mode = mode
        self.rows = {}
        self.sessions = {}
        self.refreshes = {}
        self.calls = []
        self.race_applied = False
        self.insert_response_dropped = False

    def session(self, label, session_id=None):
        token = 'synthetic-' + label + '-' + str(len(self.sessions))
        refresh = 'synthetic-refresh-' + str(len(self.sessions))
        self.sessions[token] = {'label': label, 'active': True,
                                'id': session_id if session_id is not None else len(self.sessions)}
        self.refreshes[refresh] = token
        return {'access_token': token, 'refresh_token': refresh,
                'user': {'id': IDS[label]}}

    def open(self, request, timeout):
        url = urlsplit(request.full_url)
        if url.scheme != 'https' or url.hostname != 'jclbqbanojfexayqxupy.supabase.co':
            raise AssertionError('Unexpected test target; no network is permitted')
        path = url.path
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        body = json.loads(request.data) if request.data is not None else None
        self.calls.append((request.method, path, query, request.get_header('Origin')))
        authorization = request.get_header('Authorization') or ''
        token = authorization.removeprefix('Bearer ')
        session = self.sessions.get(token)
        if path == '/auth/v1/token':
            if query['grant_type'] == 'password':
                label = 'A' if body['email'] == 'synthetic-a@example.invalid' else 'B'
                return Response(200, self.session(label))
            old = self.sessions.get(self.refreshes.get(body['refresh_token']))
            return Response(200, self.session(old['label'], old['id'])) if old and old['active'] else Response(400, {})
        if path == '/auth/v1/logout':
            if self.mode == 'logout_failure' and session and session['label'] == 'B':
                return Response(500, {})
            if session:
                for current in self.sessions.values():
                    if current['id'] == session['id']:
                        current['active'] = False
            return Response(204, None)
        if path == '/rest/v1/rpc/stride_session_active':
            return Response(200, bool(session and session['active']))
        if path != '/rest/v1/stride_snapshots':
            raise AssertionError('Unexpected route; no network is permitted')
        if not session or not session['active']:
            return Response(200, []) if request.method == 'GET' else Response(403, {})
        label = session['label']
        owner = IDS[label]
        if request.method == 'POST':
            if body['user_id'] != owner:
                return Response(403, {})
            if owner in self.rows:
                return Response(409, {})
            self.rows[owner] = deepcopy(body)
            if self.mode == 'dropped_insert' and label == 'A' and not self.insert_response_dropped:
                self.insert_response_dropped = True
                raise URLError('Synthetic response lost after committing fixture')
            return Response(201, [deepcopy(body)])
        if query.get('user_id') != 'eq.' + owner:
            return Response(200, [])
        row = self.rows.get(owner)
        if (self.mode == 'replacement_race' and label == 'A' and
                request.method == 'DELETE' and 'envelope->>ciphertext' in query and not self.race_applied):
            # A different writer replaces the snapshot after cleanup's read,
            # retaining its revision. The atomic envelope predicates must win.
            self.race_applied = True
            row['envelope']['ciphertext'] = 'Y29uY3VycmVudC1uZXctc25hcHNob3Q='
        if row is None:
            return Response(200, [])
        for key, expected in query.items():
            if key == 'select':
                continue
            actual = row['envelope'].get(key.removeprefix('envelope->>')) if key.startswith('envelope->>') else row.get(key)
            if expected != 'eq.' + str(actual):
                return Response(200, [])
        if request.method == 'GET':
            return Response(200, [deepcopy(row)])
        if request.method == 'PATCH':
            row.update(body)
            return Response(200, [deepcopy(row)])
        if request.method == 'DELETE':
            return Response(200, [self.rows.pop(owner)])
        raise AssertionError('Unexpected method; no network is permitted')


def exercise(mode):
    transport = Transport(mode)
    origin = 'https://stride-summit-verified.modernferret3.chatgpt.site'
    environment = {
        'STRIDE_TEST_ACCOUNTS_ONLY': 'YES',
        'STRIDE_TEST_ORIGIN': origin,
        'STRIDE_TEST_EMAIL_A': 'synthetic-a@example.invalid',
        'STRIDE_TEST_PASSWORD_A': 'synthetic-test-only-password-A',
        'STRIDE_TEST_EMAIL_B': 'synthetic-b@example.invalid',
        'STRIDE_TEST_PASSWORD_B': 'synthetic-test-only-password-B',
        'STRIDE_ALLOW_TEST_ACCOUNT_DELETION': 'NO',
    }
    with TemporaryDirectory(prefix='stride-account-safety-') as temporary:
        directory = Path(temporary)
        (directory / 'tests').mkdir()
        script = directory / 'tests/hosted_accounts.py'
        script.write_bytes((ROOT / 'tests/hosted_accounts.py').read_bytes())
        (directory / 'cloud-config.js').write_bytes((ROOT / 'cloud-config.js').read_bytes())
        output = io.StringIO()
        code = 0
        with (patch.dict(os.environ, environment),
              patch('urllib.request.build_opener', return_value=transport),
              patch('subprocess.check_output', return_value='0' * 40),
              redirect_stdout(output), redirect_stderr(output)):
            try:
                runpy.run_path(str(script), run_name='__main__')
            except SystemExit as error:
                code = error.code
        report = json.loads((directory / 'audit-results/hosted-accounts.json').read_text())
        rendered = json.dumps(report) + output.getvalue()
        assert all(value not in rendered for key, value in environment.items() if key.startswith(('STRIDE_TEST_EMAIL_', 'STRIDE_TEST_PASSWORD_')))
        assert not any(token in rendered for token in transport.sessions)
        assert all(call[3] == origin for call in transport.calls)
        assert report['email_delivery_tested'] is False and report['recovery_link_tested'] is False
        return transport, report, code, output.getvalue()


if __name__ == '__main__':
    transport, report, code, output = exercise('normal')
    assert code == 0 and report['status'] == 'passed'
    assert not transport.rows and not any(session['active'] for session in transport.sessions.values())
    assert 'cleanup and session revocation verified' in output
    print('PASS Successful API sequence reports success only after cleanup and revocation')
    transport, report, code, output = exercise('dropped_insert')
    assert code and report['status'] == 'failed' and transport.insert_response_dropped
    assert not transport.rows and not any(session['active'] for session in transport.sessions.values())
    assert 'checks passed' not in output
    print('PASS Lost insert response still tracks and removes its committed fixture')
    transport, report, code, output = exercise('replacement_race')
    assert code and report['status'] == 'failed' and transport.race_applied
    assert transport.rows[IDS['A']]['envelope']['ciphertext'] == 'Y29uY3VycmVudC1uZXctc25hcHNob3Q='
    assert IDS['B'] not in transport.rows and 'checks passed' not in output
    print('PASS Concurrent replacement with reused revision survives conditional cleanup')
    transport, report, code, output = exercise('logout_failure')
    assert code and report['status'] == 'failed'
    assert not transport.rows and any(session['active'] for session in transport.sessions.values())
    assert any(row.get('session') == 'revocation_unconfirmed' for row in report['cleanup'])
    assert 'checks passed' not in output
    print('PASS Unconfirmed session revocation fails the result instead of printing success')
    print('4/4 synthetic runner safety scenarios passed. No hosted identities or email tested.')
