"""Subtle tactile mix from real recordings only (Pixabay). Single hits are cut out of longer takes by onset detection."""
import numpy as np, subprocess, wave, random
SR = 48000; DUR = 270/24; N = int(SR*(DUR+0.5)); out = np.zeros(N); random.seed(4)
def raw(name, af=None):
    cmd = ["ffmpeg","-loglevel","error","-i","px/"+name] + (["-af", af] if af else []) + ["-ac","1","-ar",str(SR),"-f","f32le","-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True).stdout, dtype=np.float32).astype(float)
def hits(x, length, min_gap=0.25, thr=0.25):
    env = np.convolve(np.abs(x), np.ones(240)/240, 'same'); pk = env.max(); res = []; i = 0
    while i < len(x):
        if env[i] > thr*pk:
            s = max(0, i-200); seg = x[s:s+int(length*SR)].copy()
            f = int(.04*SR); seg[-f:] *= np.linspace(1, 0, f); seg[:60] *= np.linspace(0, 1, 60)
            res.append((env[i:i+int(.05*SR)].max(), seg)); i += int(min_gap*SR)
        else: i += 120
    return res
def norm(seg): return seg/(np.abs(seg).max()+1e-9)
def pick(lst, k=None):  # prefer gentler hits: the middle of the loudness range
    lst = sorted(lst, key=lambda t: t[0]); mid = lst[len(lst)//4: 3*len(lst)//4] or lst
    return [norm(s) for _, s in mid]
def place(sig, t, g):
    i = int(max(0, t)*SR); j = min(N, i+len(sig)); out[i:j] += sig[:j-i]*g
F = lambda f: f/24
keys = pick(hits(raw("macbook-keys.mp3", "highpass=f=120"), .14, .1, .12) + hits(raw("macbook-typing.mp3", "highpass=f=120"), .14, .1, .2))
steps = pick(hits(raw("wooden-blocks.mp3", "lowpass=f=5000,highpass=f=90"), .22, .3, .3))
soft = pick(hits(raw("soft-impact.mp3", "lowpass=f=4000"), .35, .5, .3))
paper = raw("paper-pile.mp3"); pen = np.convolve(np.abs(paper), np.ones(480)/480, 'same'); st = np.argmax(pen > .3*pen.max())
paper = norm(paper[max(0, st-800): st + int(1.6*SR)]); paper[-int(.3*SR):] *= np.linspace(1, 0, int(.3*SR))
glass = pick(hits(raw("glass-gentle.mp3"), .5, .6, .3)); tap = pick(hits(raw("glass-tap.mp3"), .3, .3, .3))
whoosh = norm(raw("deep-whoosh.mp3", "lowpass=f=2500"))[:int(1.2*SR)]; whoosh[-int(.3*SR):] *= np.linspace(1, 0, int(.3*SR))

room = norm(raw("cinematic-room-tone.mp3", "lowpass=f=2500"))
place(room[:N], 0, .03)
lands = [(45,'J'),(53,'O'),(62,'B'),(74,'space'),(83,'H'),(91,'U'),(99,'N'),(108,'T'),(121,'space2'),(129,'H'),(139,'Q'),(164,'return')]
for i,(f,lab) in enumerate(lands):
    k = keys[i % len(keys)]
    if lab.startswith('space'): place(k, F(f), .26); place(keys[(i+7) % len(keys)], F(f)+.012, .14)   # wide bar: two soft clacks
    elif lab == 'return': place(k, F(f), .36); place(keys[(i+3) % len(keys)], F(f)+.008, .22); place(random.choice(steps), F(f), .18)
    else: place(k, F(f), .22)
    place(random.choice(steps), F(f)-.004, .1)          # his body touching down, very soft
place(random.choice(tap), F(165), .05)                   # the table appearing: almost nothing
place(random.choice(soft), F(226), .07)                  # sticky note lands on his head: a whisper
out = out[:int(SR*DUR)]; out = out/np.abs(out).max()*.6
with wave.open("mix4.wav","wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes())
print("ok")
