#!/usr/bin/env bash
# Fetch metadata or stage a reviewed public commit. Never executes remote code.
set -Eeuo pipefail
umask 077
export GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_PAGER=cat
REPO='https://github.com/multitek-indo/Script-dan-perintah.git'
SUB='nextcloud/portal-pendaftaran-ekamulya'
command -v git >/dev/null || { echo 'STOP: install git'; exit 1; }
[[ $EUID == 0 ]] || { echo 'Jalankan sebagai teknisi root'; exit 1; }
case ${1:-check} in
check)
 printf 'Installed deployment: '; cat /opt/ncitms-hub/TRAINING_VERSION
 timeout 30s git -c credential.helper= ls-remote --exit-code "$REPO" refs/heads/main
 echo 'Ini commit remote, bukan bukti bahwa versi baru tersedia atau tepercaya. Review source sebelum upgrade.';;
stage)
 [[ $# == 2 && $2 =~ ^[a-f0-9]{40}$ ]] || { echo 'Usage: update.sh stage <SHA-40-yang-sudah-direview>'; exit 1; }
 EXPECTED=$2
 install -d -m 0700 /var/backups/ncitms-update
 WORK=$(mktemp -d /var/backups/ncitms-update/.fetch-XXXXXX)
 trap 'rm -rf -- "$WORK"' EXIT
 timeout 120s git -c credential.helper= clone --depth 1 --single-branch --branch main --no-checkout "$REPO" "$WORK/repo"
 GOT=$(git -C "$WORK/repo" rev-parse HEAD)
 [[ $GOT == "$EXPECTED" ]] || { echo 'STOP: main berubah sejak review; jangan instal'; exit 1; }
 DEST=$(mktemp -d /var/backups/ncitms-update/STAGED-XXXXXX)
 git -C "$WORK/repo" archive --format=tar "$GOT" "$SUB" > "$DEST/source.tar"
 printf '%s\n' "$GOT" > "$DEST/COMMIT"
 (cd "$DEST"; sha256sum source.tar COMMIT > SHA256SUMS; sha256sum -c SHA256SUMS)
 echo "[PASS] Arsip source untuk review: $DEST. Tidak ada code yang dijalankan.";;
*) echo 'Usage: update.sh check | stage <reviewed SHA-40>'; exit 1;;
esac
