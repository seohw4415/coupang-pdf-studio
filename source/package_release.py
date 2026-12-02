"""Run after building the Windows bundle; publish assets before updating update.json."""
from pathlib import Path
import hashlib,json,zipfile
root=Path(__file__).resolve().parents[1];bundle=root/'CoupangPDF';out=root.parent/'output';out.mkdir(exist_ok=True)
v=json.loads((bundle/'app/version.json').read_text())['version']
package=out/f'CoupangPDF_Update_{v}.zip'
with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED,6) as z:
    for folder in ('app','runtime'):
        for f in sorted((bundle/folder).rglob('*')):
            if f.is_file() and '__pycache__' not in f.parts:z.write(f,f.relative_to(bundle))
manifest={'app':'CoupangPDFStudio','format':1,'version':v,'url':f'https://github.com/seohw4415/coupang-pdf-studio/releases/download/v{v}/{package.name}','sha256':hashlib.sha256(package.read_bytes()).hexdigest(),'size':package.stat().st_size,'notes':'명세서 단독 출력 작업 폴더를 프로그램 내부 저장소로 변경하여 바탕화면 폴더 생성 방지. 출력·복원·원본 보존 유지.'}
(out/'update.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(manifest,ensure_ascii=False))
