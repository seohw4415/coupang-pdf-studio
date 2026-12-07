"""Import arbitrary PDFs into the existing, durable 2x2 print workflow."""
from pathlib import Path
from datetime import datetime
import os,shutil,copy
from print_core import count_2x2_sheets
from print_session import PrintSession,manifest_work_root
from processor import unique

def add_pdfs(paths,session=None):
    if session and session.active:
        if session.data['labels']=='uncertain' or (session.items('라벨') and session.data['labels']!='pending'):
            raise ValueError('이미 전송했거나 출력 확인이 필요한 작업입니다. 대기열을 확인하고 업로드 내역을 비운 뒤 새 PDF를 추가해 주세요.')
    else:session=None
    existing={os.path.normcase(str(Path(p).resolve())) for p in session.data['sources']} if session else set()
    added=[];rejected=[]
    for raw in paths:
        p=Path(raw).resolve();key=os.path.normcase(str(p))
        if key in existing:continue
        try:
            if not p.is_file() or p.suffix.lower()!='.pdf':raise ValueError('PDF 파일이 아닙니다.')
            count_2x2_sheets([p])
            if session is None:
                root=manifest_work_root().parent/'LabelJobs';root.mkdir(parents=True,exist_ok=True)
                folder=root/('2x2_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'));folder.mkdir()
                session=PrintSession.create({'folder':str(folder),'records':[],'counts':{'라벨':0,'명세서':0},'excel':False})
            dest=session.folder/'라벨';dest.mkdir(exist_ok=True)
            target=unique(dest,p.name);before=copy.deepcopy(session.data)
            try:
                shutil.copy2(p,target)
                relative='라벨/'+target.name
                session.data['items'].append({'relative':relative,'kind':'라벨','state':'pending','warning':''})
                session.data['sources'].append(str(p));session.data['labels']='pending'
                session.data['result']['records'].append({'file':p.name,'output':relative,'status':'완료','message':'2×2 직접 추가'})
                session.data['result']['counts']['라벨']=len(session.items('라벨'))
                session.save()
            except Exception:
                session.data=before;target.unlink(missing_ok=True);raise
            existing.add(key);added.append(str(p))
        except Exception as exc:rejected.append(p.name+': '+str(exc))
    return session,added,rejected
