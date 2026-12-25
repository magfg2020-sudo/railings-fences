#!/bin/bash
# Builds the zip and runs the tests in both Blender versions, side by side. Each run has its own user folder.
cd "$(dirname "$0")/.."; mkdir -p out; V=$(grep '^version' railings_fences/blender_manifest.toml | cut -d'"' -f2); Z=$(cygpath -m "$PWD/release/railings_fences-$V.zip"); rm -rf railings_fences/__pycache__
"/e/programs 3/blender.exe" --command extension build --source-dir railings_fences --output-dir release 2>&1 | grep -i "created\|error"
one() { D=$PWD/out/$1-$3; rm -rf "$D"; mkdir -p "$D/user"; W=$(cygpath -m "$D"); export BLENDER_USER_RESOURCES="$W/user"
  if [ $3 = buttons ]; then "$2" -b --factory-startup -t 1 --python-exit-code 1 -P test/ops.py -- "$Z" > "$D/log" 2>&1; echo "== $1 buttons: exit $?"; grep -v "^Info\|^$\|^STATUS\|TBB\|Saved\|^Blender\|^Read" "$D/log" | tail -${N:-12}
  else timeout 90 "$2" --factory-startup -t 1 --enable-event-simulate -p 50 50 1100 750 -P test/click.py -- "$W" > "$D/log" 2>&1; echo "== $1 clicks: exit $?"; cat "$D/click.txt"; grep -i "error\|Traceback" "$D/log"; fi; }
A=$(ls /e/blender42test/*/blender.exe | head -1); B="/e/programs 3/blender.exe"
for k in buttons clicks; do one 4.2 "$A" $k > out/r4.2-$k.txt 2>&1 & one 5.2 "$B" $k > out/r5.2-$k.txt 2>&1 & done; wait; cat out/r[45].2-*.txt
