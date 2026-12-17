#!/bin/bash
# Start from the AutoDL checkout. A gate or worker failure stops the whole screen session.
set -eo pipefail
cd "$(dirname "$0")/.."
root=$(dirname "$PWD")
b="$root/batches"
mkdir -p "$b"
if [[ ${1:-} == worker ]]; then
  source reproduction/env.sh
  php_egl
  exec </dev/null >>"$b/worker.log" 2>&1
  date -Is
  python scripts/download_assets.py student --destination "$W/student" --verify
  runner=("$W/envs/hsmujoco/bin/python" reproduction/batch.py)
  if [[ $2 == start ]]; then "${runner[@]}" gate; fi
  exec "${runner[@]}" resume
fi
mode=${1:-start}
[[ $mode == start || $mode == resume ]] || exit 2
exec 8>"$b/launch.lock"
flock -n 8
flock -n "$b/batch.lock" true
flock -n "$root/cache/sim.lock" true
if screen -ls | grep -q '[.]php48[[:space:]]'; then echo "php48 already running"; exit 2; fi
if [[ $mode == resume ]]; then
  test -f "$b/latest/gates.ok"
  if [[ -f "$b/latest/PAUSE" ]]; then mv "$b/latest/PAUSE" "$b/latest/resumed-$(date +%s)"; fi
fi
# Keep the screen pty open in a parent shell while the worker redirects
# all three streams. A successful screen fork alone does not prove startup.
bytes=$(stat -c %s "$b/worker.log" 2>/dev/null || echo 0)
screen -dmS php48 bash -c 'bash "$1" worker "$2"; rc=$?; exit "$rc"' php48 "$PWD/reproduction/background.sh" "$mode"
for ((i=0;i<40;i++)); do
  sleep .25
  if [[ -s "$b/worker.log" ]] && (( $(stat -c %s "$b/worker.log") > bytes )) &&
       screen -ls | grep -q '[.]php48[[:space:]]'; then
    echo "php48 worker started; see $b/worker.log and $b/latest/progress.txt"
    exit 0
  fi
done
echo "Cannot confirm php48 worker startup. Check screen -ls and $b/worker.log" >&2
exit 1
