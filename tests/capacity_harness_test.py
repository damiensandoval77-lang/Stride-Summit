"""Safety and measurement checks against a loopback HTTP fixture only."""
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import argparse
import hashlib
import json
import threading
import time
import unittest

from capacity_baseline import (Budget, Client, Endpoint, SITE, Stage, approved_site,
                               execute, percentile, plan, run_stage, static_asset_url,
                               summarize)


class Handler(BaseHTTPRequestHandler):
    destination_calls = 0
    lock = threading.Lock()

    def log_message(self, *args):
        pass

    def do_GET(self):
        body = b'reviewed synthetic application asset'
        status = 200
        if self.path == '/redirect':
            status = 302
        elif self.path == '/limited':
            status = 429
        elif self.path == '/private':
            body = b'{"private":"synthetic body must never enter the report"}'
        elif self.path == '/denied':
            status, body = 401, b'{"message":"API access denied"}'
        elif self.path == '/slow':
            time.sleep(.06)
        elif self.path == '/unavailable':
            status, body = 503, b'fixture unavailable'
        elif self.path == '/destination':
            with Handler.lock:
                Handler.destination_calls += 1
        self.send_response(status)
        self.send_header('Content-Type', 'application/json' if self.path == '/denied' else 'text/plain')
        self.send_header('Content-Length', str(len(body) + (7 if self.path == '/truncated' else 0)))
        self.send_header('Cache-Control', 'public, max-age=60')
        self.send_header('Set-Cookie', 'fixture-secret=must-not-be-logged')
        if self.path == '/redirect':
            self.send_header('Location', '/destination')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.close_connection = True


class HarnessSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()
        cls.base = 'http://127.0.0.1:' + str(cls.server.server_address[1])

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join(timeout=2)

    def endpoint(self, path='/ok', **kw):
        return Endpoint('fixture', self.base + path, **kw)

    def test_only_reviewed_origin_is_executable(self):
        self.assertEqual(approved_site(SITE), SITE)
        self.assertEqual(approved_site(SITE.rstrip('/')), SITE)
        for value in ('http://127.0.0.1/', 'https://example.com/', SITE + '?x=1',
                      SITE + '#fragment', SITE.replace('https://', 'https://a:b@'),
                      SITE + '../', 'https://damiensandoval77-lang.github.io/Stride-Summit/'):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                approved_site(value)

    def test_request_budget_stops_before_an_extra_dispatch(self):
        budget = Budget(max_requests=3)
        for _ in range(3):
            self.assertTrue(budget.begin(10))
            budget.finish(10, 4)
        self.assertFalse(budget.begin(10))
        self.assertEqual(budget.requests, 3)
        self.assertEqual(budget.bytes, 12)
        self.assertEqual(budget.reason, 'request_budget')

    def test_only_known_html_canonical_paths_are_mapped(self):
        self.assertEqual(static_asset_url('index.html'), SITE)
        self.assertEqual(static_asset_url('stride-and-summit.html'), SITE + 'stride-and-summit')
        self.assertEqual(static_asset_url('app.js'), SITE + 'app.js')

    def test_concurrent_reservations_cannot_exceed_byte_budget(self):
        budget = Budget(max_bytes=100)
        with ThreadPoolExecutor(max_workers=12) as pool:
            reservations = list(pool.map(lambda _: budget.begin(80), range(12)))
        self.assertEqual(sum(reservations), 1)
        self.assertEqual(budget.requests, 1)
        self.assertEqual(budget.reserved, 80)
        budget.finish(80, 40)
        self.assertEqual(budget.reserved, 0)
        self.assertEqual(budget.bytes, 40)

    def test_expired_scheduling_deadline_makes_no_request(self):
        budget = Budget(max_seconds=-1)
        row, body = Client(budget).get(self.endpoint())
        self.assertEqual(row['error'], 'not_dispatched')
        self.assertEqual(budget.requests, 0)
        self.assertEqual(body, b'')

    def test_full_body_digest_and_cache_evidence(self):
        body = b'reviewed synthetic application asset'
        budget = Budget()
        endpoint = self.endpoint(digest=hashlib.sha256(body).hexdigest(), limit=len(body))
        row, received = Client(budget).get(endpoint)
        self.assertTrue(row['ok'])
        self.assertEqual(received, body)
        self.assertEqual(row['bytes'], len(body))
        self.assertEqual(row['cache_headers']['cache-control'], 'public, max-age=60')
        self.assertNotIn('must-not-be-logged', json.dumps(row))
        self.assertEqual(budget.active, 0)

    def test_mixed_release_bytes_stop_load(self):
        budget = Budget()
        row, _ = Client(budget).get(self.endpoint(digest='0' * 64))
        self.assertFalse(row['ok'])
        self.assertEqual(budget.reason, 'release_digest_mismatch')

    def test_redirect_is_never_followed(self):
        before = Handler.destination_calls
        budget = Budget()
        row, _ = Client(budget).get(self.endpoint('/redirect'))
        self.assertEqual(row['status'], 302)
        self.assertEqual(Handler.destination_calls, before)
        self.assertEqual(budget.reason, 'redirect_or_access_gate')

    def test_rate_limit_stops_without_retries(self):
        budget = Budget()
        row, _ = Client(budget).get(self.endpoint('/limited'))
        self.assertEqual(row['status'], 429)
        self.assertEqual(budget.requests, 1)
        self.assertEqual(budget.reason, 'http_429')

    def test_unexpected_anonymous_access_does_not_read_body(self):
        budget = Budget()
        endpoint = self.endpoint('/private', kind='denial', expected_status=(401, 403))
        row, body = Client(budget, 'synthetic-test-key').get(endpoint)
        self.assertEqual(budget.reason, 'anonymous_access_boundary_failed')
        self.assertEqual(body, b'')
        self.assertEqual(row['bytes'], 0)
        self.assertNotIn('synthetic-test-key', json.dumps(row))

    def test_expected_denial_is_success_not_a_capacity_error(self):
        endpoint = self.endpoint('/denied', kind='denial', expected_status=(401, 403))
        row, _ = Client(Budget()).get(endpoint)
        self.assertTrue(row['ok'])
        result = summarize([row])
        self.assertEqual(result['unexpected_responses'], 0)
        self.assertEqual(result['http_statuses'], {'401': 1})

    def test_oversized_response_aborts_before_body_download(self):
        budget = Budget()
        row, _ = Client(budget).get(self.endpoint(limit=4))
        self.assertEqual(row['bytes'], 0)
        self.assertEqual(budget.reason, 'response_size_limit')

    def test_truncated_response_cannot_pass(self):
        row, _ = Client(Budget()).get(self.endpoint('/truncated'))
        self.assertFalse(row['ok'])
        self.assertIn(row.get('error'), ('truncated_response', 'response_error', 'transport_error'))

    def test_load_generator_drops_offers_instead_of_queuing_a_burst(self):
        stage = Stage('loopback-overload', 40, .3, 1, 1000)
        budget = Budget()
        result = run_stage(stage, [self.endpoint('/slow')], Client(budget))
        self.assertEqual(result['status'], 'failed')
        self.assertGreater(result['dropped_offers'], 0)
        self.assertLess(result['requests'], stage.offers)
        self.assertLessEqual(budget.peak, 1)
        self.assertEqual(budget.reason, 'stage_acceptance_failed')

    def test_repeated_server_failure_stops_before_ramp_up(self):
        stage = Stage('loopback-failure', 20, 1, 1, 1000)
        budget = Budget()
        result = run_stage(stage, [self.endpoint('/unavailable')], Client(budget))
        self.assertEqual(result['status'], 'failed')
        self.assertLessEqual(budget.requests, 4)
        self.assertEqual(budget.reason, 'three_consecutive_unexpected_responses')

    def test_percentiles_and_fixed_profile_are_explicit(self):
        values = list(range(1, 101))
        self.assertEqual((percentile(values, 50), percentile(values, 95), percentile(values, 99)),
                         (50, 95, 99))
        profile = plan('all')
        self.assertEqual(profile['workload_requests'], 570)
        self.assertEqual(profile['static_workload_requests'], 510)
        self.assertEqual(profile['public_api_workload_requests'], 60)
        self.assertEqual(profile['auth_login_or_email_requests'], 0)
        self.assertEqual(profile['database_mutations'], 0)

    def test_preflight_failure_writes_evidence_without_starting_stages(self):
        row = {'endpoint': 'release.json', 'kind': 'static', 'status': 302,
               'ok': False, 'bytes': 0, 'latency_ms': 1,
               'cache_headers': {}, 'error': 'unexpected_redirect'}
        with TemporaryDirectory() as folder, patch('capacity_baseline.Client.get', return_value=(row, b'')):
            output = Path(folder) / 'capacity.json'
            result = execute('all', 'a' * 40, output)
            saved = json.loads(output.read_text())
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(saved['stages'], [])
        self.assertFalse(saved['high_traffic_capacity_passed'])
        self.assertEqual(saved['failure'], 'unexpected_redirect')


if __name__ == '__main__':
    unittest.main(verbosity=2)
