# Kaggle GPU kernel: Real-ESRGAN upscale for one chunk of frames.
# Expects env: CHUNK_URL (zip of png frames), OUT_NAME
# kernel-metadata.json must set enable_gpu: true
import os, subprocess, sys, urllib.request, zipfile, glob

subprocess.run([sys.executable, "-m", "pip", "install", "-q",
                "realesrgan", "basicsr", "facexlib", "gfpgan"], check=True)

url = os.environ["CHUNK_URL"]; out = os.environ.get("OUT_NAME", "upscaled")
urllib.request.urlretrieve(url, "in.zip")
zipfile.ZipFile("in.zip").extractall("in")

import torch, cv2
from basicsr.archs.rrdbnet_arch import RRDBNet
from realesrgan import RealESRGANer
model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
upsampler = RealESRGANer(scale=4, model_path="https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth",
                         model=model, tile=256, pre_pad=0, half=True,
                         device="cuda" if torch.cuda.is_available() else "cpu")
os.makedirs("out", exist_ok=True)
for f in sorted(glob.glob("in/*.png")):
    img = cv2.imread(f)
    res, _ = upsampler.enhance(img, outscale=4)
    cv2.imwrite(os.path.join("out", os.path.basename(f)), res)
subprocess.run(["zip", "-qr", out + ".zip", "out"], check=True)
print("DONE", out + ".zip", len(glob.glob("out/*.png")), "frames")
