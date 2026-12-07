import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
import fitz
from direct_print import add_pdfs
from print_session import PrintSession
from print_core import make_2x2,count_2x2_sheets

class DirectPDF(unittest.TestCase):
 def test_import_order_restore_cleanup_and_bad_input(self):
  with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'LOCALAPPDATA':tmp}):
   root=Path(tmp);paths=[]
   for name,count in [('일반10.pdf',7),('일반2.pdf',10)]:
    p=root/name
    with fitz.open() as d:
     for _ in range(count):d.new_page()
     d.save(p)
    paths.append(p)
   before=[p.read_bytes() for p in paths]
   bad=root/'bad.pdf';bad.write_bytes(b'invalid')
   s,added,rejected=add_pdfs(paths+[bad,root/'missing.pdf',paths[0]])
   self.assertEqual(len(added),2);self.assertEqual(len(rejected),2)
   s=PrintSession.load(s.folder);self.assertTrue(s.active)
   copies=[s.path(i) for i in s.items('라벨')]
   self.assertEqual(count_2x2_sheets(copies),5)
   self.assertEqual(make_2x2(copies,s.spool),5)
   _,added,_=add_pdfs(paths,s);self.assertFalse(added)
   s.data['labels']='sent'
   with self.assertRaises(ValueError):add_pdfs(paths,s)
   s.close();self.assertFalse((s.folder/'.coupang-print-work').exists())
   self.assertEqual([p.read_bytes() for p in paths],before)
 def test_same_names_are_distinct_and_manifest_not_selected(self):
  with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'LOCALAPPDATA':tmp}):
   root=Path(tmp);paths=[]
   for name in ['a','b']:
    folder=root/name;folder.mkdir();p=folder/'booking.pdf'
    with fitz.open() as d:d.new_page();d.save(p)
    paths.append(p)
   s,added,rejected=add_pdfs(paths)
   self.assertEqual(len(s.items('라벨')),2);self.assertEqual(s.items('명세서'),[])
   self.assertNotEqual(s.items('라벨')[0]['relative'],s.items('라벨')[1]['relative'])
   s.data['labels']='uncertain'
   with self.assertRaises(ValueError):add_pdfs(paths,s)

 def test_add_to_extracted_labels_preserves_manifest_work(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/'라벨').mkdir();(root/'명세서').mkdir()
   label=root/'라벨'/'original.pdf';other=root/'other.pdf'
   for p in [label,other]:
    with fitz.open() as d:d.new_page();d.save(p)
   result={'folder':tmp,'records':[{'output':'라벨/original.pdf','status':'완료'},{'output':'명세서/later.pdf','status':'완료'}],'counts':{'라벨':1,'명세서':1}}
   s=PrintSession.create(result)
   s,added,rejected=add_pdfs([other],s)
   self.assertEqual(len(s.items('라벨')),2);self.assertEqual(len(s.items('명세서')),1)
   self.assertEqual(s.items('명세서')[0]['state'],'pending')
   s=PrintSession.load(root);self.assertEqual(len(s.data['result']['records']),3)
