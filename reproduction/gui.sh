#!/bin/bash
# Two SSH terminals on the same instance. Display and keys via TurboVNC.
set -eo pipefail
source "$(dirname "$0")/env.sh"
cd "$PHP"
php_gui
case "${1:-}" in
  sim)
    bash reproduction/vnc.sh
    export PHP_TERRAIN=${PHP_TERRAIN:-terrain-locomotion-plane}
    exec 9>"$W/cache/sim.lock"
    flock -n 9 || exit 2
    ulimit -c 0
    echo $$ >"$W/cache/viewer.pid"
    python() {
      if [[ $1 == */run_sim.py ]]; then command python "$PHP/reproduction/gantry_guard.py" "$@"
      else command python "$@"; fi
    }
    export -f python
    exec "$VGL/bin/vglrun" -d egl bash run_php_sim.sh ;;
  policy)
    test -f /dev/shm/depth_img_shm
    export GUI_SIM_PID=$(cat "$W/cache/viewer.pid")
    kill -0 "$GUI_SIM_PID"
    # Place policy terminal beside the viewer on the VNC display.
    exec xterm -fn fixed -geometry 66x32+860+5 -title PHP -e bash reproduction/gui.sh attached ;;
  attached)
    python3() {
      if [[ $1 == */run_policy.py ]]; then command python3 "$PHP/reproduction/gui_cpu.py" "$@"
      else command python3 "$@"; fi
    }
    export -f python3
    exec script -qefc "bash run_php_inference.sh" "$W/logs/gui-policy-$(date +%Y%m%d-%H%M%S).log" ;;
  *) echo "gui.sh sim|policy"; exit 2 ;;
esac
