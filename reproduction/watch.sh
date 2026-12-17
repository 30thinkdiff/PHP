#!/bin/bash
# Run on local Linux. Only the MP4 byte stream crosses SSH.
set -eo pipefail
case "${1:-}" in
  flat) id=20261217-162428-fullflat ;;
  course) id=20261217-162538-course ;;
  fast) id=20261217-162757-fastcourse ;;
  *) id=${1:-}; [[ "$id" =~ ^[0-9]{8}-[0-9]{6}-[a-zA-Z0-9_-]+$ ]] || { echo 'watch.sh flat|course|fast|RUN_ID'; exit 2; };;
esac
ssh -T -p 38794 root@connect.nmb2.seetacloud.com "cat /root/autodl-tmp/php/runs/$id/physics.mp4" |
  ffplay -loglevel error -autoexit -i pipe:0
