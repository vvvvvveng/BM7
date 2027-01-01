#!/bin/sh
# 在 Mac 上跑 GoAndBypassCloudflare 解 Turnstile → 抓 magicrule 规则清单 → 拉回 SG④
# 用法: retry_sync.sh
set -u
MAC="$(cat /tmp/mac_user)@100.110.190.59"
LOG=/root/bm7/retry.log
echo "=== $(date '+%F %T') start" >> $LOG

SSHOPT="-o StrictHostKeyChecking=no -o ConnectTimeout=15 -o PreferredAuthentications=password -o PubkeyAuthentication=no"

mac() { sshpass -f /tmp/mac_pw ssh $SSHOPT "$MAC" "$1"; }
macput() { sshpass -f /tmp/mac_pw scp $SSHOPT "$1" "$MAC:$2"; }
macget() { sshpass -f /tmp/mac_pw scp $SSHOPT "$MAC:$1" "$2"; }

# 1) 确保 gab 服务在跑（Chromium 路径）
if ! mac 'curl -sS -m 5 http://127.0.0.1:8191/health >/dev/null 2>&1'; then
  echo "gab not running, starting..." >> $LOG
  mac 'pkill -f gab-dbg; sleep 2; cd ~/gab-setup && (CF_BROWSER_PATH="$HOME/gab-setup/chrome/chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" CF_TURNSTILE_TIMEOUT=60 CF_SSRF_ALLOW_CIDRS="198.18.0.0/15" nohup ./gab-dbg --port 8191 --host 0.0.0.0 --browsers 1 > server.log 2>&1 &); sleep 12; curl -sS -m 5 http://127.0.0.1:8191/health'
fi

# 2) Mac 上跑同步
mac 'cd ~/gab-setup/bm7 && python3 sync_via_gab.py --gab http://127.0.0.1:8191 --sync ~/gab-setup/bm7/bm7sync' 2>&1 | tail -5 >> $LOG

# 3) 拉回结果
mac 'tar -czf /tmp/bm7sync-out.tgz -C ~/gab-setup/bm7 bm7sync' 
macget /tmp/bm7sync-out.tgz /tmp/bm7sync-out.tgz && tar -xzf /tmp/bm7sync-out.tgz -C /root/ && echo "pulled $(ls /root/bm7sync/manifests/*/ | wc -l) files" >> $LOG

# 4) 同步到手机挂载（只覆盖新增/变化的）
for c in /root/bm7sync/manifests/*/; do
  name=$(basename "$c")
  mkdir -p "/var/minis/mounts/Scripting/bm7-sync/manifests/$name"
  for f in "$c"*.json; do
    [ -f "$f" ] || continue
    b=$(basename "$f")
    if [ ! -f "/var/minis/mounts/Scripting/bm7-sync/manifests/$name/$b" ]; then
      cp "$f" "/var/minis/mounts/Scripting/bm7-sync/manifests/$name/$b"
    fi
  done
done
echo "=== $(date '+%F %T') done, total $(ls /root/bm7sync/manifests/*/ | wc -l)" >> $LOG
tail -20 $LOG
