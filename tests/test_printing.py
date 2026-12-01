import sys,tempfile,unittest,subprocess,os
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import fitz
from print_core import make_2x2,print_batch,fingerprint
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
    def test_layout_order_and_file_boundaries(self):
        ten=self.pdf('center10.pdf',1);two=self.pdf('center2.pdf',5);out=self.root/'print.pdf'
        self.assertEqual(make_2x2([ten,two],out),3)
        with fitz.open(out) as d:
            self.assertEqual((d[0].rect.width,d[0].rect.height),(595,842))
            for i in range(4):
                matches=d[0].search_for('center2.pdf PAGE '+str(i+1));self.assertEqual(len(matches),1)
                b=matches[0];self.assertEqual(b.x0>297.5,bool(i%2));self.assertEqual(b.y0>421,bool(i//2))
            self.assertIn('PAGE 5',d[1].get_text());self.assertIn('center10',d[2].get_text())
    def item(self):
        p=self.pdf('center1.pdf',1);return {'path':str(p),'source':str(p),'sha256':fingerprint(p)}
    def test_success_cleanup_after_submission(self):
        item=self.item();events=[]
        def run(cmd,**kw):
            self.assertEqual(cmd[1:6],['-print-to','printer','-silent','-print-settings','portrait,fit'])
            self.assertTrue(Path(cmd[-1]).is_file());events.append('sent');return SimpleNamespace(returncode=0)
        r=print_batch([item],self.root,self.exe,'printer',True,runner=run,recycler=lambda p:events.append('recycled'))
        self.assertEqual(events,['sent','recycled']);self.assertEqual(r['state'],'전송 완료')
    def test_failure_never_cleans(self):
        item=self.item();clean=[]
        with self.assertRaises(RuntimeError):print_batch([item],self.root,self.exe,'printer',True,runner=lambda *a,**k:SimpleNamespace(returncode=1),recycler=clean.append)
        self.assertFalse(clean);self.assertTrue(Path(item['source']).exists())
    def test_timeout_no_retry_no_cleanup(self):
        item=self.item();calls=[];clean=[]
        def run(*a,**k):calls.append(1);raise subprocess.TimeoutExpired('Sumatra',300)
        with self.assertRaises(RuntimeError):print_batch([item],self.root,self.exe,'printer',True,runner=run,recycler=clean.append)
        self.assertEqual(len(calls),1);self.assertFalse(clean)
    def test_changed_source_is_preserved(self):
        item=self.item();item['sha256']='changed';clean=[]
        r=print_batch([item],self.root,self.exe,'printer',True,runner=lambda *a,**k:SimpleNamespace(returncode=0),recycler=clean.append)
        self.assertFalse(clean);self.assertEqual(r['cleanup'][0]['status'],'보존')
    @unittest.skipUnless(os.name=='nt','Windows recycle integration')
    def test_windows_recycle(self):
        from print_core import recycle
        p=self.root/'recycle-test.txt';p.write_text('disposable CI fixture')
        recycle(p);self.assertFalse(p.exists())
    def test_cleanup_off(self):
        item=self.item();clean=[]
        print_batch([item],self.root,self.exe,'printer',False,runner=lambda *a,**k:SimpleNamespace(returncode=0),recycler=clean.append)
        self.assertFalse(clean)
if __name__=='__main__':unittest.main()
