#!/usr/bin/env bash
set -euo pipefail
umask 077

[ "$(hostname -s)" = "registration-host" ] || {
    echo "STOP: Server tidak sesuai"
    exit 1
}

echo "===== INSTALL NCITMS SYNC V1.0 ====="

for FILE in \
    /opt/ncitms-sync \
    /etc/ncitms-sync \
    /var/lib/ncitms-sync \
    /etc/systemd/system/ncitms-sync.service \
    /etc/systemd/system/ncitms-sync.timer
do
    if [ -e "$FILE" ]; then
        echo "STOP: Sudah tersedia $FILE"
        exit 1
    fi
done

command -v python3 >/dev/null

if getent passwd ncitms-sync >/dev/null; then
    echo "STOP: Akun ncitms-sync sudah tersedia"
    exit 1
fi

echo
read -rp "Username Nextcloud [admin]: " NC_USER </dev/tty
NC_USER="${NC_USER:-admin}"

read -rsp "App Password Nextcloud: " NC_PASS </dev/tty
echo

[ -n "$NC_PASS" ] || {
    echo "STOP: App Password kosong"
    exit 1
}

useradd --system --user-group --no-create-home \
    --shell /usr/sbin/nologin ncitms-sync

install -d -m 0755 /opt/ncitms-sync
install -d -m 0750 -o root -g ncitms-sync /etc/ncitms-sync
install -d -m 0700 -o ncitms-sync -g ncitms-sync \
    /var/lib/ncitms-sync

printf '%s\n%s\n' "$NC_USER" "$NC_PASS" \
    > /etc/ncitms-sync/auth

chown root:ncitms-sync /etc/ncitms-sync/auth
chmod 0640 /etc/ncitms-sync/auth

unset NC_PASS NC_USER

cat > /opt/ncitms-sync/sync.py <<'PYTHON'
#!/usr/bin/env python3

import os
import sys
import json
import base64
import fcntl
from pathlib import Path
from datetime import datetime, date, timezone, timedelta
from urllib.request import (
    Request, build_opener, HTTPRedirectHandler
)
from urllib.error import HTTPError, URLError

BASE = "https://nextcloud.example.com"
FORM_ID = 1
TABLE_ID = 3
WIB = timezone(timedelta(hours=7))

STATE = Path("/var/lib/ncitms-sync")
PENDING = STATE / "pending"

FORM_TITLE = (
    "FORMULIR PENDAFTARAN PESERTA "
    "PELATIHAN LPK EKA MULYA"
)

TABLE_TITLE = (
    "DATABASE PENDAFTARAN PESERTA LPK EKA MULYA"
)

FORM_API = (
    f"/ocs/v2.php/apps/forms/api/v3/forms/{FORM_ID}"
)

TABLE_API = (
    f"/index.php/apps/tables/api/1/tables/{TABLE_ID}"
)

MAPPING = {
    1: 17,
    2: 18,
    4: 19,
    9: 20,
    10: 21,
    11: 22,
    12: 23,
    14: 24,
    15: 25,
    17: 26,
    18: 27,
    19: 28,
    20: 29,
}

EXPECTED_TYPES = {
    1: {"short"},
    2: {"short"},
    4: {"date"},
    9: {"multiple", "multiple_unique", "dropdown"},
    10: {"short"},
    11: {"short"},
    12: {"short"},
    14: {"dropdown"},
    15: {"short"},
    17: {"dropdown"},
    18: {"dropdown"},
    19: {"long"},
    20: {"dropdown"},
}

SELECTION_IDS = {20, 24, 26, 29, 31}
TEXT_IDS = {14, 15, 17, 18, 21, 22, 23, 25, 27, 28}

class SyncError(Exception):
    pass

def log(message):
    timestamp = datetime.now(WIB).isoformat(
        timespec="seconds"
    )
    print(timestamp, message, flush=True)

def require(condition, message):
    if not condition:
        raise SyncError(message)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

OPENER = build_opener(NoRedirect())

user, password = Path(
    "/etc/ncitms-sync/auth"
).read_text().splitlines()

AUTH = base64.b64encode(
    f"{user}:{password}".encode()
).decode()

def api(path, method="GET", payload=None):
    headers = {
        "Authorization": "Basic " + AUTH,
        "OCS-APIRequest": "true",
        "Accept": "application/json",
        "User-Agent": "NCITMS-Sync/1.0",
        "Cache-Control": "no-cache"
    }

    body = None

    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(
            payload, ensure_ascii=False
        ).encode("utf-8")

    request = Request(
        BASE + path,
        data=body,
        headers=headers,
        method=method
    )

    try:
        with OPENER.open(request, timeout=30) as res:
            data = json.load(res)
    except HTTPError as e:
        raise SyncError(
            f"HTTP {e.code}: {method} {path}"
        ) from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise SyncError(
            f"Koneksi/respons gagal: {method} {path}"
        ) from None

    if isinstance(data, dict) and "ocs" in data:
        ocs = data["ocs"]
        meta = ocs.get("meta", {})

        require(
            str(meta.get("statuscode")) in ("100", "200"),
            f"OCS API gagal: {method} {path}"
        )

        return ocs["data"]

    return data

def pages(path, key=None):
    output = []
    seen = set()
    offset = 0
    limit = 100

    while True:
        result = api(
            f"{path}?limit={limit}&offset={offset}"
        )

        batch = result[key] if key else result

        require(
            isinstance(batch, list),
            "Format pagination tidak sesuai"
        )

        if not batch:
            break

        for item in batch:
            item_id = int(item["id"])

            require(
                item_id not in seen,
                "Pagination berubah atau ID ganda"
            )

            seen.add(item_id)
            output.append(item)

        offset += len(batch)

    return output

def norm(value):
    return " ".join(
        str(value).strip().casefold().split()
    )

def select_id(column, label):
    opts = column.get("selectionOptions") or []

    if isinstance(opts, str):
        opts = json.loads(opts)

    found = [
        option["id"]
        for option in opts
        if norm(option["label"]) == norm(label)
    ]

    require(
        len(found) == 1,
        f"Pilihan tidak cocok di CID={column['id']}"
    )

    return int(found[0])

def cells(row):
    return {
        int(cell["columnId"]): cell.get("value")
        for cell in row["data"]
    }

def validate_schema(questions, columns):
    require(
        set(questions) == set(MAPPING),
        "Struktur Forms berubah; periksa pemetaan QID"
    )

    for qid, types in EXPECTED_TYPES.items():
        require(
            questions[qid]["type"] in types,
            f"Tipe pertanyaan berubah QID={qid}"
        )

    required = TEXT_IDS | SELECTION_IDS | {16, 19, 30}

    require(
        required.issubset(columns),
        "Ada kolom Tables yang hilang"
    )

    for cid in TEXT_IDS:
        require(
            columns[cid]["type"] == "text",
            f"Tipe teks berubah CID={cid}"
        )

    for cid in SELECTION_IDS:
        col = columns[cid]
        require(
            col["type"] == "selection"
            and not col.get("subtype"),
            f"Tipe selection berubah CID={cid}"
        )

    require(
        columns[16]["type"] == "datetime"
        and not columns[16].get("subtype"),
        "Format Tanggal Daftar berubah"
    )

    require(
        columns[19]["type"] == "datetime"
        and columns[19].get("subtype") == "date",
        "Format Tanggal Lahir berubah"
    )

    require(
        columns[30]["type"] == "selection"
        and columns[30].get("subtype") == "check",
        "Format persetujuan privasi berubah"
    )

    require(
        norm(columns[14]["title"]) == "id submission",
        "CID 14 bukan lagi ID Submission"
    )

    # Periksa kompatibilitas seluruh opsi Forms
    for qid in (9, 14, 17, 20):
        cid = MAPPING[qid]

        for option in questions[qid].get("options", []):
            if option.get("optionType", "choice") != "choice":
                continue

            select_id(columns[cid], option["text"])

def make_payload(sub, questions, columns):
    sid = int(sub["id"])
    answers = {}

    for ans in sub["answers"]:
        qid = int(ans["questionId"])

        if qid in MAPPING:
            answers.setdefault(qid, []).append(ans["text"])

    timestamp = datetime.fromtimestamp(
        int(sub["timestamp"]), WIB
    )

    data = {
        14: str(sid),
        15: f"EM-{timestamp:%Y}-{sid:06d}",
        16: timestamp.strftime("%Y-%m-%d %H:%M"),
        31: select_id(
            columns[31], "Pendaftaran Baru"
        )
    }

    for qid, cid in MAPPING.items():
        values = [
            str(v)
            for v in answers.get(qid, [])
            if v is not None and str(v).strip()
        ]

        required = questions[qid].get("isRequired", False)

        require(
            values or not required,
            f"SID={sid} jawaban wajib kosong QID={qid}"
        )

        if not values:
            continue

        require(
            len(values) == 1,
            f"SID={sid} jawaban ganda QID={qid}"
        )

        value = values[0]

        if cid == 19:
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                raise SyncError(
                    f"SID={sid} format tanggal lahir tidak valid"
                ) from None

        elif cid in SELECTION_IDS:
            value = select_id(columns[cid], value)

        data[cid] = value

    # CID 30 tidak diisi setuju.
    # Form saat ini belum memiliki pertanyaan persetujuan.

    return data

def verify(row, expected):
    actual = cells(row)

    require(
        int(row["tableId"]) == TABLE_ID,
        "Row tersimpan pada tabel yang salah"
    )

    mismatch = [
        cid
        for cid, value in expected.items()
        if str(actual.get(cid)) != str(value)
    ]

    require(
        not mismatch,
        f"Verifikasi gagal pada CID={mismatch}"
    )

def main():
    apply = "--apply" in sys.argv

    only = None
    if "--submission" in sys.argv:
        idx = sys.argv.index("--submission")
        only = int(sys.argv[idx + 1])

    mode = "APPLY" if apply else "DRY RUN"

    log(f"NCITMS SYNC V1.0 | {mode}")

    form = api(FORM_API)
    table = api(TABLE_API)

    require(
        int(form["id"]) == FORM_ID
        and form["title"] == FORM_TITLE,
        "Identitas Form tidak sesuai"
    )

    require(
        int(table["id"]) == TABLE_ID
        and table["title"] == TABLE_TITLE,
        "Identitas Tables tidak sesuai"
    )

    questions = {
        int(q["id"]): q
        for q in form["questions"]
        if int(q.get("order") or 0) > 0
    }

    columns = {
        int(c["id"]): c
        for c in api(TABLE_API + "/columns")
    }

    validate_schema(questions, columns)

    submissions = pages(
        FORM_API + "/submissions",
        "submissions"
    )

    rows = pages(TABLE_API + "/rows")

    log(f"Forms: {len(submissions)} submission")
    log(f"Tables: {len(rows)} row")
    log("Pemetaan struktur: 13/13")

    existing = {}

    for row in rows:
        value = cells(row).get(14)

        if value is None or not str(value).strip():
            raise SyncError(
                f"ROW={row['id']} tidak memiliki ID Submission"
            )

        key = str(value).strip()

        require(
            key not in existing,
            f"ID Submission ganda: {key}"
        )

        existing[key] = row

    if PENDING.exists():
        pending_sid = PENDING.read_text().strip()

        matches = [
            s for s in submissions
            if str(s["id"]) == pending_sid
        ]

        require(
            len(matches) == 1
            and pending_sid in existing,
            f"POST sebelumnya belum pasti. "
            f"Periksa SID={pending_sid} sebelum retry."
        )

        verify(
            existing[pending_sid],
            make_payload(matches[0], questions, columns)
        )

        if apply:
            PENDING.unlink()

        log(f"SID={pending_sid} transaksi terverifikasi")

    created = 0
    skipped = 0
    ready = 0

    for sub in sorted(
        submissions, key=lambda s: int(s["id"])
    ):
        sid = int(sub["id"])

        if only is not None and sid != only:
            continue

        if str(sid) in existing:
            skipped += 1
            log(f"[SKIP] SID={sid} sudah tersimpan")
            continue

        data = make_payload(sub, questions, columns)
        ready += 1

        if not apply:
            log(
                f"[READY] SID={sid} | "
                f"{len(data)} kolom siap dikirim"
            )
            continue

        # Simpan penanda sebelum POST.
        # Mencegah retry buta jika koneksi terputus.
        with PENDING.open("x") as f:
            f.write(str(sid))
            f.flush()
            os.fsync(f.fileno())

        result = api(
            TABLE_API + "/rows",
            method="POST",
            payload={"data": data}
        )

        row_id = int(result["id"])

        saved = api(
            f"/index.php/apps/tables/api/1/rows/{row_id}"
        )

        verify(saved, data)

        PENDING.unlink()

        existing[str(sid)] = saved
        created += 1

        log(f"[PASS] SID={sid} -> ROW={row_id}")

    log(
        f"SUMMARY | READY={ready} "
        f"CREATED={created} SKIPPED={skipped}"
    )

    if not apply:
        log("DRY RUN: Tidak ada data yang diubah")

if __name__ == "__main__":
    try:
        with (STATE / "sync.lock").open("a") as lock:
            fcntl.flock(
                lock, fcntl.LOCK_EX | fcntl.LOCK_NB
            )
            main()

    except BlockingIOError:
        log("STOP: Sinkronisasi lain sedang berjalan")
        sys.exit(1)

    except SyncError as e:
        log(f"[ERROR] {e}")
        sys.exit(1)

    except Exception as e:
        log(
            f"[ERROR] {type(e).__name__}. "
            "Detail disembunyikan demi privasi."
        )
        sys.exit(1)
PYTHON

chmod 0755 /opt/ncitms-sync/sync.py

python3 -m py_compile /opt/ncitms-sync/sync.py

cat > /etc/systemd/system/ncitms-sync.service <<'SERVICE'
[Unit]
Description=NCITMS Nextcloud Forms to Tables Sync
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=ncitms-sync
Group=ncitms-sync
ExecStart=/usr/bin/python3 /opt/ncitms-sync/sync.py --apply
Environment=PYTHONUNBUFFERED=1
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/ncitms-sync
TimeoutStartSec=300
SERVICE

cat > /etc/systemd/system/ncitms-sync.timer <<'TIMER'
[Unit]
Description=NCITMS Sync Every 30 Seconds

[Timer]
OnBootSec=30s
OnUnitInactiveSec=30s
AccuracySec=1s
Unit=ncitms-sync.service

[Install]
WantedBy=timers.target
TIMER

chmod 0644 /etc/systemd/system/ncitms-sync.service
chmod 0644 /etc/systemd/system/ncitms-sync.timer

systemctl daemon-reload

echo
echo "===== DRY RUN ====="

runuser -u ncitms-sync -- \
    python3 /opt/ncitms-sync/sync.py

echo
echo "===== INSTALASI SELESAI ====="
echo "Timer belum diaktifkan."
echo "Tidak ada data peserta yang ditulis."
