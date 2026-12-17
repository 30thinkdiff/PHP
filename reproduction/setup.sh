#!/bin/bash
set -eo pipefail
source "$(dirname "$0")/env.sh"
cd "$W"
mkdir -p home/.holosoma_deps cache tmp logs runs envs
test -e home/.holosoma_deps/miniconda3 || ln -s /root/miniconda3 home/.holosoma_deps/miniconda3
git -C src submodule update --init --recursive
test "$(git -C "$H" rev-parse HEAD)" = 4a0bf04cde5930af5ed59da797568d32be972525
for name in hsmujoco hsinference; do
  if [[ ! -x envs/$name/bin/python ]]; then
    CONDA_PKGS_DIRS=/root/miniconda3/pkgs conda create --offline -yn "$name" python=3.10.8 pip || conda create -yn "$name" python=3.10 pip
  fi
done
command -v uv || python -m pip install --target cache/uvtools uv==0.13.15
export UV_INDEX_URL=${UV_INDEX_URL:-https://mirrors.huaweicloud.com/repository/pypi/simple}
export UV_HTTP_TIMEOUT=120
sim=envs/hsmujoco/bin/python
inf=envs/hsinference/bin/python
uv pip install --python "$sim" 'torch==2.6.0+cpu' --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match
uv pip install --python "$sim" -c "$PHP/reproduction/hsmujoco.txt" -e "$H/src/holosoma[unitree]" mujoco mujoco-python-viewer imageio-ffmpeg psutil 'torch==2.6.0+cpu'
uv pip install --python "$inf" -c "$PHP/reproduction/hsinference.txt" -e "$H/src/holosoma_inference[unitree]" psutil
if [[ -d student ]]; then
  python src/scripts/download_assets.py student --destination "$W/student" --verify
else
  python src/scripts/download_assets.py student --destination "$W/student"
fi
