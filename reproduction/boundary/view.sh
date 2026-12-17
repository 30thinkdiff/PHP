#!/bin/bash
# Local CLI for the 2026-12-17/18 archive. Video is streamed and not saved locally.
set -eo pipefail
remote=(ssh -T -o BatchMode=yes -o ConnectTimeout=12 -o ServerAliveInterval=30 -p "${PHP_PORT:-38794}" "${PHP_HOST:-root@connect.nmb2.seetacloud.com}")
case ${1:-status} in
 status|watch) "${remote[@]}" "cd /root/autodl-tmp/php/src && bash reproduction/boundary.sh ${1:-status}";;
 results)
    "${remote[@]}" 'cd /root/autodl-tmp/php && /root/miniconda3/bin/python -' <<'PY'
from collections import Counter
from pathlib import Path
import json
rows=[json.loads(x) for part in ['01','02'] for x in (Path('boundary/cb20261217_'+part)/'rows.jsonl').read_text().splitlines()]
for phase in dict.fromkeys(r['phase'] for r in rows):
    s=[r for r in rows if r['phase']==phase]
    print(phase,len(s),dict(Counter(r["reason"] for r in s)))
for i,r in enumerate(rows,1):
    if (Path('runs')/r['run']/'physics.mp4').exists():print("视频",i,r["phase"],r["seq"],r["mode"],r["reason"],r["run"])
PY
 ;;
 video|stream)
    [[ ${2:-} =~ ^[1-9][0-9]{0,2}$ && $2 -le 148 ]] || exit 2
    function read_php_archive_video() {
    "${remote[@]}" "cd /root/autodl-tmp/php && /root/miniconda3/bin/python - $2" <<'PY'
from pathlib import Path
import sys,shutil,json,hashlib
i=int(sys.argv[1])
p=Path('boundary')/('cb20261217_01' if i<=124 else 'cb20261217_02')
r=json.loads((p/'rows.jsonl').read_text().splitlines()[(i-1)%124])
d=Path('runs')/r['run']
if not (d/'physics.mp4').exists(): raise SystemExit('本轮未选为代表视频')
h=r.get('video') or (d/'posthoc_video.sha256').read_text().split()[0]
data=(d/'physics.mp4').read_bytes()
if hashlib.sha256(data).hexdigest()!=h:raise SystemExit('视频校验失败')
sys.stdout.buffer.write(data)
PY
    }
    if [[ $1 == video ]];then read_php_archive_video "$@" | ffplay -loglevel error -autoexit -i -
    else read_php_archive_video "$@";fi
 ;;
 *) echo 'view.sh [results|video N|stream N]'; exit 2;;
esac
