"""Release verification and staging. No user documents are read or uploaded."""
import hashlib, json, os, re, shutil, stat, tempfile, urllib.request, urllib.parse, zipfile
from pathlib import Path, PurePosixPath
VERSION = '2.3.1'
REPO = 'seohw4415/coupang-pdf-studio'
MANIFEST = f'https://raw.githubusercontent.com/{REPO}/main/update.json'
MAX_DOWNLOAD = 300 * 1024**2
MAX_EXPANDED = 900 * 1024**2

def version(v):
    if not isinstance(v,str) or not re.fullmatch(r'\d{1,4}\.\d{1,4}\.\d{1,4}',v):
        raise ValueError('올바르지 않은 버전 정보입니다.')
    return tuple(map(int,v.split('.')))

def atomic_json(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix='.write-',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def read_json(path, default):
    try:return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError,ValueError):return default

def validate_manifest(data):
    if data.get('app')!='CoupangPDFStudio' or data.get('format')!=1:
        raise ValueError('이 프로그램의 업데이트 파일이 아닙니다.')
    version(data.get('version'))
    expected=f'https://github.com/{REPO}/releases/download/v{data["version"]}/CoupangPDF_Update_{data["version"]}.zip'
    if data.get('url')!=expected:raise ValueError('공식 배포 주소가 아닙니다.')
    if not re.fullmatch('[0-9a-f]{64}',str(data.get('sha256',''))):raise ValueError('파일 검증 정보가 없습니다.')
    if type(data.get('size')) is not int or not 0<data['size']<=MAX_DOWNLOAD:raise ValueError('업데이트 파일 크기를 확인할 수 없습니다.')
    return data

def open_url(url):
    req=urllib.request.Request(url,headers={'User-Agent':'CoupangPDFStudio/'+VERSION,'Cache-Control':'no-cache'})
    r=urllib.request.urlopen(req,timeout=20)
    if urllib.parse.urlsplit(r.url).scheme!='https':
        r.close();raise ValueError('보안 연결이 아닙니다.')
    return r

def check():
    with open_url(MANIFEST) as r:
        raw=r.read(65537)
    if len(raw)>65536:raise ValueError('업데이트 정보가 너무 큽니다.')
    data=validate_manifest(json.loads(raw))
    return data if version(data['version'])>version(VERSION) else None

def safe_extract(archive,destination):
    destination=Path(destination)
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist();seen=set();total=0
        if len(infos)>20000:raise ValueError('파일 개수 제한을 초과했습니다.')
        for info in infos:
            name=info.orig_filename;p=PurePosixPath(name)
            if not p.parts or p.parts[0] not in ('app','runtime') or p.is_absolute() or '\\' in name or '\x00' in name:
                raise ValueError('허용되지 않은 파일 경로입니다.')
            for part in p.parts:
                if part in ('.','..') or ':' in part or part.endswith((' ','.')) or re.match(r'(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)',part):
                    raise ValueError('안전하지 않은 파일 경로입니다.')
            key=str(p).casefold()
            if key in seen:raise ValueError('중복 파일 경로입니다.')
            seen.add(key)
            if stat.S_ISLNK(info.external_attr>>16):raise ValueError('링크 파일은 허용되지 않습니다.')
            total+=info.file_size
            if total>MAX_EXPANDED:raise ValueError('압축 해제 크기 제한을 초과했습니다.')
        for required in ('app/main.py','app/ui.py','app/version.json','runtime/pythonw.exe'):
            if required not in seen:raise ValueError('필수 프로그램 파일이 없습니다: '+required)
        for info in infos:
            target=destination.joinpath(*PurePosixPath(info.filename).parts)
            if info.is_dir():target.mkdir(parents=True,exist_ok=True);continue
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src,target.open('wb') as dst:shutil.copyfileobj(src,dst,1024*1024)

def stage(data,root,progress=lambda n:None):
    validate_manifest(data)
    if version(data['version'])<=version(VERSION):raise ValueError('현재보다 새로운 버전만 설치할 수 있습니다.')
    root=Path(root);versions=root/'versions';versions.mkdir(parents=True,exist_ok=True)
    target=versions/data['version']
    if target.exists():raise ValueError('해당 버전 폴더가 이미 있습니다. 프로그램을 다시 실행한 후 확인해 주세요.')
    temp=Path(tempfile.mkdtemp(prefix='.stage-',dir=versions));archive=temp/'package.zip';payload=temp/'payload'
    try:
        h=hashlib.sha256();count=0
        with open_url(data['url']) as response,archive.open('wb') as out:
            while True:
                chunk=response.read(1024*512)
                if not chunk:break
                count+=len(chunk)
                if count>data['size']:raise ValueError('파일 크기가 배포 정보와 다릅니다.')
                out.write(chunk);h.update(chunk);progress(min(90,int(count/data['size']*90)))
        if count!=data['size'] or h.hexdigest()!=data['sha256']:raise ValueError('파일 검증 실패: 다운로드가 중단되었거나 파일이 변경되었습니다.')
        safe_extract(archive,payload)
        if read_json(payload/'app/version.json',{}).get('version')!=data['version']:raise ValueError('패키지 버전이 일치하지 않습니다.')
        os.replace(payload,target);progress(100)
        return data['version']
    finally:shutil.rmtree(temp,ignore_errors=True)
