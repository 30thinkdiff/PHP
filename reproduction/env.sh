# source this file in bash from a fresh SSH session
export PHP=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
export W=$(dirname "$PHP") H="$PHP/thirdparty/holosoma"
export HOME="$W/home" CONDA_ENVS_PATH="$W/envs" CONDA_PKGS_DIRS="$W/cache/conda"
export TMPDIR="$W/tmp" UV_CACHE_DIR="$W/cache/uv" PIP_CACHE_DIR="$W/cache/pip" XDG_CACHE_HOME="$W/cache"
export PATH="$W/cache/uvtools/bin:/root/miniconda3/bin:$PATH"
export BACKBONE="$W/student/depth_backbone.onnx" STUDENT="$W/student/student.onnx"
export TV="$W/cache/tv/opt/TurboVNC/bin" VGL="$W/cache/vgl/opt/VirtualGL"
export XAUTHORITY="$W/cache/xauth" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONUNBUFFERED=1
php_gui() {
  export DISPLAY=:4 LD_LIBRARY_PATH="$W/cache/vgl/usr/lib:${LD_LIBRARY_PATH:-}"
  unset MUJOCO_GL PYOPENGL_PLATFORM
}
php_egl() {
  unset DISPLAY
  export MUJOCO_GL=egl PYOPENGL_PLATFORM=egl
}
