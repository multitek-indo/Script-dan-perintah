import unittest
from unittest.mock import patch
import local_sync as m
from ncitms_stats import fingerprint
H='nextcloud.example.com'
def row(i,t): return {'id':i,'title':f'Portal {i}','url':f'https://{H}/apps/forms/s/{t}'}
class TestLocal(unittest.TestCase):
    def test_mapping(self):
        a,b=row(1,'AAA111'),row(2,'BBB222')
        s,err=m.collect(H,[a,b],lambda t:[('BBB222',1,6,'LPK')]); self.assertFalse(err); self.assertNotIn('count',s['forms']['1']); self.assertEqual(s['forms']['2']['count'],6); self.assertEqual(s['forms']['2']['nextcloud_id'],1); self.assertEqual(s['forms']['1']['url_sha256'],fingerprint(a['url']))
    def test_zero(self):
        s,e=m.collect(H,[row(1,'AAA111')],lambda t:[('AAA111',2,0,'Form')]); self.assertEqual(s['forms']['1']['count'],0)
    def test_ambiguous(self):
        s,e=m.collect(H,[row(1,'AAA111')],lambda t:[('AAA111',1,6,'A'),('AAA111',2,0,'B')]); self.assertNotIn('count',s['forms']['1'])
    def test_failure(self):
        def f(t): raise RuntimeError()
        s,e=m.collect(H,[row(1,'AAA111')],f); self.assertTrue(e); self.assertNotIn('count',s['forms']['1'])
    def test_foreign_domain(self):
        r=row(1,'AAA111'); r['url']=r['url'].replace(H,'other.example.com'); s,e=m.collect(H,[r],lambda t: self.assertEqual(t,set()) or []); self.assertNotIn('count',s['forms']['1'])
    def test_query(self):
        with patch.object(m,'run',side_effect=['nextcloud\n','oc_\n','414141313131\t1\t6\t4C504B\n']) as run:
            self.assertEqual(m.query({'AAA111'}),[('AAA111',1,6,'LPK')]); q=run.call_args.args[1]; self.assertIn('START TRANSACTION READ ONLY',q); self.assertIn('sh.share_type=3',q); self.assertIn("'414141313131'",q); self.assertIn('ROLLBACK',q); self.assertNotIn('AAA111',q)
    def test_bad_config(self):
        with patch.object(m,'run',side_effect=['bad;sql','oc_']):
            with self.assertRaises(ValueError): m.query({'AAA111'})
    def test_empty(self):
        with patch.object(m,'run') as r: self.assertEqual(m.query(set()),[]); r.assert_not_called()
    def test_duplicate_share(self):
        s,e=m.collect(H,[row(1,'AAA111')],lambda t:[('AAA111',1,6,'A'),('AAA111',1,6,'A')]); self.assertEqual(s['forms']['1']['count'],6)
if __name__=='__main__': unittest.main()
