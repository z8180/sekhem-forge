#!/usr/bin/env python3
"""Natural Arabic TTS: one clip per sentence, real breathing gaps, room tone, gentle chain.
Why: a single long edge-tts call runs words together with no pauses, which is what makes it
sound robotic. Sentence-level clips + gaps + a short room reverb fix most of it."""
import asyncio, os, subprocess, time, edge_tts

CHAIN = ("highpass=f=85,lowpass=f=13000,"
         "equalizer=f=190:t=q:w=1.0:g=2.5,"
         "equalizer=f=2800:t=q:w=1.4:g=-2,"
         "equalizer=f=6200:t=q:w=2.0:g=1.5,"
         "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2")

def _tts(text, voice, out, rate=None, pitch=None, tries=5):
    if os.path.exists(out) and os.path.getsize(out) > 3000: return out
    kw = {}
    if rate: kw["rate"] = rate
    if pitch: kw["pitch"] = pitch
    for a in range(tries):
        try:
            asyncio.run(edge_tts.Communicate(text, voice, **kw).save(out))
            if os.path.getsize(out) > 3000: return out
        except Exception as e:
            print("tts retry", type(e).__name__, a, flush=True); time.sleep(2 + 2*a)
    raise RuntimeError("tts failed: " + text[:40])

def build(lines, voice, outdir, gap=0.42, rate=None, pitch=None, process=True, room=True):
    os.makedirs(outdir, exist_ok=True)
    parts = []
    for i, s in enumerate(lines):
        parts.append(_tts(s, voice, os.path.join(outdir, f"s{i:03d}.mp3"), rate, pitch))
    sil = os.path.join(outdir, "gap.wav")
    subprocess.run(["ffmpeg","-loglevel","error","-y","-f","lavfi","-i","anullsrc=r=24000:cl=mono","-t",str(gap),sil],check=True)
    lst = os.path.join(outdir, "list.txt")
    with open(lst,"w") as f:
        for i,p in enumerate(parts):
            f.write(f"file '{os.path.abspath(p)}'\n")
            if i < len(parts)-1: f.write(f"file '{os.path.abspath(sil)}'\n")
    raw = os.path.join(outdir, "voice_raw.mp3")
    subprocess.run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i",lst,"-ar","24000","-b:a","192k",raw],check=True)
    if not process: return raw
    af = CHAIN + (",aecho=0.85:0.5:13|27:0.16|0.08" if room else "") + ",alimiter=limit=0.95"
    dst = os.path.join(outdir, "voice.mp3")
    subprocess.run(["ffmpeg","-loglevel","error","-y","-i",raw,"-af",af,"-ar","44100","-b:a","192k",dst],check=True)
    return dst
