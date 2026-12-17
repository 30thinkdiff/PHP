#!/bin/bash
set -eu
source "$(dirname "$0")/env.sh"
php_gui
umask 077
cd "$W"
if [[ ${1:-} == install ]]; then
  mkdir -p cache/apt/partial
  apt-get update
  apt-get -o Dir::Cache::archives="$W/cache/apt" install -y --no-install-recommends libegl1 libglu1-mesa mesa-utils xterm xauth x11-xkb-utils xfonts-base xkb-data libxtst6 libxv1 libgl1-mesa-dri x11-utils libglfw3 cmake libeigen3-dev
  curl -fLSs https://autodl-public.ks3-cn-beijing.ksyuncs.com/tool/vnc/turbovnc_2.2.5_amd64.deb -o cache/turbo.deb
  curl -fLSs https://github.com/VirtualGL/virtualgl/releases/download/3.1.4/virtualgl_3.1.4_amd64.deb -o cache/vgl.deb
  echo '1097e6c760332a3528ec545a25ced39872b88e6891405a3e049cde6cc0ec9173  cache/turbo.deb
02edc6b599571c385389af1a006f07a70c298e1d97c580a9bfd4b39d835c51e6  cache/vgl.deb' | sha256sum -c -
  dpkg-deb -x cache/turbo.deb cache/tv
  dpkg-deb -x cache/vgl.deb cache/vgl
fi
if ! xdpyinfo >/dev/null 2>&1; then
  touch "$XAUTHORITY"
  xauth add :4 . "$(openssl rand -hex 16)"
  test -s cache/secret || openssl rand -base64 6 >cache/secret
  "$TV/vncpasswd" -f <cache/secret >cache/passwd
  nohup "$TV/Xvnc" :4 -dridir /usr/lib/x86_64-linux-gnu/dri -localhost -nolisten tcp -auth "$XAUTHORITY" -geometry 1280x800 -depth 24 -rfbauth "$W/cache/passwd" -rfbport 5904 >logs/vnc4 2>&1 </dev/null &
  sleep 2
fi
xdpyinfo | grep dimensions
"$VGL/bin/vglrun" -d egl glxinfo -B | grep 'OpenGL renderer'
