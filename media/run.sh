#!/usr/bin/env bash
set -uo pipefail
mkdir -p out
( set -e
  command -v ffmpeg >/dev/null || { sudo apt-get update -qq; sudo apt-get install -y -qq ffmpeg; }
  python3 media/fetch.py
  if [ -f media/final.m4a ] && grep -q '"whisper":true' media/job.json; then
    python3 -m venv /tmp/v; /tmp/v/bin/pip install -q --prefer-binary faster-whisper
    ffmpeg -v error -y -i media/final.m4a -ac 1 -ar 16000 /tmp/f.wav
    /tmp/v/bin/python - <<'P'
import json,wave,numpy as np
from faster_whisper import WhisperModel
w=wave.open('/tmp/f.wav');a=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
s,_=WhisperModel('small.en',device='cpu',compute_type='int8').transcribe(a,language='en',word_timestamps=True)
json.dump([(x.word.strip(),round(x.start,2),round(x.probability,2)) for q in s for x in q.words],open('out/final_words.json','w'))
P
  fi
  if [ -f media/scene.json.gz ] && python3 -c "import json,sys;sys.exit(not json.load(open('media/job.json')).get('blender'))"; then
    sudo apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 libxkbcommon0 libsm6
    curl -sSfL https://download.blender.org/release/Blender4.5/blender-4.5.1-linux-x64.tar.xz | tar xJ -C /tmp
    /tmp/blender-4.5.1-linux-x64/blender -b --factory-startup -P media/blender_test.py
  fi ) > out/log.txt 2>&1; code=$?
tail -n 60 out/log.txt; cp -r out /tmp/out
git config user.name whybuilt-bot; git config user.email whybuilt-bot@users.noreply.github.com
git checkout -q --orphan media-out; git rm -rfq .; rm -rf out; cp -r /tmp/out/* .
git add -A; git commit -qm "Media inputs with licences"; git push -qf origin media-out
exit $code
