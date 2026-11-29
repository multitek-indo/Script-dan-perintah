#!/usr/bin/env python3
import argparse,re
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('host');p.add_argument('state',type=Path);p.add_argument('--front',type=int,default=8095);p.add_argument('--back',type=int,default=8096);a=p.parse_args()
assert re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',a.host), 'Invalid DNS name'
assert re.fullmatch(r'/[a-zA-Z0-9_./-]+',str(a.state));assert 1024<=a.front<=65535 and 1024<=a.back<=65535 and a.front!=a.back
print(f'''worker_processes 1;
pid {a.state}/nginx.pid;
error_log stderr warn;
events {{ worker_connections 256; }}
http {{
    access_log off;
    client_body_temp_path {a.state}/body;
    proxy_temp_path {a.state}/proxy;
    server {{
        listen 127.0.0.1:{a.front};
        server_name {a.host};
        client_max_body_size 16k;
        proxy_pass_header Set-Cookie;
        proxy_http_version 1.1;
        proxy_set_header Host {a.host};
        proxy_set_header Connection "";
        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
        proxy_send_timeout 30s;
        proxy_cache off;
        location = /admin/appearance {{
            client_max_body_size 1100k;
            client_body_buffer_size 1100k;
            proxy_pass http://127.0.0.1:{a.back};
        }}
        location = /admin/builder-upload {{
            client_max_body_size 1100k;
            client_body_buffer_size 1100k;
            proxy_pass http://127.0.0.1:{a.back};
        }}
        location / {{ proxy_pass http://127.0.0.1:{a.back}; }}
    }}
}}''')
