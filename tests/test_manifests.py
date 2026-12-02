import sys,tempfile,unittest,os
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import fitz
from manifest_legacy import classify_pages,find_korean_font
from manifest_core import build_manifest,submit_manifest,PRINT_SETTINGS
from print_session import PrintSession
class ManifestTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def fixture(self):
  p=self.root/'center(명세서).pdf'
  with fitz.open() as d:
   for text in ['Shipment Manifest','쿠팡 제출용','업체 보관용','continuation','QR code']:
    d.new_page().insert_text((30,30),text,fontname='korea')
   d.save(p)
  return p
 def test_v12_order_and_numbering(self):
  p=self.fixture();original=p.read_bytes()
  with fitz.open(p) as d:ordered,unknown=classify_pages(d)
  self.assertEqual([i for i,k in ordered],[4,0,2,3,1]);self.assertFalse(unknown)
  font=find_korean_font() if os.name=='nt' else Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
  bad=self.root/'bad.pdf';bad.write_bytes(b'invalid')
  r=build_manifest([p,bad],self.root,font)
  self.assertEqual(r['ok'],[str(p)]);self.assertEqual(r['failed'],[str(bad)]);self.assertEqual(p.read_bytes(),original)
  with fitz.open(r['output']) as d:
   self.assertEqual(len(d),5)
   for i in (0,1):self.assertNotIn('/3',d[i].get_text())
   for i in range(2,5):self.assertIn(f'{i-1}/3',d[i].get_text())
 def test_engine_settings_and_fallback(self):
  exe=self.root/'engine.exe';exe.touch();calls=[]
  def run(cmd,**kw):calls.append(cmd);return SimpleNamespace(returncode=0)
  self.assertEqual(submit_manifest(self.root/'out.pdf',exe,'Printer',runner=run),'sent')
  self.assertEqual(calls[0][1:5],['-print-to','Printer','-print-settings',PRINT_SETTINGS])
  calls=[];self.assertEqual(submit_manifest(self.root/'out.pdf','','',shell_print=lambda *a:calls.append(a)),'uncertain');self.assertEqual(calls[0][1],'print')
 def test_engine_error_never_double_prints_with_fallback(self):
  exe=self.root/'engine.exe';exe.touch();calls=[]
  with self.assertRaises(RuntimeError):submit_manifest(self.root/'out.pdf',exe,'Printer',runner=lambda *a,**k:SimpleNamespace(returncode=5,stderr='fail',stdout=''),shell_print=lambda *a:calls.append(a))
  self.assertFalse(calls)
class SessionTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
  r={'folder':str(self.root),'records':[{'output':'라벨/A.pdf','status':'완료'},{'output':'명세서/B.pdf','status':'확인 필요'},{'output':'명세서/C.pdf','status':'완료'}]}
  self.s=PrintSession.create(r);self.s.spool.write_bytes(b'spool');(self.root/'original.pdf').write_bytes(b'original')
 def tearDown(self):self.tmp.cleanup()
 def test_cleanup_after_last_success_only(self):
  s=self.s;s.data['labels']='sent';s.save();self.assertFalse(s.finish_if_ready());self.assertTrue(s.spool.exists())
  s.items('명세서')[0]['state']='sent';s.items('명세서')[1]['state']='error';self.assertFalse(s.finish_if_ready())
  s.items('명세서')[1]['state']='sent';self.assertTrue(s.finish_if_ready());self.assertFalse((self.root/'.coupang-print-work').exists());self.assertEqual((self.root/'original.pdf').read_bytes(),b'original')
 def test_interrupted_transfer_restores_as_uncertain(self):
  self.s.data['labels']='sent';self.s.items('명세서')[0]['state']='sending';self.s.save();s=PrintSession.load(self.root)
  self.assertEqual(s.data['labels'],'sent');self.assertEqual(s.items('명세서')[0]['state'],'uncertain');self.assertTrue(s.spool.exists());self.assertFalse(s.finish_if_ready())
 def test_generate_only_keeps_session(self):
  self.s.data['last_manifest']={'output':'generated.pdf'};self.s.save();self.assertFalse(self.s.finish_if_ready());self.assertTrue(self.s.spool.exists())
 def test_manifest_before_labels_keeps_spool(self):
  for i in self.s.items('명세서'):i['state']='sent'
  self.assertFalse(self.s.finish_if_ready());self.assertTrue(self.s.spool.exists())
 def test_labels_only_waits_for_explicit_final_step(self):
  self.s.data['items']=self.s.items('라벨');self.s.data['labels']='sent'
  self.assertFalse(self.s.finish_if_ready());self.assertTrue(self.s.spool.exists())
  self.s.data['finish_without_manifest']=True;self.assertTrue(self.s.finish_if_ready())
 def test_escape_path_rejected(self):
  self.s.data['items'][0]['relative']='../outside.pdf';self.s.save()
  with self.assertRaises(ValueError):PrintSession.load(self.root)
