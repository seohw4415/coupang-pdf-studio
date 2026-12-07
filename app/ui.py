from pathlib import Path
import os, datetime
from PySide6.QtCore import Qt, Signal, QThread, QUrl, QSize
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QPolygonF, QDesktopServices, QFont, QIcon
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import (QMainWindow,QWidget,QFrame,QLabel,QVBoxLayout,QHBoxLayout,QPushButton,
    QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QFileDialog,QMessageBox,QProgressBar,QApplication,QStackedWidget)
from processor import classify, process, desktop
from update_core import VERSION
from update_ui import UpdateController

STYLE='''
QMainWindow {background:#F8EAE5;} QWidget {color:#443B39;font-size:13px;}
QFrame#shell {background:#FCF8F5;border:1px solid #FFFFFF;border-radius:22px;}
QFrame#sidebar {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #EF805E,stop:1 #BF421F);border-radius:18px;}
QLabel#brand {color:white;font-size:23px;font-weight:800;}
QLabel#sideSmall {color:#FFE0D4;font-size:10px;}
QPushButton#nav {background:transparent;color:#FFE5DA;border:0;border-radius:11px;padding:15px 4px;font-size:12px;}
QPushButton#nav:checked {background:#FFFFFF;color:#C94E2D;font-weight:700;}
QLabel#eyebrow {color:#C56B52;font-size:10px;font-weight:700;}
QLabel#title {font-size:25px;font-weight:700;color:#3B3330;}
QLabel#muted {color:#9A8E87;font-size:12px;}
QLabel#sub {color:#8A7A72;font-size:12px;}
QLabel#badge {background:#F2E6DF;color:#A1654D;border-radius:12px;padding:6px 10px;font-size:10px;}
QFrame#card {background:white;border:1px solid #F0E6DF;border-radius:14px;}
QFrame#right {background:white;border:1px solid #F1E7E1;border-radius:17px;}
QLabel#metric {font-size:28px;font-weight:700;color:#4B3B34;}
QLabel#section {font-size:16px;font-weight:700;color:#493B34;}
QLabel#detailTitle {font-size:13px;font-weight:700;}
QPushButton {background:#F4EDE7;border:1px solid #EDE1D8;border-radius:9px;padding:9px 15px;color:#806957;}
QPushButton:hover {background:#EDE1D8;}
QPushButton:disabled {color:#B8AEA8;background:#F1ECE7;border-color:#ECE6E0;}
QPushButton#primary {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #EF805E,stop:1 #D55631);color:white;border:0;font-weight:700;padding:13px 18px;}
QPushButton#primary:hover {background:#D95F3A;}
QPushButton#primary:disabled {background:#E9C8BA;color:#FFF9F5;}
QPushButton#small {background:white;color:#A18A7E;border:0;padding:6px 10px;font-size:11px;}
QPushButton#small:hover {background:#F7EEE8;}
QTableWidget {background:white;border:0;gridline-color:#F1EBE6;selection-background-color:#FCE6DA;selection-color:#7B4530;alternate-background-color:#FCF9F7;outline:0;}
QTableWidget::item {padding:8px;border-bottom:1px solid #F4EFEB;}
QHeaderView::section {background:#FAF6F2;color:#9F8B7C;border:0;padding:11px 8px;font-size:11px;font-weight:500;}
QProgressBar {border:0;background:#F4E9E0;border-radius:3px;height:6px;max-height:6px;}
QProgressBar::chunk {background:#E6764E;border-radius:3px;}
QScrollBar:vertical {background:#FBF7F3;width:7px;margin:0;}
QScrollBar::handle:vertical {background:#DCCBC0;border-radius:3px;min-height:30px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
'''

def label(text,name=None,wrap=False):
    w=QLabel(text)
    if name:w.setObjectName(name)
    w.setWordWrap(wrap)
    return w

def button(text,fn,name=None):
    w=QPushButton(text)
    if name:w.setObjectName(name)
    w.setCursor(Qt.PointingHandCursor);w.clicked.connect(fn)
    return w

class Parcel(QWidget):
    def __init__(self):
        super().__init__();self.setMinimumHeight(130);self.setMaximumHeight(155)
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width()/2,self.height()/2+7);p.setPen(Qt.NoPen)
        p.setBrush(QColor('#F5ECE0'));p.drawRoundedRect(-110,-49,220,108,12,12)
        p.setBrush(QColor('#E8D8BF'));p.drawEllipse(-62,38,129,15)
        def poly(coords,color):
            p.setBrush(QColor(color));p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in coords]))
        poly([(-51,-25),(0,-47),(53,-25),(2,-2)],'#D5B58A')
        poly([(-51,-25),(2,-2),(2,46),(-51,22)],'#C79D69')
        poly([(2,-2),(53,-25),(53,22),(2,46)],'#B68B59')
        poly([(-14,-41),(-2,-46),(49,-23),(38,-18)],'#E7CFA6')
        poly([(38,-18),(49,-23),(49,-3),(38,2)],'#DDC195')
        poly([(-40,-8),(-12,4),(-12,22),(-40,10)],'#F9F4E9')
        p.setPen(QPen(QColor('#796652'),1.5))
        for x in range(-35,-17,3):p.drawLine(x,0+(x+35)*.43,x,8+(x+35)*.43)

class DropZone(QFrame):
    dropped=Signal(list);choose=Signal()
    def __init__(self):
        super().__init__();self.setAcceptDrops(True);self.enabled=True
        self.setMinimumHeight(137);self.setMaximumHeight(155)
        l=QVBoxLayout(self);l.setContentsMargins(20,15,20,15);l.setSpacing(5)
        title=label('＋  원본 PDF를 여기에 놓으세요');title.setStyleSheet('font-size:17px;font-weight:700;color:#9F614B;');title.setAlignment(Qt.AlignCenter);l.addWidget(title)
        sub=label('라벨과 명세서를 함께 넣어도 자동으로 분류합니다.','sub');sub.setAlignment(Qt.AlignCenter);l.addWidget(sub)
        row=QHBoxLayout();row.addStretch();self.pick=button('PDF 파일 선택',self.choose.emit);row.addWidget(self.pick);row.addStretch();l.addLayout(row)
        self.decorate(False)
    def decorate(self,active):
        self.setStyleSheet('DropZone {background:'+('#FBE5D9' if active else '#FFF9F5')+';border:2px dashed '+('#E57A54' if active else '#E8CFC0')+';border-radius:14px;}')
    def dragEnterEvent(self,e):
        if self.enabled and e.mimeData().hasUrls():e.acceptProposedAction();self.decorate(True)
    def dragLeaveEvent(self,e):self.decorate(False)
    def dropEvent(self,e):
        self.decorate(False)
        if self.enabled:
            self.dropped.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]);e.acceptProposedAction()

class Worker(QThread):
    update=Signal(int,int,dict);done=Signal(dict);failed=Signal(str)
    def __init__(self,files,root=None):super().__init__();self.files=files;self.root=root
    def run(self):
        try:self.done.emit(process(self.files,self.root,lambda n,t,r:self.update.emit(n,t,r)))
        except Exception as e:self.failed.emit(str(e))

class Window(QMainWindow):
    def __init__(self,output_root=None):
        super().__init__();self.output_root=output_root;self.files=[];self.busy=False;self.results_mode=False;self.last_folder=None;self.worker=None;self.pending_print=False;self.session=None
        self.setWindowTitle('쿠팡 PDF 통합 도우미');self.resize(1250,830);self.setMinimumSize(1080,730);self.setStyleSheet(STYLE);self.setAcceptDrops(True)
        outer=QWidget();self.setCentralWidget(outer);ol=QVBoxLayout(outer);ol.setContentsMargins(24,24,24,24)
        shell=QFrame();shell.setObjectName('shell');ol.addWidget(shell)
        body=QHBoxLayout(shell);body.setContentsMargins(0,0,0,0);body.setSpacing(0)
        side=QFrame();side.setObjectName('sidebar');side.setFixedWidth(87);sl=QVBoxLayout(side);sl.setContentsMargins(10,27,10,20);sl.setSpacing(18)
        logo=label('C','brand');logo.setAlignment(Qt.AlignCenter);sl.addWidget(logo)
        tiny=label('PDF STUDIO','sideSmall');tiny.setAlignment(Qt.AlignCenter);sl.addWidget(tiny);sl.addSpacing(20)
        self.pdf_nav=button('PDF\n통합 처리',lambda:self.show_page(0),'nav');self.pdf_nav.setCheckable(True);self.pdf_nav.setChecked(True);sl.addWidget(self.pdf_nav)
        self.print_nav=button('2×2\n자동 출력',lambda:self.show_page(1),'nav');self.print_nav.setCheckable(True);sl.addWidget(self.print_nav)
        self.manifest_nav=button('명세서\n자동 출력',lambda:self.show_page(2),'nav');self.manifest_nav.setCheckable(True);sl.addWidget(self.manifest_nav)
        self.side_open=button('저장\n폴더',self.open_folder,'nav');sl.addWidget(self.side_open);sl.addStretch();sl.addWidget(button('사용\n안내',self.help,'nav'));sl.addWidget(label('  v'+VERSION,'sideSmall'));body.addWidget(side)
        center=QWidget();cl=QVBoxLayout(center);cl.setContentsMargins(25,25,25,24);cl.setSpacing(15);self.pages=QStackedWidget();self.pages.addWidget(center);body.addWidget(self.pages,1)
        head=QHBoxLayout();titles=QVBoxLayout();titles.setSpacing(3);titles.addWidget(label('JARDIN  /  DOCUMENT WORKSPACE','eyebrow'));titles.addWidget(label('쿠팡 PDF 통합 도우미','title'));head.addLayout(titles);head.addStretch();badge=label('●  내 PC에서 안전하게 처리','badge');head.addWidget(badge,0,Qt.AlignTop);cl.addLayout(head)
        cl.addWidget(label('파일은 간편하게, 납품 준비는 한 번에.','sub'))
        stats=QHBoxLayout();stats.setSpacing(10);self.metric_labels=[]
        for title,desc in [('전체 파일','이번 작업 PDF'),('라벨','Truck · Label'),('명세서','booking · document')]:
            card=QFrame();card.setObjectName('card');l=QVBoxLayout(card);l.setContentsMargins(16,12,16,12);l.setSpacing(2);l.addWidget(label(title,'muted'));num=label('0','metric');l.addWidget(num);l.addWidget(label(desc,'eyebrow'));self.metric_labels.append(num);stats.addWidget(card)
        cl.addLayout(stats)
        self.drop=DropZone();self.drop.dropped.connect(self.add_files);self.drop.choose.connect(self.choose);cl.addWidget(self.drop)
        tablehead=QHBoxLayout();self.table_title=label('처리할 파일','section');tablehead.addWidget(self.table_title);tablehead.addStretch();self.remove_btn=button('선택 제거',self.remove_selected,'small');tablehead.addWidget(self.remove_btn);self.clear_btn=button('전체 비우기',self.clear,'small');tablehead.addWidget(self.clear_btn);cl.addLayout(tablehead)
        self.table=QTableWidget(0,4);self.table.setHorizontalHeaderLabels(['구분','파일명','크기','상태']);self.table.verticalHeader().hide();self.table.setAlternatingRowColors(True);self.table.setShowGrid(False);self.table.setSelectionBehavior(QAbstractItemView.SelectRows);self.table.setEditTriggers(QAbstractItemView.NoEditTriggers);self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);self.table.setColumnWidth(0,70);self.table.setColumnWidth(2,73);self.table.setColumnWidth(3,88);self.table.verticalHeader().setDefaultSectionSize(43);self.table.setMinimumHeight(110);cl.addWidget(self.table,1)
        self.progress=QProgressBar();self.progress.setTextVisible(False);self.progress.setValue(0);cl.addWidget(self.progress)
        self.status=label('PDF를 추가하면 자동 분류됩니다.','sub',True);cl.addWidget(self.status)
        self.run_btn=button('추출하고 바탕화면에 저장  →',self.start,'primary');self.run_btn.setEnabled(False);cl.addWidget(self.run_btn)
        right=QFrame();self.right=right;right.setObjectName('right');right.setFixedWidth(264);rl=QVBoxLayout(right);rl.setContentsMargins(20,27,20,22);rl.setSpacing(13);body.addWidget(right)
        rl.addWidget(label('작업 안내','section'));rl.addWidget(label('오늘의 납품 서류 정리','sub'));rl.addWidget(Parcel())
        rl.addWidget(label('저장 위치','detailTitle'));rl.addWidget(label('바탕화면 · 작업별 새 폴더','sub'));self.location=label('쿠팡_PDF_날짜_시간','muted',True);self.location.setTextInteractionFlags(Qt.TextSelectableByMouse);rl.addWidget(self.location)
        line=QFrame();line.setFixedHeight(1);line.setStyleSheet('background:#F1E7DF;');rl.addWidget(line)
        for title,desc in [('01   라벨 폴더','센터명_TRUCK_001(라벨).pdf'),('02   명세서 폴더','센터명_TRUCK_001(명세서).pdf'),('03   납품정보 엑셀','센터 · P/T 수량 · 예약시간 · 주소')]:
            rl.addWidget(label(title,'detailTitle'));rl.addWidget(label(desc,'muted',True))
        rl.addStretch()
        note=label('라벨 출력 후에도 작업을 유지합니다.\n명세서 출력 완료 또는 전체 비우기로 정리합니다.','sub',True);rl.addWidget(note)
        self.open_btn=button('결과 폴더 열기',self.open_folder);self.open_btn.setEnabled(False);rl.addWidget(self.open_btn)
        rl.addWidget(label('원래 폴더의 PDF는 그대로 유지됩니다.\n명세서가 있을 때 엑셀이 생성됩니다.','muted',True))
        self.update_status=label('현재 버전 v'+VERSION,'muted',True);rl.addWidget(self.update_status)
        self.update_button=QPushButton('업데이트 확인');rl.addWidget(self.update_button)
        self.updater=UpdateController(self,self.update_button,self.update_status)
        from print_ui import PrintPanel
        self.print_panel=PrintPanel(self);self.pages.addWidget(self.print_panel);self.sync_run_label()
        from manifest_ui import ManifestPanel
        self.manifest_panel=ManifestPanel(self);self.pages.addWidget(self.manifest_panel);self.restore_session()
    def show_page(self,index):
        self.pages.setCurrentIndex(index);self.pdf_nav.setChecked(index==0);self.print_nav.setChecked(index==1);self.manifest_nav.setChecked(index==2);self.right.setVisible(index==0)
        if index==1:self.print_panel.refresh()
        if index==2:self.manifest_panel.refresh()
    def has_pending_session(self):return bool(self.session and self.session.active)
    def remember_session(self):
        self.last_folder=str(self.session.folder);self.open_btn.setEnabled(True);self.location.setText(self.session.folder.name)
        self.print_panel.settings.setValue('print/active_folder',self.last_folder)
    def restore_session(self):
        folder=self.print_panel.settings.value('print/active_folder','')
        if not folder:return
        try:
            from print_session import PrintSession
            session=PrintSession.load(folder)
            if not session.active:return
            self.session=session;self.files=[Path(p) for p in session.data['sources']];self.results_mode=True
            self.print_panel.accept_result(session.data['result'])
            self.print_panel.sent=session.data['labels']=='sent'
            if session.data['labels']=='uncertain':self.print_panel.run.setText('대기열 확인 후 다시 출력')
            elif self.print_panel.sent:self.print_panel.run.setText('인쇄 전송 완료')
            self.remember_session();self.print_panel.refresh();self.manifest_panel.refresh();self.run_btn.setEnabled(False)
            records=session.data['result']['records'];self.table.setRowCount(len(records))
            for n,r in enumerate(records):self.set_row(n,[r.get('output','').split('/')[0],Path(r.get('output',r.get('file',''))).name,'—',r['status']])
            self.table_title.setText('진행 중인 작업 결과')
            self.set_status('이전 출력 작업을 복원했습니다. 남은 명세서 또는 라벨 출력을 진행하세요.')
        except Exception as exc:self.set_status('이전 작업을 불러오지 못했습니다: '+str(exc))
    def finish_session(self):
        if not self.session:return
        try:finished=self.session.finish_if_ready()
        except Exception as exc:
            QMessageBox.warning(self,'작업 정리 확인',str(exc));return
        if not finished:
            if self.session.data['labels']=='sent' and hasattr(self,'manifest_panel'):
                self.print_panel.status.setText('라벨 전송 완료 · 명세서 출력까지 목록과 임시파일을 유지합니다.')
            return
        self.reset_worklist('모든 인쇄 전송 완료 · 작업 목록과 출력용 임시파일 정리 완료. 원본·추출 결과·명세서 통합 PDF는 보존됩니다.')
    def reset_worklist(self,message):
        self.files=[];self.results_mode=False;self.pending_print=False;self.table_title.setText('처리할 파일');self.refresh()
        self.print_panel.items=[];self.print_panel.sent=False;self.print_panel.run.setText('이름순으로 2×2 출력');self.print_panel.refresh();self.manifest_panel.refresh()
        self.print_panel.settings.remove('print/active_folder')
        self.set_status(message);self.print_panel.status.setText(message);self.manifest_panel.status.setText(message)
    def sync_run_label(self):
        if not self.busy:self.run_btn.setText('추출하고 자동 출력  →' if hasattr(self,'print_panel') and self.print_panel.auto.isChecked() else '추출하고 바탕화면에 저장  →')
    def set_status(self,text):self.status.setText(text)
    def dragEnterEvent(self,e):
        if not self.busy and e.mimeData().hasUrls():e.acceptProposedAction()
    def dropEvent(self,e):
        if not self.busy:
            paths=[u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
            if self.pages.currentIndex()==1:self.print_panel.add_paths(paths)
            elif self.pages.currentIndex()==2:self.manifest_panel.add_paths(paths)
            else:self.add_files(paths)
            e.acceptProposedAction()
    def choose(self):
        paths,_=QFileDialog.getOpenFileNames(self,'원본 PDF 추가','','PDF 파일 (*.pdf *.PDF)');self.add_files(paths)
    def kind(self,name):
        try:return classify(name)
        except ValueError:return '미분류'
    def add_files(self,paths):
        if self.busy:return
        if self.has_pending_session():
            QMessageBox.information(self,'진행 중인 출력 작업','현재 작업을 마치거나 전체 비우기를 누른 뒤 새 통합 처리를 시작해 주세요. 명세서 추가는 명세서 자동 출력 메뉴에서 가능합니다.');return
        accepted=[];rejected=[]
        for raw in paths:
            p=Path(raw)
            if p.is_file() and p.suffix.lower()=='.pdf':accepted.append(p.resolve())
            else:rejected.append(p.name)
        if accepted and self.results_mode:self.files=[];self.results_mode=False;self.table_title.setText('처리할 파일')
        existing={os.path.normcase(str(p)) for p in self.files}
        for p in accepted:
            key=os.path.normcase(str(p))
            if key not in existing:self.files.append(p);existing.add(key)
        if not self.results_mode:self.refresh()
        self.set_status('추가할 수 없는 파일: '+', '.join(rejected) if rejected else f'PDF {len(self.files)}개가 준비되었습니다. 추출 버튼을 눌러 주세요.')
    def refresh(self):
        self.table.setRowCount(len(self.files))
        kinds=[self.kind(p.name) for p in self.files]
        for n,p in enumerate(self.files):
            try:size=f'{p.stat().st_size/1024/1024:.1f} MB'
            except OSError:size='이동됨'
            self.set_row(n,[kinds[n],p.name,size,'대기' if kinds[n]!='미분류' else '이름 확인'])
        for w,n in zip(self.metric_labels,[len(self.files),kinds.count('라벨'),kinds.count('명세서')]):w.setText(str(n))
        self.run_btn.setEnabled(bool(self.files) and not self.busy and not self.has_pending_session());self.progress.setValue(0)
    def set_row(self,n,values,tip=''):
        for c,value in enumerate(values):
            item=QTableWidgetItem(str(value));item.setToolTip(tip or str(value))
            if c!=1:item.setTextAlignment(Qt.AlignCenter)
            if c==3:
                color='#35845C' if value=='완료' else '#C05A3D' if value in ['실패','확인 필요','이름 확인'] else '#9B8C80'
                item.setForeground(QColor(color))
            self.table.setItem(n,c,item)
    def clear(self):
        if self.busy:return
        if self.has_pending_session():
            try:self.session.close()
            except Exception as exc:
                QMessageBox.warning(self,'작업 정리 확인',str(exc));return
        self.reset_worklist('업로드 내역과 출력용 임시파일을 정리했습니다. 원본·추출 결과는 보관됩니다. 명세서는 나중에 다시 추가해 출력할 수 있습니다.')
    def remove_selected(self):
        if self.busy:return
        if self.results_mode:return
        for n in sorted({i.row() for i in self.table.selectedIndexes()},reverse=True):self.files.pop(n)
        self.refresh()
    def lock(self,value):
        self.busy=value;self.drop.enabled=not value
        self.update_button.setEnabled(not value and not self.updater.running())
        for w in [self.drop.pick,self.clear_btn,self.remove_btn]:w.setEnabled(not value)
        self.run_btn.setEnabled(not value and bool(self.files) and not self.has_pending_session());self.run_btn.setText('작업 중입니다…' if value else '추출하고 바탕화면에 저장  →')
        if hasattr(self,'print_panel'):self.print_panel.lock(value)
        if hasattr(self,'manifest_panel'):self.manifest_panel.lock(value)
        self.sync_run_label()
    def start(self):
        if self.busy or not self.files or self.has_pending_session():return
        if self.print_panel.auto.isChecked() and any(self.kind(p.name)=='라벨' for p in self.files):
            try:self.print_panel.validate()
            except Exception as exc:
                self.show_page(1);QMessageBox.warning(self,'출력 설정 확인',str(exc));return
        self.pending_print=False
        self.lock(True);self.progress.setMaximum(len(self.files));self.progress.setValue(0);self.set_status('PDF 이름 변경과 납품정보 추출을 시작합니다.')
        self.worker=Worker([(p,p.name) for p in self.files],self.output_root)
        self.worker.update.connect(self.on_progress);self.worker.done.connect(self.on_done);self.worker.failed.connect(self.on_failed);self.worker.finished.connect(self.on_finished);self.worker.start()
    def on_progress(self,n,total,record):
        self.progress.setValue(n);self.set_status(f'{n} / {total} 처리 · {record["file"]}')
        item=self.table.item(n-1,3)
        if item:item.setText(record['status']);item.setToolTip(record.get('message',''))
    def on_done(self,result):
        if result['folder']:
            from print_session import PrintSession
            self.session=PrintSession.create(result,self.files);self.remember_session()
        self.print_panel.accept_result(result);self.manifest_panel.refresh();self.pending_print=self.print_panel.auto.isChecked() and bool(self.print_panel.selected())
        records=result['records'];self.table.setRowCount(len(records))
        for n,r in enumerate(records):self.set_row(n,[self.kind(r['file']),r.get('output',r['file']).split('/')[-1],'—',r['status']],r.get('message') or r.get('output',''))
        self.results_mode=True;self.table_title.setText('이번 작업 결과')
        self.last_folder=result['folder'];self.open_btn.setEnabled(bool(self.last_folder))
        if self.last_folder:self.location.setText(Path(self.last_folder).name)
        failed=sum(r['status']=='실패' for r in records);warn=sum(r['status']=='확인 필요' for r in records)
        self.set_status(f'라벨 {result["counts"]["라벨"]}개 · 명세서 {result["counts"]["명세서"]}개 저장 / 실패 {failed}개 · 확인 필요 {warn}개'+('  |  명세서 출력 완료 또는 전체 비우기로 목록을 정리할 수 있습니다.' if self.last_folder else '  |  파일 내용을 확인해 주세요.'))
    def on_failed(self,message):
        self.set_status('저장하지 못했습니다: '+message);QMessageBox.warning(self,'처리 오류',message+'\n\n입력 목록은 유지됩니다. 원인을 확인한 뒤 다시 시도해 주세요.')
    def on_finished(self):
        self.lock(False)
        if self.pending_print:
            self.pending_print=False;self.show_page(1);self.print_panel.start()
    def open_folder(self):
        target=self.last_folder or str(self.output_root or desktop())
        if Path(target).exists():QDesktopServices.openUrl(QUrl.fromLocalFile(target))
    def help(self):
        QMessageBox.information(self,'사용 안내','1. 원본 PDF를 끌어다 놓거나 파일 선택을 누르세요.\n2. 추출 버튼을 누르면 바탕화면에 결과가 저장됩니다.\n3. 마지막에 명세서 자동 출력 메뉴에서 출력하세요.\n4. 모든 출력 전송이 끝나면 목록과 임시파일이 정리됩니다. 명세서를 나중에 출력하려면 전체 비우기를 누르세요.\n\nTruck / Label → 라벨\nbooking / document → 명세서 + 납품정보 엑셀\n두 종류 키워드가 섞이면 명세서를 우선합니다.\n\n원본 페이지·CPLB·RC 표시는 유지됩니다.\n2×2 자동 출력 메뉴에서 라벨을 이름순으로 출력할 수 있습니다.\n출력용 임시파일과 작업 목록만 정리되며 원래 폴더의 PDF는 유지됩니다.\n스캔 이미지 PDF는 텍스트/OCR 처리가 먼저 필요합니다.\n\n오류 사유는 파일 행에 마우스를 올리거나 처리결과.txt에서 확인하세요.')
    def closeEvent(self,e):
        if self.updater.running():
            QMessageBox.information(self,'업데이트 확인 중','업데이트 확인 또는 다운로드가 끝난 뒤 닫아 주세요.');e.ignore();return
        if self.busy:QMessageBox.information(self,'저장 중입니다','작업이 끝난 뒤 프로그램을 닫아 주세요.');e.ignore()
        else:e.accept()
