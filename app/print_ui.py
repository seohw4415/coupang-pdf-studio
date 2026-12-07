from pathlib import Path
from PySide6.QtCore import QThread,Signal,QSettings,Qt
from PySide6.QtPrintSupport import QPrinterInfo
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QCheckBox,QLineEdit,QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox
from print_core import find_sumatra,name_key,print_batch,count_2x2_sheets

class PrintWorker(QThread):
    status=Signal(str)
    def __init__(self,items,folder,exe,printer,spool=None):
        super().__init__();self.args=(items,folder,exe,printer);self.spool=spool;self.result=None;self.error=None
    def run(self):
        try:self.result=print_batch(*self.args,progress=self.status.emit,spool_path=self.spool)
        except Exception as exc:self.error=str(exc)

class PrintPanel(QWidget):
    def __init__(self,window):
        super().__init__();self.window=window;self.items=[];self.folder=None;self.worker=None;self.sent=False;self.setAcceptDrops(True)
        self.settings=QSettings('JardinTools','CoupangPDFStudio')
        layout=QVBoxLayout(self);layout.setContentsMargins(25,25,25,24);layout.setSpacing(14)
        title=QLabel('2×2 자동 출력');title.setObjectName('title');layout.addWidget(title)
        intro=QLabel('추출한 라벨 또는 여기에 직접 추가한 PDF를 이름순으로 출력합니다.\nA4 한 장에 4페이지 · 왼쪽 위 → 오른쪽 위 → 왼쪽 아래 → 오른쪽 아래');intro.setWordWrap(True);layout.addWidget(intro)
        self.auto=QCheckBox('추출이 끝나면 자동 출력');self.auto.setChecked(self.settings.value('print/auto',True,type=bool));layout.addWidget(self.auto)
        note=QLabel('라벨 출력 후 목록과 임시파일을 유지합니다. 명세서 출력 완료 또는 업로드 내역 비우기로 정리합니다.\n원래 폴더의 PDF와 추출 결과 PDF·엑셀은 그대로 보관합니다.');note.setWordWrap(True);note.setObjectName('muted');layout.addWidget(note)
        row=QHBoxLayout();row.addWidget(QLabel('출력 도구'));self.exe=QLineEdit(self.settings.value('print/sumatra','') or find_sumatra());self.exe.setPlaceholderText('SumatraPDF.exe 위치');self.exe.setAcceptDrops(False);row.addWidget(self.exe,1);self.browse=QPushButton('찾기');self.browse.clicked.connect(self.choose);row.addWidget(self.browse);layout.addLayout(row)
        self.sheet_total=QLabel();self.sheet_total.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        self.sheet_total.setStyleSheet('QLabel { background: #fff0e9; color: #a83b1c; border: 1px solid #efd5c9; border-radius: 9px; padding: 10px 16px; font-size: 16px; font-weight: 600; }')
        self.sheet_total.setWordWrap(True);layout.addWidget(self.sheet_total)
        self.printer=QLabel();layout.addWidget(self.printer)
        tip=QLabel('프린터 설정: A4 · 세로 · 한 면에 1페이지로 설정하세요.\n이미 4칸으로 배치하므로 프린터의 4-in-1 기능은 끄세요.');tip.setWordWrap(True);tip.setObjectName('sub');layout.addWidget(tip)
        self.table=QTableWidget(0,2);self.table.setHorizontalHeaderLabels(['순서','출력 파일명']);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.verticalHeader().hide();self.table.setEditTriggers(QTableWidget.NoEditTriggers);layout.addWidget(self.table,1)
        actions=QHBoxLayout();self.add=QPushButton('PDF 추가 · 파일을 여기에 끌어다 놓으세요');self.add.clicked.connect(self.choose_pdfs);actions.addWidget(self.add)
        self.clear_work=QPushButton('업로드 내역 비우기 · 작업 마무리');self.clear_work.clicked.connect(window.clear);actions.addWidget(self.clear_work);layout.addLayout(actions)
        self.status=QLabel('PDF를 끌어다 놓거나 PDF 추가 버튼을 누르세요. 목록 확인 후 출력 버튼을 눌러 주세요.');self.status.setWordWrap(True);layout.addWidget(self.status)
        self.run=QPushButton('이름순으로 2×2 출력');self.run.setObjectName('primary');self.run.clicked.connect(self.start);layout.addWidget(self.run)
        for key,widget in [('auto',self.auto)]:
            widget.toggled.connect(lambda value,k=key:self.settings.setValue('print/'+k,value))
        self.auto.toggled.connect(lambda _:window.sync_run_label())
        self.exe.editingFinished.connect(lambda:self.settings.setValue('print/sumatra',self.exe.text().strip()))
        self.refresh()
    def choose_pdfs(self):
        paths,_=QFileDialog.getOpenFileNames(self,'2×2 출력 PDF 추가','','PDF 파일 (*.pdf *.PDF)');self.add_paths(paths)
    def dragEnterEvent(self,e):
        if not self.window.busy and e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.window.busy:
            self.add_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]);e.acceptProposedAction()
    def add_paths(self,paths):
        if self.window.busy or not paths:return
        if not self.window.has_pending_session() and self.window.files:
            QMessageBox.information(self,'입력 목록 확인','PDF 통합 처리의 대기 파일을 먼저 처리하거나 전체 비우기를 눌러 주세요.');return
        from direct_print import add_pdfs
        try:session,added,rejected=add_pdfs(paths,self.window.session)
        except Exception as exc:QMessageBox.warning(self,'PDF 추가 확인',str(exc));return
        if added:
            self.window.session=session;self.window.remember_session()
            self.accept_result(session.data['result']);self.window.manifest_panel.refresh()
            self.window.refresh()
        self.status.setText(f'PDF {len(added)}개 추가 · 목록 확인 후 이름순으로 2×2 출력을 눌러 주세요.' if added else '추가된 PDF가 없습니다. 중복 파일 또는 파일 상태를 확인해 주세요.')
        if rejected:QMessageBox.warning(self,'추가하지 못한 파일','\n'.join(rejected))
    def choose(self):
        path,_=QFileDialog.getOpenFileName(self,'SumatraPDF 선택','','실행 파일 (*.exe)')
        if path:self.exe.setText(path);self.settings.setValue('print/sumatra',path)
    def printer_name(self):return QPrinterInfo.defaultPrinterName()
    def validate(self):
        if not Path(self.exe.text().strip()).is_file():raise ValueError('SumatraPDF.exe를 찾을 수 없습니다. 2×2 자동 출력 메뉴에서 위치를 선택해 주세요.')
        if not self.printer_name():raise ValueError('Windows 기본 프린터를 먼저 설정해 주세요.')
    def selected(self):return sorted([i for i in self.items if i['kind']=='라벨'],key=lambda i:name_key(i['path']))
    def accept_result(self,result):
        self.folder=result['folder'];self.items=[];self.sent=False;self.run.setText('이름순으로 2×2 출력')
        for record in result['records']:
            if record.get('output','').startswith('라벨/') and record['status']=='완료':
                self.items.append({'path':str(Path(self.folder)/record['output']),'kind':record['output'].split('/')[0]})
        self.refresh();self.status.setText('추출 완료 · 출력 대상을 확인해 주세요. 확인 필요·실패 파일은 자동 출력에서 제외됩니다.')
    def refresh(self,*_):
        selected=self.selected();self.table.setRowCount(len(selected))
        for n,item in enumerate(selected):
            self.table.setItem(n,0,QTableWidgetItem(str(n+1)));self.table.setItem(n,1,QTableWidgetItem(Path(item['path']).name))
        try:
            sheets=count_2x2_sheets([i['path'] for i in selected])
            self.sheet_total.setText(f'최종 출력 라벨 총합 : {sheets:,}장')
            self.sheet_total.setToolTip('A4 용지 기준 · 파일마다 4페이지당 1장, 남는 페이지는 1장으로 계산합니다.\n추출 라벨과 이 메뉴에 직접 추가한 PDF를 포함합니다.')
        except Exception:
            self.sheet_total.setText('최종 출력 라벨 총합 : 확인 필요')
            self.sheet_total.setToolTip('읽을 수 없는 PDF가 있어 전체 장수를 계산하지 못했습니다. 출력 대상 파일을 확인해 주세요.')
        self.printer.setText('Windows 기본 프린터: '+(self.printer_name() or '설정되지 않음'))
        self.add.setEnabled(not self.window.busy)
        self.clear_work.setEnabled(not self.window.busy)
        self.run.setEnabled(bool(selected) and not self.window.busy and not self.sent)
    def lock(self,busy):
        for widget in (self.auto,self.exe,self.browse):widget.setEnabled(not busy)
        self.refresh()
    def start(self):
        if self.window.busy or self.sent or not self.selected():return
        if self.run.text()=='대기열 확인 후 다시 출력':
            if QMessageBox.question(self,'중복 출력 확인','프린터 대기열과 실제 출력물을 확인하셨나요? 이번 작업 전체를 다시 전송합니다.',QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes:return
        try:self.validate()
        except Exception as exc:QMessageBox.warning(self,'출력 설정 확인',str(exc));return
        session=self.window.session
        if session:
            session.data['labels']='sending';session.save()
        self.window.lock(True);self.status.setText('출력을 준비하고 있습니다…')
        self.worker=PrintWorker(self.selected(),self.folder,self.exe.text().strip(),self.printer_name(),session.spool if session else None)
        self.worker.status.connect(self.status.setText);self.worker.finished.connect(self.finished);self.worker.start()
    def finished(self):
        self.window.lock(False)
        if self.worker.error:
            if self.window.session:
                self.window.session.data['labels']='uncertain';self.window.session.save()
            self.status.setText('출력 확인 필요 · 목록과 임시파일을 유지합니다.')
            QMessageBox.warning(self,'출력 확인 필요',self.worker.error)
            # Require explicit user action for retry, never automatic resend.
            self.run.setText('대기열 확인 후 다시 출력')
        else:
            self.sent=True;report=self.worker.result
            if self.window.session:
                self.window.session.data['labels']='sent';self.window.session.save()
            self.status.setText(f"인쇄 전송 완료 · PDF {len(report['order'])}개 / A4 {report['sheets']}장\n목록 유지 · 마지막에 명세서 자동 출력을 진행해 주세요.")
            self.run.setText('인쇄 전송 완료');self.refresh();self.window.finish_session()
