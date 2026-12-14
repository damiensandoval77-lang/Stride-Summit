"""Stage an already verified public release for the existing dedicated Site.

This does not publish or change Site access. It copies only digest-verified
public application files, never local profiles, credentials or test artifacts.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
import hashlib
import json
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from release_identity import verify_manifest

PROJECT = 'appgprj_6b1f01c905c48191814eadbc6bac9a3a'
SOURCE = 'https://damiensandoval77-lang.github.io/Stride-Summit/'


def fetch(path):
    request = Request(SOURCE + path, headers={
        'User-Agent': 'Stride-Summit-dedicated-release',
        'Cache-Control': 'no-cache',
    })
    with urlopen(request, timeout=30) as response:
        if response.status != 200 or not response.url.startswith(SOURCE):
            raise ValueError('Unexpected source response')
        data = response.read(5_000_001)
    if len(data) > 5_000_000:
        raise ValueError('Release file is too large')
    return data


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', required=True, type=Path)
    parser.add_argument('--expected-commit', required=True)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    hosting = json.loads((checkout / '.openai/hosting.json').read_text())
    if hosting.get('project_id') != PROJECT or hosting.get('static') not in (None, {'directory': 'dist'}):
        raise ValueError('Use the existing dedicated Site checkout')
    manifest_bytes = fetch('release.json')
    manifest = json.loads(manifest_bytes)
    files = verify_manifest(manifest, args.expected_commit)

    with TemporaryDirectory(prefix='stride-verified-release-') as temporary:
        staged = Path(temporary)

        def copy_file(item):
            name, digest = item
            if Path(name).is_absolute() or '..' in Path(name).parts:
                raise ValueError('Unsafe manifest path')
            content = fetch(name)
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError('Source digest mismatch: ' + name)
            target = staged / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(copy_file, files.items()))
        if fetch('release.json') != manifest_bytes:
            raise ValueError('Source changed during staging; nothing replaced')
        (staged / 'release.json').write_bytes(manifest_bytes)
        (staged / 'assets/exercise-manifest.json').write_bytes(
            (ROOT / 'assets/exercise-manifest.json').read_bytes())
        (staged / '_headers').write_bytes((ROOT / 'scripts/dedicated-headers.txt').read_bytes())
        destination = checkout / ('dist' if hosting.get('static') else 'verified-release')
        # Only the selected Site's reproducible static output is replaced.
        # Source Git history and the hosting identity remain intact.
        if destination.exists():
            shutil.rmtree(destination)
        shutil.copytree(staged, destination)
    print(json.dumps({'project_id': PROJECT, 'application_commit': manifest['commit'],
                      'verified_files': len(files), 'offline_shell': manifest['offline_shell'],
                      'checkout': str(checkout), 'published': False}, indent=2))


if __name__ == '__main__':
    main()
