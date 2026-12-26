#!/bin/sh
# Copies the flight frames from nst-n6 into $1, grades them and writes public/flight/{wide,tall}/NNN.webp.
set -eu
RAW=$1; cd "$(dirname "$0")/.."
mkdir -p "$RAW" public/flight/wide public/flight/tall
rsync -a nst-n6:taksh/painted/wide nst-n6:taksh/painted/tall "$RAW/"
for size in wide tall; do
  ls "$RAW/$size" | sed 's/^0\(...\)\.png$/\1/' | xargs -P6 -I{} ./blender/finish.sh "$RAW/$size/0{}.png" "public/flight/$size/{}.webp" 56 14
done
du -sh public/flight/wide public/flight/tall
