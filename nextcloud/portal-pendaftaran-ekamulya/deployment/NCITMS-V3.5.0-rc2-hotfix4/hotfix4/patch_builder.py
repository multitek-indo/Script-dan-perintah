#!/usr/bin/env python3
"""Strict additive patch for the exact Hotfix 2/3 Portal Builder baseline."""
import hashlib
import sys
from pathlib import Path

EXPECTED = '24b0a1050981d939bb753a40173e14cb8cd9ea3468810bf93bd40cc75278d756'

VISITS = '''    def visit_stats():
        today=now().date()
        first=(today-dt.timedelta(days=89)).isoformat()
        last=today.isoformat()
        try:
            with db() as c:
                rows=c.execute("SELECT day, SUM(count) AS total FROM builder_stats WHERE kind='view' AND fid=0 AND day BETWEEN ? AND ? GROUP BY day ORDER BY day DESC",(first,last)).fetchall()
        except sqlite3.Error:
            return '<h3>Kunjungan portal (pageview)</h3><p>Data kunjungan belum tersedia.</p>'
        total=sum(r['total'] for r in rows)
        daily={r['day']:r['total'] for r in rows}
        peak=max([r['total'] for r in rows]+[1])
        detail=''.join(f'<tr><td>{e(r["day"])}</td><td>{r["total"]} <span class="builder-bar" style="width:{round(80*r["total"]/peak)}px"></span></td></tr>' for r in rows)
        if not detail:detail='<tr><td colspan="2">Belum ada kunjungan tercatat dalam periode ini.</td></tr>'
        return ('<h3>Kunjungan portal (pageview)</h3>'
                '<p>Jumlah halaman beranda yang dibuka, bukan pengunjung unik. Refresh dapat menambah kunjungan. Data agregat WIB; tidak menggunakan IP atau cookie untuk analytics.</p>'
                f'<p><strong>Kunjungan hari ini: {daily.get(last,0)}</strong> · <strong>Total kunjungan 90 hari: {total}</strong></p>'
                '<p>Hanya kunjungan yang tercatat; periode saat penghitung nonaktif tidak dapat dipulihkan.</p>'
                '<div class="builder-table"><table><tr><th>Tanggal (WIB)</th><th>Pageview</th></tr>'+detail+'</table></div>')
'''

def patch(raw):
    if hashlib.sha256(raw).hexdigest()!=EXPECTED:
        raise ValueError('STOP: baseline Builder bukan Hotfix 2/3 yang didukung (jangan timpa kode produksi).')
    s=raw.decode('utf-8')
    def once(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError('STOP: anchor berbeda')
        s=s.replace(a,b,1)
    once('    def page(title,content,admin=False,user=None):\n',VISITS+'    def page(title,content,admin=False,user=None):\n')
    once('            body=render_submission_stats(forms)\n', '''            body=visit_stats()+'<hr><h3>Respons formulir terkirim (Nextcloud)</h3><p>Angka respons mengikuti tautan Nextcloud yang disimpan pada portal, bukan nama label. Pastikan judul dan tujuan tautan sesuai.</p>'+render_submission_stats(forms)
''')
    once("                cfg=read();return send_public(self,public(cfg,query=query),503 if cfg['maintenance'] else 200)","""                cfg=read();body=public(cfg,query=query)
                if not cfg['maintenance']:count('view')
                return send_public(self,body,503 if cfg['maintenance'] else 200)""")
    compile(s,'ncitms_builder.py','exec')
    return s

if __name__=='__main__':
    try:Path(sys.argv[2]).write_text(patch(Path(sys.argv[1]).read_bytes()),encoding='utf-8')
    except (ValueError,OSError) as e:raise SystemExit(str(e))
