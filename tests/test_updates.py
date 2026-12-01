import io,json,os,sys,tempfile,unittest,zipfile,hashlib,stat
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str((Path('app') if Path('app/update_core.py').exists() else Path('work/CoupangPDF/app')).resolve()))
import update_core as u
class Response(io.BytesIO):
    url='https://github.com/'
class Tests(unittest.TestCase):
    def setUp(self):
        fixed=patch.object(u,'VERSION','2.1.0');fixed.start();self.addCleanup(fixed.stop)
    def package(self,extra=None):
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w') as z:
            for name,data in {'app/main.py':'pass','app/ui.py':'pass','app/version.json':'{"version":"2.2.0"}','runtime/pythonw.exe':'MZ'}.items():z.writestr(name,data)
            if extra:
                name,data=extra
                if isinstance(name,str):
                    item=zipfile.ZipInfo(name);item.filename=name
                    z.writestr(item,data)
                else:z.writestr(name,data)
        return f.getvalue()
    def manifest(self,raw):return dict(app='CoupangPDFStudio',format=1,version='2.2.0',url='https://github.com/'+u.REPO+'/releases/download/v2.2.0/CoupangPDF_Update_2.2.0.zip',size=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    def test_semver(self):self.assertGreater(u.version('2.10.0'),u.version('2.9.9'))
    def test_bad_versions(self):
        for v in ['../../x','2.1','v2.1.0',None]:
            with self.assertRaises(ValueError):u.version(v)
    def test_wrong_host(self):
        d=self.manifest(b'x');d['url']='https://evil.com/x'
        with self.assertRaises(ValueError):u.validate_manifest(d)
    def test_stage_success(self):
        raw=self.package();d=self.manifest(raw)
        with tempfile.TemporaryDirectory() as t,patch.object(u,'open_url',return_value=Response(raw)):
            self.assertEqual(u.stage(d,t),'2.2.0');self.assertTrue((Path(t)/'versions/2.2.0/app/main.py').exists());self.assertFalse((Path(t)/'update-state.json').exists())
    def test_hash_mismatch_preserves_current(self):
        raw=self.package();d=self.manifest(raw);d['sha256']='0'*64
        with tempfile.TemporaryDirectory() as t,patch.object(u,'open_url',return_value=Response(raw)):
            state=Path(t)/'update-state.json';state.write_text('{"current":"base"}')
            with self.assertRaises(ValueError):u.stage(d,t)
            self.assertEqual(json.loads(state.read_text()),{'current':'base'});self.assertEqual(list((Path(t)/'versions').iterdir()),[])
    def test_truncated(self):
        raw=self.package()
        with tempfile.TemporaryDirectory() as t,patch.object(u,'open_url',return_value=Response(raw[:-5])):
            with self.assertRaises(ValueError):u.stage(self.manifest(raw),t)
    def test_unsafe_paths(self):
        for name in ['../bad','app/../../bad','/app/bad','app\\bad','app/x:ads','app/CON.txt','app/end.','app/end ']:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as t:
                with self.assertRaises(ValueError):u.safe_extract(io.BytesIO(self.package((name,'x'))),t)
    def test_symlink(self):
        i=zipfile.ZipInfo('app/link');i.create_system=3;i.external_attr=(stat.S_IFLNK|0o777)<<16
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):u.safe_extract(io.BytesIO(self.package((i,'../foo'))),t)
    def test_case_collision(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):u.safe_extract(io.BytesIO(self.package(('app/MAIN.py','x'))),t)
    def test_internal_version_mismatch(self):
        raw=self.package();d=self.manifest(raw);d['version']='2.3.0';d['url']=d['url'].replace('2.2.0','2.3.0')
        with tempfile.TemporaryDirectory() as t,patch.object(u,'open_url',return_value=Response(raw)):
            with self.assertRaises(ValueError):u.stage(d,t)
    def test_no_downgrade(self):
        d=self.manifest(b'x');d['version']='2.0.0';d['url']=d['url'].replace('2.2.0','2.0.0')
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):u.stage(d,t)
    def test_check_latest(self):
        d=self.manifest(b'x');d['version']='2.1.0';d['url']=d['url'].replace('2.2.0','2.1.0')
        with patch.object(u,'open_url',return_value=Response(json.dumps(d).encode())):self.assertIsNone(u.check())
    def test_boot_failure_rollback(self):
        import desktop
        with tempfile.TemporaryDirectory() as t:
            state=Path(t)/'state.json';u.atomic_json(state,{'current':'base','pending':'2.2.0'})
            with patch.object(desktop,'STATE',state),patch.object(desktop,'run_child',side_effect=[(False,1),(True,0)]) as run,patch.object(desktop,'notify'):
                desktop.main()
            self.assertEqual(u.read_json(state,{})['current'],'base');self.assertEqual(run.call_count,2);self.assertNotIn('pending',u.read_json(state,{}))
if __name__=='__main__':unittest.main()
