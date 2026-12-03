from pathlib import Path
from datetime import datetime
import shutil,time
from PySide6.QtCore import QThread,Signal
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox
from manifest_core import build_manifest,submit_manifest
from processor import unique
from print_session import PrintSession,manifest_work_root

class ManifestWorker(QThread):
    status=Signal(str)
    def __init__(self,paths,folder,engine,printer,do_print):
        super().__init__();self.paths=paths;self.folder=folder;self.engine=engine;self.printer=printer;self.do_print=do_print;self.result=None;self.error=None
    def run(self):
        try:
            self.result=build_manifest(self.paths,self.folder,progress=self.status.emit)
            if not self.result['ok']:raise RuntimeError('처리 가능한 명세서가 없습니다. 실행로그를 확인해 주세요.')
            if self.do_print:
                self.status.emit('기본 프린터에 명세서를 전송하고 있습니다…');start=time.perf_counter()
                try:self.result['delivery']=submit_manifest(self.result['output'],self.engine,self.printer)
                finally:
                    with open(self.result['log'],'a',encoding='utf-8-sig') as f:f.write(f'\n[인쇄 엔진] {self.engine or "Windows 기본 PDF 앱"}\n[시간] 인쇄 요청 {time.perf_counter()-start:.2f}초')
        except Exception as exc:self.error=str(exc)

class ManifestPanel(QWidget):
    def __init__(self,window):
        super().__init__();self.window=window;self.worker=None;self.setAcceptDrops(True)
        layout=QVBoxLayout(self);layout.setContentsMargins(25,25,25,24);layout.setSpacing(13)
        title=QLabel('명세서 자동 출력');title.setObjectName('title');layout.addWidget(title)
        note=QLabel('마지막 업무 단계에서 명세서를 출력하세요.\nQR → 출입확인서 → 업체 보관용 → 쿠팡 제출용 → 기타\nQR·출입확인서는 문서명만, 나머지는 문서명과 1/N 번호를 표시합니다.');note.setWordWrap(True);layout.addWidget(note)
        self.add=QPushButton('명세서 PDF 추가 · 여기에 파일/폴더를 놓아도 됩니다');self.add.clicked.connect(self.choose);layout.addWidget(self.add)
        self.engine=QLabel();self.engine.setWordWrap(True);layout.addWidget(self.engine)
        row=QHBoxLayout();self.engine_btn=QPushButton('인쇄 엔진 찾기');self.engine_btn.clicked.connect(self.choose_engine);row.addWidget(self.engine_btn)
        folder=QPushButton('결과 폴더 열기');folder.clicked.connect(window.open_folder);row.addWidget(folder);layout.addLayout(row)
        self.table=QTableWidget(0,2);self.table.setHorizontalHeaderLabels(['명세서 파일명','상태']);self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch);self.table.verticalHeader().hide();self.table.setEditTriggers(QTableWidget.NoEditTriggers);layout.addWidget(self.table,1)
        self.status=QLabel('통합 처리한 명세서가 자동 연결됩니다. 명세서만 따로 추가해도 됩니다.');self.status.setWordWrap(True);layout.addWidget(self.status)
        row=QHBoxLayout();self.make=QPushButton('통합 PDF 만들기');self.make.clicked.connect(lambda:self.start(False));row.addWidget(self.make)
        self.run=QPushButton('통합 PDF 만들고 바로 출력');self.run.setObjectName('primary');self.run.clicked.connect(lambda:self.start(True));row.addWidget(self.run);layout.addLayout(row)
        self.confirm=QPushButton('기본 PDF 앱에서 출력 확인 완료 · 작업 마무리');self.confirm.clicked.connect(self.confirm_fallback);layout.addWidget(self.confirm)
        self.clear_work=QPushButton('업로드 내역 비우기 · 명세서는 나중에 출력');self.clear_work.clicked.connect(window.clear);layout.addWidget(self.clear_work)
        self.finish_empty=QPushButton('이번 작업은 명세서 없음 · 작업 마무리');self.finish_empty.clicked.connect(self.finish_without_manifest);layout.addWidget(self.finish_empty)
        tip=QLabel('A4 · 단면 · 1부 출력. 원본과 추출 결과는 보존합니다.\n기본 PDF 앱으로 출력할 경우, 실제 출력 확인 후 위 마무리 버튼을 눌러 주세요.');tip.setWordWrap(True);tip.setObjectName('muted');layout.addWidget(tip)
        self.refresh()
    def items(self):return self.window.session.items('명세서') if self.window.session and self.window.session.active else []
    def refresh(self):
        items=self.items();self.table.setRowCount(len(items))
        states={'pending':'대기','sending':'전송 중','sent':'전송 완료','uncertain':'대기열 확인 필요','error':'파일 확인 필요'}
        for n,i in enumerate(items):
            self.table.setItem(n,0,QTableWidgetItem(Path(i['relative']).name));self.table.setItem(n,1,QTableWidgetItem(states[i['state']]))
        pending=any(i['state']!='sent' for i in items);busy=self.window.busy
        for b in (self.make,self.run):b.setEnabled(pending and not busy)
        self.clear_work.setEnabled(not busy)
        self.add.setEnabled(not busy);self.engine_btn.setEnabled(not busy)
        engine=self.window.print_panel.exe.text().strip()
        self.engine.setText('인쇄 엔진: '+(engine if Path(engine).is_file() else 'Windows 기본 PDF 앱 (출력 확인 후 마무리 필요)'))
        session=self.window.session
        self.confirm.setVisible(bool(session and session.data.get('fallback_pending')));self.confirm.setEnabled(not busy)
        self.finish_empty.setVisible(bool(session and session.active and not items));self.finish_empty.setEnabled(not busy and bool(session and session.data['labels']=='sent'))
    def lock(self,busy):self.refresh()
    def choose_engine(self):self.window.print_panel.choose();self.refresh()
    def choose(self):
        paths,_=QFileDialog.getOpenFileNames(self,'명세서 PDF 추가','','PDF 파일 (*.pdf *.PDF)');self.add_paths(paths)
    def dragEnterEvent(self,e):
        if not self.window.busy and e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.window.busy:self.add_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]);e.acceptProposedAction()
    def add_paths(self,paths):
        if self.window.busy:return
        files=[]
        for raw in paths:
            p=Path(raw)
            if p.is_dir():files.extend(sorted(p.glob('*.pdf')))
            elif p.is_file() and p.suffix.lower()=='.pdf':files.append(p)
        if not files:return
        try:
            s=self.window.session
            if not s or not s.active:
                if self.window.files:
                    QMessageBox.information(self,'입력 목록 확인','PDF 통합 처리의 대기 파일을 먼저 처리하거나 비워 주세요.');return
                root=Path(self.window.output_root or manifest_work_root());root.mkdir(parents=True,exist_ok=True)
                folder=root/('쿠팡_명세서_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'));folder.mkdir()
                s=PrintSession.create({'folder':str(folder),'records':[],'counts':{'라벨':0,'명세서':0},'excel':False})
                self.window.session=s
            dest=s.folder/'명세서';dest.mkdir(exist_ok=True)
            existing=set(s.data['sources']);added=0
            for p in files:
                source=str(p.resolve())
                if source in existing:continue
                target=unique(dest,p.name);shutil.copy2(p,target)
                s.data['items'].append({'relative':'명세서/'+target.name,'kind':'명세서','state':'pending','warning':''})
                s.data['sources'].append(source);existing.add(source);added+=1
            s.save();self.window.remember_session();self.status.setText(f'명세서 {added}개 추가 · 원래 파일은 그대로 유지됩니다.');self.refresh()
        except Exception as exc:QMessageBox.warning(self,'파일 추가 오류',str(exc))
    def start(self,do_print):
        if self.window.busy or not self.items():return
        s=self.window.session;items=[i for i in self.items() if i['state']!='sent']
        if not items:return
        if do_print and any(i['state']=='uncertain' for i in items):
            if QMessageBox.question(self,'중복 출력 확인','실제 출력물과 프린터 대기열을 확인하셨나요? 미확정 명세서를 다시 전송합니다.',QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes:return
        if do_print:
            for i in items:i['state']='sending'
            s.data.pop('fallback_pending',None);s.save()
        self.window.lock(True)
        self.worker=ManifestWorker([str(s.path(i)) for i in items],s.folder,self.window.print_panel.exe.text().strip(),self.window.print_panel.printer_name(),do_print)
        self.worker.status.connect(self.status.setText);self.worker.finished.connect(self.finished);self.worker.start()
    def finished(self):
        s=self.window.session;result=self.worker.result or {};printed=self.worker.do_print
        if printed:
            for i in self.items():
                if i['state']!='sending':continue
                path=str(s.path(i))
                i['state']='error' if path in result.get('failed',[]) else ('uncertain' if self.worker.error else result.get('delivery','uncertain'))
            if result.get('delivery')=='uncertain' and not self.worker.error:s.data['fallback_pending']=result['ok']
        s.data['last_manifest']=result;s.save();self.window.lock(False)
        if self.worker.error:
            self.status.setText('출력 확인 필요 · 목록과 임시파일 유지 · 실행로그를 확인해 주세요.')
            QMessageBox.warning(self,'명세서 처리 오류',self.worker.error+'\n인쇄를 요청했다면 재시도 전에 프린터 대기열을 확인해 주세요.')
        else:
            self.status.setText(f"PDF {len(result.get('ok',[]))}개 처리 · 실패 {len(result.get('failed',[]))}개\n"+('인쇄 요청을 전달했습니다.' if printed else '통합 PDF 저장 완료 · 아직 출력 전이므로 목록과 임시파일을 유지합니다.'))
            if printed:self.window.finish_session()
        self.refresh()
    def confirm_fallback(self):
        s=self.window.session
        if self.window.busy or not s:return
        confirmed=s.data.pop('fallback_pending',[])
        for i in self.items():
            if str(s.path(i)) in confirmed:i['state']='sent'
        s.save();self.window.finish_session();self.refresh()

    def finish_without_manifest(self):
        s=self.window.session
        if self.window.busy or not s or self.items() or s.data['labels']!='sent':return
        s.data['finish_without_manifest']=True;s.save();self.window.finish_session();self.refresh()
