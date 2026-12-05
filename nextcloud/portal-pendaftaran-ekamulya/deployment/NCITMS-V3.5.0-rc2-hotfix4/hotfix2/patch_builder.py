#!/usr/bin/env python3
import hashlib,sys
from pathlib import Path
EXPECTED='39553c16cc9efcc2219acdc218bbc68057db796e7204d4dba307c79a64e4f834'
def patch(raw):
    if hashlib.sha256(raw).hexdigest()!=EXPECTED:raise ValueError('STOP: baseline Builder berbeda')
    s=raw.decode()
    def once(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError('STOP: anchor berbeda')
        s=s.replace(a,b,1)
    once('from zoneinfo import ZoneInfo','from zoneinfo import ZoneInfo\nfrom ncitms_stats import render as render_submission_stats')
    start=s.index("        elif section=='analytics':\n");end=s.index('        msg=',start)
    s=s[:start]+"        elif section=='analytics':\n            body=render_submission_stats(forms)\n"+s[end:]
    once(";stats=c.execute('SELECT * FROM builder_stats ORDER BY day DESC LIMIT 300').fetchall()",'')
    once("cfg=read();count('view');return send_public",'cfg=read();return send_public')
    once("url=g['canonical'](r['url']);count('click',rid);return self.redirect(url)","url=g['canonical'](r['url']);return self.redirect(url)")
    compile(s,'ncitms_builder.py','exec');return s
if __name__=='__main__':Path(sys.argv[2]).write_text(patch(Path(sys.argv[1]).read_bytes()))
