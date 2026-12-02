# MuseTalk v1.5 talking-character test v2 on Kaggle T4 (py3.13-safe deps).
import os, subprocess, glob, sys

def run(cmd, check=True):
    print("+", cmd, flush=True)
    return subprocess.run(cmd, shell=True, check=check)

import torch
print("torch", torch.__version__, "cuda", torch.version.cuda, flush=True)

# 1) locate inputs robustly (mount path may differ from slug guess)
IMG = AUD = None
for root, _, files in os.walk("/kaggle/input"):
    for f in files:
        if f == "char3_girl.png": IMG = os.path.join(root, f)
        if f == "girl_line_ar-EG.mp3": AUD = os.path.join(root, f)
print("IMG:", IMG, "AUD:", AUD, flush=True)
print("input listing:", os.listdir("/kaggle/input") if os.path.exists("/kaggle/input") else "NO /kaggle/input", flush=True)
assert IMG and AUD, "dataset files not found under /kaggle/input"

os.chdir("/kaggle/working")
if not os.path.exists("MuseTalk"):
    run("git clone --depth 1 https://github.com/TMElyralab/MuseTalk.git")
os.chdir("/kaggle/working/MuseTalk")

# 2) deps: modern pins compatible with py3.13; skip tensorflow/gradio/numpy pin
run("pip install -q --no-cache-dir openmim diffusers==0.30.2 accelerate==0.28.0 "
    "transformers==4.39.2 huggingface_hub==0.30.2 opencv-python-headless soundfile "
    "librosa einops omegaconf ffmpeg-python 'imageio[ffmpeg]' gdown")
run("pip install -q -U setuptools pip")
# torch downgrade: mmcv prebuilt wheels only exist up to torch 2.4.x/cu121; Kaggle image ships torch 2.11+cu130
run("pip install -q --no-cache-dir torch==2.4.1 torchvision==0.19.1 torchaudio==2.4.1 --index-url https://download.pytorch.org/whl/cu121")
run("mim install -q mmengine", check=False)
r = run('mim install -q "mmcv==2.2.0" "mmdet==3.3.0" "mmpose==1.3.2"', check=False)
if r.returncode != 0:
    print("MMLAB INSTALL FAILED - dependency wall on this image", flush=True)
    sys.exit(2)

# 3) weights (huggingface_hub 0.30.2 provides huggingface-cli)
os.makedirs("models/face-parse-bisent", exist_ok=True)
run('huggingface-cli download TMElyralab/MuseTalk --local-dir models --include "musetalkV15/musetalk.json" "musetalkV15/unet.pth"')
run('huggingface-cli download stabilityai/sd-vae-ft-mse --local-dir models/sd-vae --include "config.json" "diffusion_pytorch_model.bin"')
run('huggingface-cli download openai/whisper-tiny --local-dir models/whisper --include "config.json" "pytorch_model.bin" "preprocessor_config.json"')
run('huggingface-cli download yzd-v/DWPose --local-dir models/dwpose --include "dw-ll_ucoco_384.pth"')
run('huggingface-cli download ByteDance/LatentSync --local-dir models/syncnet --include "latentsync_syncnet.pt"')
run("gdown --id 154JgKpzCPW82qINcVieuPH3fZ2e0P812 -O models/face-parse-bisent/79999_iter.pth")
run("curl -sL https://download.pytorch.org/models/resnet18-5c106cde.pth -o models/face-parse-bisent/resnet18-5c106cde.pth")

# 4) prep inputs
run(f"ffmpeg -y -loop 1 -i '{IMG}' -t 7.4 -r 25 -vf scale=640:-2 -pix_fmt yuv420p /kaggle/working/still.mp4")
run(f"ffmpeg -y -i '{AUD}' /kaggle/working/line.wav")

open("configs/inference/test.yaml", "w").write(
    'task_0:\n  video_path: "/kaggle/working/still.mp4"\n  audio_path: "/kaggle/working/line.wav"\n  bbox_shift: 0\n')

# 5) inference; PYTHONPATH covers the vendored face_detection package
run("PYTHONPATH=/kaggle/working/MuseTalk/musetalk/utils:$PYTHONPATH "
    "python -m scripts.inference --inference_config configs/inference/test.yaml "
    "--result_dir /kaggle/working/results "
    "--unet_model_path models/musetalkV15/unet.pth "
    "--unet_config models/musetalkV15/musetalk.json "
    "--version v15 --use_float16")

mp4s = [p for p in glob.glob("/kaggle/working/results/**/*.mp4", recursive=True) if "temp" not in p.lower()]
print("results:", mp4s, flush=True)
if mp4s:
    import shutil
    shutil.copy(mp4s[0], "/kaggle/working/out_talk.mp4")
    print("DONE out_talk.mp4", flush=True)
else:
    print("NO RESULT VIDEO", flush=True)
    sys.exit(3)
