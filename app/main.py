"""쿠팡 PDF 통합 도우미 — Native Qt desktop, AGPL-3.0-or-later."""
import os, sys, traceback
from pathlib import Path

def boot():
    from PySide6.QtWidgets import QApplication, QMessageBox
    from PySide6.QtGui import QFont, QIcon
    from ui import Window
    app = QApplication(sys.argv)
    app.setApplicationName('쿠팡 PDF 통합 도우미')
    app.setOrganizationName('JardinTools')
    app.setFont(QFont('맑은 고딕' if os.name=='nt' else 'Noto Sans CJK KR',10))
    app.setWindowIcon(QIcon(str(Path(__file__).with_name('app.ico'))))
    w=Window();w.show()
    if os.name=='nt':
        import subprocess
        install_root=Path(os.environ.get('COUPANG_INSTALL_ROOT',Path(__file__).resolve().parent.parent))
        from update_core import VERSION
        if not (install_root/('shell-repair-'+VERSION+'.json')).exists():
            subprocess.Popen([sys.executable,str(Path(__file__).with_name('shell_repair.py')),str(install_root)],creationflags=0x08000000)
    from PySide6.QtCore import QTimer
    def ready():
        token=os.environ.get('COUPANG_READY_FILE')
        if token:Path(token).write_text('ready',encoding='ascii')
    QTimer.singleShot(300,ready)
    return app.exec()

if __name__=='__main__':
    try: sys.exit(boot())
    except Exception:
        import tempfile
        error=traceback.format_exc()
        log=Path(tempfile.gettempdir())/'CoupangPDF_error.txt';log.write_text(error,encoding='utf-8')
        if os.name=='nt':
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,'프로그램 시작 중 오류가 발생했습니다.\n설치 프로그램을 다시 실행해 주세요.\n\n오류 기록: '+str(log)+'\n\n'+error[-700:],'쿠팡 PDF 통합 도우미',0x10)
        else: raise
