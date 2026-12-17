#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")/.."
root=$(dirname "$PWD")
b="$root/boundary"
mkdir -p "$b"
if [[ ${1:-} == worker ]]; then
  source reproduction/env.sh
  php_egl
  export MPLBACKEND=Agg MPLCONFIGDIR="$W/cache/mpl" TZ=Asia/Shanghai
  exec </dev/null >>"$b/$2.worker.log" 2>&1
  date -Is
  python scripts/download_assets.py student --destination "$W/student" --verify
  exec "$W/envs/hsmujoco/bin/python" reproduction/boundary_run.py "$2" "$3"
fi
case ${1:-status} in
 status|watch)
  while :; do
   cat "$b/latest/progress.txt"
   read -r pid age < <(/root/miniconda3/bin/python -c 'import json,sys,time;s=json.load(open(sys.argv[1]));print(s["pid"],int(time.time()-s["heartbeat"]))' "$b/latest/status.json")
   if ! grep -q '^RUNNING' "$b/latest/progress.txt"; then break; fi
   if ! kill -0 "$pid" 2>/dev/null || (( age>90 )); then echo "心跳过期或进程退出，请检查 worker.log"; break; fi
   if [[ $1 != watch ]];then break;fi
   sleep 15
  done; exit 0;;
 pause) touch "$b/latest/PAUSE"; exit 0;;
 start) name=${2:-cb$(date +%Y%m%d_%H%M%S)}; [[ $name =~ ^cb[0-9_]+$ ]] && test ! -e "$b/$name" || exit 1
   until_ts=${3:-$(($(date +%s)+10800))};;
 resume) name=$(basename "$(readlink -f "$b/latest")"); until_ts=0; test -e "$b/latest/PAUSE";;
 *) exit 2;;
esac
exec 8>"$b/launch.lock"
flock -n 8
flock -n "$root/batches/batch.lock" true
flock -n "$root/cache/sim.lock" true
if screen -ls | grep -q '[.]phpboundary[[:space:]]'; then exit 2; fi
if [[ $1 == resume ]];then mv "$b/latest/PAUSE" "$b/latest/resume-$(date +%s)";fi
screen -dmS phpboundary bash -c 'bash "$1" worker "$2" "$3"; rc=$?; exit "$rc"' run "$PWD/reproduction/boundary.sh" "$name" "$until_ts"
for ((i=0;i<60;i++)); do
 sleep .5
 if [[ -s "$b/$name/progress.txt" ]] && grep -q '^RUNNING' "$b/$name/progress.txt" && screen -ls|grep -q '[.]phpboundary[[:space:]]'; then cat "$b/$name/progress.txt"; exit 0; fi
done
tail "$b/$name.worker.log"; exit 1
