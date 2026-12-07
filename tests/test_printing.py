import sys,tempfile,unittest,subprocess,os
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import fitz
from print_core import make_2x2,print_batch,count_2x2_sheets
class Printing(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.exe=self.root/'SumatraPDF.exe';self.exe.touch()
    def tearDown(self):self.tmp.cleanup()
    def pdf(self,name,count):
        p=self.root/name
        with fitz.open() as doc:
            for n in range(count):doc.new_page().insert_text((30,30),name+' PAGE '+str(n+1))
            doc.save(p)
        return p
    def test_sheet_count_matches_actual_output(self):
        files=[self.pdf(f'center{i}.pdf',n) for i,n in enumerate([10,7,16,20])]
        self.assertEqual(count_2x2_sheets(files),14)
        self.assertEqual(make_2x2(files,self.root/'count-output.pdf'),14)
        self.assertEqual(count_2x2_sheets([]),0)
        # Separate files must not share a sheet, even when both have spare cells.
        self.assertEqual(count_2x2_sheets([self.pdf('a.pdf',1),self.pdf('b.pdf',1)]),2)
        with self.assertRaises(Exception):count_2x2_sheets(files+[self.root/'missing.pdf'])
    def test_layout_order_and_file_boundaries(self):
        ten=self.pdf('center10.pdf',1);two=self.pdf('center2.pdf',5);out=self.root/'print.pdf'
        self.assertEqual(make_2x2([ten,two],out),3)
        with fitz.open(out) as d:
            self.assertEqual((d[0].rect.width,d[0].rect.height),(595,842))
            for i in range(4):
                matches=d[0].search_for('center2.pdf PAGE '+str(i+1));self.assertEqual(len(matches),1)
                b=matches[0];self.assertEqual(b.x0>297.5,bool(i%2));self.assertEqual(b.y0>421,bool(i//2))
            self.assertIn('PAGE 5',d[1].get_text());self.assertIn('center10',d[2].get_text())
    def test_success_single_job_temp_removed_source_preserved(self):
        p=self.pdf('center1.pdf',1);before=p.read_bytes();calls=[]
        def run(cmd,**kw):
            self.assertEqual(cmd[1:6],['-print-to','printer','-silent','-print-settings','portrait,fit'])
            self.assertTrue(Path(cmd[-1]).is_file());calls.append(cmd);return SimpleNamespace(returncode=0)
        r=print_batch([{'path':str(p)}],self.root,self.exe,'printer',runner=run)
        self.assertEqual(len(calls),1);self.assertFalse(Path(calls[0][-1]).exists());self.assertEqual(p.read_bytes(),before)
        self.assertEqual(r['state'],'전송 완료')
    def test_workflow_spool_retained_after_success_and_failure(self):
        p=self.pdf('label.pdf',1);spool=self.root/'labels-spool.pdf'
        print_batch([{'path':str(p)}],self.root,self.exe,'printer',spool_path=spool,runner=lambda *a,**k:SimpleNamespace(returncode=0))
        self.assertTrue(spool.exists())
        with self.assertRaises(RuntimeError):print_batch([{'path':str(p)}],self.root,self.exe,'printer',spool_path=spool,runner=lambda *a,**k:SimpleNamespace(returncode=1))
        self.assertTrue(spool.exists());self.assertTrue(p.exists())
    def test_failure_preserves_source_removes_temporary(self):
        p=self.pdf('center1.pdf',1);calls=[]
        def run(cmd,**kw):calls.append(cmd);return SimpleNamespace(returncode=1)
        with self.assertRaises(RuntimeError):print_batch([{'path':str(p)}],self.root,self.exe,'printer',runner=run)
        self.assertTrue(p.exists());self.assertFalse(Path(calls[0][-1]).exists())
    def test_timeout_no_retry(self):
        p=self.pdf('center1.pdf',1);calls=[]
        def run(cmd,**kw):calls.append(cmd);raise subprocess.TimeoutExpired('Sumatra',300)
        with self.assertRaises(RuntimeError):print_batch([{'path':str(p)}],self.root,self.exe,'printer',runner=run)
        self.assertEqual(len(calls),1);self.assertTrue(p.exists());self.assertFalse(Path(calls[0][-1]).exists())
    def test_bad_pdf_does_not_submit_partial_job(self):
        p=self.pdf('center1.pdf',1);bad=self.root/'center2.pdf';bad.write_bytes(b'invalid')
        calls=[]
        with self.assertRaises(RuntimeError):print_batch([{'path':str(p)},{'path':str(bad)}],self.root,self.exe,'printer',runner=lambda *a,**k:calls.append(a))
        self.assertFalse(calls);self.assertTrue(p.exists())

class PrintPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QSettings
        cls.tmp=tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.IniFormat);QSettings.setPath(QSettings.IniFormat,QSettings.UserScope,cls.tmp.name)
        cls.app=QApplication.instance() or QApplication([])
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_sheet_total_refreshes_and_excludes_non_printable_items(self):
        from print_ui import PrintPanel
        window=SimpleNamespace(busy=False,sync_run_label=lambda:None,clear=lambda:None)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'라벨').mkdir();records=[]
            for i,n in enumerate([10,7,16,20]):
                path=root/'라벨'/f'{i}.pdf'
                with fitz.open() as doc:
                    for _ in range(n):doc.new_page()
                    doc.save(path)
                records.append({'output':f'라벨/{i}.pdf','status':'완료'})
            records.extend([{'output':'명세서/missing.pdf','status':'완료'},{'output':'라벨/failed.pdf','status':'실패'}])
            panel=PrintPanel(window);panel.accept_result({'folder':folder,'records':records})
            self.assertEqual(panel.sheet_total.text(),'최종 출력 라벨 총합 : 14장')
            panel.sent=True;panel.refresh()
            self.assertEqual(panel.sheet_total.text(),'최종 출력 라벨 총합 : 14장')
            (root/'라벨'/'0.pdf').unlink();panel.refresh()
            self.assertIn('확인 필요',panel.sheet_total.text())
            panel.items=[];panel.refresh()
            self.assertEqual(panel.sheet_total.text(),'최종 출력 라벨 총합 : 0장')
            panel.close();panel.deleteLater()
    def test_clear_pending_session_preserves_files_and_allows_new_work(self):
        from ui import Window
        from print_session import PrintSession
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);original=root/'Truck_original.pdf';original.write_bytes(b'original')
            (root/'명세서').mkdir();manifest=root/'명세서'/'B.pdf';manifest.write_bytes(b'manifest')
            w=Window();result={'folder':folder,'records':[{'output':'명세서/B.pdf','status':'완료'}]}
            w.session=PrintSession.create(result,[original]);w.session.spool.write_bytes(b'spool')
            w.files=[original];w.results_mode=True;w.remember_session();w.print_panel.accept_result(result)
            w.busy=True;w.clear();self.assertTrue(w.has_pending_session())
            w.busy=False;w.clear()
            self.assertFalse(w.has_pending_session());self.assertFalse(w.files)
            self.assertEqual(w.print_panel.table.rowCount(),0);self.assertEqual(w.manifest_panel.table.rowCount(),0)
            self.assertFalse(w.print_panel.settings.value('print/active_folder',''))
            self.assertFalse((root/'.coupang-print-work').exists())
            self.assertEqual(original.read_bytes(),b'original');self.assertEqual(manifest.read_bytes(),b'manifest')
            restored=PrintSession.load(root);self.assertFalse(restored.active)
            self.assertEqual(restored.items('명세서')[0]['state'],'pending')
            w.add_files([str(original)]);self.assertTrue(w.run_btn.isEnabled())
            w.clear();w.output_root=str(root);w.manifest_panel.add_paths([str(manifest)])
            self.assertTrue(w.has_pending_session());self.assertEqual(len(w.manifest_panel.items()),1)
            w.clear();w.close();w.deleteLater()
    def test_direct_pdf_drop_and_restore(self):
        from ui import Window
        from unittest.mock import patch
        from PySide6.QtCore import QMimeData,QUrl,QPointF,Qt
        from PySide6.QtGui import QDropEvent
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'LOCALAPPDATA':folder}):
            source=Path(folder)/'arbitrary.pdf'
            with fitz.open() as doc:
                for _ in range(7):doc.new_page()
                doc.save(source)
            w=Window();w.show_page(1)
            mime=QMimeData();mime.setUrls([QUrl.fromLocalFile(str(source))])
            event=QDropEvent(QPointF(10,10),Qt.CopyAction,mime,Qt.LeftButton,Qt.NoModifier)
            w.dropEvent(event)
            self.assertTrue(event.isAccepted());self.assertEqual(w.print_panel.table.rowCount(),1)
            self.assertEqual(w.print_panel.sheet_total.text(),'최종 출력 라벨 총합 : 2장')
            self.assertTrue(w.print_panel.run.isEnabled());self.assertFalse(w.print_panel.worker)
            w.print_panel.dropEvent(event);self.assertEqual(w.print_panel.table.rowCount(),1)
            w.close();w.deleteLater()
            w=Window();self.assertEqual(w.print_panel.table.rowCount(),1)
            self.assertEqual(w.manifest_panel.table.rowCount(),0)
            w.clear();self.assertTrue(source.exists());self.assertEqual(w.print_panel.table.rowCount(),0)
            w.close();w.deleteLater()
    def test_labels_only_retained_until_manifest_done(self):
        from ui import Window
        w=Window();p=w.print_panel
        result={'folder':self.tmp.name,'records':[{'output':'라벨/A.pdf','status':'완료'},{'output':'명세서/B.pdf','status':'완료'},{'output':'라벨/C.pdf','status':'실패'}]}
        from print_session import PrintSession
        w.session=PrintSession.create(result);w.session.spool.write_bytes(b'spool')
        p.accept_result(result);self.assertEqual(len(p.selected()),1)
        self.assertEqual(Path(p.selected()[0]['path']).name,'A.pdf')
        p.worker=SimpleNamespace(error=None,result={'order':['A.pdf'],'sheets':1})
        p.finished();self.assertEqual(len(p.items),1);self.assertFalse(p.run.isEnabled())
        self.assertTrue(w.session.spool.exists());self.assertTrue(w.session.active)
        w.session.items('명세서')[0]['state']='sent';w.finish_session()
        self.assertEqual(p.items,[]);self.assertFalse(w.session.active)
        self.assertFalse((w.session.folder/'.coupang-print-work/labels.pdf').exists())
        w.close();w.deleteLater()
    def test_partial_manifest_success_retained_and_retry_skips_sent(self):
        from ui import Window
        from print_session import PrintSession
        with tempfile.TemporaryDirectory() as folder:
            w=Window();s=PrintSession.create({'folder':folder,'records':[{'output':'명세서/A.pdf','status':'완료'},{'output':'명세서/B.pdf','status':'완료'}]})
            w.session=s
            for i in s.items('명세서'):i['state']='sending'
            good=str(s.path(s.items('명세서')[0]));bad=str(s.path(s.items('명세서')[1]))
            w.manifest_panel.worker=SimpleNamespace(do_print=True,error=None,result={'ok':[good],'failed':[bad],'delivery':'sent'})
            w.manifest_panel.finished()
            self.assertEqual([i['state'] for i in s.items('명세서')],['sent','error']);self.assertTrue(s.active)
            s.items('명세서')[1]['state']='sending'
            w.manifest_panel.worker=SimpleNamespace(do_print=True,error=None,result={'ok':[bad],'failed':[],'delivery':'uncertain'})
            w.manifest_panel.finished();self.assertTrue(s.active)
            w.manifest_panel.confirm_fallback();self.assertFalse(s.active);self.assertEqual(w.manifest_panel.table.rowCount(),0)
            w.close();w.deleteLater()
    def test_standalone_manifest_uses_appdata_and_restores(self):
        from unittest.mock import patch
        from ui import Window
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);source=base/'input.pdf';source.write_bytes(b'unchanged input')
            with patch.dict(os.environ,{'LOCALAPPDATA':str(base/'AppData')}),patch('processor.desktop',side_effect=AssertionError('Desktop must not be used')):
                w=Window();w.manifest_panel.add_paths([str(source)])
                stored=w.session.folder
                self.assertTrue(stored.is_relative_to((base/'AppData'/'CoupangPDFStudio'/'ManifestJobs').resolve()))
                self.assertTrue((stored/'명세서'/'input.pdf').exists());self.assertEqual(source.read_bytes(),b'unchanged input')
                self.assertEqual(len(list(base.glob('쿠팡_명세서_*'))),0)
                w.close();w.deleteLater()
                restored=Window();self.assertEqual(restored.session.folder,stored);self.assertEqual(len(restored.manifest_panel.items()),1)
                restored.print_panel.settings.remove('print/active_folder');restored.close();restored.deleteLater()
if __name__=='__main__':unittest.main()
