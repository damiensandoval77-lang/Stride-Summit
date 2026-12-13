"""Wait for the exact Pages upload to be visible in GitHub's supported REST API.

The deployment action remains the publication gate: its artifact service has a
separate index. Two matching REST reads give publication time to propagate while
proving the upload's identity, without choosing a previous attempt's artifact.
"""
import json
import os
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ArtifactError(RuntimeError):
    pass


class RetryableError(ArtifactError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        # Never forward the bearer token to a redirect target.
        return None


def read_artifacts(url, token):
    request = Request(url, headers={
        'Authorization': f'Bearer {token}',
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2026-03-10',
        'User-Agent': 'Stride-Summit-Pages-publication',
        'Cache-Control': 'no-cache',
    })
    try:
        with build_opener(NoRedirect).open(request, timeout=10) as response:
            payload = response.read(1_000_001)
    except HTTPError as error:
        # Response bodies, headers and exception strings can contain secrets.
        status = error.code
        error.close()
        message = f'GitHub artifact listing returned HTTP {status}'
        if status in (404, 408, 500, 502, 503, 504):
            raise RetryableError(message) from None
        raise ArtifactError(message) from None
    except (URLError, TimeoutError, OSError):
        raise RetryableError('GitHub artifact listing was temporarily unavailable') from None
    if len(payload) > 1_000_000:
        raise ArtifactError('GitHub artifact listing exceeded the response limit')
    try:
        data = json.loads(payload)
    except (ValueError, UnicodeError):
        raise ArtifactError('GitHub artifact listing was not valid JSON') from None
    if (not isinstance(data, dict) or not isinstance(data.get('artifacts'), list)
            or type(data.get('total_count')) is not int or data['total_count'] < 0
            or not all(isinstance(item, dict) for item in data['artifacts'])):
        raise ArtifactError('GitHub artifact listing has an invalid structure')
    if data['total_count'] != len(data['artifacts']):
        # An attempt-specific name should have exactly one result, not pages of
        # candidates. Never overlook an unseen duplicate or choose the newest.
        raise ArtifactError('GitHub artifact listing is incomplete; uniqueness is unproven')
    return data['artifacts']


def wait_for_artifact(*, api_url, repository, run_id, run_attempt, expected_sha,
                      artifact_id, artifact_name, token, attempts=12, interval=5):
    endpoint = urlsplit(api_url)
    local_fixture = endpoint.scheme == 'http' and endpoint.hostname in ('127.0.0.1', 'localhost')
    if (not (endpoint.scheme == 'https' or local_fixture) or not endpoint.hostname
            or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment):
        raise ArtifactError('Invalid GitHub API base URL')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ArtifactError('Invalid GitHub repository identifier')
    if any(type(value) is not int or value <= 0 for value in (run_id, run_attempt, artifact_id)):
        raise ArtifactError('Run, attempt and uploaded artifact identifiers must be positive integers')
    if not re.fullmatch(r'[0-9a-f]{40}', expected_sha):
        raise ArtifactError('Expected release must be a full commit SHA')
    if artifact_name != f'github-pages-{run_id}-{run_attempt}':
        raise ArtifactError('Pages artifact name must identify the current run and attempt')
    if not token:
        raise ArtifactError('GitHub token is missing')
    if not 2 <= attempts <= 12 or not 0 <= interval <= 5:
        raise ArtifactError('Artifact polling must use two to twelve attempts and at most five-second intervals')

    query = urlencode({'name': artifact_name, 'per_page': 100})
    url = f'{api_url.rstrip("/")}/repos/{repository}/actions/runs/{run_id}/artifacts?{query}'
    consecutive = 0
    for attempt in range(1, attempts + 1):
        try:
            artifacts = read_artifacts(url, token)
            matches = [item for item in artifacts if item.get('name') == artifact_name]
            if len(matches) > 1:
                raise ArtifactError('Multiple artifacts match this run and attempt; deployment is ambiguous')
            if not matches:
                raise RetryableError('The uploaded Pages artifact is not yet visible')
            artifact = matches[0]
            if artifact.get('id') != artifact_id:
                raise ArtifactError('Visible Pages artifact does not match the uploaded artifact ID')
            if artifact.get('expired') is not False:
                raise ArtifactError('Uploaded Pages artifact is expired or lacks expiration metadata')
            if type(artifact.get('size_in_bytes')) is not int or artifact['size_in_bytes'] <= 0:
                raise ArtifactError('Uploaded Pages artifact is empty or lacks size metadata')
            run = artifact.get('workflow_run')
            if not isinstance(run, dict) or run.get('id') != run_id:
                raise ArtifactError('Uploaded Pages artifact belongs to a different workflow run')
            if run.get('head_sha') != expected_sha:
                raise ArtifactError('Uploaded Pages artifact does not match the expected release commit')
            consecutive += 1
            print(f'Pages artifact {artifact_id} ({artifact_name}): matching observation '
                  f'{consecutive}/2, poll {attempt}/{attempts}', flush=True)
            if consecutive == 2:
                print(f'Pages upload identity and REST visibility PASS: run {run_id}, '
                      f'attempt {run_attempt}, commit {expected_sha}', flush=True)
                return artifact
        except RetryableError as error:
            consecutive = 0
            print(f'Pages artifact visibility poll {attempt}/{attempts}: {error}', flush=True)
        if attempt < attempts:
            time.sleep(interval)
    raise ArtifactError(f'Pages upload was not consistently visible after {attempts} bounded polls')


def positive_environment_integer(name):
    raw = os.environ.get(name, '')
    if not re.fullmatch(r'[1-9][0-9]*', raw):
        raise ArtifactError(f'{name} must contain a positive integer')
    return int(raw)


def main():
    try:
        wait_for_artifact(
            api_url=os.environ.get('GITHUB_API_URL', 'https://api.github.com'),
            repository=os.environ.get('GITHUB_REPOSITORY', ''),
            run_id=positive_environment_integer('GITHUB_RUN_ID'),
            run_attempt=positive_environment_integer('GITHUB_RUN_ATTEMPT'),
            expected_sha=os.environ.get('GITHUB_SHA', ''),
            artifact_id=positive_environment_integer('PAGES_ARTIFACT_ID'),
            artifact_name=os.environ.get('PAGES_ARTIFACT_NAME', ''),
            token=os.environ.get('GH_TOKEN', ''),
        )
    except ArtifactError as error:
        print(f'::error::{error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
