#!/bin/sh
# Adds bloom and a light grade to a render and writes WebP. finish.sh IN.png OUT.webp QUALITY BLUR
ffmpeg -v error -i "$1" -filter_complex "format=gbrp,split[a][b];[b]curves=all='0/0 0.72/0 1/0.85',gblur=sigma=$4[g];[a][g]blend=all_mode=screen,eq=contrast=1.05:saturation=1.1,format=rgb24" -f image2pipe -c:v ppm - | cwebp -quiet -q "$3" -m 6 -o "$2" -- -
