#!/bin/bash
# record-screen.sh <seconds> <out.mp4>   Records the whole macOS screen.
# Order tried: 1 screencapture -v (proven on macos-26 runner)  2 ffmpeg avfoundation  3 screencapture frame loop stitched by ffmpeg.
# Needs: ffmpeg (brew install ffmpeg). Screen Recording permission (hosted runners: see grant-tcc.sh).
set -u
DUR=${1:-30}; OUT=${2:-screen.mp4}; TMP=$(mktemp -d); MOV="$TMP/s.mov"
ok(){ [ -s "$1" ] && [ "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$1" 2>/dev/null | cut -d. -f1)" -ge 1 ] 2>/dev/null; }
echo "method 1: screencapture -v for ${DUR}s"
screencapture -v -V "$DUR" "$MOV" 2>"$TMP/e1" && ok "$MOV" && { ffmpeg -v error -y -i "$MOV" -vf "scale=1280:-2,fps=15" -c:v libx264 -crf 28 -pix_fmt yuv420p -an "$OUT"; echo "METHOD=screencapture-v OUT=$OUT"; exit 0; }
cat "$TMP/e1"
echo "method 2: ffmpeg avfoundation"
ffmpeg -v error -y -f avfoundation -framerate 15 -capture_cursor 1 -i "Capture screen 0" -t "$DUR" -vf "scale=1280:-2" -pix_fmt yuv420p "$OUT" 2>"$TMP/e2" && ok "$OUT" && { echo "METHOD=ffmpeg-avfoundation OUT=$OUT"; exit 0; }
cat "$TMP/e2"
echo "method 3: screencapture frame loop"
END=$((SECONDS+DUR)); i=0
while [ $SECONDS -lt $END ]; do screencapture -x -C "$TMP/f$(printf %05d $i).png"; i=$((i+1)); sleep 0.2; done
ffmpeg -v error -y -framerate 5 -pattern_type glob -i "$TMP/f*.png" -vf "scale=1280:-2" -c:v libx264 -pix_fmt yuv420p "$OUT" && ok "$OUT" && { echo "METHOD=frame-loop OUT=$OUT frames=$i"; exit 0; }
echo "ALL METHODS FAILED"; exit 1
