#!/usr/bin/env bash
# Narration of voice/script.json with Kokoro (Apache-2.0), then a check with Whisper (MIT).
# Runs on a free standard runner. Results go to the branch "voice-out", not to the website.
set -uo pipefail
mkdir -p out
main() {
  set -e
  sudo apt-get update -qq; sudo apt-get install -y -qq espeak-ng ffmpeg python3-venv
  python3 -m venv /tmp/venv; . /tmp/venv/bin/activate
  pip install -q torch --index-url https://download.pytorch.org/whl/cpu
  pip install -q "kokoro>=0.9.4" soundfile faster-whisper scipy numpy pip
  V=$(python -c "import json;print(json.load(open('voice/script.json'))['voice'])")
  python voice/voice.py voice/script.json out --kokoro "$V" --speed 1.0
  python voice/mix.py voice/script.json out
  python - <<'P'
import json
from faster_whisper import WhisperModel
m=WhisperModel("small.en",device="cpu",compute_type="int8");r={}
for f in("voice","mix"):
    s,_=m.transcribe(f"out/{f}.wav",language="en");r[f]=" ".join(x.text.strip() for x in s)
json.dump(r,open("out/heard.json","w"),indent=1)
P
}
( main ) > out/log.txt 2>&1; code=$?
tail -n 30 out/log.txt; rm -f out/mix.wav
cp -r out /tmp/out
git config user.name whybuilt-bot; git config user.email actions@users.noreply.github.com
git checkout -q --orphan voice-out; git rm -rfq .; rm -rf out; cp /tmp/out/* .
git add *.txt *.wav *.json 2>/dev/null || git add log.txt
git commit -qm "Narration"; git push -qf origin voice-out
exit $code
