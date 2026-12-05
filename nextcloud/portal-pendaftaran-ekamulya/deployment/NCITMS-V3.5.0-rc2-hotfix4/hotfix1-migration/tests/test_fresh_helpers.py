#!/usr/bin/env python3
import os,sys,tempfile,subprocess,sqlite3,http.client,time,socket,re,json,hashlib
from pathlib import Path
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parents[1]; HOST='portal.example.test';NC='office.example.test';NAME='Institut Uji & Belajar';PW='Test-only-Long-Pass-2026';checks=[]
def check(name,ok):
 if not ok:raise AssertionError(name)
 checks.append(name);print('[PASS]',name,flush=True)
def free():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def request(port,method,path,data=None,h=None):
 c=http.client.HTTPConnection('127.0.0.1',port,timeout=5);c.request(method,path,data,h or {});r=c.getresponse();out=(r.status,dict(r.getheaders()),r.read().decode());c.close();return out
def token(body,name='csrf'):return re.search('name="'+name+'" value="([^"]+)"',body).group(1)
