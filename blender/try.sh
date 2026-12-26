#!/bin/sh
# Quick look: renders each quoted hall.py argument list on nst-n6, three at a time, into $OUT.
set -eu
cd "$(dirname "$0")"; scp -q hall.py title.ttf nst-n6:taksh/
RUN=test-$(date +%H%M%S)-$$
printf '%s\n' "$@" | ssh -o BatchMode=yes nst-n6 "cd ~/taksh && mkdir $RUN && xargs -P3 -I{} sh -c 'nice -n 10 ~/opt/blender-5.3.0-linux-x64/blender -b --factory-startup -P hall.py -- --out $RUN {} 2>&1 | grep -E \"Error|Traceback|line [0-9]|Saved\"'"
mkdir -p "$OUT"; scp -qr "nst-n6:taksh/$RUN/." "$OUT/"
