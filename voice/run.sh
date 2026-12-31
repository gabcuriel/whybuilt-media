#!/usr/bin/env bash
# voice/job.txt: one line per script: script file in voice/, then the speed. Several scripts share one run.
set -uo pipefail
mkdir -p out
main() {
  set -e
  sudo apt-get update -qq; sudo apt-get install -y -qq espeak-ng ffmpeg python3-venv
  python3 -m venv /tmp/venv; . /tmp/venv/bin/activate
  pip install -q "torch==2.6.0" --index-url https://download.pytorch.org/whl/cpu
  pip install -q --prefer-binary "kokoro>=0.9.4" soundfile faster-whisper scipy numpy pip pip-licenses
  while read -r S R; do
    case "$S" in ""|\#*) continue;; esac
    O="out/${S%.json}"
    V=$(python -c "import json,sys;print(json.load(open(sys.argv[1]))['voice'])" "voice/$S")
    python voice/voice.py "voice/$S" "$O" --kokoro "$V" --speed "$R" </dev/null
    python voice/mix.py "voice/$S" "$O" </dev/null
  done < voice/job.txt
  python - <<'P'
import json,glob,os,sys
sys.path.insert(0,'voice')
from voice import pcm16k
from faster_whisper import WhisperModel
m=WhisperModel("small.en",device="cpu",compute_type="int8")
for d in glob.glob("out/*/"):
    r={}
    for f in("voice","mix"):
        s,_=m.transcribe(pcm16k(f"{d}{f}.wav"),language="en",word_timestamps=True);s=list(s)
        r[f]=" ".join(x.text.strip() for x in s);r[f+"_words"]=[(w.word.strip(),round(w.probability,2)) for x in s for w in x.words]
    json.dump(r,open(d+"heard.json","w"),indent=1);os.remove(d+"mix.wav")
P
  pip-licenses --packages kokoro misak faster-whisper ctranslate2 torch soundfile numpy scipy --format=markdown > out/licences.txt
  for M in hexgrad/Kokoro-82M Systran/faster-whisper-small.en; do
    curl -s "https://huggingface.co/api/models/$M" | python -c "import json,sys;d=json.load(sys.stdin);print('$M',(d.get('cardData') or {}).get('license'),d.get('sha'))" >> out/licences.txt
  done
}
( main ) > out/log.txt 2>&1; code=$?
tail -n 30 out/log.txt
cp -r out /tmp/out
git config user.name whybuilt-bot; git config user.email actions@users.noreply.github.com
git checkout -q --orphan voice-out; git rm -rfq .; rm -rf out; cp -r /tmp/out/* .
git add -A; git commit -qm "Narration"; git push -qf origin voice-out
exit $code
