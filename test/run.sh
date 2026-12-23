#!/bin/bash
# Builds the zip and runs the tests in both Blender versions.
cd "$(dirname "$0")/.."; mkdir -p out; Z=$(cygpath -m "$PWD/release/railings_fences-1.0.0.zip"); O=$(cygpath -m "$PWD/out")
"/e/programs 3/blender.exe" --command extension build --source-dir railings_fences --output-dir release 2>&1 | grep -i "created\|error"
for b in /e/blender42test/*/blender.exe "/e/programs 3/blender.exe"; do
  "$b" -b --factory-startup --python-exit-code 1 -P test/ops.py -- "$Z" 2>&1 | grep -v "^Info\|^$\|^STATUS\|TBB\|Saved\|^Blender\|^Read" | tail -${1:-30}
  [ -f test/click.py ] && { rm -f out/click.txt; timeout 90 "$b" --factory-startup --enable-event-simulate -p 50 50 1100 750 -P test/click.py -- "$O" >out/log.txt 2>&1; tail -${2:-4} out/click.txt; }
done; true
