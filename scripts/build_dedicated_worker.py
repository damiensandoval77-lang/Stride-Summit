"""Embed an already verified static release in a deterministic Cloudflare Worker.

No downloads or configuration/secrets discovery. The exact 48-file release
allowlist, full commit and every SHA-256 must match before an output is written.
Use --self-test to execute the emitted Worker in Node against the input bytes.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

CORE_FILES = {
    "index.html", "style.css", "app.js", "pwa.js", "app-version.js",
    "cloud-config.js", "nutrition-data.js", "training-fuel.js", "manifest.webmanifest",
    "icon.svg", "sw.js", "stride-and-summit.html",
    "assets/icons/apple-touch-icon.png", "assets/icons/icon-192.png",
    "assets/icons/icon-512.png", "assets/icons/icon-maskable-512.png",
}
EXERCISE_FOLDERS = (
    "Bodyweight_Squat", "Butt_Lift_Bridge", "Dead_Bug", "Dumbbell_Bench_Press",
    "Dumbbell_Shoulder_Press", "Goblet_Squat", "Incline_Push-Up", "Leg_Press",
    "Pushups", "Seated_Cable_Rows", "Wide-Grip_Lat_Pulldown",
)
REPDB_STEMS = (
    "bird-dog", "bodyweight-good-morning", "bodyweight-reverse-lunge",
    "dumbbell-romanian-deadlift", "hip-thrust",
)
ALLOWED_FILES = CORE_FILES | {
    f"assets/exercises/{folder}/{index}.jpg" for folder in EXERCISE_FOLDERS for index in (0, 1)
} | {f"assets/repdb/{stem}-{phase}.webp" for stem in REPDB_STEMS for phase in ("start", "peak")}
MAX_TOTAL_BYTES = 8 * 1024 * 1024
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8", ".svg": "image/svg+xml; charset=utf-8",
    ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp",
}

WORKER = r'''
const CACHE_CONTROL = 'public, max-age=0, must-revalidate, no-transform';
function headersFor(asset) {
  return new Headers({
    'Content-Type': asset.type,
    'Content-Length': String(asset.length),
    'ETag': '"sha256-' + asset.sha256 + '"',
    'Cache-Control': CACHE_CONTROL,
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'strict-origin-when-cross-origin'
  });
}
function errorResponse(status, method) {
  const body = status === 405 ? 'Method Not Allowed\n' : 'Not Found\n';
  const headers = new Headers({
    'Content-Type': 'text/plain; charset=utf-8',
    'Content-Length': String(body.length),
    'Cache-Control': 'no-store, no-transform',
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'strict-origin-when-cross-origin'
  });
  if (status === 405) headers.set('Allow', 'GET, HEAD');
  return new Response(method === 'HEAD' ? null : body, {status, headers});
}
function routeFromUrl(value) {
  // Inspect the supplied path before URL normalization. Encoded/ambiguous paths
  // have no aliases; every public file uses an ASCII allowlisted literal path.
  const match = /^https?:\/\/[^/?#]*(\/[^?#]*)?(?:[?#]|$)/.exec(value);
  if (!match) return null;
  const raw = match[1] || '/';
  if (/[\\%\u0000-\u0020\u007f]/.test(raw) || raw.split('/').some(x => x === '.' || x === '..')) return null;
  let url;
  try { url = new URL(value); } catch { return null; }
  if (url.pathname !== raw) return null;
  return raw === '/' ? '/index.html' : raw === '/stride-and-summit' ? '/stride-and-summit.html' : raw;
}
function matchesEtag(value, etag) {
  return !!value && value.split(',').some(part => {
    const tag = part.trim();
    return tag === '*' || tag.replace(/^W\//, '') === etag;
  });
}
export default {
  async fetch(request) {
    const method = request.method;
    if (method !== 'GET' && method !== 'HEAD') return errorResponse(405, method);
    const route = routeFromUrl(request.url);
    const asset = route && Object.hasOwn(ASSETS, route) ? ASSETS[route] : null;
    if (!asset) return errorResponse(404, method);
    const headers = headersFor(asset);
    if (matchesEtag(request.headers.get('If-None-Match'), headers.get('ETag'))) {
      headers.delete('Content-Length');
      return new Response(null, {status: 304, headers});
    }
    if (method === 'HEAD') return new Response(null, {status: 200, headers});
    const decoded = atob(asset.base64);
    const bytes = new Uint8Array(decoded.length);
    for (let i = 0; i < decoded.length; i++) bytes[i] = decoded.charCodeAt(i);
    return new Response(bytes, {status: 200, headers});
  }
};
'''

NODE_TEST = r'''
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const [modulePath, inputRoot, manifestPath] = process.argv.slice(2);
const worker = (await import(pathToFileURL(modulePath))).default;
const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
globalThis.fetch = () => { throw new Error('Worker must not make network requests'); };
let checks = 0;
const check = (condition, label) => { assert.ok(condition, label); checks++; };
const expectedTypes = {
  '.html':'text/html; charset=utf-8', '.css':'text/css; charset=utf-8',
  '.js':'application/javascript; charset=utf-8', '.json':'application/json; charset=utf-8',
  '.webmanifest':'application/manifest+json; charset=utf-8', '.svg':'image/svg+xml; charset=utf-8',
  '.png':'image/png', '.jpg':'image/jpeg', '.webp':'image/webp'
};
const request = (route, method='GET', headers={}) => worker.fetch(new Request('https://acceptance.invalid'+route, {method, headers}));
function verifyHeaders(response, name, bytes) {
  check(response.headers.get('Content-Type')===expectedTypes[path.extname(name)], name+' content type');
  check(response.headers.get('Content-Length')===String(bytes.length), name+' content length');
  check(response.headers.get('ETag')==='"sha256-'+createHash('sha256').update(bytes).digest('hex')+'"',name+' strong exact-byte ETag');
  check(response.headers.get('Cache-Control')==='public, max-age=0, must-revalidate, no-transform', name+' no-transform cache policy');
  check(response.headers.get('X-Content-Type-Options')==='nosniff', name+' nosniff');
  check(response.headers.get('Referrer-Policy')==='strict-origin-when-cross-origin', name+' referrer policy');
}
for (const name of [...Object.keys(manifest.files),'release.json']) {
  const bytes = await readFile(path.join(inputRoot,name));
  for (const method of ['GET','HEAD']) {
    const response = await request('/'+name,method);
    check(response.status===200,name+' '+method+' status');
    verifyHeaders(response,name,bytes);
    const actual = Buffer.from(await response.arrayBuffer());
    check(method==='HEAD' ? actual.length===0 : actual.equals(bytes),name+' '+method+' exact bytes/body');
  }
}
for (const [route,name] of [['/','index.html'],['/?source=friend','index.html'],['/index.html?build=1','index.html'],['/stride-and-summit','stride-and-summit.html'],['/stride-and-summit?source=friend','stride-and-summit.html']]) {
  const expected = await readFile(path.join(inputRoot,name));
  const response = await request(route);
  check(response.status===200 && Buffer.from(await response.arrayBuffer()).equals(expected),route+' alias/query exact bytes');
  verifyHeaders(response,name,expected);
}
const index = await request('/');
const etag = index.headers.get('ETag');
for (const method of ['GET','HEAD']) for (const value of [etag, 'W/'+etag, '"different", '+etag, '*']) {
  const response = await request('/',method,{'If-None-Match':value});
  check(response.status===304 && (await response.arrayBuffer()).byteLength===0,method+' valid conditional response');
  check(response.headers.get('ETag')===etag && response.headers.get('Cache-Control').includes('no-transform'),'304 retains identity/cache headers');
}
check((await request('/','GET',{'If-None-Match':'"different"'})).status===200,'nonmatching condition returns representation');
for (const route of ['/unknown','/index','/stride-and-summit/','/.env','/.git/config','/release.json/extra','//index.html','/%69ndex.html','/%2Findex.html','/assets/%2e%2e/index.html','/constructor','/__proto__']) {
  const response = await request(route);
  // WHATWG Request normalizes encoded dot segments before a Worker receives it;
  // also test unnormalized inputs below, since no original path survives that.
  if (new URL('https://acceptance.invalid'+route).pathname==='/index.html') continue;
  check(response.status===404,route+' is not an allowed route');
  check((await response.text())==='Not Found\n',route+' explicit 404 body');
}
for (const raw of ['/../index.html','/a/../index.html','/%2e%2e/index.html','/a\\..\\index.html','/index.html\u0000']) {
  const response = await worker.fetch({url:'https://acceptance.invalid'+raw,method:'GET',headers:new Headers()});
  check(response.status===404,raw+' unnormalized traversal/invalid path rejected');
}
const missingHead = await request('/unknown','HEAD');
check(missingHead.status===404 && (await missingHead.arrayBuffer()).byteLength===0,'missing HEAD has no body');
for (const method of ['POST','PUT','PATCH','DELETE','OPTIONS']) {
  const response = await request('/',method);
  check(response.status===405 && response.headers.get('Allow')==='GET, HEAD',method+' rejected with Allow');
  check((await response.text())==='Method Not Allowed\n',method+' explicit 405 body');
}
console.log(JSON.stringify({status:'passed',checks,embedded_routes:Object.keys(manifest.files).length+1,source_commit:manifest.commit}));
'''


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in release manifest")
        result[key] = value
    return result


def read_regular_file(root: Path, name: str, maximum: int) -> bytes:
    path = root / name
    if not path.resolve().is_relative_to(root) or any(part.is_symlink() for part in (path, *path.parents) if part != root and part.is_relative_to(root)):
        raise ValueError("Symlink or escaped asset path: " + name)
    if not path.is_file() or not 0 < path.stat().st_size <= maximum:
        raise ValueError("Missing, empty or oversized release file: " + name)
    return path.read_bytes()


def build(asset_dir: Path, expected_commit: str) -> tuple[bytes, dict, dict]:
    if not re.fullmatch(r"[0-9a-f]{40}", expected_commit):
        raise ValueError("Expected commit must be a full lowercase 40-character SHA")
    root = asset_dir.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Asset input must be an existing directory")
    release_bytes = read_regular_file(root, "release.json", 128 * 1024)
    release = json.loads(release_bytes, object_pairs_hook=unique_object)
    if not isinstance(release, dict) or release.get("schema") != 1 or release.get("commit") != expected_commit:
        raise ValueError("Release schema/commit does not match the requested verified release")
    if not isinstance(release.get("offline_shell"), str) or not re.fullmatch(r"[0-9a-f]{16}", release["offline_shell"]):
        raise ValueError("Invalid offline shell identity")
    hashes = release.get("files")
    if not isinstance(hashes, dict) or set(hashes) != ALLOWED_FILES or len(hashes) != 48:
        raise ValueError("Release must contain exactly the 48 explicitly allowlisted asset paths")
    contents = {}
    total = len(release_bytes)
    for name, digest in sorted(hashes.items()):
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid asset digest: " + name)
        data = read_regular_file(root, name, MAX_TOTAL_BYTES)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Release asset SHA-256 mismatch: " + name)
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise ValueError("Embedded assets exceed the 8 MiB compilation budget")
        contents[name] = data
    if contents["app-version.js"] != ("window.STRIDE_APP_VERSION=" + json.dumps(expected_commit) + ";\n").encode():
        raise ValueError("Running application identity does not match the expected commit")
    contents["release.json"] = release_bytes
    embedded = {
        "/" + name: {"type": CONTENT_TYPES[Path(name).suffix], "length": len(data),
                     "sha256": hashlib.sha256(data).hexdigest(), "base64": base64.b64encode(data).decode("ascii")}
        for name, data in sorted(contents.items())
    }
    source = (
        "// Generated from verified Stride & Summit release " + expected_commit + ".\n"
        "// Static data only: no network calls, environment secrets or runtime storage.\n"
        "const ASSETS = Object.freeze(" + json.dumps(embedded, sort_keys=True, separators=(",", ":")) + ");\n" + WORKER
    ).encode()
    return source, release, {"commit": expected_commit, "verified_asset_files": 48,
                             "embedded_routes": len(embedded), "asset_bytes": total,
                             "worker_bytes": len(source), "worker_sha256": hashlib.sha256(source).hexdigest()}


def verify_in_node(source: bytes, asset_dir: Path, release: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="stride-worker-check-") as temporary:
        folder = Path(temporary)
        worker, tester, manifest = folder / "worker.mjs", folder / "check.mjs", folder / "release.json"
        worker.write_bytes(source)
        tester.write_text(NODE_TEST)
        manifest.write_text(json.dumps(release))
        result = subprocess.run(["node", str(tester), str(worker), str(asset_dir.resolve()), str(manifest)],
                                capture_output=True, text=True, check=False, timeout=30)
        if result.returncode:
            raise RuntimeError("Generated Worker verification failed: " + result.stderr[-5000:])
        return json.loads(result.stdout)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-dir", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--self-test", action="store_true", help="Verify every generated route in Node before writing output")
    args = parser.parse_args()
    source, release, result = build(args.asset_dir, args.expected_commit)
    output = args.output.resolve()
    if output in {(args.asset_dir.resolve() / name).resolve() for name in ALLOWED_FILES | {"release.json"}}:
        parser.error("Output cannot replace an input release asset")
    if args.self_test:
        result["node_verification"] = verify_in_node(source, args.asset_dir, release)
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".stride-worker-", dir=output.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(source)
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    result["output"] = str(output)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
