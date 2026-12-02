# vstudio (private cinematic video tool, first version)
Spec in, versioned MP4 out. Chunked and resumable. No daily limit, no cost.

## Run
    npm i            # hyperframes, gsap, three (see package.json)
    pip install edge-tts faster-whisper
    python3 vstudio.py make spec.json [--budget 100]   # re-run the same command to resume
Output: projects/<name>/vN/{video.mp4,spec.json,credits.txt,scene/}. A new run never overwrites an older version.

## What is inside
- Voice: edge-tts ar-EG-ShakirNeural, NO pitch/rate args (they broke it), commas after colliding words.
- Word timings: faster-whisper small, mapped onto the script words.
- Scene template (template/index.html): HyperFrames + GSAP, huge word-by-word Arabic (Tajawal ExtraBold, OFL), gold highlight box on key words, caption line, bloom/grain/vignette.
- render_long.py: renders 5 s chunks, skips finished chunks (resume), stitches, mixes voice + ducked music.
- Backgrounds: any clips you list in spec "bg" (loops to length). Our own 3D neuron forest (three.js) was rendered once as bg3d.mp4.
- Optional AI clips: Lightricks/ltx-video-distilled Space through gradio_client with a HF token (text-to-video, 4 s per call, about 10 s each, 512x768).

## Measured here (1 CPU, no GPU)
~11 s of rendering per 1 s of finished video (14.7 s demo took ~170 s; 6.8 s test took ~75 s).
Estimate: 5 min video ~55 min, 10 min ~110 min. Chunks make it safe to stop and resume.

## Free hosting (checked on official pages, Dec 2 2026)
- GitHub Actions, public repo: free, ubuntu-latest 4 vCPU / 16 GB, 6 h per job. Best fit. Repo must be public (do not commit secrets; use Actions secrets). workflow in .github/workflows/render.yml is an UNTESTED draft.
- Hugging Face Spaces: CPU Basic is 2 vCPU / 16 GB free hardware, BUT creating a Gradio/Docker Space needs a paid plan; free accounts get static Spaces and up to 2 ZeroGPU Gradio Spaces. So not a host for this engine on a free account.
- Kaggle notebooks: free 2x T4, ~30 GPU h/week, 12 h sessions (third-party guides, not official numbers). Colab: limits not published, 12 h max.
- Oracle Always Free ARM: guides say cut to 2 OCPU / 12 GB in 2026, signup needs a card. Not verified.

## Known weaknesses
- Frames checked by eye only; voice tone and music not judged by ear.
- Only one scene template so far; 3D scene is pre-rendered, not parameterised.
- Whisper word mapping falls back to Whisper text when word counts differ.
- AI clips are short, low resolution, motion varies by prompt.
- Music Alex-Productions is CC BY 3.0: credit it in the post.
