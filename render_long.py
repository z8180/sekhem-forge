#!/usr/bin/env python3
"""Chunked, resumable HyperFrames render + stitch + audio mix.
usage: render_long.py SCENE_DIR TOTAL_SECONDS [--chunk 5] [--budget 100] [--voice v.mp3] [--music m.oga] [--out out.mp4]
Re-run the same command until it prints DONE: finished chunks are skipped (resume)."""
import subprocess, sys, os, time, argparse
ap=argparse.ArgumentParser(); ap.add_argument('scene'); ap.add_argument('total',type=float)
ap.add_argument('--chunk',type=float,default=5); ap.add_argument('--budget',type=float,default=1e9)
ap.add_argument('--only',default=''); ap.add_argument('--no-stitch',action='store_true'); ap.add_argument('--voice'); ap.add_argument('--music'); ap.add_argument('--out',default='final.mp4')
a=ap.parse_args(); t0=time.time(); rd=os.path.join(a.scene,'renders'); os.makedirs(rd,exist_ok=True)
lock=os.path.expanduser('~/.cache/hyperframes/locks/render.lock')
n=int(-(-a.total//a.chunk)); parts=[]
for i in range(n):
    s=i*a.chunk; e=min(a.total,s+a.chunk); p=os.path.join(rd,f'chunk_{i:04d}.mp4'); parts.append(p)
    if os.path.exists(p) and os.path.getsize(p)>10000: continue
    if a.only and not (int(a.only.split('-')[0])<=i<=int(a.only.split('-')[1])): continue
    if time.time()-t0>a.budget: print(f'PAUSED at chunk {i}/{n}; re-run to resume'); sys.exit(0)
    if os.path.exists(lock): os.remove(lock)
    r=subprocess.run(['npx','hyperframes','render','--start',str(s),'--end',str(e),'-o',p]+(['--resolution',os.environ['VS_RES']] if os.environ.get('VS_RES') else []),cwd=a.scene,capture_output=True,text=True)
    if r.returncode or not os.path.exists(p): print('chunk failed',i,r.stdout[-300:]); sys.exit(1)
    print(f'chunk {i+1}/{n} ok {time.time()-t0:.0f}s')
if a.no_stitch: print('CHUNKS DONE'); sys.exit(0)
lst=os.path.join(rd,'list.txt'); open(lst,'w').write(''.join(f"file '{os.path.abspath(p)}'\n" for p in parts))
sil=os.path.join(rd,'silent.mp4'); subprocess.run(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',lst,'-c','copy',sil],check=True)
if a.voice:
    cmd=['ffmpeg','-loglevel','error','-y','-i',sil,'-i',a.voice]
    if a.music:
        cmd+=['-stream_loop','-1','-i',a.music,'-filter_complex',"[1:a]highpass=f=70,equalizer=f=140:t=q:w=1:g=3,acompressor=threshold=-18dB:ratio=3,volume=1.4,asplit[v1][v2];[2:a]volume=0.3[m];[m][v1]sidechaincompress=threshold=0.04:ratio=6:attack=20:release=400[md];[v2][md]amix=inputs=2:duration=first:normalize=0[a]"]
    else: cmd+=['-filter_complex','[1:a]acompressor=threshold=-18dB:ratio=3[a]']
    cmd+=['-map','0:v','-map','[a]','-t',str(a.total),'-c:v','libx264','-crf','25','-c:a','aac','-b:a','160k',a.out]
    subprocess.run(cmd,check=True)
else: os.replace(sil,a.out)
print('DONE',a.out)
