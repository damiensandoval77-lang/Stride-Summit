"""Real HTTP fixtures for Pages visibility delays and rerun artifact selection."""
from contextlib import contextmanager, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit
import json
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location('wait_pages_artifact', ROOT / 'scripts/wait_pages_artifact.py')
PAGES = module_from_spec(SPEC)
SPEC.loader.exec_module(PAGES)
TOKEN = 'fixture-token-must-never-appear-in-diagnostics'
SHA = 'a' * 40
NAME = 'github-pages-123-2'
ARTIFACT = {
    'id': 42, 'name': NAME, 'size_in_bytes': 512, 'expired': False,
    'workflow_run': {'id': 123, 'head_sha': SHA},
}


@contextmanager
def artifact_api(snapshots):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            parsed = urlsplit(self.path)
            query = parse_qs(parsed.query)
            requests.append({
                'path': parsed.path, 'query': query,
                'authenticated': self.headers.get('Authorization') == f'Bearer {TOKEN}',
                'version': self.headers.get('X-GitHub-Api-Version'),
            })
            snapshot = snapshots[min(len(requests) - 1, len(snapshots) - 1)]
            status = snapshot.get('status', 200)
            if 'raw' in snapshot:
                payload = snapshot['raw'].encode()
            else:
                # Implement the supported REST name filter over an inventory
                # containing earlier attempts as well as the intended upload.
                inventory = snapshot.get('artifacts', [])
                selected = [item for item in inventory if item.get('name') == query.get('name', [None])[0]]
                payload = json.dumps({'total_count': len(selected), 'artifacts': selected}).encode()
            self.send_response(status)
            for name, value in snapshot.get('headers', {}).items():
                self.send_header(name, value)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}', requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class PagesArtifactTests(unittest.TestCase):
    def wait(self, base, **overrides):
        arguments = dict(
            api_url=base, repository='example/stride', run_id=123, run_attempt=2,
            expected_sha=SHA, artifact_id=42, artifact_name=NAME, token=TOKEN,
            attempts=5, interval=0,
        )
        arguments.update(overrides)
        return PAGES.wait_for_artifact(**arguments)

    def assert_requests(self, requests, count):
        self.assertEqual(len(requests), count)
        for request in requests:
            self.assertEqual(request['path'], '/repos/example/stride/actions/runs/123/artifacts')
            self.assertEqual(request['query'], {'name': [NAME], 'per_page': ['100']})
            self.assertTrue(request['authenticated'])
            self.assertEqual(request['version'], '2026-03-10')

    def test_delayed_visibility_requires_two_consecutive_matching_reads(self):
        snapshots = [{'artifacts': []}, {'artifacts': [ARTIFACT]},
                     {'artifacts': []}, {'artifacts': [ARTIFACT]}, {'artifacts': [ARTIFACT]}]
        output = StringIO()
        with artifact_api(snapshots) as (base, requests), redirect_stdout(output):
            self.assertEqual(self.wait(base)['id'], 42)
            self.assert_requests(requests, 5)
        self.assertIn('commit ' + SHA, output.getvalue())
        self.assertNotIn(TOKEN, output.getvalue())

    def test_previous_duplicate_names_do_not_block_the_unique_attempt(self):
        old = [dict(ARTIFACT, id=40, name='github-pages'),
               dict(ARTIFACT, id=41, name='github-pages')]
        with artifact_api([{'artifacts': old + [ARTIFACT]}]) as (base, requests), redirect_stdout(StringIO()):
            self.assertEqual(self.wait(base)['id'], 42)
            self.assert_requests(requests, 2)

    def test_duplicate_current_attempt_names_fail_without_choosing_newest(self):
        duplicate = dict(ARTIFACT, id=43)
        with artifact_api([{'artifacts': [ARTIFACT, duplicate]}]) as (base, requests):
            with self.assertRaisesRegex(PAGES.ArtifactError, 'Multiple artifacts'):
                self.wait(base)
            self.assert_requests(requests, 1)

    def test_wrong_identity_expiration_or_empty_upload_fails_immediately(self):
        cases = [
            (dict(ARTIFACT, id=43), 'uploaded artifact ID'),
            (dict(ARTIFACT, workflow_run={'id': 122, 'head_sha': SHA}), 'different workflow run'),
            (dict(ARTIFACT, workflow_run={'id': 123, 'head_sha': 'b' * 40}), 'expected release commit'),
            (dict(ARTIFACT, expired=True), 'expired'),
            (dict(ARTIFACT, size_in_bytes=0), 'empty'),
        ]
        for artifact, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                with artifact_api([{'artifacts': [artifact]}]) as (base, requests):
                    with self.assertRaisesRegex(PAGES.ArtifactError, expected_error):
                        self.wait(base)
                    self.assert_requests(requests, 1)

    def test_old_attempt_only_times_out_at_the_bound(self):
        old = dict(ARTIFACT, name='github-pages-123-1')
        with artifact_api([{'artifacts': [old]}]) as (base, requests), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(PAGES.ArtifactError, 'after 3 bounded polls'):
                self.wait(base, attempts=3)
            self.assert_requests(requests, 3)

    def test_transient_http_failure_recovers_without_disclosing_response_body(self):
        output = StringIO()
        snapshots = [{'status': 503, 'raw': TOKEN}, {'artifacts': [ARTIFACT]}]
        with artifact_api(snapshots) as (base, requests), redirect_stdout(output):
            self.assertEqual(self.wait(base)['id'], 42)
            self.assert_requests(requests, 3)
        self.assertIn('HTTP 503', output.getvalue())
        self.assertNotIn(TOKEN, output.getvalue())

    def test_permission_denial_rate_limit_and_redirect_fail_without_token_leak(self):
        for status in (403, 429, 302):
            with self.subTest(status=status):
                response = {'status': status, 'raw': TOKEN, 'headers': {'Location': '/capture?secret=' + TOKEN}}
                with artifact_api([response]) as (base, requests):
                    with self.assertRaisesRegex(PAGES.ArtifactError, f'HTTP {status}') as error:
                        self.wait(base)
                    self.assertNotIn(TOKEN, str(error.exception))
                    self.assert_requests(requests, 1)

    def test_incomplete_listing_cannot_prove_uniqueness(self):
        response = {'raw': json.dumps({'total_count': 2, 'artifacts': [ARTIFACT]})}
        with artifact_api([response]) as (base, requests):
            with self.assertRaisesRegex(PAGES.ArtifactError, 'uniqueness is unproven'):
                self.wait(base)
            self.assert_requests(requests, 1)

    def test_legacy_name_is_rejected_before_any_http_request(self):
        with artifact_api([{'artifacts': [ARTIFACT]}]) as (base, requests):
            with self.assertRaisesRegex(PAGES.ArtifactError, 'current run and attempt'):
                self.wait(base, artifact_name='github-pages')
            self.assertEqual(requests, [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
