import argparse,sys
from pathlib import Path
from prepare import patch_nginx
a=argparse.ArgumentParser();a.add_argument('host');a.add_argument('state');a.add_argument('--front');a.add_argument('--back');v=a.parse_args();t=v.state
s="worker_processes 1; pid %s/nginx.pid; error_log stderr warn; events {worker_connections 128;} http {access_log off; client_body_temp_path %s/body; proxy_temp_path %s/proxy; server {listen 127.0.0.1:8095; server_name %s;\n"%(t,t,t,v.host)
for loc in ('= /','= /index.html','= /admin','^~ /admin/','= /admin/appearance','= /admin/builder-upload'):
 s+=' location '+loc+' { proxy_pass http://127.0.0.1:8096; proxy_http_version 1.1; proxy_set_header Host '+v.host+'; proxy_set_header Connection ""; client_max_body_size 1100k; }\n'
s+=' location / { return 404; }\n}}'
print(patch_nginx(s).replace('127.0.0.1:8095','127.0.0.1:'+v.front).replace('127.0.0.1:8096','127.0.0.1:'+v.back))
