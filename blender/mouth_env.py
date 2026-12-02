# wav -> per-frame mouth-open envelope JSON for scene_char.py
# usage: python3 mouth_env.py in.wav out.json [fps]
import sys, wave, json, struct

wav_path, out_path = sys.argv[1], sys.argv[2]
fps = int(sys.argv[3]) if len(sys.argv) > 3 else 24

w = wave.open(wav_path, 'rb')
sr, nch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
raw = w.readframes(n); w.close()

import array
a = array.array('h', raw)
if nch > 1: a = a[::nch]

per = max(1, sr // fps)
env = {}
mx = 1
vals = []
for i in range(0, len(a), per):
    seg = a[i:i+per]
    rms = (sum(x*x for x in seg) / max(1, len(seg))) ** 0.5
    vals.append(rms); mx = max(mx, rms)
for f, v in enumerate(vals, start=1):
    env[f] = round(min(1.0, (v / mx) * 1.4), 3)
json.dump(env, open(out_path, 'w'))
print("frames:", len(env))
