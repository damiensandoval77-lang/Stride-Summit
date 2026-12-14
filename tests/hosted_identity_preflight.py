"""Read-only hosted identity prerequisites, never an account/email acceptance pass.

Run against the public application origin before inviting test accounts. This
uses only public configuration, Auth health/settings and OPTIONS preflights. It
never sends signup/recovery mail, creates a user, or reads an account's records.
An open signup service fails the intended invite-only policy even when the UI
hides registration. SMTP delivery and real-account gates always remain separate.
"""
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import argparse
import hashlib
import json
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PROJECT = 'https://jclbqbanojfexayqxupy.supabase.co'
DEFAULT_SITE = 'https://damiensandoval77-lang.github.io/Stride-Summit/'


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, *, method='GET', headers=None):
    request = Request(url, method=method, headers={
        'User-Agent': 'Stride-Summit-read-only-identity-preflight',
        'Cache-Control': 'no-cache', **(headers or {})})
    try:
        response = build_opener(NoRedirects()).open(request, timeout=20)
    except HTTPError as error:
        response = error
    with response:
        raw = response.read(300_001)
        if len(raw) > 300_000:
            raise ValueError('Public prerequisite response exceeds the size limit')
        return response.status, response.headers, raw


def run(site, expected_commit, output):
    parsed = urlsplit(site)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or
            parsed.password or parsed.query or parsed.fragment):
        raise ValueError('Use the exact HTTPS app URL without credentials, query or fragment')
    site = site.rstrip('/') + '/'
    origin = parsed.scheme + '://' + parsed.netloc
    if not re.fullmatch(r'[0-9a-f]{40}', expected_commit):
        raise ValueError('Expected release must be a full commit SHA')
    report = {
        'schema': 1, 'site': site, 'origin': origin,
        'expected_commit': expected_commit, 'status': 'failed',
        'scope': 'Read-only public identity prerequisites; does not close A01',
        'creates_accounts': False, 'sends_email': False, 'mutates_data': False,
        'genuine_signup_tested': False, 'email_delivery_tested': False,
        'recovery_link_tested': False, 'smtp_configuration_verified': False,
        'server_redirect_allowlist_verified': False,
        'checks': [],
    }

    def check(label, condition):
        report['checks'].append({'check': label, 'status': 'passed' if condition else 'failed'})
        print(('PASS ' if condition else 'FAIL ') + label, flush=True)
        return condition

    try:
        status, _, raw = fetch(site + 'release.json')
        if not check('Application release is accessible without host sign-in', status == 200):
            raise ValueError('Application origin is not publicly readable')
        manifest = json.loads(raw)
        commit = manifest.get('commit')
        report['observed_commit'] = commit if isinstance(commit, str) and re.fullmatch(r'[0-9a-f]{40}', commit) else None
        check('Published release matches the requested commit', report['observed_commit'] == expected_commit)
        status, _, config_bytes = fetch(site + 'cloud-config.js')
        if not check('Published cloud configuration loads', status == 200):
            raise ValueError('Published cloud configuration is unavailable')
        check('Cloud configuration matches the published digest',
              hashlib.sha256(config_bytes).hexdigest() == manifest.get('files', {}).get('cloud-config.js'))
        config = config_bytes.decode('utf-8')
        base_match = re.search(r"url:'([^']+)'", config)
        key_match = re.search(r"publishableKey:'([^']+)'", config)
        if not check('Application targets the dedicated Stride Supabase project',
                     base_match is not None and base_match.group(1) == PROJECT):
            raise ValueError('Unexpected project; no requests sent to it')
        if not check('Application uses a public publishable key', key_match is not None and
                     re.fullmatch(r'sb_publishable_[A-Za-z0-9_-]+', key_match.group(1)) is not None):
            raise ValueError('Unexpected client key format')
        check('Invite-only app does not advertise public registration',
              re.search(r'publicSignup\s*:\s*false', config) is not None)
        headers = {'apikey': key_match.group(1), 'Origin': origin}
        status, _, _ = fetch(PROJECT + '/auth/v1/health', headers=headers)
        check('Hosted Auth health responds successfully', status == 200)
        status, _, raw = fetch(PROJECT + '/auth/v1/settings', headers=headers)
        if not check('Hosted Auth settings can be inspected', status == 200):
            raise ValueError('Hosted settings are unavailable')
        settings = json.loads(raw)
        providers = settings.get('external') or {}
        report['observed_auth_settings'] = {
            'disable_signup': settings.get('disable_signup'),
            'mailer_autoconfirm': settings.get('mailer_autoconfirm'),
            'email_provider_enabled': providers.get('email'),
            'anonymous_signin_enabled': providers.get('anonymous_users'),
        }
        check('Server enforces the intended invite-only signup policy', settings.get('disable_signup') is True)
        check('Email confirmation remains enabled', settings.get('mailer_autoconfirm') is False)
        check('Email authentication is enabled', providers.get('email') is True)
        check('Anonymous sign-in is disabled', providers.get('anonymous_users') is False)
        if re.search(r'accountDeletion\s*:\s*true', config):
            status, cors, _ = fetch(PROJECT + '/functions/v1/stride-delete-account', method='OPTIONS', headers={
                **headers, 'Access-Control-Request-Method': 'POST',
                'Access-Control-Request-Headers': 'authorization,apikey,content-type',
            })
            allowed_headers = {part.strip().lower() for part in cors.get('Access-Control-Allow-Headers', '').split(',')}
            allowed_methods = {part.strip().upper() for part in cors.get('Access-Control-Allow-Methods', '').split(',')}
            check('Account-deletion preflight allows the exact app origin',
                  status in (200, 204) and cors.get('Access-Control-Allow-Origin') == origin)
            check('Account-deletion preflight permits required method and headers',
                  'POST' in allowed_methods and
                  {'authorization', 'apikey', 'content-type'} <= allowed_headers)
            status, cors, _ = fetch(PROJECT + '/functions/v1/stride-delete-account', method='OPTIONS', headers={
                'Origin': 'https://stride-untrusted.example.invalid',
                'Access-Control-Request-Method': 'POST',
                'Access-Control-Request-Headers': 'authorization,apikey,content-type',
            })
            check('Account-deletion preflight does not authorize an unrelated origin',
                  cors.get('Access-Control-Allow-Origin') not in ('*', 'https://stride-untrusted.example.invalid'))
        else:
            check('Account-deletion control is configured for acceptance', False)
        report['status'] = 'passed' if all(row['status'] == 'passed' for row in report['checks']) else 'failed'
    except Exception as error:
        # Exception messages/response bodies can contain remote data. Keep only
        # the type and the safe check labels, never tokens, keys or account data.
        report['error_type'] = type(error).__name__
        print('Prerequisite inspection stopped: ' + type(error).__name__, flush=True)
    finally:
        report['checked_at'] = datetime.now(timezone.utc).isoformat()
        report['full_hosted_identity_status'] = 'not_run'
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + '\n')
        print('Hosted identity prerequisites: ' + report['status'].upper() +
              '. Signup, mail delivery and recovery-link acceptance remain untested.', flush=True)
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site-url', default=os.getenv('SITE_URL', DEFAULT_SITE))
    parser.add_argument('--expected-commit', default=os.getenv('EXPECTED_RELEASE_SHA') or
                        subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip())
    parser.add_argument('--output', type=Path, default=ROOT / 'audit-results/hosted-identity-prerequisites.json')
    args = parser.parse_args()
    raise SystemExit(run(args.site_url, args.expected_commit, args.output))
