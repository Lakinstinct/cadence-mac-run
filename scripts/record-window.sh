#!/bin/bash
# record-window.sh <AppName> <seconds> <out.mp4> [fps]   Records only one app's window (re-resolves the window every frame, so a panel that opens and closes is followed).
# Needs: ffmpeg, swiftc, scripts/winlist.swift next to this file, Screen Recording permission.
set -u
APP=${1:-Cadence}; DUR=${2:-20}; OUT=${3:-window.mp4}; FPS=${4:-4}
D=$(cd "$(dirname "$0")" && pwd); TMP=$(mktemp -d)
[ -x /tmp/winlist ] || swiftc -O "$D/winlist.swift" -o /tmp/winlist || exit 1
END=$((SECONDS+DUR)); i=0; miss=0; DELAY=$(python3 -c "print(1/$FPS)")
while [ $SECONDS -lt $END ]; do
  # biggest visible window of the app, prefer normal windows (layer 0), else any (menu-bar panels use higher layers)
  WID=$(/tmp/winlist "$APP" | awk '$5>40 && $6>40 {print ($2==0?0:1), $5*$6, $1}' | sort -k1,1n -k2,2nr | head -1 | awk '{print $3}')
  if [ -n "$WID" ]; then screencapture -x -o -l"$WID" "$TMP/f$(printf %05d $i).png" 2>/dev/null && i=$((i+1)); else miss=$((miss+1)); fi
  sleep "$DELAY"
done
echo "frames=$i missed(no window)=$miss"
RATE=$(python3 -c "print(max(1,round($i/$DUR*100)/100))")  # real capture rate, so the clip plays at real speed
[ "$i" -ge 2 ] || { echo "no window frames captured"; exit 1; }
# windows differ in size: pad every frame onto one fixed canvas
ffmpeg -v error -y -framerate "$RATE" -pattern_type glob -i "$TMP/f*.png" -vf "scale=640:480:force_original_aspect_ratio=decrease,pad=640:480:(ow-iw)/2:(oh-ih)/2:color=black" -c:v libx264 -pix_fmt yuv420p -r 10 "$OUT" && echo "METHOD=window-frame-loop OUT=$OUT frames=$i"
