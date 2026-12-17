#!/bin/bash
# Run either on the local Linux machine or in a dedicated SSH session on AutoDL.
set -eo pipefail
case "${1:-status}" in
  status|watch|results|pause|video) action=${1:-status};;
  *) echo "progress.sh [status|watch|results|pause|video]"; exit 2;;
esac
remote=(ssh -T -o ConnectTimeout=10 -o ServerAliveInterval=30 -p 38794 root@connect.nmb2.seetacloud.com)
if [[ -d /root/autodl-tmp/php/batches/latest ]]; then remote=(); fi
query() {
  "${remote[@]}" /root/miniconda3/bin/python - "$action" "${1:-0}" <<'PY'
import json,sys,time,os
from pathlib import Path
b=Path("/root/autodl-tmp/php/batches/latest").resolve()
cmd=sys.argv[1]
if cmd=="pause":
    (b/"PAUSE").touch()
    print("将在当前一轮完成后暂停")
if cmd=="results":
    print((b/"report.md").read_text())
    sys.exit()
if cmd=="video":
    rows=[json.loads(x) for x in (b/"completed.jsonl").read_text().splitlines()]
    i=int(sys.argv[2])
    if not 0<=i<=len(rows): raise SystemExit("尚未完成此轮")
    print(rows[i-1]["run"])
    sys.exit()
while True:
    s=json.loads((b/"status.json").read_text())
    if cmd=="watch":print("\033[2J\033[H",end="")
    print((b/"progress.txt").read_text(),end="")
    if s["state"]=="ERROR": print((b/"error.txt").read_text()[-800:])
    if s["state"]=="RUNNING":
        age=int(time.time()-s["heartbeat"])
        if not Path(f"/proc/{s['pid']}").exists() or age>60:
            print(f"警告：进程已退出或心跳滞后 {age} 秒，预计时间不可用")
            break
        if (b/"PAUSE").exists(): print("已请求轮间暂停")
    sys.stdout.flush()
    if cmd!="watch" or s["state"]!="RUNNING": break
    time.sleep(10)
PY
}
if [[ "$action" == video ]]; then
  bash "$(dirname "$0")/watch.sh" "$(query "${2:-0}")"
else
  query
fi
