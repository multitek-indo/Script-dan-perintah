"""Regression: no manual nginx -t between service stop and systemd start.
Actual nginx tests illustrate missing runtime directory; not a real systemd test.
"""
import subprocess, tempfile, unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]
class RuntimeOrder(unittest.TestCase):
 def test_migrate(self):
  s=(P/'migrate.sh').read_text(); normal=s.split('changed=1\n',1)[1]
  self.assertNotIn('nginx -t',normal)
  self.assertLess(normal.index('systemctl stop'),normal.index('systemctl start ncitms-hub.service'))
  self.assertLess(normal.index('systemctl start ncitms-hub.service'),normal.index('systemctl start ncitms-portal.service'))
  self.assertIn('nginx -t -c "$B/prepared/nginx.conf"',s.split('changed=0',1)[0])
 def test_auto_rollback(self):
  s=(P/'migrate.sh').read_text().split('finish(){',1)[1].split('trap finish EXIT',1)[0]
  self.assertNotIn('nginx -t',s)
  self.assertIn('systemctl start ncitms-hub.service && systemctl start ncitms-portal.service',s)
  self.assertLess(s.index('cp -a "$B/nginx.conf"'),s.index('systemctl start'))
 def test_manual_rollback(self):
  s=(P/'rollback.sh').read_text(); before,after=s.split('systemctl stop',1)
  self.assertIn('nginx -t -c "$B/nginx.conf"',before)
  self.assertNotIn('nginx -t',after)
  self.assertLess(after.index('systemctl start ncitms-hub.service'),after.index('systemctl start ncitms-portal.service'))
 def test_nginx_runtime(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);r=p/'run'; c=p/'nginx.conf';c.write_text(f'pid {r}/nginx.pid;\nerror_log stderr;\nevents {{}}\n')
   def check():return subprocess.run(['nginx','-t','-c',str(c)],capture_output=True,text=True)
   r.mkdir(); self.assertEqual(check().returncode,0)
   for f in r.iterdir():f.unlink()
   r.rmdir(); failed=check();self.assertNotEqual(failed.returncode,0);self.assertIn('nginx.pid',failed.stderr)
   r.mkdir();self.assertEqual(check().returncode,0)
if __name__=='__main__':unittest.main(verbosity=2)
