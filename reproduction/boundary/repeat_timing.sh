#!/bin/bash
# Reproduce only the separate timing cohort with fresh IDs. Launch during the main cohort.
set -eo pipefail
cd "$(dirname "$0")/../.."
source reproduction/env.sh
php_egl
export MPLBACKEND=Agg MPLCONFIGDIR="$W/cache/mpl" PYTHONPATH="$PHP/reproduction" TZ=Asia/Shanghai
old=${1:?main cohort name}
new=${2:?new timing cohort name}
[[ "$old" =~ ^cb[0-9_]+$ && "$new" =~ ^cb[0-9_]+$ && "$old" != "$new" ]]
test ! -e "$W/boundary/$new"
test "$(readlink -f "$W/boundary/latest")" = "$W/boundary/$old"
test -f "$W/boundary/$old/version.json"
test -z "$(git status --porcelain)"
sha=$(git rev-parse HEAD)
git diff --exit-code ac94093 "$sha" -- reproduction/{hooks.py,episode.sh,boundary_plan.py,boundary_score.py,boundary_scene.py,boundary_run.py,baseline_health.py,verify.py,metrics.py}
folder="$W/boundary/driver_$new"
mkdir "$folder"
file="$folder/boundary_timing.py"
sed -e "s/cb20261217_01/$old/g" -e "s/cb20261217_02/$new/g" -e "s/ac94093773440cd2a816d6699f304fc02d427e6d/$sha/g" reproduction/boundary_timing.py > "$file"
digest=$(sha256sum "$file" | cut -d' ' -f1)
screen -dmS "php$new" bash -c 'cd "$PHP"; "$W/envs/hsmujoco/bin/python" "$1" "$2" "$3" </dev/null >"$4" 2>&1; echo exit=$? >>"$4"' timing "$file" "$digest" "$sha" "$folder/worker.log"
echo "$folder/worker.log"
