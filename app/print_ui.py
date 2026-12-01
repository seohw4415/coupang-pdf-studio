from pathlib import Path
from PySide6.QtCore import QThread,Signal,QSettings
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from PySide6.QtPrintSupport import QPrinterInfo
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QCheckBox,QLineEdit,QFileDialog,QTableWidget,QTableWidgetItem,QHeaderView,QMessageBox
from print_core import find_sumatra,name_key,print_batch

class PrintWorker(QThread):
    status=Signal(str)
    def __init__(self,items,folder,exe,printer,cleanup):
        super().__init__();self.args=(items,folder,exe,printer,cleanup);self.result=None;self.error=None
    def run(self):
        try:self.result=print_batch(*self.args,progress=self.status.emit)
        except Exception as exc:self.error=str(exc)

class PrintPanel(QWidget):
    def __init__(self,window):
        super().__init__();self.window=window;self.items=[];self.folder=None;self.worker=None;self.sent=False
        self.settings=QSettings('JardinTools','CoupangPDFStudio')
        layout=QVBoxLayout(self);layout.setContentsMargins(25,25,25,24);layout.setSpacing(14)
        title=QLabel('2×2 자동 출력');title.setObjectName('title');layout.addWidget(title)
        intro=QLabel('PDF 통합 처리에서 추출한 파일을 이름순으로 출력합니다.\nA4 한 장에 4페이지 · 왼쪽 위 → 오른쪽 위 → 왼쪽 아래 → 오른쪽 아래');intro.setWordWrap(True);layout.addWidget(intro)
        self.auto=QCheckBox('추출이 끝나면 자동 출력');self.auto.setChecked(self.settings.value('print/auto',True,type=bool));layout.addWidget(self.auto)
        self.manifests=QCheckBox('명세서도 2×2로 출력 (기본: 라벨만 출력)');self.manifests.setChecked(self.settings.value('print/manifests',False,type=bool));layout.addWidget(self.manifests)
        self.cleanup=QCheckBox('인쇄 전송 성공 후 해당 원본 PDF를 휴지통으로 이동');self.cleanup.setChecked(self.settings.value('print/cleanup',False,type=bool));layout.addWidget(self.cleanup)
        note=QLabel('실제 종이 출력 완료는 확인할 수 없습니다. 실패·내용 변경·확인 필요 원본은 보존합니다.\n추출된 PDF와 납품정보 엑셀은 결과 폴더에 남습니다.');note.setWordWrap(True);note.setObjectName('muted');layout.addWidget(note)
        row=QHBoxLayout();row.addWidget(QLabel('출력 도구'));self.exe=QLineEdit(self.settings.value('print/sumatra','') or find_sumatra());self.exe.setPlaceholderText('SumatraPDF.exe 위치');row.addWidget(self.exe,1);self.browse=QPushButton('찾기');self.browse.clicked.connect(self.choose);row.addWidget(self.browse);layout.addLayout(row)
        self.printer=QLabel();layout.addWidget(self.printer)
        tip=QLabel('프린터 설정: A4 · 세로 · 한 면에 1페이지로 설정하세요.\n이미 4칸으로 배치하므로 프린터의 4-in-1 기능은 끄세요.');tip.setWordWrap(True);tip.setObjectName('sub');layout.addWidget(tip)
        self.table=QTableWidget(0,2);self.table.setHorizontalHeaderLabels(['순서','추출 파일명']);self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.verticalHeader().hide();self.table.setEditTriggers(QTableWidget.NoEditTriggers);layout.addWidget(self.table,1)
        self.status=QLabel('PDF 통합 처리에서 파일을 추출하면 여기에 표시됩니다.');self.status.setWordWrap(True);layout.addWidget(self.status)
        self.run=QPushButton('이름순으로 2×2 출력');self.run.setObjectName('primary');self.run.clicked.connect(self.start);layout.addWidget(self.run)
        for key,widget in [('auto',self.auto),('manifests',self.manifests),('cleanup',self.cleanup)]:
            widget.toggled.connect(lambda value,k=key:self.settings.setValue('print/'+k,value))
        self.auto.toggled.connect(lambda _:window.sync_run_label())
        self.manifests.toggled.connect(self.refresh)
        self.exe.editingFinished.connect(lambda:self.settings.setValue('print/sumatra',self.exe.text().strip()))
        self.refresh()
    def choose(self):
        path,_=QFileDialog.getOpenFileName(self,'SumatraPDF 선택','','실행 파일 (*.exe)')
        if path:self.exe.setText(path);self.settings.setValue('print/sumatra',path)
    def printer_name(self):return QPrinterInfo.defaultPrinterName()
    def validate(self):
        if not Path(self.exe.text().strip()).is_file():raise ValueError('SumatraPDF.exe를 찾을 수 없습니다. 2×2 자동 출력 메뉴에서 위치를 선택해 주세요.')
        if not self.printer_name():raise ValueError('Windows 기본 프린터를 먼저 설정해 주세요.')
    def selected(self):return sorted([i for i in self.items if self.manifests.isChecked() or i['kind']=='라벨'],key=lambda i:name_key(i['path']))
    def accept_result(self,result):
        self.folder=result['folder'];self.items=[];self.sent=False;self.run.setText('이름순으로 2×2 출력')
        for record in result['records']:
            if record.get('output') and record['status']=='완료':
                self.items.append({'path':str(Path(self.folder)/record['output']),'kind':record['output'].split('/')[0],'source':record.get('source'),'sha256':record.get('sha256')})
        self.refresh();self.status.setText('추출 완료 · 출력 대상을 확인해 주세요. 확인 필요·실패 파일은 자동 출력에서 제외됩니다.')
    def refresh(self,*_):
        selected=self.selected();self.table.setRowCount(len(selected))
        for n,item in enumerate(selected):
            self.table.setItem(n,0,QTableWidgetItem(str(n+1)));self.table.setItem(n,1,QTableWidgetItem(Path(item['path']).name))
        self.printer.setText('Windows 기본 프린터: '+(self.printer_name() or '설정되지 않음'))
        self.run.setEnabled(bool(selected) and not self.window.busy and not self.sent)
    def lock(self,busy):
        for widget in (self.auto,self.manifests,self.cleanup,self.exe,self.browse):widget.setEnabled(not busy)
        self.refresh()
    def start(self):
        if self.window.busy or self.sent or not self.selected():return
        if self.run.text()=='대기열 확인 후 다시 출력':
            if QMessageBox.question(self,'중복 출력 확인','프린터 대기열과 실제 출력물을 확인하셨나요? 이번 작업 전체를 다시 전송합니다.',QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes:return
        try:self.validate()
        except Exception as exc:QMessageBox.warning(self,'출력 설정 확인',str(exc));return
        self.window.lock(True);self.status.setText('출력을 준비하고 있습니다…')
        self.worker=PrintWorker(self.selected(),self.folder,self.exe.text().strip(),self.printer_name(),self.cleanup.isChecked())
        self.worker.status.connect(self.status.setText);self.worker.finished.connect(self.finished);self.worker.start()
    def finished(self):
        self.window.lock(False)
        if self.worker.error:
            self.status.setText('출력 확인 필요 · 원본은 보존했습니다.')
            QMessageBox.warning(self,'출력 확인 필요',self.worker.error)
            # Require explicit user action for retry, never automatic resend.
            self.run.setText('대기열 확인 후 다시 출력')
        else:
            self.sent=True;report=self.worker.result
            recycled=sum(x['status']=='휴지통 이동' for x in report['cleanup'])
            kept=len(report['cleanup'])-recycled
            self.status.setText(f"인쇄 전송 완료 · PDF {len(report['order'])}개 / A4 {report['sheets']}장\n원본 휴지통 이동 {recycled}개 · 보존 {kept}개. 실제 출력물은 프린터에서 확인해 주세요.")
            self.run.setText('인쇄 전송 완료');self.refresh()
