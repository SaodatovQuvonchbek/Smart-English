#!/bin/sh
set -eu
mc alias set local "http://minio:9000" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD"
if [ "$S3_BUCKET" != "smart-english-private" ]; then
  echo 'This deployment policy is scoped to S3_BUCKET=smart-english-private.' >&2
  exit 1
fi
mc mb --ignore-existing "local/$S3_BUCKET"
mc anonymous set none "local/$S3_BUCKET"
mc admin policy create local smartenglish-app /config/minio-policy.json >/dev/null 2>&1 || true
mc admin user add local "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null 2>&1 || true
mc admin policy attach local smartenglish-app --user "$S3_ACCESS_KEY"
