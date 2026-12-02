# Sekhem Forge job distributor

Goal: render/upscale/voice jobs split into chunks, executed in parallel across
GitHub Actions runners (CPU) and Kaggle sessions (GPU), with resume.

## Pieces

1. Manifest. One JSON per video job:
   { job_id, spec_hash, chunks: [ {id, kind, status, artifact} ] }
   kind: render (CPU) | upscale (GPU) | rvc (GPU) | aivideo (GPU) | stitch (CPU)
   The manifest is the resume state. spec_hash changes -> new chunks.

2. Actions CPU pool (done, render_parallel.yml):
   - prep job builds the project, hashes it (phash), emits the chunk matrix.
   - matrix render jobs, each chunk range cached under
     vs-<phash>-<resolution>-<range> (actions/cache). Re-run of a failed job
     skips finished chunks; re-dispatch with same spec reuses cache for 7 days.
   - stitch job merges chunk artifacts, masters audio, uploads final.

3. Kaggle GPU pool (needs KAGGLE_USERNAME + KAGGLE_KEY secrets):
   - 2x T4 16GB, ~30 h/week free, phone-verified account required.
   - `kaggle kernels push` one kernel per GPU chunk (kernel-metadata.json with
     enable_gpu: true). Kernel reads its chunk spec from a gist/artifact URL,
     writes outputs, exits.
   - Orchestrator workflow polls `kaggle kernels status`, downloads with
     `kaggle kernels output`, marks chunk done in the manifest cache.
   - Weekly budget guard: track consumed GPU minutes in the manifest;
     stop dispatching at 28 h, defer remaining chunks to next week.

4. Resume rule: a chunk is done iff its output exists in cache/artifacts AND
   matches the current phash. Everything else re-runs.

## Order of work
- [x] Actions matrix + stitch
- [x] per-chunk cache resume
- [ ] Kaggle kernel template for Real-ESRGAN upscale chunks
- [ ] orchestrator workflow (dispatch, poll, collect)
- [ ] budget guard
