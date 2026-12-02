# MuseTalk v1.5 (MIT) talking-character test on Kaggle T4.
# Input dataset: sekhemforge/sekhem-film-assets (char3_girl.png + girl_line_ar-EG.mp3)
# Output: /kaggle/working/out_talk.mp4
import os, subprocess, glob, shutil, textwrap

os.chdir("/kaggle/working")
subprocess.run("git clone --depth 1 https://github.com/TMElyralab/MuseTalk.git", shell=True, check=True)
os.chdir("/kaggle/working/MuseTalk")
subprocess.run("pip install -q -r requirements.txt", shell=True)
subprocess.run("sh ./download_weights.sh", shell=True, check=True)

IMG = "/kaggle/input/sekhem-film-assets/char3_girl.png"
AUD = "/kaggle/input/sekhem-film-assets/girl_line_ar-EG.mp3"
subprocess.run(f"ffmpeg -y -loop 1 -i {IMG} -t 7.4 -r 25 -vf scale=640:-2 -pix_fmt yuv420p /kaggle/working/still.mp4", shell=True, check=True)
subprocess.run(f"ffmpeg -y -i {AUD} /kaggle/working/line.wav", shell=True, check=True)

open("configs/inference/test.yaml", "w").write(textwrap.dedent("""
task_0:
  video_path: "/kaggle/working/still.mp4"
  audio_path: "/kaggle/working/line.wav"
  bbox_shift: 0
"""))

subprocess.run("python -m scripts.inference --inference_config configs/inference/test.yaml "
               "--result_dir /kaggle/working/results "
               "--unet_model_path models/musetalkV15/unet.pth "
               "--unet_config models/musetalkV15/musetalk.json "
               "--version v15 --use_float16", shell=True, check=True)

mp4s = [p for p in glob.glob("/kaggle/working/results/**/*.mp4", recursive=True) if "temp" not in p.lower()]
mp4s.sort(key=os.path.getmtime)
shutil.copy(mp4s[-1], "/kaggle/working/out_talk.mp4")
print("DONE", mp4s[-1])
