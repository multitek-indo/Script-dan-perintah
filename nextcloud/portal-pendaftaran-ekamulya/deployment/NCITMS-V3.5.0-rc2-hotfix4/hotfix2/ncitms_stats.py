#!/usr/bin/env python3
"""Render only verified Nextcloud submission counts. No network in Hub."""
import datetime as dt
import hashlib
import html
import json
from pathlib import Path
from zoneinfo import ZoneInfo

SNAPSHOT=Path('/var/lib/ncitms-submission-stats/snapshot.json')
TZ=ZoneInfo('Asia/Jakarta')
def fingerprint(url):
    return hashlib.sha256(url.strip().encode()).hexdigest()

def render(forms, path=SNAPSHOT, now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    try:
        data=json.loads(path.read_text())
        stamp=dt.datetime.fromisoformat(data['checked_at'])
        if stamp.tzinfo is None or not 0 <= (now-stamp).total_seconds() <= 180:
            raise ValueError('stale')
        rows=data['forms']
        if not isinstance(rows,dict): raise ValueError('invalid')
        label=stamp.astimezone(TZ).strftime('%d-%m-%Y %H:%M:%S WIB')
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        rows={};label='Belum tersedia atau sinkronisasi kedaluwarsa'
    out=[];seen=set();total=0;complete=True
    for f in forms:
        r=rows.get(str(f['id']),{})
        n=r.get('count') if isinstance(r,dict) and r.get('url_sha256')==fingerprint(f['url']) else None
        nid=r.get('nextcloud_id') if isinstance(r,dict) else None
        valid=type(n) is int and n>=0 and type(nid) is int and nid>0
        if valid:
            status='Terverifikasi';value=str(n)
            if nid not in seen: total+=n;seen.add(nid)
        else:
            value='—';status='Belum terverifikasi';complete=False
        out.append('<tr><td>'+html.escape(str(f['title']))+'</td><td>'+value+'</td><td>'+status+'</td></tr>')
    summary=str(total) if complete else 'Belum tersedia (sinkronisasi belum lengkap)'
    return ('<p>Hanya respons yang tersimpan di Nextcloud Forms. Klik, pageview, dan draft tidak dihitung. '
            'Jumlah kumulatif respons saat ini, bukan peserta unik. Respons yang dihapus tidak lagi dihitung.</p>'
            '<p><strong>Total respons seluruh formulir: '+summary+'</strong></p><p>Sinkronisasi: '+html.escape(label)+'</p>'
            '<div class="builder-table"><table><tr><th>Formulir</th><th>Respons terkirim</th><th>Status</th></tr>'+''.join(out)+'</table></div>')
