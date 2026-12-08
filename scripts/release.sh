#!/usr/bin/env bash
# 发布一次改动：导出生产库对象 → 同步 app 源码 → 提交 → 打 tag → 推送 GitHub
#
# 用法:
#   ./scripts/release.sh 1.0.1 "fix: 质检单列表隐藏报表日期"
#
set -euo pipefail

VERSION_NEW="${1:?用法: release.sh <版本号> \"<提交说明>\"}"
MSG="${2:?用法: release.sh <版本号> \"<提交说明>\"}"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

cd "$REPO_DIR"

echo "== 1/5 导出生产库对象"
docker cp "$REPO_DIR/scripts/export_customisations.py" erpnext-backend-1:/tmp/exp.py >/dev/null
docker cp "$REPO_DIR/scripts/import_customisations.py" erpnext-backend-1:/tmp/imp.py >/dev/null
( cd /opt/erpnext && ./dc.sh exec -T backend bash -lc \
  'cd /home/frappe/frappe-bench/sites && ../env/bin/python /tmp/exp.py >/dev/null && echo exported' )
docker cp erpnext-backend-1:/tmp/customisations.json "$REPO_DIR/fixtures/customisations.json" >/dev/null

echo "== 2/5 同步自定义 app 源码"
rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' \
  /opt/erpnext/build/apps/knitwear_qc/ "$REPO_DIR/apps/knitwear_qc/"

echo "== 3/5 同步构建文件与站点文件"
cp /opt/erpnext/build/Dockerfile.* /opt/erpnext/build/assets.json "$REPO_DIR/build/" 2>/dev/null || true
docker cp erpnext-backend-1:/home/frappe/frappe-bench/sites/erp.example.com/public/files/qc_start.js \
  "$REPO_DIR/site/qc_start.js" >/dev/null 2>&1 || true
cp /opt/erpnext/AGENTS.md /opt/erpnext/UPGRADES.md "$REPO_DIR/docs/" 2>/dev/null || true

echo "== 4/5 提交"
echo "$VERSION_NEW" > VERSION
git add -A
if git diff --cached --quiet; then
  echo "没有变化，跳过提交"
else
  git commit -q -m "$MSG"
fi

echo "== 5/5 打 tag 并推送"
git tag -a "v$VERSION_NEW" -m "$MSG" 2>/dev/null || echo "tag v$VERSION_NEW 已存在"
git push origin main --tags

echo "完成：v$VERSION_NEW 已推送。记得在 CHANGELOG.md 顶部补一条。"
