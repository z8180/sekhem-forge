#!/usr/bin/env python3
"""Cinematic edit layer: cuts on word hits, per-shot camera move + impact shake + flash, procedural sound design."""
import subprocess, os, math, wave, random
import numpy as np
SR=44100
def sh(c): subprocess.run(c,check=True)

def pick_cuts(words, dur, target=2.2):
    starts=[w['s'] for w in words]; cuts=[0.0]; t=target
    while t < dur-1.2:
        s=min(starts,key=lambda x:abs(x-t))
        if s-cuts[-1]>=1.4: cuts.append(round(s-0.04,2)); t=cuts[-1]+target
        else: t+=0.3
    cuts.append(dur); return cuts

def build_bg(clips, cuts, out, tmp):
    os.makedirs(tmp,exist_ok=True); parts=[]
    moves=['in','out','left','right','in','up']
    for i in range(len(cuts)-1):
        L=round(cuts[i+1]-cuts[i],3); c=clips[i%len(clips)]; off=0.0 if (i//len(clips))%2==0 else 1.2
        mv=moves[i%len(moves)]; p=os.path.join(tmp,f's{i:02d}.mp4'); parts.append(p)
        z0,z1={'in':(1.15,1.38),'out':(1.4,1.15)}.get(mv,(1.3,1.3))
        px={'left':'(1-t/%f)'%L,'right':'(t/%f)'%L}.get(mv,'0.5')
        py={'up':'(t/%f)'%L}.get(mv,'0.5')
        shake="+16*sin(95*t)*max(0,1-t/0.22)"
        vf=(f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,"
            f"scale=w='1080*({z0}+({z1}-{z0})*t/{L})':h=-2:eval=frame,"
            f"crop=1080:1920:x='(iw-1080)*{px}{shake}':y='(ih-1920)*{py}',"
            f"fade=t=in:st=0:d=0.1:color=white,format=yuv420p")
        if os.path.exists(p) and os.path.getsize(p)>5000: continue
        sh(['ffmpeg','-loglevel','error','-y','-ss',str(off),'-i',c,'-t',str(L),'-vf',vf,'-an','-c:v','libx264','-crf','18','-preset','veryfast',p])
    lst=os.path.join(tmp,'l.txt'); open(lst,'w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in parts))
    sh(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',lst,'-c','copy',out])
    return out

def _noise(n,rng): return rng.standard_normal(n)
def synth_sfx(cuts, hits, dur, out, seed=3):
    rng=np.random.default_rng(seed); y=np.zeros((int(dur*SR)+SR,2))
    def add(t,sig,g=1.0):
        i=int(t*SR); 
        if i<0: return
        n=min(len(sig),len(y)-i); y[i:i+n,0]+=sig[:n]*g; y[i:i+n,1]+=sig[:n]*g
    def whoosh(L=0.55):
        n=int(L*SR); x=_noise(n,rng); t=np.linspace(0,1,n)
        env=np.sin(np.pi*t)**2
        # sweeping lowpass via cumulative smoothing of varying length
        out=np.zeros(n); a=0.0
        for k in range(n):
            c=0.02+0.5*t[k]; a+=c*(x[k]-a); out[k]=a
        return out/np.max(np.abs(out)+1e-9)*env*0.55
    def impact(L=1.1):
        n=int(L*SR); t=np.arange(n)/SR
        f=48+60*np.exp(-t*14); ph=2*np.pi*np.cumsum(f)/SR
        body=np.sin(ph)*np.exp(-t*4.2); click=_noise(n,rng)*np.exp(-t*60)*0.35
        tail=_noise(n,rng)*np.exp(-t*5)*0.08
        return np.tanh((body*1.3+click+tail))*0.9
    def riser(L=1.8):
        n=int(L*SR); t=np.linspace(0,1,n); x=_noise(n,rng); 
        base=np.zeros(n); a=0
        for k in range(n):
            c=0.01+0.6*t[k]**2; a+=c*(x[k]-a); base[k]=a
        base=base/np.max(np.abs(base)+1e-9)
        tone=np.sin(2*np.pi*np.cumsum(180+900*t**2)/SR)*0.25
        return (base*0.6+tone)*(t**1.6)*0.7
    for c in cuts[1:-1]:
        add(max(0,c-0.32),whoosh(),0.8); add(c,impact(0.6),0.35)
    add(0.0,impact(),0.9)
    for h in hits: add(h,impact(),0.75)
    if len(cuts)>2: add(max(0,cuts[-2]-1.7),riser(),0.7)
    y=np.tanh(y*1.2)*0.9
    pcm=(y*32767).astype(np.int16)
    with wave.open(out,'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return out
