import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from prepare import patch_app,patch_nginx
class Patch(unittest.TestCase):
 def test_additive(self):
  source='HOST = "portal.example.test"\nNC = "cloud.example.test"\nbuilder_init = install_builder(globals())\nif True:\n        builder_init()\n'
  new=patch_app(source);self.assertIn('training_init()',new);self.assertIn('SELECT published',new);self.assertIn('HOST = "portal.example.test"',new)
  with self.assertRaises(ValueError):patch_app(new)
 def test_missing_anchor(self):
  with self.assertRaises(ValueError):patch_app('HOST = "portal.example.test"\nNC = "cloud.example.test"\n')
 def test_routes(self):
  s='server {\n location = / { proxy_pass http://127.0.0.1:8096; }\n location ^~ /admin/ { proxy_pass http://127.0.0.1:8096; }\n location / { return 404; }\n}'
  n=patch_nginx(s);self.assertIn('location = /programs {',n);self.assertIn('location = /verify-certificate {',n);self.assertIn('location / { return 404; }',n)
  with self.assertRaises(ValueError):patch_nginx(n)
 def test_wrong_proxy(self):
  with self.assertRaises(ValueError):patch_nginx('server {\n location = / { proxy_pass http://127.0.0.1:9999; }\n}')
if __name__=='__main__':unittest.main(verbosity=2)
