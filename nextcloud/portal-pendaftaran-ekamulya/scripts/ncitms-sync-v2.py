#!/usr/bin/env python3
"""NCITMS Dynamic Schema Sync V2.0. Uses the existing V1 API/auth helper.
Audit is the default; no DELETE requests; no direct database writes.
"""
import argparse
import fcntl
import json
import os
import runpy
import sys
import time
from pathlib import Path
from datetime import datetime, date, timezone, timedelta

STATE = Path('/var/lib/ncitms-sync')
LEGACY = Path('/opt/ncitms-sync/sync.py')
FORM_ID, TABLE_ID = 1, 3
TABLE_UUID = 'REPLACE_WITH_TABLE_UUID'
TABLE_TITLE = 'DATABASE PENDAFTARAN PESERTA LPK EKA MULYA'
F = '/ocs/v2.php/apps/forms/api/v3/forms/1'
T = '/index.php/apps/tables/api/1/tables/3'
ROOT = '/index.php/apps/tables/api/1'
WIB = timezone(timedelta(hours=7))
BASELINE = {
  1:(17,'Nama lengkap','Nama Lengkap'), 2:(18,'Tempat lahir','Tempat Lahir'),
  4:(19,'Tanggal Lahir','Tanggal Lahir'), 9:(20,'Jenis Kelamin','Jenis Kelamin'),
  10:(21,'Kota/Kabupaten domisili','Domisili'), 11:(22,'Nomor WhatsApp','WhatsApp'),
  12:(23,'Email aktif','Email'), 14:(24,'Pendidikan terakhir','Pendidikan'),
  15:(25,'Asal sekolah/perusahaan','Asal Instansi'), 17:(26,'Status pekerjaan','Status Pekerjaan'),
  18:(27,'Program pelatihan','Program Training'), 19:(28,'Motivasi mengikuti pelatihan','Motivasi'),
  20:(29,'Sumber informasi','Sumber Informasi')}
ADMIN = {14,15,16,30,31}
SUPPORTED = {'short','long','date','datetime','time','multiple','multiple_unique','dropdown','linearscale','color','ranking'}
COLUMN_PENDING = STATE / 'pending-column-v2'
ROW_PENDING = STATE / 'pending'

class Error(Exception): pass

def need(ok, message):
    if not ok: raise Error(message)

def log(message):
    print(datetime.now(WIB).isoformat(timespec='seconds'), message, flush=True)

def norm(s): return ' '.join(str(s or '').casefold().split())

def js(v): return json.dumps(v, ensure_ascii=False, separators=(',',':'))

def read_json(v): return json.loads(v) if isinstance(v,str) and v else v

def opts(c):
    v=read_json(c.get('selectionOptions')) or []
    need(isinstance(v,list), f"Format opsi tidak valid CID={c['id']}")
    return [{'id':int(o['id']), 'label':str(o['label'])} for o in v]

def labels(q):
    return [str(o['text']) for o in q.get('options',[]) if o.get('optionType','choice') == 'choice' and str(o.get('text','')).strip()]

def add_options(old, new):
    result=[dict(o) for o in old]
    used={norm(o['label']) for o in old}
    next_id=max((o['id'] for o in old),default=-1)+1
    for label in new:
        if norm(label) not in used:
            result.append({'id':next_id,'label':label})
            used.add(norm(label)); next_id+=1
    return result

def option_id(c,v):
    found=[o['id'] for o in opts(c) if norm(o['label'])==norm(v)]
    need(len(found)==1,f"Pilihan tidak cocok/ambigu CID={c['id']}")
    return found[0]

def title_for(qid,q,cols,cid=None):
    title=str(q.get('text') or '').strip() or f'Pertanyaan {qid}'
    if qid in BASELINE and title == BASELINE[qid][1]: title=BASELINE[qid][2]
    title=title.encode('utf-8')[:175].decode('utf-8','ignore').strip()
    taken={norm(c['title']) for i,c in cols.items() if i!=cid}
    if norm(title) in taken: title+=f' [Q{qid}]'
    need(norm(title) not in taken,f"Judul kolom bentrok QID={qid}")
    return title

def technical(qid): return f'ncitms_f1_q{qid}'

def typed_column(q):
    typ=q['type']; extra=q.get('extraSettings') or {}
    need(isinstance(extra,dict) or extra==[],f"Extra settings tidak dikenal QID={q['id']}")
    if extra==[]: extra={}
    if typ in {'dropdown','multiple_unique'} and not extra.get('allowOtherAnswer') and labels(q):
        return 'selection',''
    if typ=='date' and not extra.get('dateRange'): return 'datetime','date'
    # Multi-answer values are stored as JSON text rather than collapsing choices.
    return 'text','line' if typ in {'short','time','color','linearscale'} else 'long'

def compatible(q,c):
    t,s=c['type'],c.get('subtype') or ''
    if t=='text' and s in {'line','long'}: return True
    if t=='datetime' and s=='date':
        return q['type']=='date' and not (q.get('extraSettings') or {}).get('dateRange')
    if t=='selection' and s=='': return q['type'] in {'multiple','multiple_unique','dropdown'}
    return False

# Keep the whole existing DTO: API v1 update clears several omitted fields.
DTO_KEYS=('title','technicalName','subtype','mandatory','description','numberPrefix','numberSuffix',
 'numberDefault','numberMin','numberMax','numberDecimals','textDefault','textAllowedPattern','textMaxLength',
 'textUnique','datetimeDefault','usergroupMultipleItems','usergroupSelectUsers','usergroupSelectGroups','usergroupSelectTeams')

def update_dto(c,title,options=None):
    need(all(k in c for k in DTO_KEYS),f"Metadata kolom belum lengkap CID={c['id']}")
    d={k:c[k] for k in DTO_KEYS}
    d['title']=title
    d['customSettings']=c.get('customSettings') or []
    d['usergroupShowUserStatus']=c.get('showUserStatus')
    u=c.get('usergroupDefault')
    d['usergroupDefault']=u if isinstance(u,str) or u is None else js(u)
    sd=c.get('selectionDefault')
    d['selectionDefault']=sd if isinstance(sd,str) else js(sd) if sd is not None else None
    if c['type']=='selection' and (c.get('subtype') or '')=='':
        d['selectionOptions']=js(opts(c) if options is None else options)
    else:
        # Preserve selection metadata on other types when present.
        so=c.get('selectionOptions')
        d['selectionOptions']=so if isinstance(so,str) else js(so) if so is not None else None
    return d

def create_dto(q,title):
    t,s=typed_column(q)
    return dict(title=title,technicalName=technical(int(q['id'])),type=t,subtype=s,mandatory=False,
      description='NCITMS Forms ID 1, QID '+str(q['id']),numberPrefix='',numberSuffix='',
      numberDefault=None,numberMin=None,numberMax=None,numberDecimals=0,textDefault=None,
      textAllowedPattern=None,textMaxLength=None,textUnique=False,datetimeDefault=None,
      selectionOptions=js(add_options([],labels(q))) if t=='selection' else '[]',selectionDefault=None,
      usergroupDefault=None,usergroupMultipleItems=False,usergroupSelectUsers=False,usergroupSelectGroups=False,
      usergroupSelectTeams=False,usergroupShowUserStatus=False,selectedViewIds=[],customSettings=[])

def mark(path,text):
    with path.open('x') as f:
        f.write(str(text)); f.flush(); os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)

def get_columns(api):
    cols={int(c['id']):c for c in api(T+'/columns')}
    need(all(int(c['tableId'])==TABLE_ID for c in cols.values()),'Kolom bukan milik tabel tujuan')
    return cols

def map_columns(api,questions,cols,apply):
    actions=0; mapping={}; blocked={}
    by_tech={}
    for c in cols.values():
        key=c.get('technicalName')
        if key and str(key).startswith('ncitms_f1_q'):
            need(key not in by_tech,'Technical name duplikat')
            by_tech[key]=int(c['id'])
    if COLUMN_PENDING.exists():
        key=COLUMN_PENDING.read_text().strip()
        need(key in by_tech,'POST kolom sebelumnya belum pasti; periksa pending-column-v2')
        log('[RECOVER] Kolom pending sudah ditemukan')
        if apply: COLUMN_PENDING.unlink()
    for qid,(cid,_,_) in BASELINE.items():
        if qid not in questions: log(f'[RETAIN] QID={qid} dihapus; CID={cid} tidak dihapus')
    for key,cid in by_tech.items():
        if key not in {technical(qid) for qid in questions}: log(f'[RETAIN] Kolom dinamis CID={cid} tidak dihapus')
    for qid,q in sorted(questions.items(),key=lambda item:int(item[1]['order'])):
        if q['type'] not in SUPPORTED:
            blocked[qid]=f"Tipe {q['type']} perlu integrasi khusus"
            log(f'[WARN] QID={qid} {blocked[qid]}'); continue
        if qid in BASELINE:
            cid=BASELINE[qid][0]
            if cid not in cols:
                blocked[qid]='Kolom lama hilang, periksa backup'
                log(f'[WARN] QID={qid} {blocked[qid]}'); continue
        else: cid=by_tech.get(technical(qid))
        title=title_for(qid,q,cols,cid)
        if cid is None:
            d=create_dto(q,title)
            log(f"[CREATE COLUMN] QID={qid} | {title} | {d['type']}/{d['subtype']}")
            actions+=1
            if apply:
                mark(COLUMN_PENDING,technical(qid))
                result=api(T+'/columns','POST',d)
                cid=int(result['id']); fresh=get_columns(api)
                need(cid in fresh and fresh[cid].get('technicalName')==technical(qid),'Verifikasi kolom baru gagal')
                need(fresh[cid]['type']==d['type'] and (fresh[cid].get('subtype') or '')==d['subtype'],'Tipe kolom baru tidak sesuai')
                need(fresh[cid]['title']==title,'Judul kolom baru berbeda')
                if d['type']=='selection': need(opts(fresh[cid])==json.loads(d['selectionOptions']),'Opsi kolom baru berbeda')
                cols.update(fresh); COLUMN_PENDING.unlink()
            else:
                cid=-qid
                cols[cid]=dict(d,id=cid,tableId=TABLE_ID)
        c=cols[cid]
        if not compatible(q,c):
            blocked[qid]=f"Tipe {q['type']} tidak kompatibel dengan CID={cid}"
            log(f'[WARN] QID={qid} {blocked[qid]}'); continue
        mapping[qid]=cid
        old_options=opts(c) if c['type']=='selection' else []
        new_options=add_options(old_options,labels(q)) if c['type']=='selection' else []
        if c['title']!=title or new_options!=old_options:
            log(f"[UPDATE COLUMN] QID={qid} CID={cid} | {c['title']} -> {title} | opsi baru={len(new_options)-len(old_options)}")
            actions+=1
            if apply:
                d=update_dto(c,title,new_options if c['type']=='selection' else None)
                api(ROOT+f'/columns/{cid}','PUT',d)
                fresh=get_columns(api)[cid]
                need(fresh['title']==title and fresh['type']==c['type'] and (fresh.get('subtype') or '')==(c.get('subtype') or ''),'Verifikasi pembaruan kolom gagal')
                if c['type']=='selection': need(opts(fresh)==new_options,'Verifikasi opsi gagal')
                cols[cid]=fresh
            else:
                cols[cid]=dict(c,title=title,selectionOptions=new_options if c['type']=='selection' else c.get('selectionOptions'))
        else: log(f"[MAP] QID={qid} -> CID={cid} | {q['text']} | {q['type']} -> {c['type']}/{c.get('subtype') or ''}")
    need(len(set(mapping.values()))==len(mapping),'Pemetaan kolom tidak unik')
    need(not(set(mapping.values()) & ADMIN),'Pemetaan mengenai kolom administratif')
    return mapping,blocked,actions

def cells(row): return {int(c['columnId']):c.get('value') for c in row['data']}

def answer_value(vals,c):
    if c['type']=='selection':
        need(len(vals)==1,f"Jawaban ganda tidak muat pada pilihan tunggal CID={c['id']}")
        return option_id(c,vals[0])
    if c['type']=='datetime':
        need(len(vals)==1,f"Rentang tanggal tidak kompatibel CID={c['id']}")
        try: return date.fromisoformat(vals[0]).isoformat()
        except ValueError: raise Error(f"Tanggal tidak valid CID={c['id']}") from None
    value=vals[0] if len(vals)==1 else js(vals)
    maxlen=c.get('textMaxLength')
    if maxlen: need(len(value)<=int(maxlen),f"Jawaban melebihi batas CID={c['id']}")
    return value

def data_for(sub,questions,mapping,blocked,cols):
    answers={}
    for a in sub['answers']:
        qid=int(a['questionId']); value=a.get('text')
        if qid not in questions: continue # historical question not erased in Tables
        if value is None or str(value).strip()=='': continue
        need(isinstance(value,(str,int,float)),f"Format jawaban khusus QID={qid}")
        answers.setdefault(qid,[]).append(str(value))
    # Never silently drop an unsupported answer.
    for qid in answers:
        need(qid not in blocked and qid in mapping,f"Jawaban belum dapat dipetakan QID={qid}")
    return {mapping[qid]:answer_value(vals,cols[mapping[qid]]) for qid,vals in answers.items()}

def eq(a,b): return a is not None and b is not None and str(a)==str(b)

def empty(v): return v is None or (isinstance(v,str) and not v.strip())

def verify(row,expected):
    need(int(row['tableId'])==TABLE_ID,'Row bukan milik tabel tujuan')
    actual=cells(row)
    diff=[cid for cid,v in expected.items() if not eq(actual.get(cid),v)]
    need(not diff,f'Verifikasi nilai gagal CID={diff}')

def create_row_data(sub,source,cols):
    sid=int(sub['id']); dt=datetime.fromtimestamp(int(sub['timestamp']),WIB)
    return {14:str(sid),15:f'EM-{dt:%Y}-{sid:06d}',16:dt.strftime('%Y-%m-%d %H:%M'),31:option_id(cols[31],'Pendaftaran Baru'),**source}

def execute(api,pages,apply,overwrite):
    # Keep a single virtual plan available for dry-run payload validation.
    form=api(F); table=api(T)
    need(int(form['id'])==FORM_ID and int(table['id'])==TABLE_ID,'Identitas Form/Table berbeda')
    need(table.get('uuid')==TABLE_UUID if table.get('uuid') else table.get('title')==TABLE_TITLE,'Tabel tujuan berbeda dari audit')
    need(not table.get('archived',False),'Tabel tujuan diarsipkan')
    questions={int(q['id']):q for q in form['questions'] if int(q.get('order') or 0)>0}
    cols=get_columns(api)
    need({14,15,16,31}.issubset(cols),'Kolom administratif hilang')
    need(norm(cols[14]['title'])=='id submission' and cols[14]['type']=='text','Kolom ID Submission berubah')
    need(cols[15]['type']=='text' and cols[16]['type']=='datetime' and not cols[16].get('subtype') and cols[31]['type']=='selection' and not cols[31].get('subtype'),'Tipe kolom administratif berubah')
    option_id(cols[31],'Pendaftaran Baru')
    submissions=pages(F+'/submissions','submissions'); rows=pages(T+'/rows')
    count=form.get('submissionCount')
    if isinstance(count,int): need(count==len(submissions),'Jumlah submission API berubah saat dibaca; ulangi audit')
    existing={}
    for row in rows:
        need(int(row['tableId'])==TABLE_ID,'Row di luar tabel tujuan')
        v=cells(row).get(14); key=str(v or '').strip()
        if not key: log(f"[RETAIN] ROW={row['id']} tanpa SID (manual)"); continue
        need(key.isdigit(),f"SID tidak valid ROW={row['id']}")
        key=str(int(key)); need(key not in existing,f'SID duplikat={key}'); existing[key]=row
    sids={str(int(s['id'])) for s in submissions}
    log(f'Forms={len(submissions)} | Tables={len(rows)} | SID cocok={len(sids & set(existing))} | belum masuk={len(sids-set(existing))}')
    for sid in sorted(set(existing)-sids): log(f'[RETAIN] SID={sid} tidak ada lagi di Forms')
    if ROW_PENDING.exists():
        sid=ROW_PENDING.read_text().strip()
        need(sid in existing,'POST row sebelumnya belum pasti; periksa file pending')
        raise Error(f'SID={sid} pending sudah punya row; verifikasi isi sebelum menghapus marker secara manual')
    virtual=dict(cols)
    mapping,blocked,changes=map_columns(api,questions,virtual,False)
    log(f'Skema: aktif={len(questions)} | terpetakan={len(mapping)} | tindakan={changes} | tipe bermasalah={len(blocked)}')
    if apply:
        if changes or COLUMN_PENDING.exists():
            mapping,blocked,_=map_columns(api,questions,cols,True)
            cols=get_columns(api)
        else: cols=virtual
    else: cols=virtual
    creates=updates=skips=conflicts=errors=0
    for sub in sorted(submissions,key=lambda s:int(s['id'])):
        sid=int(sub['id']); row=existing.get(str(sid))
        try: source=data_for(sub,questions,mapping,blocked,cols)
        except Error as e:
            errors+=1; log(f'[BLOCKED] SID={sid} | {e}'); continue
        if row is None:
            d=create_row_data(sub,source,cols)
            log(f'[CREATE ROW] SID={sid} | kolom={len(d)}')
            if apply:
                mark(ROW_PENDING,sid)
                result=api(T+'/rows','POST',{'data':d})
                rid=int(result['id']); saved=api(ROOT+f'/rows/{rid}')
                verify(saved,d); ROW_PENDING.unlink(); log(f'[PASS] SID={sid} -> ROW={rid}')
            creates+=1
        else:
            old=cells(row); delta={}; differs=[]
            for cid,value in source.items():
                if eq(old.get(cid),value): continue
                if empty(old.get(cid)) or overwrite: delta[cid]=value
                else: differs.append(cid)
            if differs:
                conflicts+=len(differs); log(f'[REVIEW] SID={sid} nilai lama dipertahankan CID={differs}')
            if delta:
                rid=int(row['id']); log(f'[UPDATE ROW] SID={sid} ROW={rid} CID={list(delta)}')
                if apply:
                    # Re-read before writing to reduce risk of concurrent manual edits.
                    latest=api(ROOT+f'/rows/{rid}'); latest_cells=cells(latest)
                    need(int(latest['tableId'])==TABLE_ID and str(latest_cells.get(14))==str(sid),'Identitas row berubah')
                    need(all(eq(latest_cells.get(cid),old.get(cid)) or (empty(latest_cells.get(cid)) and empty(old.get(cid))) for cid in delta),'Row diubah bersamaan; ulangi')
                    api(ROOT+f'/rows/{rid}','PUT',{'data':delta})
                    verify(api(ROOT+f'/rows/{rid}'),delta)
                updates+=1
            else: skips+=1
    log(f'SUMMARY | SCHEMA={changes} CREATE={creates} UPDATE={updates} SKIP={skips} CONFLICT={conflicts} BLOCKED={errors} UNSUPPORTED={len(blocked)}')
    if not apply: log('AUDIT: tidak ada perubahan pada Forms/Tables')
    return 2 if errors or blocked else 0

def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--audit',action='store_true')
    mode.add_argument('--apply',action='store_true')
    parser.add_argument('--update-existing',action='store_true',help='Timpa nilai sumber yang berbeda, bukan kolom admin')
    args=parser.parse_args()
    old=runpy.run_path(str(LEGACY),run_name='ncitms_legacy_api')
    need(old.get('FORM_ID')==FORM_ID and old.get('TABLE_ID')==TABLE_ID,'Konfigurasi V1 tidak sesuai')
    api,pages=old['api'],old['pages']
    log('NCITMS SYNC V2.0 | '+('APPLY' if args.apply else 'AUDIT'))
    with (STATE/'sync.lock').open('a') as lock:
        for _ in range(20):
            try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB); break
            except BlockingIOError: time.sleep(0.5)
        else: raise Error('Sinkronisasi sedang berjalan; ulangi audit')
        return execute(api,pages,args.apply,args.update_existing)

if __name__=='__main__':
    try: sys.exit(main())
    except Error as e: log('[ERROR] '+str(e)); sys.exit(1)
    except Exception as e:
        # Legacy SyncError messages contain HTTP codes/paths, never response values.
        log('[ERROR] '+(str(e) if type(e).__name__=='SyncError' else type(e).__name__)); sys.exit(1)
