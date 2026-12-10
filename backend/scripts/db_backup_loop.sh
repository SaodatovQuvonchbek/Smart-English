#!/bin/sh
set -eu
: "${BACKUP_ENCRYPTION_PASSPHRASE:?BACKUP_ENCRYPTION_PASSPHRASE must be set to a long random secret}"
if [ "${#BACKUP_ENCRYPTION_PASSPHRASE}" -lt 50 ] || printf '%s' "$BACKUP_ENCRYPTION_PASSPHRASE" | grep -Eiq 'replace-with|change-me|example'; then
  echo 'Backup encryption passphrase must be at least 50 characters and not an example value.' >&2
  exit 1
fi
mkdir -p /backups
while true; do
  stamp=$(date +%Y%m%d-%H%M%S)
  plain=$(mktemp /tmp/smartenglish-backup.XXXXXX)
  encrypted_tmp=$(mktemp /backups/.smartenglish-backup.XXXXXX)
  trap 'rm -f "$plain" "$encrypted_tmp"' EXIT HUP INT TERM
  pg_dump --format=custom --no-owner --no-acl --file="$plain"
  openssl enc -aes-256-cbc -salt -pbkdf2 -iter 600000 \
    -pass env:BACKUP_ENCRYPTION_PASSPHRASE -in "$plain" -out "$encrypted_tmp"
  mv "$encrypted_tmp" "/backups/smart-english-$stamp.dump.enc"
  rm -f "$plain"
  find /backups -type f -name 'smart-english-*.dump.enc' -mtime +30 -delete
  trap - EXIT HUP INT TERM
  sleep 86400
done
