Round 2 state (5:05 PM):
- Repo /tmp/repo (push to github.com/z8180/sekhem-forge with token file /home/sandbox/.vault/github-token-2ddc96/password; use git push URL with x-access-token, never change remotes). Workflow render.yml inputs: spec, resolution.
- Round 1 sample /downloads/cine1_ci.mp4 FAILED bar (repetitive neuron clips, no 3D, one text layout, robotic voice). Parent agreed not to send it.
- Stock downloaded in /downloads/stock (NASA PD): Evolution_of_Galaxies_H264.mp4 (60s), GSFC_20140911_SDO_m11651_Flare.mp4; credits.txt there. NASA search: filenames with spaces break; URL-quote the href. Wikimedia Commons API works (license per file).
- TODO: more stock (earth, nebula) ; grade stock (gbrp, gold/blue); mix into cine spec bg list (each 2s shot a different clip); 3D shots (character-3d presenter + globe from /downloads/mf/proj/scenes, 40s/s local, better via Actions); layout variants; Arabic TTS HF space test (HF token via vault write-file); chunked parallel long test; delete GitHub token file at end.
- Parallel workflow render_parallel.yml pushed (prep -> matrix chunks -> stitch); testing with spec_ci at 4K, 1 chunk/job. 8K patch included. Check run result via API.
- 5:16 PM: render-parallel run 46910445515 (spec_ci, 4K, 3 parallel chunk jobs): prep ok (5m42 mostly slow apt-get), 3 chunk jobs ok in 52-112 s each, stitch in progress (slow apt). TODO: remove `apt-get install ffmpeg` steps from both workflows (ubuntu-latest already has ffmpeg) - saves minutes. After stitch: download artifact "final", verify 2160x3840, then report numbers (only as part of the next sample report).
- 5:17 apt steps removed and pushed.
- 5:20 PM user ask (via main): port paid capabilities to free infra: research+test open Arabic TTS (XTTS-v2, F5-TTS, Fish, MMS-TTS/Piper/others; check Arabic support+licence), open video models (LTX, Wan, CogVideoX), Real-ESRGAN/upscalers (CPU on Actions test), free GPU tiers (Kaggle, Colab, HF ZeroGPU) + job distributor across Actions runners and GPU sessions with resume. Honest "equal vs lower than paid". Report only when something passes the bar.
- 5:21 TTS licence findings (HF API): SWivid/Habibi-TTS (Egyptian specialized, F5 arch) CC-BY-NC-SA-4.0; MAdel121/f5-tts-egyptian-arabic CC-BY-NC-4.0; IbrahimSalah/Arabic-F5-TTS-v2 fair-noncommercial-research; KickItLikeShika/NileTTS-XTTS Apache-2.0 (but XTTS-v2 base is Coqui CPML non-commercial -> unclear). All matter because user wants to sell to clients. edge-tts (Microsoft) is the only commercially-usable path today besides his own recordings. Testing Nile-XTTS quality on Actions CPU (workflow tts_test.yml); needs reference wav (use edge-tts Shakir clip as synthetic reference, NOT user's voice).
- 5:22 BUG FOUND: parallel run 46910445515 output was 1080p because render_long.py in repo lost VS_RES patch (overwritten by cp). Fixed+pushed, re-dispatched render_parallel (spec_ci, 4K, 1 chunk/job); verify final is 2160x3840. Also tts_test workflow dispatched (Nile-XTTS on CPU); artifact 'tts' has wavs.
- 5:25 ffmpeg is NOT preinstalled on runner: now FedericoCarboni/setup-ffmpeg@v3 in workflows. tts_test needs coqui-tts[codec]. Both re-dispatched; check runs, tts artifact 'tts'.

## 2026-12-02 5:33 PM update
- Blender headless works locally and in CI: gold 3D title card, Cycles CPU,
  track-to camera, DOF, floor reflection. Fixed: missing render call, flat
  text, framing. 960x540x48 samples x24 frames dispatched.
- render_parallel resume: per-chunk actions/cache keyed by project content
  hash (phash) + resolution + range. Fixed duplicate-if YAML bug.
- tts_test: six added, then torchcodec needed system ffmpeg libs -> pinned
  torch/torchaudio 2.4.1 instead (soundfile backend, no torchcodec).
- RVC licenses: code MIT, HuBERT MIT, RMVPE Apache-2.0, pretrained v2 weights
  UNLICENSED (gray). From-scratch training on his own voice = clean.
- Azure Speech F0: 0.5M chars/mo neural TTS free, commercial OK, card
  required at signup (no prepaid). ar-EG Salma/Shakir, no express-as styles,
  no Arabic HD voices. edge-tts = same voices unofficial.
- Mixamo: royalty-free incl. commercial films (Adobe FAQ). Poly Haven: CC0
  verified on their license page.
- Real-ESRGAN ncnn on 1 CPU (llvmpipe): >120 s for ONE 1080p->4K frame.
  CPU upscale not viable for video; GPU tier (Kaggle) required.
- Free GPU research: Kaggle 2xT4 ~30 h/week (phone verification needed);
  HF ZeroGPU free ~5 min/day (useless); Colab free unreliable.
- docs/distributor.md: manifest + Actions matrix + Kaggle pool design.

## 5:38 PM
- 4K parallel VERIFIED: final artifact 2160x3840, 11.5s, Arabic correct
  (run 46915657918). Saved /downloads/par4k_final.mp4.
- tts pins: torch/torchaudio 2.4.1 + transformers 4.46.3 + six click spacy.
- Blender HDRI title improved: dark bg + HDRI reflections via Light Path mix.
- Character Kian v1 renders (3 expressions, walk, talk); cast = JSON design
  sheets + shared parametric rig; per-character voice ids; episode pipeline.
- Poly Haven API keyless (1000 HDRIs); Mixamo royalty-free incl commercial.

## 5:52 PM - CHARGE target
- Charge Open Movie Library is CC0-1.0 (Blender Studio, extensions.blender.org).
  Direct CDN .blend downloads (no key): cdn.extensions.blender.org/asset-libraries/charge/
  616 meshes/71 collections in Scrapyard_Assembled_Exterior alone (166MB).
- Requires Blender 5.3 (407MB tarball works headless, download.blender.org/release/Blender5.3/).
- Local probe: industrial alley w/ instanced walls, barrels, fog (0.004), HDRI
  + warm/cool lights = Charge-like mood confirmed at draft res.
- blender/scene_charge.py in repo. CI next: switch blender.yml to 5.3 +
  download assets from CDN, render alley walkthrough (camera dolly 5s).

## 6:02 PM
- kian_test + title_hdri both SUCCESS on CI. Kian: 8.1s/frame@32sp; title 25s/frame@48sp.
  Evidence: /downloads/kian_test.mp4, title_hdri.mp4. Reported to main.
- blender.yml now: bversion input (4.2.3/5.3.0), asset_url + hdri_url CDN inputs.
- Dispatched: charge_alley (5.3, scrapyard set, dolly 24f), globe_test (24f).

## 2026-12-02 18:35 - AI video generator tests (NEW PRIORITY from main)
Pivot: Zizo wants minutes-fast AI generation, not slow Blender. Tested Upsampler.com (no signup, no watermark, open models on HF spaces):
- Wan 2.2 14B T2V: mission-scene prompt -> 832x480@16fps 5s, ~2 min total. CINEMATIC (moon/fog/mountains/figures). /downloads/wan22_14b_mission.mp4
- LTX 2.5 T2V: rain scene -> 768x512@24fps 5s WITH synchronized audio (mean -24.5dB), <1 min. /downloads/ltx25_rain.mp4
- Wan 2.2 14B I2V: Kian Blender frame -> 5s animated walk/head-turn, character preserved. HYBRID PIPELINE VALIDATED. /downloads/wan22_i2v_kian.mp4
Daily allowance ~3 clips (LTX costs 2x). Licenses: Wan Apache 2.0 (clean), LTX <$10M revenue OK, CogVideoX needs free CN registration, HunyuanVideo not EU/UK/SK.
Web tiers Dec 2026: Flow 50cr/day (best, SynthID only), Dreamina 120/day watermark, PixVerse 30/day no-commercial, Kling dead (10cr/mo), Pika 0 free, Flyne no-signup.
Kaggle kernel committed: kaggle/wan_t2v_kernel.py (Wan2.1-1.3B on T4). Waiting on his phone-verified Kaggle account.
scene_mission.py: framing/moon fixes pending; test harness added (RENDER_ONLY env). charge_alley CI succeeded but look is flat, not bar-level; parked.

## 2026-12-02 19:00 - Film Ep1 opening package + Kaggle setup
- Shot list: film/shotlist_ep1_opening.md (10 shots ~60s, mixed day/dusk/night/interior).
- 5 reference frames (Upsampler image gen, Z-Image Turbo + Flux 2 Klein 4B): char1 masked lead, char2 engineer, char3 girl, char4 Kian photoreal, shot5 beings alliance. All original designs, bar-passing.
- 3 I2V shots rendered (Wan 2.2 14B): shot6 masked lead, shot8 girl goggles, shot9 Kian boot-up. All pass. film/clips/.
- Upsampler daily image allowance: Z-Image exhausted (3), Flux works (2 used). Video allowance still alive after 6 gens total today.
- Kaggle: saved creds INVALID (401 API, wrong website login). Google SSO path: password accepted, waiting for his phone "Verify it's you" approval. Then create API token in Settings.
- Lightning AI: 50 free GPU h (80 with phone verify), no card - next scale target. Kaggle ToS: one account per person - no second account.
- vault: Kaggle login sandbox copies at /home/sandbox/.vault/kaggle-9b773e/ (invalid creds, will refresh after token creation).

## 7:04 PM - Kaggle GPU live
- Kaggle signed in via Google SSO (sekhemforge), phone verified, API token created, vault "Kaggle" entry updated, CLI verified.
- Wan2.1-T2V-1.3B kernels: shot1 + shot2 pushed and QUEUED on T4x2.
- VERIFIED LIMIT: max 2 concurrent GPU batch sessions on free tier. shot3/shot4/shot10 staged in kaggle/shots/, push when slots free.

## 7:09 PM - state handoff
- Kaggle LIVE (sekhemforge, KGAT token in vault "Kaggle" entry + ~/.kaggle/access_token workspace). Max 2 GPU batch sessions (verified).
- shot1/shot2 v1 OOM'd (full .to(cuda) on T4); v2 = cpu offload + expandable_segments + 30 steps, QUEUED.
- shot3/4/10 staged: /tmp/kshots/<shot>/ + repo kaggle/shots/. Push when slots free.
- Lightning AI signups DISABLED sitewide right now (Google + magic link, verified). Retry tomorrow. Colab = fallback worker 2.
- Talking test ready: MuseTalk (MIT) kernel TODO - input film/frames/char3_girl.png + film/audio/girl_line_ar-EG.mp3 (7s edge-tts Salma). LatentSync Apache2.0 fallback, Wan2.2-S2V-14B Apache2.0 cinematic.
- DISPATCHER.md committed: autonomous overnight pipeline, review-gated.

## 7:39 PM - mid-evening state
- Google Flow ACTIVATED (sekhem Google): onboarding done, Veo 3.1 Lite 10 cr/clip, daily free credits. Megacity shot rendering in project e92868e9-4ba9-4614-8950-c3751396691c (tab 3).
- Upsampler: shot3 (2s) + shot4 (5s) delivered + clinic clips A+B. Pool still alive.
- Kaggle: shot2 v3 RUNNING, shot1 v2 queued (will ERROR flow_shift; push v3 from /tmp/kshots/shot1).
- Clinic sample v1 assembled (14s, /downloads/clinic_sample_v1.mp4, repo samples/) - reported w/ weaknesses (garbled wall text, 480p, edge-tts VO).
- Control board LIVE: https://z8180.github.io/sekhem-forge/ (docs/index.html, reads film/QUEUE.json). Approve/redo via prefilled wa.me links.
- DISPATCHER.md: twin system, hybrid count (8 realistic; 4 live), 24/7 target w/ honest 70-80% uptime now.
- NEXT: pull Flow clip; Kaggle poll/push v3 shot1 + shots 3,10 + talk kernel; Colab worker B; Actions cron dispatcher; board v2 per-shot links.

## 2026-12-02 19:53 EET
- SHOT 1 DONE via Google Flow (Veo 3.1 Lite): 8s 720p desert megacity, passes bar, delivered to user. Saved to samples/shot1_megacity_veo_8s.mp4.
- Shot 2 Kaggle v3 FAILED bar (flat sky, no wall). v4 repushed with wall-dominant prompt, RUNNING.
- Shot 1 Kaggle v2 still queued (flow_shift bug will error); deprioritized since Flow delivered shot 1 — will NOT push v3; slot goes to shot10/talk next.
- QUEUE.json updated: shot1=done, shot2=redo_running.

## 2026-12-02 20:42 EET
- SHOT 2 REDO DONE: v4 wall-dominant prompt passes bar (832x480 5s, Kaggle Wan2.1). Delivered + samples/shot2_border_wall_5s.mp4.
- Shot10 v1 pushed to Kaggle (freed slot). Shot1 Kaggle deprioritized; queued v2 will error and be ignored.
- Delivered so far: shots 1, 2, 3, 4, 6, 8, 9. Remaining: 5, 7, 10 (running), talk (MuseTalk staged).

## 2026-12-02 21:02 EET
- Shot1 Kaggle v2 ERRORed as expected (flow_shift bug) — ignored, shot 1 delivered via Flow.
- MuseTalk talk test v1 pushed to Kaggle (both GPU slots now busy: shot10 + talk).

## 2026-12-02 21:26 EET
- MuseTalk v1 ERROR diagnosed: (a) dataset file path not found under /kaggle/input, (b) requirements.txt numpy pin fails to build on Kaggle's py3.13, (c) download_weights.sh echoes success even though huggingface-cli broke (hub v2 renamed it hf), so no weights landed.
- v2 pushed: robust os.walk input discovery, modern pins (mmcv 2.2.0/mmdet 3.3.0/mmpose 1.3.2 via mim), pinned huggingface_hub 0.30.2 for working CLI, explicit weight downloads, PYTHONPATH for vendored face_detection. Exits loudly if the MMLab stack won't install (likely failure point: no prebuilt mmcv wheel for Kaggle's torch).

## 2026-12-02 21:44 EET
- SHOT 10 DONE: passes bar (silhouetted crew overlooking desert, golden hour). Delivered + samples/shot10_overlook_crew_5s.mp4. 8/10 shots delivered; 5 and 7 reserved for Flow Veo tomorrow.
- MuseTalk v2: input mount path fixed (/kaggle/input/datasets/sekhemforge/...), then mim crashed on py3.13 (pkg_resources ImpImporter). v3 pushed with setuptools upgrade. Next possible wall: no prebuilt mmcv wheel for Kaggle's torch.

## 2026-12-02 22:25 EET
- MuseTalk v3: my sed broke indentation (fixed in v4). v4: setuptools fix worked, mim ran, but mmcv==2.2.0 tried source build against torch 2.11.0+cu130 (no prebuilt wheels past torch 2.4) and failed. v5 pushed: downgrades torch to 2.4.1/cu121 in-kernel, then mim installs prebuilt mmcv/mmdet/mmpose. If this fails, talking test moves to Colab tomorrow.

## 2026-12-02 22:52 EET
- SHOTS 5 + 7 DONE same-night per Zizo: Upsampler parallel pools (Wan 14B + LTX 2.5), I2V from reference frames, both pass bar. ALL 10 SHOTS NOW DELIVERED.
- Learning: Upsampler separate model allowances enable true parallel generation (2 tabs, 2 models, both finished ~4 min).
- MuseTalk v6 (torch 2.5.1/cu121) still running on Kaggle.

## 2026-12-02 23:01 EET
- FULL CUT v1 DELIVERED: sekhem_forge_ep1_opening_v1.mp4 (51.9s, 832x480, 8.3MB). All 10 shots in shotlist order, title card ends exactly on the rap's first beat drop (1.63s), every cut snapped to the 89 BPM beat grid of Zizo's own track EL EZZA EL AKHEERA (audio extracted from his video message; selfie footage NOT used visually). End card: music credit to Zizo + AI-generated notice. ffmpeg assembly, zero cost.

## 2026-12-02 23:46 EET
- MuseTalk Kaggle attempts closed (v2-v7). Final diagnosis: Kaggle image is Python 3.13; torch+torchvision pairs with py3.13 wheels start at torch 2.6; mmcv prebuilt wheels stop at torch ~2.5 (and mim itself needed a setuptools fix). Source builds fail. Dependency wall is structural, not fixable by pinning.
- COLAB PLAN (tomorrow): Colab runs Python 3.12, where torch 2.4.1 cp312 wheels exist and mmcv 2.2.0 has cu121/torch2.4 prebuilt wheels via mim. Kernel script needs one change: torch pin 2.4.1/0.19.1/2.4.1 + cu121 index (already documented in kaggle/shots/musetalk_kernel.py history).

## Dec 3 midday update
- MuseTalk ported to Colab (colab/musetalk_test.ipynb, py3.12 + torch 2.4.1/cu121). Run all triggered 12:30 PM.
- Colab free GPU pool exhausted at 12:41 PM ("No backend with GPU available"); CPU fallback declined (inference not viable). Retrying every ~15 min.
- Lightning AI: signups reopened, but Google OAuth requires device verification on the user's phone. User declined; path PARKED per main's instruction. No new sign-ins without explicit OK.
- Google Flow: 50 daily credits confirmed (refresh 5:12 AM). No spend without parent OK.
- LatentSync fallback scoped: no MMLab deps, but pins (torch 2.5.1, numpy 1.26, decord) conflict with Kaggle py3.13; viable on Colab py3.12 only. Holding as second fallback.
