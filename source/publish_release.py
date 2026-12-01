"""Publish tested artifacts, verify download, then atomically advance the feed."""
import os,json,subprocess,hashlib,urllib.request,base64,time
from pathlib import Path
repo='seohw4415/coupang-pdf-studio'
def gh(*args):
    return subprocess.check_output(['gh',*args],text=True)
def api(path,*args):return json.loads(gh('api',path,*args))
meta=json.loads(Path('output/update.json').read_text());v=meta['version'];tag='v'+v
if api(f'repos/{repo}/git/ref/heads/main')['object']['sha']!=os.environ['SOURCE_SHA']:
    raise RuntimeError('main changed during build; do not publish stale artifacts')
existing=[r for r in api(f'repos/{repo}/releases') if r['tag_name']==tag]
files=[str(p) for p in Path('output').iterdir() if p.suffix in ('.exe','.zip')]
if existing:
    r=existing[0]
    if not r['draft']:raise RuntimeError('Version already published; increment the version')
    gh('release','upload',tag,*files,'--repo',repo,'--clobber')
    gh('release','edit',tag,'--repo',repo,'--draft=false','--latest','--target',os.environ['SOURCE_SHA'])
else:
    gh('release','create',tag,*files,'--repo',repo,'--target',os.environ['SOURCE_SHA'],'--title',f'쿠팡 PDF 통합 도우미 v{v}','--notes','최초 1회 설치 후 프로그램의 업데이트 확인 버튼을 사용하세요. Windows 설치·Qt 시작·검증된 패키지 적용·재실행 테스트 통과. 업무 PDF/엑셀은 업로드하지 않습니다.')
# Read the public, unauthenticated URL that the desktop client will use.
for attempt in range(6):
    try:
        with urllib.request.urlopen(meta['url'],timeout=60) as r:
            h=hashlib.sha256();size=0
            while chunk:=r.read(1024*1024):h.update(chunk);size+=len(chunk)
        if h.hexdigest()!=meta['sha256'] or size!=meta['size']:raise RuntimeError('Published bytes mismatch')
        break
    except Exception:
        if attempt==5:raise
        time.sleep(5)
# Updating the feed is last: clients never see an unavailable release.
try:old=api(f'repos/{repo}/contents/update.json')['sha']
except subprocess.CalledProcessError:old=None
args=['--method','PUT','-f',f'message=Publish verified update feed {v}','-f','content='+base64.b64encode(Path('output/update.json').read_bytes()).decode(),'-f','branch=main']
if old:args+=['-f','sha='+old]
api(f'repos/{repo}/contents/update.json',*args)
print('PUBLIC_DOWNLOAD_HASH_AND_UPDATE_FEED_PASS')
