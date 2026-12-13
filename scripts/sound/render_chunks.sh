#!/bin/bash
# chunked render in fresh processes (low-RAM sandbox), then concat + mux the full mix
set -e
P=$1; SEG=${2:-8}
R="$(cd "$(dirname "$0")/.." && pwd)/zelva_render.py"
TOTAL=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $P/audio/voice.wav)
mkdir -p $P/build/slices; cd $P/build/slices; : > list.txt
i=0; s=0
while python3 -c "import sys; sys.exit(0 if $s < $TOTAL - 0.01 else 1)"; do
  e=$(python3 -c "print(min($s+$SEG, $TOTAL))")
  f=$(printf "s%02d.mp4" $i)
  if [ ! -f $f.done ]; then
    cd /tmp && uv run -q --with numpy --with scipy --with pyyaml --with pillow --with opencv-python-headless python $R $P --start $s --end $e --out $P/build/slices/$f --crf 21 --maxrate 7M 2>&1 | tail -1
    cd $P/build/slices; touch $f.done
  fi
  echo "file '$f'" >> list.txt
  i=$((i+1)); s=$e
done
ffmpeg -y -v error -f concat -safe 0 -i list.txt -i $P/audio/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart $P/final.mp4
echo RENDER_DONE
