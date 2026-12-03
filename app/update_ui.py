import os
from pathlib import Path
from PySide6.QtCore import QThread, Signal, QTimer
from PySide6.QtWidgets import QMessageBox, QApplication
from update_core import VERSION, check, stage, atomic_json, read_json

class UpdateWorker(QThread):
    progress=Signal(int)
    def __init__(self,root,data=None):
        super().__init__();self.root=root;self.data=data;self.result=None;self.error=None
    def run(self):
        try:self.result=stage(self.data,self.root,self.progress.emit) if self.data else check()
        except Exception as e:self.error=str(e)

class UpdateController:
    def __init__(self,window,button,status):
        self.window=window;self.button=button;self.status=status;self.worker=None;self.available=None;self.installing=False
        self.root=Path(os.environ.get('COUPANG_INSTALL_ROOT',Path(__file__).resolve().parent.parent))
        button.clicked.connect(self.clicked)
        QTimer.singleShot(2000,lambda:self.lookup(False))
    def running(self):return self.worker is not None and self.worker.isRunning()
    def clicked(self):
        if self.available:self.install()
        else:self.lookup(True)
    def lookup(self,manual):
        if self.running() or self.window.busy:return
        self.button.setEnabled(False);self.status.setText('새 버전 확인 중…')
        self.worker=UpdateWorker(self.root)
        self.worker.finished.connect(lambda:self.checked(manual));self.worker.start()
    def checked(self,manual):
        error=self.worker.error;self.available=self.worker.result
        self.button.setEnabled(not self.window.busy)
        if error:
            self.status.setText('업데이트 확인 불가 · 다시 확인 가능')
            if manual:QMessageBox.information(self.window,'업데이트 확인','인터넷 연결 또는 배포 서버를 확인해 주세요. 기존 기능은 계속 사용할 수 있습니다.\n\n'+error)
        elif self.available:
            self.button.setText('새 버전 업데이트');self.status.setText('새 버전 v'+self.available['version']+' 사용 가능')
            if manual:self.install()
        else:
            self.status.setText('최신 버전입니다 · v'+VERSION)
            if manual:QMessageBox.information(self.window,'업데이트 확인','현재 최신 버전(v'+VERSION+')을 사용 중입니다.')
    def install(self):
        if self.running() or self.window.busy or not self.available:return
        if self.window.files or self.window.has_pending_session():
            QMessageBox.information(self.window,'처리할 PDF가 있습니다','현재 작업을 마치거나 업로드 내역을 비운 다음 업데이트해 주세요.\nPDF 통합 처리의 전체 비우기를 누르면 원본과 추출 결과를 보관한 채 작업을 마칠 수 있습니다.');return
        data=self.available
        if QMessageBox.question(self.window,'프로그램 업데이트',f'v{VERSION} → v{data["version"]}\n\n'+str(data.get('notes',''))[:2500]+'\n\n업데이트 후 프로그램이 다시 실행됩니다. 진행할까요?',QMessageBox.Yes|QMessageBox.No)!=QMessageBox.Yes:return
        self.installing=True;self.window.lock(True);self.button.setEnabled(False)
        self.window.run_btn.setText('업데이트를 적용하고 있습니다…');self.status.setText('업데이트 다운로드 중…')
        self.window.progress.setRange(0,100);self.window.progress.setValue(0)
        self.worker=UpdateWorker(self.root,data)
        self.worker.progress.connect(self.window.progress.setValue)
        self.worker.finished.connect(self.installed);self.worker.start()
    def installed(self):
        self.installing=False
        if self.worker.error:
            self.window.lock(False);self.button.setEnabled(True);self.status.setText('업데이트 실패 · 기존 버전 유지')
            QMessageBox.warning(self.window,'업데이트 실패',self.worker.error+'\n\n기존 프로그램과 작업 결과는 유지됩니다.');return
        try:
            s=read_json(self.root/'update-state.json',{});s['pending']=self.worker.result
            atomic_json(self.root/'update-state.json',s)
        except Exception as e:
            self.window.lock(False);self.button.setEnabled(True)
            QMessageBox.warning(self.window,'업데이트 적용 실패',str(e));return
        self.status.setText('업데이트 완료 · 다시 실행합니다…')
        QApplication.instance().exit(75)
