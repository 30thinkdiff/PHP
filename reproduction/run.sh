#!/bin/bash
# Run a fresh closed-loop session, summarize, check selected inputs and render.
set -eo pipefail
source "$(dirname "$0")/env.sh"
cd "$PHP"
php_egl
export TAG=${TAG:-trial}
[[ "$TAG" =~ ^[a-zA-Z0-9_-]+$ ]]
receipt=$(mktemp "$W/tmp/episode.XXXXXX")
bash reproduction/episode.sh | tee "$receipt"
d=$(head -1 "$receipt")
test -f "$d/done"
"$W/envs/hsmujoco/bin/python" reproduction/metrics.py "$d"
"$W/envs/hsinference/bin/python" reproduction/verify.py "$d"
flock -w 120 "$W/cache/sim.lock" "$W/envs/hsmujoco/bin/python" reproduction/video.py "$d" | tee "$d/video.log"
sha256sum "$d/physics.mp4" >"$d/video.sha256"
