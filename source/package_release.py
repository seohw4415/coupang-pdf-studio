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
manifest={'app':'CoupangPDFStudio','format':1,'version':v,'url':f'https://github.com/seohw4415/coupang-pdf-studio/releases/download/v{v}/{package.name}','sha256':hashlib.sha256(package.read_bytes()).hexdigest(),'size':package.stat().st_size,'notes':'2×2 자동 출력 화면에 실제 필요한 A4 라벨 용지 총합 표시. 파일별 4페이지당 1장, 나머지는 올림하여 합산.'}
(out/'update.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(manifest,ensure_ascii=False))
