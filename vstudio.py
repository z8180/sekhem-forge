#!/usr/bin/env python3
"""vstudio: spec -> cinematic Arabic video. Versioned, chunked, resumable.
  python3 vstudio.py make spec.json [--budget 100]     (re-run the same command to resume)
spec.json: {"name","lines":["..."],"keys":["word"],"voice":"ar-EG-ShakirNeural","bg":["clip.mp4",...],"music":"file","fps":30}
Voice rule (tested): no pitch/rate args; put a comma after words that collide (e.g. 'المخ،')."""
import json,os,re,sys,shutil,subprocess,asyncio,glob,time
H=os.path.dirname(os.path.abspath(__file__))
def run(c,**k): return subprocess.run(c,check=True,**k)
def version_dir(name):
    base=os.path.join(H,'projects',name); os.makedirs(base,exist_ok=True)
    vs=sorted(glob.glob(base+'/v*')); return vs
def make(specp,budget,only='',nostitch=False):
    spec=json.load(open(specp)); name=spec['name']
    vs=version_dir(name)
    # resume: reuse last unfinished version, else new
    cur=vs[-1] if vs and not os.path.exists(vs[-1]+'/video.mp4') else os.path.join(H,'projects',name,f'v{len(vs)+1}')
    os.makedirs(cur,exist_ok=True); scene=cur+'/scene'
    if not os.path.exists(cur+'/dur.txt'):
        shutil.copytree(H+'/template',scene,ignore=shutil.ignore_patterns('renders','work-*'),dirs_exist_ok=True)
        os.symlink(H+'/node_modules',scene+'/node_modules') if not os.path.exists(scene+'/node_modules') else None
        shutil.copy(specp,cur+'/spec.json')
        text=' '.join(spec['lines'])
        import voice as _v
        if spec.get('voice_style','seg')=='seg':
            _v.build(spec['lines'],spec.get('voice','ar-EG-ShakirNeural'),scene+'/assets/voice_src',
                     gap=spec.get('gap',0.42),rate=spec.get('rate'),pitch=spec.get('pitch'))
            shutil.copy(scene+'/assets/voice_src/voice.mp3',scene+'/assets/voice.mp3')
        else:
            import edge_tts
            async def tts():
                for k in range(4):
                    try: await edge_tts.Communicate(text,spec.get('voice','ar-EG-ShakirNeural')).save(scene+'/assets/voice.mp3'); return
                    except Exception as e: print('tts retry',e); await asyncio.sleep(2)
                raise SystemExit('voice failed')
            asyncio.run(tts())
        from faster_whisper import WhisperModel
        m=WhisperModel('small',device='cpu',compute_type='int8')
        seg,_=m.transcribe(scene+'/assets/voice.mp3',language='ar',word_timestamps=True)
        w=[(x.word.strip(),float(x.start),float(x.end)) for s in seg for x in s.words]
        toks=[t for t in re.split(r'\s+',text) if t]
        clean=lambda t:re.sub(r'[،,.؟?!:]','',t)
        if len(w)!=len(toks): print(f'warn: whisper words {len(w)} != script words {len(toks)}; using whisper text'); toks=[x[0] for x in w]; n=min(len(w),len(toks))
        words=[]
        for i,(t,(_,s,e)) in enumerate(zip(toks,w)):
            nxt=w[i+1][1] if i+1<len(w) else s+1
            words.append({'w':clean(t),'s':round(s+.03,2),'e':round(min(e,s+.85,nxt),2)})
        dur=round(float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',scene+'/assets/voice.mp3']))+0.3,2)
        # caption lines with timing
        lines=[];idx=0
        for L in spec['lines']:
            n=len([t for t in L.split() if t]); s=words[idx]['s'] if idx<len(words) else dur; idx+=n; lines.append([L,s])
        for i in range(len(lines)): lines[i].append(lines[i+1][1]-.05 if i+1<len(lines) else dur-.1)
        def bold(L): 
            for k in spec.get('keys',[]): L=L.replace(k,'<b>'+k+'</b>')
            return L
        jl=json.dumps([[bold(a),b,c] for a,b,c in lines],ensure_ascii=False)
        h=open(scene+'/index.html').read()
        h=re.sub(r'const lines=\[.*?\];','const lines='+jl+';',h,flags=re.S)
        h=re.sub(r'const KEY=new Set\(\[.*?\]\);','const KEY=new Set('+json.dumps(spec.get('keys',[]),ensure_ascii=False)+');',h)
        h=h.replace('14.7',str(dur))
        h=re.sub(r'\n.*#v2.*','',h); h=re.sub(r'\n.*#flash".*','',h)
        h=re.sub(r' <video id="v2".*?</video>\n','',h,flags=re.S)
        h=h.replace('#f2b53a',spec.get('accent','#f2b53a')).replace('242,181,58',spec.get('accent_rgb','242,181,58'))
        if spec.get('bgfilter'): h=re.sub(r'filter:contrast\(1\.1\) brightness\(\.95\)','filter:'+spec['bgfilter'],h)
        open(scene+'/index.html','w').write(h)
        open(scene+'/params.js','w').write('window.WORDS='+json.dumps(words,ensure_ascii=False)+';')
        # background: concat clips (looped) to cover duration
        bgs=[os.path.abspath(b) for b in spec.get('bg',[scene+'/assets/vid/bg3d.mp4'])]
        if spec.get('cine'):
            import cine
            cuts=cine.pick_cuts(words,dur,spec.get('cut_every',2.2)); print('cuts',cuts)
            cine.build_bg(bgs,cuts,scene+'/assets/vid/bg3d.mp4',cur+'/shots')
            hits=[w['s'] for w in words if w['w'] in spec.get('keys',[])]
            cine.synth_sfx(cuts,hits,dur,cur+'/sfx.wav')
            run(['ffmpeg','-loglevel','error','-y','-i',scene+'/assets/voice.mp3','-i',cur+'/sfx.wav','-filter_complex','[0:a]volume=1.0[v];[1:a]volume=0.55[s];[v][s]amix=inputs=2:duration=longest:normalize=0[a]','-map','[a]','-b:a','192k',scene+'/assets/voice_mix.mp3'])
            os.replace(scene+'/assets/voice_mix.mp3',scene+'/assets/voice.mp3')
            h2=open(scene+'/index.html').read(); h2=h2.replace('tl.fromTo("#v1",{scale:1.0},{scale:1.22,duration:14,ease:"none"},0);',''); open(scene+'/index.html','w').write(h2)
        else:
            lst=cur+'/bg.txt'; open(lst,'w').write(''.join(f"file '{b}'\n" for b in bgs*max(1,int(dur/10)+1)))
            run(['ffmpeg','-loglevel','error','-y','-f','concat','-safe','0','-i',lst,'-t',str(dur),'-vf','scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p','-an','-c:v','libx264','-crf','22',scene+'/assets/vid/bg3d.mp4'])
        open(cur+'/dur.txt','w').write(str(dur))
        print('prepared',cur,'duration',dur)
    dur=float(open(cur+'/dur.txt').read())
    cmd=[sys.executable,H+'/render_long.py',scene,str(dur),'--chunk','5','--budget',str(budget),'--voice',scene+'/assets/voice.mp3','--out',cur+'/video.mp4']
    if spec.get('music'): cmd+=['--music',spec['music']]
    if only: cmd+=['--only',only]
    if nostitch: cmd+=['--no-stitch']
    run(cmd)
    if os.path.exists(cur+'/video.mp4'):
        open(cur+'/credits.txt','w').write('\n'.join(spec.get('credits',['(add credits for every clip/music used)'])))
        print('VERSION READY',cur+'/video.mp4')
if __name__=='__main__':
    if sys.argv[1]=='make':
        g=lambda k,d='': sys.argv[sys.argv.index(k)+1] if k in sys.argv else d
        make(sys.argv[2],float(g('--budget',1e9)),g('--only'),'--no-stitch' in sys.argv)
