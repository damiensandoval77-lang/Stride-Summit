"""Download pinned demonstration photographs and generate a versioned offline shell."""
from pathlib import Path
from urllib.request import urlopen, Request
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,re,subprocess,time
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'assets/exercise-manifest.json').read_text())
assets={x['local']:x for pair in manifest['exercises'].values() for x in pair}
def get(x):
    dest=root/x['local']
    def valid(data):
        return (data[:2]==b'\xff\xd8' if x['local'].endswith('.jpg') else data[:4]==b'RIFF' and data[8:12]==b'WEBP') and hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==x['sha']
    if dest.exists() and valid(dest.read_bytes()):return
    repo=x.get('repository','yuhonas/free-exercise-db')
    if repo not in ('yuhonas/free-exercise-db','RepDB/exercise-dataset'):raise ValueError('Unapproved asset source')
    url='https://raw.githubusercontent.com/'+repo+'/'+x.get('source',manifest['source'])+'/'+x['path']
    for i in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'Stride-Summit-asset-build'}),timeout=30) as r:data=r.read(2_000_000)
            if not valid(data):raise ValueError('Asset digest mismatch: '+x['path'])
            dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);return
        except Exception:
            if i==2:raise
            time.sleep(2)
def build_offline_worker(files,template):
    """Include worker behavior as well as asset names/bytes in cache identity.

    A worker-only correction must have its own cache while the previous worker
    still serves open workouts. Framed names and digests make the hash stable.
    """
    identity={'template':hashlib.sha256(template.encode()).hexdigest(),
              'files':{path:hashlib.sha256(data).hexdigest() for path,data in sorted(files.items())}}
    version=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:16]
    worker=(template.replace('__CACHE_VERSION__',version)
            .replace('__SHELL_ASSETS__',json.dumps(list(files)))
            .replace('__SHELL_DIGESTS__',json.dumps(identity['files'],sort_keys=True,separators=(',',':')))
            .replace('__SHELL_LENGTHS__',json.dumps({path:len(data) for path,data in files.items()},sort_keys=True,separators=(',',':'))))
    return version,worker

def main():
    commit=os.environ.get('GITHUB_SHA') or subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if not re.fullmatch(r'[0-9a-f]{40}',commit):raise ValueError('A full source commit is required for release identity')
    # Cache the running version with the app. A network release manifest may
    # describe a waiting update, so it must not label the version already open.
    (root/'app-version.js').write_text('window.STRIDE_APP_VERSION='+json.dumps(commit)+';\n')
    with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(get,assets.values()))
    icons=['assets/icons/apple-touch-icon.png','assets/icons/icon-192.png',
           'assets/icons/icon-512.png','assets/icons/icon-maskable-512.png']
    shell=['index.html','style.css','app.js','pwa.js','app-version.js','cloud-config.js','nutrition-data.js','training-fuel.js','manifest.webmanifest','icon.svg']+icons+sorted(assets)
    version,worker=build_offline_worker({path:(root/path).read_bytes() for path in shell},(root/'scripts/service-worker.template.js').read_text())
    (root/'sw.js').write_text(worker)
    release_files=shell+['sw.js','stride-and-summit.html']
    release={'schema':1,'commit':commit,'offline_shell':version,
             'files':{path:hashlib.sha256((root/path).read_bytes()).hexdigest() for path in sorted(release_files)}}
    (root/'release.json').write_text(json.dumps(release,indent=2,sort_keys=True)+'\n')
    print(f'Asset integrity: {len(assets)} image files verified; {len(manifest["exercises"])} exercise mappings; offline shell {version}')
    print(f'Release identity: {commit}; {len(release_files)} SHA256-verified deployment files')

if __name__=='__main__':main()
