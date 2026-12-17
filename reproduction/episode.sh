#!/bin/bash
set -eo pipefail
source "$(dirname "$0")/env.sh"
cd "$PHP"
php_egl
export PYTHONFAULTHANDLER=1
ulimit -c 0
exec 9>"$W/cache/sim.lock"
flock -n 9 || exit 2
export SEED=${SEED:-42} DURATION=${DURATION:-11} TERRAIN=${TERRAIN:-plane}
export COMMANDS=${COMMANDS:-'[[0,0,"stand"],[2,0,"forward"],[4,0,"left_45"],[5,0,"forward"],[6,1,"forward"],[8,1,"stand"]]'}
export EPISODE="$W/runs/$(date +%Y%m%d-%H%M%S)-${TAG:-trial}"
mkdir "$EPISODE"
echo "$EPISODE"
if pgrep -fa '^python[0-9.]* .*holosoma.*/run_(policy|sim).py'; then echo "active process"; exit 2; fi
args=()
export PHP_TERRAIN=terrain-load-step
case $TERRAIN in
  plane) export PHP_TERRAIN=terrain-locomotion-plane;;
  default) ;;
  /*) args+=(--terrain.terrain-term.obj-file-path "$TERRAIN"); sha256sum "$TERRAIN" >"$EPISODE/mesh.sha256";;
  *) exit 2;;
esac
if [[ -n ${POSE:-} ]]; then
  read -r x y z qx qy qz qw <<<"$POSE"
  args+=(--robot.init-state.pos "[$x,$y,$z]" --robot.init-state.rot "[$qx,$qy,$qz,$qw]")
  echo "$POSE" >"$EPISODE/pose"
fi
{
  date -Is
  git rev-parse HEAD
  git submodule status
  git status --short
  sha256sum "$BACKBONE" "$STUDENT"
  echo student-assets-v1
  echo "PHP_BATCH=${PHP_BATCH:-0}"
  printf 'PHP_GANTRY=%q POSE=%q SEED=%q DURATION=%q TERRAIN=%q COMMANDS=%q LOWER=%q bash reproduction/episode.sh\n' "${PHP_GANTRY:-clear}" "${POSE:-}" "$SEED" "$DURATION" "$TERRAIN" "$COMMANDS" "${LOWER:-1.1}"
  nvidia-smi --query-gpu=name,driver_version --format=csv
} >"$EPISODE/meta"
for env in hsmujoco hsinference; do
  uv pip freeze --python "$W/envs/$env/bin/python" >"$EPISODE/$env.txt"
done
# Preserve wrapper argv and Conda activation. Interpose only on the two target scripts.
python() {
  if [[ $1 == */run_sim.py ]]; then command python "$PHP/reproduction/hooks.py" "$@"
  else command python "$@"; fi
}
python3() {
  if [[ $1 == */run_policy.py ]]; then command python3 "$PHP/reproduction/hooks.py" "$@"
  else command python3 "$@"; fi
}
export -f python python3
limit=$(awk -v t="$DURATION" 'BEGIN {print int(t+75)}')
cleanup() {
  for pid in ${pol:-} ${sim:-} ${monitor:-}; do kill -TERM "$pid" 2>/dev/null || true; done
  wait || true
}
trap cleanup EXIT
trap "exit 130" INT TERM HUP
"$W/envs/hsmujoco/bin/python" reproduction/monitor.py >"$EPISODE/resources" &
monitor=$!
timeout -k 4 "$limit" bash run_php_sim.sh "${args[@]}" --training.headless True --training.seed "$SEED" >"$EPISODE/sim.log" 2>&1 &
sim=$!
for ((i=0;i<300;i++)); do
  if [[ -e "$EPISODE/ready" && -e /dev/shm/depth_img_shm ]]; then break; fi
  kill -0 "$sim" || exit 3
  sleep .1
done
test -e "$EPISODE/ready"
timeout -k 4 "$limit" bash run_php_inference.sh >"$EPISODE/policy.log" 2>&1 &
pol=$!
while kill -0 "$pol" 2>/dev/null && kill -0 "$sim" 2>/dev/null; do sleep .25; done
test -e "$EPISODE/done"
wait "$sim"
if [[ ${PHP_BATCH:-0} == 1 ]]; then test -f "$EPISODE/sim_returned"; fi
touch "$EPISODE/sim_closed"
wait "$pol"
if [[ ${PHP_BATCH:-0} == 1 ]]; then
  test -f "$EPISODE/policy_returned"
  touch "$EPISODE/policy_closed"
fi
date -Is >>"$EPISODE/meta"
