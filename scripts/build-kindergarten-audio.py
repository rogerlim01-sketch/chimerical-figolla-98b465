from pathlib import Path
import re, json, subprocess, tempfile
import numpy as np
import soundfile as sf
from kokoro import KPipeline

html=Path("index.html")
source=html.read_text(encoding="utf-8")
data=source.split("const kidWords=",1)[1].split("const photoTitles",1)[0]
words=list(dict.fromkeys(re.findall(r"word:'([^']+)'",data)))
assert len(words)==52, words
pipeline=KPipeline(lang_code="a",repo_id="hexgrad/Kokoro-82M")
folder=Path("audio/kindergarten")
folder.mkdir(parents=True,exist_ok=True)
manifest={}
for word in words:
    spoken={"x-ray":"X ray","yo-yo":"yo-yo"}.get(word,word)
    samples=[np.asarray(a,dtype=np.float32) for _,_,a in pipeline(spoken,voice="af_heart",speed=0.9) if a is not None]
    assert samples, word
    audio=np.concatenate(samples)
    assert len(audio)>2400 and np.isfinite(audio).all() and np.max(np.abs(audio))>0.01, word
    filename=re.sub(r"[^a-z0-9]+","-",word.lower())+".mp3"
    output=folder/filename
    with tempfile.TemporaryDirectory() as tmp:
        wav=Path(tmp)/"word.wav"
        sf.write(wav,audio,24000)
        subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(wav),"-af","loudnorm=I=-19:TP=-2:LRA=7","-ar","24000","-ac","1","-b:a","64k",str(output)],check=True)
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(output)]))
    assert 0.15<duration<10 and output.stat().st_size>1000, word
    manifest[word]=str(output)
    print(word,round(duration,2),output.stat().st_size)
assert len(manifest)==52
(folder/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
# Only change kindergarten vocabulary playback after every file passes.
marker="onclick=\"say('\${item.word}')\""
replacement="onclick=\"K.playWord('\${item.word}')\""
if marker in source:
    source=source.replace(marker,replacement)
elif replacement not in source:
    raise RuntimeError("Vocabulary button not found")
old="window.SuperHeroes=SuperHeroes;"
new="""window.SuperHeroes=SuperHeroes;
K.playWord=function(w){const files="""+json.dumps(manifest)+""";const src=files[w];if(src)fixedAudio(src);else toast('找不到單字音檔')};
"""
# K is the kindergarten controller, fixedAudio is in the same scope.
if "K.playWord=function" not in source:
    assert old in source
    source=source.replace(old,new)
html.write_text(source,encoding="utf-8")
