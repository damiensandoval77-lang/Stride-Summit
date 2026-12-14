"""A fixed-budget public-host baseline, not a maximum-capacity certification.

Dry run is the default. --execute permits only the reviewed dedicated app origin
and its configured public Supabase endpoints. No account, email, database write,
cache-busting loop, retry storm or unbounded virtual-user ramp is used.
"""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import argparse
import hashlib
import json
import math
import os
import re
import threading
import time

from release_identity import verify_manifest

ROOT = Path(__file__).resolve().parents[1]
SITE = 'https://stride-summit-verified.modernferret3.chatgpt.site/'
SERVICE = 'https://jclbqbanojfexayqxupy.supabase.co'
MAX_REQUESTS = 650
MAX_BYTES = 96 * 1024 * 1024
MAX_SCHEDULE_SECONDS = 210
REQUEST_TIMEOUT_SECONDS = 5
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
PUBLIC_HEADERS = ('cache-control', 'age', 'cf-cache-status', 'x-cache',
                  'content-type', 'content-encoding', 'etag', 'vary', 'server')


@dataclass(frozen=True)
class Stage:
    name: str
    rate: int
    seconds: float
    concurrency: int
    p95_limit_ms: int

    @property
    def offers(self):
        return int(self.rate * self.seconds)


STATIC_STAGES = tuple(Stage(f'static-{rate}rps', rate, 30, 10, 1000)
                      for rate in (2, 5, 10))
SERVICE_STAGES = tuple(Stage(f'public-api-{rate}rps', rate, 10, 3, 1500)
                       for rate in (1, 2, 3))


@dataclass(frozen=True)
class Endpoint:
    label: str
    url: str
    expected_status: tuple = (200,)
    digest: str = ''
    limit: int = MAX_RESPONSE_BYTES
    kind: str = 'static'


class StopRun(RuntimeError):
    pass


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Budget:
    """Reserve response bytes before dispatch so concurrent work cannot overspend."""
    def __init__(self, max_requests=MAX_REQUESTS, max_bytes=MAX_BYTES,
                 max_seconds=MAX_SCHEDULE_SECONDS):
        self.max_requests = max_requests
        self.max_bytes = max_bytes
        self.deadline = time.monotonic() + max_seconds
        self.lock = threading.Lock()
        self.stopped = threading.Event()
        self.reason = None
        self.requests = self.bytes = self.reserved = self.active = self.peak = 0

    def stop(self, reason):
        with self.lock:
            if self.reason is None:
                self.reason = reason
            self.stopped.set()

    def begin(self, byte_limit):
        with self.lock:
            reason = None
            if self.stopped.is_set():
                return False
            if time.monotonic() >= self.deadline:
                reason = 'scheduling_deadline'
            elif self.requests >= self.max_requests:
                reason = 'request_budget'
            elif self.bytes + self.reserved + byte_limit > self.max_bytes:
                reason = 'response_byte_budget'
            if reason:
                self.reason = reason
                self.stopped.set()
                return False
            self.requests += 1
            self.reserved += byte_limit
            self.active += 1
            self.peak = max(self.peak, self.active)
            return True

    def finish(self, byte_limit, received):
        with self.lock:
            self.reserved -= byte_limit
            self.bytes += received
            self.active -= 1


class Client:
    def __init__(self, budget, api_key=''):
        self.budget = budget
        self.api_key = api_key
        self.local = threading.local()

    def get(self, endpoint, fresh=False):
        start = time.monotonic()
        row = {'endpoint': endpoint.label, 'kind': endpoint.kind, 'status': None,
               'ok': False, 'bytes': 0, 'latency_ms': 0, 'cache_headers': {}}
        # One extra byte distinguishes an exact-sized asset from appended data.
        reservation = endpoint.limit + 1
        if not self.budget.begin(reservation):
            row['error'] = 'not_dispatched'
            return row, b''
        body = b''
        response = None
        try:
            headers = {'User-Agent': 'Stride-Summit-bounded-capacity-audit',
                       'Accept-Encoding': 'identity'}
            if endpoint.kind != 'static':
                headers['apikey'] = self.api_key
                headers['Accept'] = 'application/json'
            if fresh:
                headers['Cache-Control'] = 'no-cache'
            if not hasattr(self.local, 'opener'):
                self.local.opener = build_opener(NoRedirects())
            try:
                response = self.local.opener.open(
                    Request(endpoint.url, headers=headers),
                    timeout=REQUEST_TIMEOUT_SECONDS)
            except HTTPError as error:
                response = error
            row['status'] = response.code
            row['cache_headers'] = {
                name: response.headers[name][:200]
                for name in PUBLIC_HEADERS if response.headers.get(name)
            }
            if response.code == 429:
                row['error'] = 'rate_limited'
                self.budget.stop('http_429')
                return row, b''
            if 300 <= response.code < 400:
                row['error'] = 'unexpected_redirect'
                self.budget.stop('redirect_or_access_gate')
                return row, b''
            if response.code not in endpoint.expected_status:
                row['error'] = 'unexpected_http_status'
                # Never consume a potentially exposed account response.
                if endpoint.kind == 'denial' and 200 <= response.code < 300:
                    self.budget.stop('anonymous_access_boundary_failed')
                return row, b''
            if response.headers.get('Content-Encoding', 'identity').lower() != 'identity':
                row['error'] = 'unexpected_content_encoding'
                self.budget.stop('cannot_verify_unencoded_response')
                return row, b''
            length = response.headers.get('Content-Length')
            if length and (not length.isdecimal() or int(length) > endpoint.limit):
                row['error'] = 'response_size_limit'
                self.budget.stop('response_size_limit')
                return row, b''
            chunks = []
            received = 0
            read = getattr(response, 'read1', response.read)
            while received <= endpoint.limit:
                if time.monotonic() - start >= REQUEST_TIMEOUT_SECONDS:
                    raise TimeoutError()
                chunk = read(min(65536, endpoint.limit + 1 - received))
                if not chunk:
                    break
                chunks.append(chunk)
                received += len(chunk)
                row['bytes'] = received
            body = b''.join(chunks)
            if len(body) > endpoint.limit:
                row['error'] = 'response_size_limit'
                self.budget.stop('response_size_limit')
            elif length is not None and len(body) != int(length):
                row['error'] = 'truncated_response'
            elif endpoint.digest and hashlib.sha256(body).hexdigest() != endpoint.digest:
                row['error'] = 'release_digest_mismatch'
                self.budget.stop('release_digest_mismatch')
            elif endpoint.kind in ('health', 'denial'):
                try:
                    data = json.loads(body)
                    row['ok'] = isinstance(data, dict) and bool(data)
                except (ValueError, UnicodeError):
                    row['ok'] = False
                if not row['ok']:
                    row['error'] = 'invalid_public_api_document'
            else:
                row['ok'] = True
            return row, body
        except (TimeoutError, URLError, OSError) as error:
            row['error'] = 'timeout' if isinstance(error, TimeoutError) else 'transport_error'
            return row, b''
        except Exception:
            # Do not expose transport exception strings, account bodies or headers.
            row['error'] = 'response_error'
            return row, b''
        finally:
            try:
                if response is not None:
                    response.close()
            finally:
                row['latency_ms'] = round((time.monotonic() - start) * 1000, 2)
                row['completed_at'] = datetime.now(timezone.utc).isoformat()
                self.budget.finish(reservation, row['bytes'])


def percentile(values, percent):
    """Nearest-rank percentile; retain all observations, including failed requests."""
    if not values:
        return None
    return sorted(values)[max(0, math.ceil(len(values) * percent / 100) - 1)]


def summarize(rows):
    latencies = [row['latency_ms'] for row in rows if row.get('error') != 'not_dispatched']
    statuses = {}
    for row in rows:
        status = str(row['status']) if row['status'] is not None else 'transport'
        statuses[status] = statuses.get(status, 0) + 1
    return {'requests': len(latencies), 'successful': sum(bool(r['ok']) for r in rows),
            'unexpected_responses': sum(not r['ok'] for r in rows),
            'response_bytes': sum(r['bytes'] for r in rows), 'http_statuses': statuses,
            'p50_ms': percentile(latencies, 50), 'p95_ms': percentile(latencies, 95),
            'p99_ms': percentile(latencies, 99), 'max_ms': max(latencies, default=None)}


def run_stage(stage, endpoints, client):
    start = time.monotonic()
    rows = []
    futures = set()
    dropped = 0
    consecutive_errors = 0
    observed_peak = 0

    def collect(done):
        nonlocal consecutive_errors
        for future in sorted(done, key=lambda task: task.result()[0].get('completed_at', '')):
            row, _ = future.result()
            rows.append(row)
            consecutive_errors = 0 if row['ok'] else consecutive_errors + 1
            if consecutive_errors >= 3:
                client.budget.stop('three_consecutive_unexpected_responses')
            if len(rows) >= 20:
                failures = sum(not result['ok'] for result in rows)
                if failures / len(rows) > 0.05:
                    client.budget.stop('unexpected_response_rate_over_5_percent')

    with ThreadPoolExecutor(max_workers=stage.concurrency) as pool:
        for offer in range(stage.offers):
            due = start + offer / stage.rate
            if client.budget.stopped.wait(max(0, due - time.monotonic())):
                break
            done = {future for future in futures if future.done()}
            futures.difference_update(done)
            collect(done)
            if client.budget.stopped.is_set():
                break
            # Open-loop offers never queue or catch up in a burst.
            if time.monotonic() >= due + 1 / stage.rate or len(futures) >= stage.concurrency:
                dropped += 1
                continue
            futures.add(pool.submit(client.get, endpoints[offer % len(endpoints)]))
            observed_peak = max(observed_peak, len(futures))
        while futures:
            done, futures = wait(futures, timeout=REQUEST_TIMEOUT_SECONDS,
                                 return_when=FIRST_COMPLETED)
            collect(done)
    elapsed = time.monotonic() - start
    result = {'name': stage.name, 'offered_requests_per_second': stage.rate,
              'planned_duration_seconds': stage.seconds,
              'offered_request_budget': stage.offers,
              'concurrency_limit': stage.concurrency,
              'observed_inflight_peak': observed_peak,
              'dropped_offers': dropped, 'elapsed_seconds': round(elapsed, 3),
              'p95_limit_ms': stage.p95_limit_ms, **summarize(rows)}
    result['achieved_requests_per_second'] = round(result['requests'] / max(stage.seconds, elapsed), 3)
    result['status'] = 'passed' if (
        not client.budget.stopped.is_set() and result['requests'] == stage.offers and
        not dropped and result['unexpected_responses'] == 0 and
        result['p95_ms'] is not None and result['p95_ms'] <= stage.p95_limit_ms
    ) else 'failed'
    result['samples'] = rows
    if result['status'] != 'passed':
        client.budget.stop('stage_acceptance_failed')
    return result


def configured_service():
    config = (ROOT / 'cloud-config.js').read_text()
    base = re.search(r"url:'([^']+)'", config).group(1)
    key = re.search(r"publishableKey:'([^']+)'", config).group(1)
    if base != SERVICE or not key.startswith('sb_publishable_'):
        raise StopRun('unreviewed_service_configuration')
    return key


def approved_site(value):
    parsed = urlsplit(value)
    if value.rstrip('/') + '/' != SITE or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise argparse.ArgumentTypeError('Only the reviewed dedicated app origin is allowed')
    return SITE


def static_asset_url(path):
    # The host canonicalizes these two HTML names. Request their reviewed final
    # paths directly; never follow a redirect to an arbitrary or sign-in origin.
    canonical = {'index.html': '', 'stride-and-summit.html': 'stride-and-summit'}
    return SITE + canonical.get(path, path)


def recorded_application_commit():
    record = json.loads((ROOT / 'docs/dedicated-release.json').read_text())
    if (record.get('url') != SITE or record.get('audience') != 'public' or
            record.get('deployment_status') != 'succeeded'):
        raise StopRun('dedicated_public_release_not_recorded')
    return record.get('application_commit', '')


def plan(scope):
    stages = (STATIC_STAGES if scope in ('all', 'static') else ()) + (
        SERVICE_STAGES if scope in ('all', 'service') else ())
    return {'profile': 'bounded-public-host-baseline-v1', 'site': SITE,
            'service': SERVICE if scope in ('all', 'service') else None,
            'scope': scope, 'workload_requests': sum(s.offers for s in stages),
            'static_workload_requests': sum(s.offers for s in stages if s.name.startswith('static')),
            'public_api_workload_requests': sum(s.offers for s in stages if s.name.startswith('public-api')),
            'total_request_ceiling_including_identity': MAX_REQUESTS,
            'response_byte_ceiling': MAX_BYTES,
            'scheduling_deadline_seconds': MAX_SCHEDULE_SECONDS,
            'socket_timeout_seconds': REQUEST_TIMEOUT_SECONDS,
            'stage_profiles': [{k: getattr(s, k) for k in ('name', 'rate', 'seconds', 'concurrency', 'p95_limit_ms')}
                               for s in stages],
            'auth_login_or_email_requests': 0, 'database_mutations': 0,
            'redirects_followed': False, 'load_retries': 0,
            'per_request_cache_busting': False, 'service_worker_used': False,
            'claim': 'A passing bounded baseline is not a high-traffic or authenticated-capacity pass.'}


def execute(scope, sha, output):
    started = time.monotonic()
    budget = Budget()
    report = {'schema': 1, 'started_at': datetime.now(timezone.utc).isoformat(),
              'expected_commit': sha, 'status': 'failed', 'plan': plan(scope),
              'execution_location': 'github_actions' if os.environ.get('GITHUB_ACTIONS') == 'true' else 'local_executor',
              'workflow_run_id': os.environ.get('GITHUB_RUN_ID'),
              'source_harness_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'identity_samples': [], 'stages': [],
              'high_traffic_capacity_passed': False,
              'authenticated_backup_capacity_tested': False,
              'physical_devices_tested': False,
              'measurement_scope': 'One runner; complete uncompressed response bodies; connection setup included. '
                  'Assets have been requested during preflight; inspect cache headers for cache behavior. '
                  'No forced cold-cache measurement. Request counts are not users or page loads.'}

    def required(endpoint, fresh=False):
        row, body = client.get(endpoint, fresh=fresh)
        report['identity_samples'].append(row)
        if not row['ok']:
            budget.stop(row.get('error', 'identity_probe_failed'))
            raise StopRun(row.get('error', 'identity_probe_failed'))
        return body

    try:
        client = Client(budget, configured_service())
        manifest_endpoint = Endpoint('release.json', SITE + 'release.json', limit=65536)
        manifest = json.loads(required(manifest_endpoint, fresh=True))
        files = verify_manifest(manifest, sha)
        report['observed_commit'] = manifest['commit']
        report['offline_shell'] = manifest.get('offline_shell')
        endpoints = {}
        payload_sizes = {}
        last_start = time.monotonic()
        for path, digest in sorted(files.items()):
            if budget.stopped.wait(max(0, last_start + .5 - time.monotonic())):
                raise StopRun('preflight_interrupted')
            last_start = time.monotonic()
            data = required(Endpoint(path, static_asset_url(path), digest=digest))
            payload_sizes[path] = len(data)
            endpoints[path] = Endpoint(path, static_asset_url(path), digest=digest, limit=len(data))
        # Also verify the public landing route; an asset-only pass can miss a login gate.
        homepage = Endpoint('homepage', SITE, digest=files['index.html'], limit=payload_sizes['index.html'])
        required(homepage)
        report['verified_file_count'] = len(files)
        report['complete_install_payload_bytes'] = sum(payload_sizes.values())
        photo = next(path for path in sorted(files) if path.startswith('assets/exercises/'))
        static_mix = [homepage, endpoints['app.js'], endpoints['style.css'],
                      endpoints['nutrition-data.js'], endpoints['pwa.js'],
                      endpoints['app.js'], endpoints['training-fuel.js'],
                      endpoints[photo], endpoints['assets/icons/icon-192.png'], homepage]
        service_mix = [Endpoint('auth-health', SERVICE + '/auth/v1/health',
                                limit=65536, kind='health'),
                       Endpoint('anonymous-snapshot-denial',
                                SERVICE + '/rest/v1/stride_snapshots?select=revision&limit=1',
                                expected_status=(401, 403), limit=65536, kind='denial')]
        report['static_mix'] = [{'endpoint': endpoint.label, 'bytes': endpoint.limit}
                                for endpoint in static_mix]
        if scope in ('all', 'static'):
            predicted = sum(static_mix[i % len(static_mix)].limit
                            for stage in STATIC_STAGES for i in range(stage.offers))
            report['planned_static_response_bytes'] = predicted
            if predicted + budget.bytes + 1024 * 1024 > MAX_BYTES:
                raise StopRun('review_budget_for_larger_application')
            for stage in STATIC_STAGES:
                result = run_stage(stage, static_mix, client)
                report['stages'].append(result)
                print(f"{stage.name}: {result['status']} — {result['requests']} responses, "
                      f"p95 {result['p95_ms']} ms, {result['unexpected_responses']} errors", flush=True)
                if result['status'] != 'passed':
                    raise StopRun('static_stage_failed')
        if scope in ('all', 'service'):
            for endpoint in service_mix:
                required(endpoint)
            for stage in SERVICE_STAGES:
                result = run_stage(stage, service_mix, client)
                report['stages'].append(result)
                print(f"{stage.name}: {result['status']} — {result['requests']} responses, "
                      f"p95 {result['p95_ms']} ms, {result['unexpected_responses']} errors", flush=True)
                if result['status'] != 'passed':
                    raise StopRun('public_api_stage_failed')
            for endpoint in service_mix:
                required(endpoint)
        observed_after = json.loads(required(manifest_endpoint, fresh=True))
        if observed_after != manifest:
            raise StopRun('release_changed_during_measurement')
        required(homepage)
        report['status'] = 'passed'
        report['release_unchanged'] = True
    except (StopRun, AssertionError, ValueError) as error:
        # These errors contain only generated labels/public release metadata.
        report['failure'] = str(error)[:250]
    except Exception as error:
        report['failure'] = 'unexpected_' + type(error).__name__
    finally:
        report.update(finished_at=datetime.now(timezone.utc).isoformat(),
                      elapsed_seconds=round(time.monotonic() - started, 3),
                      requests_dispatched=budget.requests,
                      response_bytes_received=budget.bytes,
                      peak_inflight_requests=budget.peak,
                      stop_reason=budget.reason,
                      remaining_gates=[
                          'Representative authenticated encrypted upload/download and conflict workload',
                          'Agreed peak demand, headroom and sustained-duration target',
                          'Backend CPU, memory, I/O, connections, quotas and server errors during load',
                          'Multiple locations, deployment under load and longer recovery/soak acceptance'])
        if not report['stages'] and report.get('failure') in ('transport_error', 'timeout'):
            report['interpretation'] = ('Transport failed before any load phase; this is not a server-capacity failure. '
                                        'No capacity conclusion can be drawn from this attempt.')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + '\n')
    print(f"Bounded public-host baseline: {report['status']}; evidence {output}", flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='Run the reviewed fixed-budget remote profile')
    parser.add_argument('--scope', choices=('all', 'static', 'service'), default='all')
    parser.add_argument('--site-url', type=approved_site, default=SITE)
    parser.add_argument('--expected-commit', default=os.environ.get('EXPECTED_RELEASE_SHA'))
    parser.add_argument('--output', type=Path, default=ROOT / 'audit-results/capacity-baseline.json')
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({'status': 'not_run', 'plan': plan(args.scope)}, indent=2))
        return 0
    try:
        sha = args.expected_commit or recorded_application_commit()
    except (StopRun, ValueError, OSError) as error:
        parser.error('Expected deployed application commit is unavailable: ' + str(error))
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        parser.error('A full expected application commit is required')
    report = execute(args.scope, sha, args.output)
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
