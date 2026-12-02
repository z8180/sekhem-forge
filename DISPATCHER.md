# Sekhem Forge Dispatcher - Design

## Goal (set 2026-12-02 by Zizo)
A system that runs on our own infrastructure at any time, autonomously:
a scheduled pipeline - idea -> script -> shot list -> generation on free GPUs
overnight -> auto assembly with voice and music -> a finished scene/episode
ready for his review in the morning.

HARD RULE: nothing is published, uploaded publicly, or sent to any client
without Zizo's explicit approval. The pipeline ends at "ready for review".

## Architecture
1. PLANNER (GitHub Actions cron, CPU, free)
   - Episode spec: story seed -> script beats -> shot list (markdown + JSON).
   - Each shot: prompt, type (T2V/I2V/talking), reference frame, dialogue line, voice.
2. DISPATCHER (Actions matrix)
   - Fans shot jobs out to free GPU workers, respecting each provider's live limits:
     - Kaggle: 2 concurrent GPU batch sessions, ~30 h/week (verified 2026-12-02).
     - Colab free: T4, interactive, backup worker.
     - Lightning AI: 50-80 free GPU h (signup currently disabled, retry).
     - Modal: ~$30/mo credits if a signup test confirms no card.
     - Upsampler web: daily free clips via browser worker.
   - Uploads outputs to release assets / HF dataset as they land.
3. VOICE (Actions CPU)
   - edge-tts ar-EG voices per character (Salma=girl, Shakir=men) - commercially clear.
   - His cloned voice only with consent + his 30s recording (pending).
4. LIP-SYNC / TALKING (Kaggle GPU)
   - MuseTalk (MIT) primary; LatentSync (Apache 2.0) fallback; Wan2.2-S2V-14B (Apache 2.0) for cinematic talking shots.
5. ASSEMBLY (Actions CPU, verified today)
   - ffmpeg montage, MotionForge camera-motion stills, Blender titles,
     CC BY music with credit, SFX, loudness normalize.
6. REVIEW GATE
   - Episode rendered to a private asset + summary posted for Zizo. STOP.
   - Publish (YouTube etc.) is a separate, approval-gated step.

## Measured speeds (running log)
- Kaggle Wan2.1-T2V-1.3B, T4, 832x480 81f: model download ~? min, gen ~? min (first runs in progress)
- Actions CPU MotionForge 1080p: ~7 s render per 1 s video (verified)
- Upsampler Wan 14B: ~2 min per 5 s shot (verified)

## Dual-system update (2026-12-02 19:20, per Zizo)
Two named parallel workers share every batch:
- WORKER A: Kaggle - 2 concurrent GPU batch sessions, ~30 h/week. Runs the Wan shot kernels.
- WORKER B: Colab free T4 - interactive notebook worker running the SAME kernel code
  (kaggle/shots/*.py runs unmodified in Colab; output saved to Drive or release assets).
- WORKER C (opportunistic web): Upsampler free daily clips via cloud browser (~2 min/shot).
- CPU workers: GitHub Actions (MotionForge stills, titles, assembly, TTS) - always parallel.

Work sharing: film/QUEUE.json lists pending shots with status (pending/claimed/done).
Each worker claims the next pending shot, writes its clip to film/clips/, marks done.
Overnight batch: planner refills QUEUE.json from the episode spec; workers drain it.

## Twin system (نظام توأمي) - 2026-12-02, per Zizo
The whole studio pipeline exists TWICE, mirrored, both draining the same
film/QUEUE.json and both ending at the same review gate:
- PIPELINE 1 (primary): planner (Actions cron) -> Kaggle GPU workers A1+A2 -> assembly (Actions).
- PIPELINE 2 (twin): same planner spec -> Colab GPU worker B + Upsampler web worker C
  -> its own assembly workflow -> same review gate.
Either pipeline alone can drain the whole queue (failover); together they halve
wall-clock. Queue claiming is atomic via status flips in QUEUE.json commits.

## Extra free streams (registry, status 2026-12-02 19:25)
- Google Flow / Veo 3.1 Lite: 50 credits/day free, 720p, uses the Sekhem Google account. TESTING ACCESS NOW. Commercial terms unstated - flagged before any client use.
- Flyne (flyne.ai): no-signup MiniMax Hailuo generation. TO TEST.
- HF ZeroGPU Spaces via our HF token: ~5 min GPU/day, ~1 clip/day marginal. LATER.
- Modal: $30/mo credits IF signup works without card. QUEUED.
- Lightning AI: 50-80 GPU h, signups disabled today. RETRY DAILY.
- Colab free T4: twin worker B. STANDING UP.
- CPU streams (already live): Actions MotionForge stills/camera-motion, titles, TTS, assembly - unlimited for our volume.

## 24/7 generation machine (design target, 2026-12-02 ~19:35, per Zizo)
Target: something is ALWAYS generating. Staggered free-quota sessions across
providers, planner refills QUEUE.json, review-gated output, free only, within terms.

Quota math (verified/estimated):
- Kaggle: ~30 GPU-h/week ÷ ~12 min/shot ≈ 150 shots/week, 2 concurrent.
- Flow (Veo 3.1 Lite): daily free credits, 10 cr/clip -> ~5 clips/day on this account.
- Upsampler: daily free pool shared across video models (~6-8 clips/day observed today).
- Colab free T4: a few GPU-h/day, dynamic, ~10-15 shots/day when available.
- Lightning (when signup reopens): 50-80 h one-time.
Duty-cycle plan: Kaggle drains queue 24/7 in 2 slots until weekly quota ends (~day 3-4),
Colab + Flow + Upsampler cover daily bursts and the post-quota gap. Actions scheduler
staggers pushes (cron every 2h) so workers never idle while quota exists.

HONEST UPTIME TODAY: ~70-80% of a 24h cycle can have at least one active generation
stream with the current queue depth; 100% once Colab worker B is up and the cron
dispatcher exists. Gap closers: Colab worker (today), dispatcher cron (1 workflow),
Lightning signup (external), Modal signup test, more daily-reset web pools (Flyne test).
