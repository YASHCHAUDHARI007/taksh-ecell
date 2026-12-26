#!/bin/sh
# Full-quality render on nst-n6 into ~/taksh/painted. Usage: final.sh start | status
set -eu
cd "$(dirname "$0")"
if [ "$1" = start ]; then
  ssh -o BatchMode=yes nst-n6 'mkdir ~/taksh/painted && cd ~/taksh/painted && mkdir wide tall stills'
  scp -q hall.py title.ttf nst-n6:taksh/painted/
  ssh -o BatchMode=yes nst-n6 'cat > ~/taksh/painted/run.sh' <<'R'
B="nice -n 10 $HOME/opt/blender-5.3.0-linux-x64/blender -b --factory-startup -P hall.py --"
for v in rocket megaphone chess candles gem rings mic turntable; do $B --out stills --view prop-$v --size 1000x1000 --samples 192; done
for v in pillars turning arch lamps sphere; do $B --out stills --view $v --size 1920x1200 --samples 160; done
touch stills/done
# Every fourth frame first, so the flight can be tried early.
for f in 1-120:4 3-120:4 2-120:2; do $B --out wide --frames $f --size 1600x900 --samples 72; done &
for f in 1-120:4 3-120:4 2-120:2; do $B --out tall --frames $f --size 720x1440 --samples 56; done &
wait; touch done
R
  ssh -o BatchMode=yes nst-n6 'cd ~/taksh/painted && setsid -f sh run.sh > run.log 2>&1 < /dev/null; echo started'
else
  ssh -o BatchMode=yes nst-n6 'cd ~/taksh/painted; echo stills $(ls stills | wc -l) wide $(ls wide | wc -l) tall $(ls tall | wc -l); ls done 2>/dev/null; grep -E "Error|Traceback" run.log | grep -v HIP | head -5'
fi
