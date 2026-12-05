#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
export GIT_PAGER=cat
HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=multitek-indo/Script-dan-perintah
TAG=ncitms-v3.5.0-rc2-hotfix4
TARGET=nextcloud/portal-pendaftaran-ekamulya/deployment/NCITMS-V3.5.0-rc2-hotfix4
[[ $# == 1 && -t 0 ]] || { echo 'Usage: bash publish-github.sh /path/to/NCITMS-V3.5.0-rc2-hotfix4.zip'; exit 1; }
ZIP=$(realpath "$1")
[[ $(basename "$ZIP") == NCITMS-V3.5.0-rc2-hotfix4.zip && -f $ZIP ]]
(cd "$HERE"; sha256sum -c --quiet RELEASE-SHA256SUMS)
# Ensure the asset is the same source tree as the files staged for Git.
python3 - "$HERE" "$ZIP" <<'PY'
import sys,zipfile
from pathlib import Path
root=Path(sys.argv[1]); entries=[x.split('  ',1)[1] for x in (root/'RELEASE-SHA256SUMS').read_text().splitlines()]+['RELEASE-SHA256SUMS']
with zipfile.ZipFile(sys.argv[2]) as z:
    expected={root.name+'/'+r for r in entries}
    names=[n for n in z.namelist() if not n.endswith('/')]
    assert len(names)==len(expected) and set(names)==expected,'ZIP contents differ'
    for r in entries:
        p=root/r
        assert p.is_file() and not p.is_symlink() and not Path(r).is_absolute() and '..' not in Path(r).parts
        assert z.read(root.name+'/'+r)==p.read_bytes(),f'ZIP mismatch: {r}'
PY
command -v gh >/dev/null && command -v git >/dev/null || { echo 'STOP: install gh dan git dahulu'; exit 1; }
gh auth status --hostname github.com
permission=$(gh repo view "$REPO" --json viewerPermission --jq .viewerPermission)
case "$permission" in ADMIN|MAINTAIN|WRITE) ;; *) echo "STOP: izin repository $permission"; exit 1;; esac
read -r login uid < <(gh api user --jq '.login + " " + (.id|tostring)')
[[ -n $login && $uid =~ ^[0-9]+$ ]]
T=$(mktemp -d "${TMPDIR:-/tmp}/ncitms-release-XXXXXX")
echo "Direktori kerja: $T (dipertahankan bila gagal)"
# CLI credential helper applies only to these Git commands, not global config.
g(){ git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"; }
g clone --branch main --single-branch "https://github.com/$REPO.git" "$T/repo"
cd "$T/repo"
[[ -z $(git status --porcelain) && ! -e $TARGET && ! -L $TARGET ]] || { echo 'STOP: folder rilis sudah ada atau working tree berubah'; exit 1; }
if g ls-remote --exit-code --tags origin "refs/tags/$TAG" >/dev/null; then echo 'STOP: tag sudah ada'; exit 1; else rc=$?; [[ $rc == 2 ]] || exit "$rc"; fi
mkdir -p "$TARGET"
python3 - "$HERE" "$TARGET" <<'PY'
from pathlib import Path
import sys,shutil
src,dst=map(Path,sys.argv[1:]); entries=[x.split('  ',1)[1] for x in (src/'RELEASE-SHA256SUMS').read_text().splitlines()]+['RELEASE-SHA256SUMS']
for r in entries:
    p=Path(r); assert not p.is_absolute() and '..' not in p.parts and '.git' not in p.parts
    assert not any((src/q).is_symlink() for q in (p,*p.parents))
    (dst/p).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src/p,dst/p)
PY
git add -- "$TARGET"
git diff --cached --stat
echo "Akun: $login | Repo: $REPO | Branch: main | Tag: $TAG (pre-release)"
echo 'Review source dan pastikan tidak ada data sensitif. Tidak ada upload database/konfigurasi VPS.'
read -rp 'Ketik PUBLISH untuk commit, push, dan release: ' ack; [[ $ack == PUBLISH ]] || exit 1
git -c user.name="$login" -c user.email="$uid+$login@users.noreply.github.com" commit -m 'fix(ncitms): bundle RC2 migration and submission/visitor statistics hotfixes' -- "$TARGET"
commit=$(git rev-parse HEAD)
g push origin HEAD:refs/heads/main
(cd "$(dirname "$ZIP")"; sha256sum "$(basename "$ZIP")") > "$T/$(basename "$ZIP").sha256"
gh release create "$TAG" "$ZIP" "$T/$(basename "$ZIP").sha256" --repo "$REPO" --target "$commit" --title 'NCITMS V3.5.0-rc2-hotfix4 — cumulative migration' --notes-file "$HERE/RELEASE-NOTES.md" --prerelease
gh release view "$TAG" --repo "$REPO" --json url,tagName,isPrerelease,assets
printf '\nCommit: %s\n' "$commit"
