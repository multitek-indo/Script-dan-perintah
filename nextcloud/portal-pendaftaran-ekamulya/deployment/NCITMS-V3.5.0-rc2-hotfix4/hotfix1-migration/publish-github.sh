#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export GIT_PAGER=cat GIT_TERMINAL_PROMPT=0
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=${1:-/home/office/ncitms-github-public-push/repository}
TARGET=nextcloud/portal-pendaftaran-ekamulya/deployment/ncitms-production-migration-rc2-hotfix1
[[ -t 0 ]] || { echo 'Jalankan dari terminal interaktif.'; exit 1; }
[[ -f $HERE/PACKAGE-SHA256SUMS ]]
(cd "$HERE"; sha256sum -c PACKAGE-SHA256SUMS)
cd "$REPO"
[[ -z $(git status --porcelain) ]] || { echo 'STOP: working tree tidak bersih.'; exit 1; }
remote=$(git remote get-url origin)
case "$remote" in https://github.com/multitek-indo/Script-dan-perintah.git|https://github.com/multitek-indo/Script-dan-perintah|git@github.com:multitek-indo/Script-dan-perintah.git) ;; *) echo 'STOP: remote tidak sesuai'; exit 1;; esac
git switch main
timeout 90s git pull --ff-only origin main
[[ ! -e $TARGET && ! -L $TARGET ]] || { echo 'STOP: direktori migration RC2 sudah ada'; exit 1; }
python3 - "$HERE" "$TARGET" <<'PY'
import sys,re,shutil
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);entries=[]
for line in (src/'PACKAGE-SHA256SUMS').read_text().splitlines():
    digest,rel=line.split('  ',1);p=Path(rel)
    if not re.fullmatch(r'[0-9a-f]{64}',digest) or p.is_absolute() or '..' in p.parts or '.git' in p.parts or not (src/p).is_file() or any(x.is_symlink() for x in [src/p,*[src/q for q in p.parents]]):raise SystemExit('Invalid manifest path')
    entries.append(p)
entries.append(Path('PACKAGE-SHA256SUMS'))
for p in entries:
    (dst/p).parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/p,dst/p)
PY
git add -- "$TARGET"
git -c core.whitespace=-blank-at-eol diff --cached --check -- "$TARGET/tests/fixtures/ncitms_builder.py"
git diff --cached --check -- "$TARGET" ":(exclude)$TARGET/tests/fixtures/ncitms_builder.py"
git --no-pager diff --cached --stat
printf '\nReview perubahan dengan git diff --cached dari terminal lain. Tidak mengunggah data runtime.\n'
read -rp 'Ketik PUBLISH untuk commit dan push, selain itu berhenti: ' ACK
[[ $ACK == PUBLISH ]] || { echo 'Berhenti; file tetap staged.'; exit 0; }
command -v gh >/dev/null || { echo 'STOP: gh dibutuhkan untuk identitas commit; commit manual jika perlu.'; exit 1; }
read -r login uid < <(gh api user --jq '.login + " " + (.id|tostring)')
[[ $login == multitek-indo && $uid =~ ^[0-9]+$ ]] || { echo 'STOP: akun GitHub tidak sesuai.'; exit 1; }
git -c user.name="$login" -c user.email="$uid+$login@users.noreply.github.com" commit -m 'feat(ncitms): fix RC2 migration runtime directory and rollback startup' -- "$TARGET"
timeout 120s git push origin main
git --no-pager log -1 --oneline
git status --short
