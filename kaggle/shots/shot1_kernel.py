# Wan2.1-T2V-1.3B on Kaggle GPU T4 x2 - text-to-video, Apache 2.0, fits one T4.
# Output: /kaggle/working/out.mp4 (saved as kernel output dataset)
import os, torch
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
from diffusers import AutoencoderKLWan, WanPipeline
from diffusers.utils import export_to_video

MODEL = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
PROMPT = "Aerial drone shot drifting over a futuristic desert megacity in bright daylight, flying cars weaving between gleaming towers, heat haze, golden smog light, cinematic film look, slow forward drift"
NEG = "blurry, low quality, distorted, watermark, text, oversaturated"
W, H, N = 832, 480, 81   # 81 frames @16fps = ~5s; model native 480p
STEPS, GUIDE, FLOW = 30, 5.0, 3.0

vae = AutoencoderKLWan.from_pretrained(MODEL, subfolder="vae", torch_dtype=torch.float32)
pipe = WanPipeline.from_pretrained(MODEL, vae=vae, torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()  # T4 15GB: offload instead of full .to("cuda")
frames = pipe(prompt=PROMPT, negative_prompt=NEG, width=W, height=H,
              num_frames=N, num_inference_steps=STEPS,
              guidance_scale=GUIDE, flow_shift=FLOW).frames[0]
export_to_video(frames, "/kaggle/working/out.mp4", fps=16)
print("DONE /kaggle/working/out.mp4")
