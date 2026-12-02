import os, time, torch, torchaudio
from huggingface_hub import snapshot_download
from TTS.tts.configs.xtts_config import XttsConfig
from TTS.tts.models.xtts import Xtts
t=time.time()
d=snapshot_download("KickItLikeShika/NileTTS-XTTS"); print(os.listdir(d))
# base XTTS-v2 config + vocab are needed
b=snapshot_download("coqui/XTTS-v2", allow_patterns=["config.json","vocab.json"])
cfg=XttsConfig(); cfg.load_json(os.path.join(b,"config.json"))
m=Xtts.init_from_config(cfg)
m.load_checkpoint(cfg, checkpoint_path=os.path.join(d,"model.pth"), vocab_path=os.path.join(b,"vocab.json"), use_deepspeed=False)
m.eval(); print("load",time.time()-t)
gpt,spk=m.get_conditioning_latents(audio_path=["tts/ref.wav"])
lines=["المخ، بيقرر في ثانية تكمل ولا لأ.","كل مرة تكمل، بتبني مسار أقوى.","العادة، مش إرادة. انتباهك، سلاح."]
os.makedirs("out",exist_ok=True)
for i,s in enumerate(lines):
    t=time.time()
    o=m.inference(s,"ar",gpt,spk,temperature=0.6)
    torchaudio.save(f"out/nile_{i}.wav",torch.tensor(o["wav"]).unsqueeze(0),24000)
    print(i,"gen sec",time.time()-t,flush=True)
