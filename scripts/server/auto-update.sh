#!/bin/bash
# KRIKORA auto-updater (runs on the old laptop, user vortex).
# Pulls the public GitHub repo main branch. When the commit changes it copies
# backend/app (and requirements.txt / data/manifests) into the live copy,
# restarts krikora-api and checks /api/v1/health. If the check fails it puts the
# previous copy back and restarts again. .env is never touched.
set -u

APP=/home/vortex/krikora
SRC=/home/vortex/krikora-src
REPO=https://github.com/gaurav09x/KRIKORA.git
BRANCH=main
MARK="$APP/.deployed_commit"
UV=/home/vortex/.local/bin/uv
PY="$APP/.venv/bin/python"

log() { echo "[$(date -Is)] $*"; }

mkdir -p "$APP"
if [ ! -d "$SRC/.git" ]; then
  log "cloning $REPO"
  git clone -q --depth 1 --branch "$BRANCH" "$REPO" "$SRC" || { log "clone failed"; exit 1; }
fi

git -C "$SRC" fetch -q --depth 1 origin "$BRANCH" || { log "fetch failed"; exit 1; }
NEW=$(git -C "$SRC" rev-parse FETCH_HEAD)
OLD=$(cat "$MARK" 2>/dev/null || true)
if [ -n "$OLD" ] && [ "$NEW" = "$OLD" ]; then
  exit 0
fi
log "new commit $NEW (deployed: ${OLD:-none})"

rm -rf "$APP/.stage" "$APP/.backup"
mkdir -p "$APP/.stage" "$APP/.backup"
ARCHIVE_PATHS="backend/app requirements.txt data/manifests"
if git -C "$SRC" cat-file -e "FETCH_HEAD:data/app_release.json" 2>/dev/null; then
  ARCHIVE_PATHS="$ARCHIVE_PATHS data/app_release.json"
fi
if ! git -C "$SRC" archive FETCH_HEAD $ARCHIVE_PATHS 2>/dev/null | tar -x -C "$APP/.stage"; then
  log "archive failed"
  rm -rf "$APP/.stage"
  exit 1
fi
if [ ! -f "$APP/.stage/backend/app/main.py" ]; then
  log "new tree has no backend/app/main.py, abort"
  rm -rf "$APP/.stage"
  exit 1
fi

cp -a "$APP/backend" "$APP/.backup/backend"
cp -a "$APP/requirements.txt" "$APP/.backup/requirements.txt" 2>/dev/null || true
[ -d "$APP/data/manifests" ] && cp -a "$APP/data/manifests" "$APP/.backup/manifests"
[ -f "$APP/data/app_release.json" ] && cp -a "$APP/data/app_release.json" "$APP/.backup/app_release.json"

rollback() {
  log "rolling back to ${OLD:-previous copy}"
  rm -rf "$APP/backend"
  [ -d "$APP/.backup/backend" ] && cp -a "$APP/.backup/backend" "$APP/backend"
  [ -f "$APP/.backup/requirements.txt" ] && cp -a "$APP/.backup/requirements.txt" "$APP/requirements.txt"
  if [ -d "$APP/.backup/manifests" ]; then
    rm -rf "$APP/data/manifests"
    cp -a "$APP/.backup/manifests" "$APP/data/manifests"
  fi
  [ -f "$APP/.backup/app_release.json" ] && cp -a "$APP/.backup/app_release.json" "$APP/data/app_release.json"
  sudo -n /usr/bin/systemctl restart krikora-api.service
  rm -rf "$APP/.stage"
}

if [ -f "$APP/.stage/requirements.txt" ] && ! cmp -s "$APP/.stage/requirements.txt" "$APP/requirements.txt"; then
  cp "$APP/.stage/requirements.txt" "$APP/requirements.txt"
  if ! "$UV" pip install -q --python "$PY" -r "$APP/requirements.txt"; then
    log "package install failed"
    rollback
    exit 1
  fi
fi

rm -rf "$APP/backend.new" "$APP/backend.old"
cp -a "$APP/.stage/backend" "$APP/backend.new"
mv "$APP/backend" "$APP/backend.old"
mv "$APP/backend.new" "$APP/backend"
if [ -d "$APP/.stage/data/manifests" ]; then
  rm -rf "$APP/data/manifests.new"
  cp -a "$APP/.stage/data/manifests" "$APP/data/manifests.new"
  rm -rf "$APP/data/manifests"
  mv "$APP/data/manifests.new" "$APP/data/manifests"
fi
if [ -f "$APP/.stage/data/app_release.json" ]; then
  cp -a "$APP/.stage/data/app_release.json" "$APP/data/app_release.json"
fi

log "restarting krikora-api"
sudo -n /usr/bin/systemctl restart krikora-api.service
ok=0
for _ in $(seq 1 25); do
  sleep 1
  if curl -fsS -m 3 http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then ok=1; break; fi
done

if [ "$ok" = 1 ]; then
  echo "$NEW" > "$MARK"
  rm -rf "$APP/backend.old" "$APP/.backup" "$APP/.stage"
  log "deployed $NEW ok"
else
  rollback
  exit 1
fi
