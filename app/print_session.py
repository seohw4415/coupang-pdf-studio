"""Durable print workflow. Only owned label spool files are cleaned on completion."""
from pathlib import Path
import json,os

def manifest_work_root():
    """Keep standalone manifest work off the Desktop and outside versioned app files."""
    base=os.environ.get('LOCALAPPDATA')
    if not base:
        base=str(Path.home()/'AppData'/'Local') if os.name=='nt' else os.environ.get('XDG_DATA_HOME',str(Path.home()/'.local/share'))
    return Path(base)/'CoupangPDFStudio'/'ManifestJobs'

class PrintSession:
    def __init__(self,folder,data):self.folder=Path(folder).resolve();self.data=data
    @classmethod
    def create(cls,result,sources=()):
        items=[]
        for r in result['records']:
            if r.get('output') and r['status']!='실패':
                items.append({'relative':r['output'],'kind':r['output'].split('/')[0],'state':'pending','warning':r.get('message','')})
        s=cls(result['folder'],{'format':1,'complete':False,'labels':'pending','items':items,'sources':[str(p) for p in sources],'result':result})
        if not s.items('라벨'):s.data['labels']='sent'
        s.save();return s
    @classmethod
    def load(cls,folder):
        folder=Path(folder).resolve();data=json.loads((folder/'출력작업상태.json').read_text(encoding='utf-8'))
        if data.get('format')!=1:raise ValueError('지원하지 않는 작업 상태입니다.')
        s=cls(folder,data)
        for i in data['items']:s.path(i)
        # Interrupted transfers have an unknown result; never resend automatically.
        if data['labels']=='sending':data['labels']='uncertain'
        for i in data['items']:
            if i['state']=='sending':i['state']='uncertain'
        return s
    def save(self):
        p=self.folder/'출력작업상태.json';tmp=p.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,p)
    def path(self,item):
        p=(self.folder/item['relative']).resolve()
        if not p.is_relative_to(self.folder):raise ValueError('잘못된 출력 경로입니다.')
        return p
    def items(self,kind):return [i for i in self.data['items'] if i['kind']==kind]
    @property
    def active(self):return not self.data['complete']
    @property
    def spool(self):
        p=self.folder/'.coupang-print-work'
        if p.is_symlink():raise ValueError('작업 폴더가 외부 경로를 가리킵니다.')
        p.mkdir(exist_ok=True);return p/'labels.pdf'
    def finish_if_ready(self):
        if not self.items('명세서') and not self.data.get('finish_without_manifest'):return False
        if self.data['labels']!='sent' or any(i['state']!='sent' for i in self.items('명세서')):return False
        self.close('printed');return True
    def close(self,reason='cleared'):
        # Remove only our known temporary PDF. Original/extracted/result PDFs stay.
        p=self.folder/'.coupang-print-work'
        if p.is_symlink():raise ValueError('작업 폴더를 정리할 수 없습니다.')
        (p/'labels.pdf').unlink(missing_ok=True)
        if p.is_dir() and not any(p.iterdir()):p.rmdir()
        self.data['complete']=True;self.data['closed_reason']=reason;self.data.pop('fallback_pending',None);self.save()
