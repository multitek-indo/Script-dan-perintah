import datetime as dt,json,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch as mock
from ncitms_stats import render,fingerprint
from sync_stats import collect,verified,token
from patch_builder import patch
H='office.example.test';U=f'https://{H}/index.php/apps/forms/s/share123';F={'id':1,'title':'LPK <test>','url':U};C={'username':'u','password':'secret','mapping':{'1':12}};D={'id':12,'permissions':['results'],'shares':[{'shareType':3,'shareWith':'share123'}],'submissionCount':0}
class Stats(unittest.TestCase):
 def view(self,data,forms=[F],now=None):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'snapshot';p.write_text(json.dumps(data));return render(forms,p,now)
 def collect(self,n=0):return collect(H,[F],C,lambda *a:{**D,'submissionCount':n})
 def test_zero(self):self.assertIn('Total respons seluruh formulir: 0',self.view(self.collect()))
 def test_success(self):self.assertIn('Total respons seluruh formulir: 1',self.view(self.collect(1)))
 def test_repeat_and_delete(self):
  self.assertIn('Total respons seluruh formulir: 2',self.view(self.collect(2)));self.assertIn('Total respons seluruh formulir: 2',self.view(self.collect(2)));self.assertIn('Total respons seluruh formulir: 1',self.view(self.collect(1)))
 def test_unauthorized(self):
  data=collect(H,[F],C,lambda *a:{**D,'permissions':['submit']});self.assertIn('Belum tersedia',self.view(data));self.assertNotIn('Total respons seluruh formulir: 0',self.view(data))
 def test_api_error(self):
  def bad(*a):raise TimeoutError()
  self.assertIn('Belum terverifikasi',self.view(collect(H,[F],C,bad)))
 def test_wrong_share(self):self.assertRaises(ValueError,verified,D,12,'wrong')
 def test_wrong_host(self):self.assertRaises(ValueError,token,U.replace(H,'evil.test'),H)
 def test_stale(self):self.assertIn('kedaluwarsa',self.view(self.collect(4),now=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=4)))
 def test_changed_url(self):self.assertIn('Belum terverifikasi',self.view(self.collect(4),[{**F,'url':U+'x'}]))
 def test_missing_count(self):self.assertRaises(ValueError,verified,{k:v for k,v in D.items() if k!='submissionCount'},12,'share123')
 def test_duplicate_forms(self):
  f2={**F,'id':2,'url':U.replace('share123','share456')};c={**C,'mapping':{'1':12,'2':12}};d={**D,'submissionCount':2,'shares':D['shares']+[{'shareType':3,'shareWith':'share456'}]};self.assertIn('Total respons seluruh formulir: 2',self.view(collect(H,[F,f2],c,lambda *a:d),[F,f2]))
 def test_html_escape(self):self.assertIn('LPK &lt;test&gt;',self.view(self.collect()))
 def test_no_answers_in_snapshot(self):self.assertNotIn('secret',json.dumps(collect(H,[F],C,lambda *a:{**D,'questions':['secret']})))
 def test_patch(self):
  p=Path(sys.argv_fixture);s=patch(p.read_bytes());self.assertNotIn("count('click',rid)",s);self.assertNotIn("count('view')",s);self.assertIn('body=render_submission_stats(forms)',s);self.assertRaises(ValueError,patch,b'other')
if __name__=='__main__':
 sys.argv_fixture=sys.argv.pop(1);unittest.main(verbosity=2)
