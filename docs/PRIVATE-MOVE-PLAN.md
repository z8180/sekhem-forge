# Plan: moving sensitive parts private (nothing changed yet; waiting for Zizo's yes)

## Inventory of this repo (123 tracked files)
| Area | Sensitive? | Why | Proposed home |
|---|---|---|---|
| `sentinel/` (check.py, audit.py, sword.py, improve.py), `canary/`, `sentinel/baseline.json`, `ALERTS.json` | YES | Detection logic, what is monitored, canary names, which attacks we simulate, alert history. An attacker who reads it learns what we catch and what we miss | private |
| `intel/`, `sentinel/intel.py` | Medium | Detector rules and held findings (open vulnerabilities in our code) | private (held findings: definitely) |
| `assessor/` (assess.py, client.py, mapping.py), `clientkit/` | Low-Medium | Method is standard; scoring and exposed-path list are our edge | public is fine; private if Zizo wants the edge |
| `app/` (Flutter source) | Medium | The APK already exposes the code; source shows how it protects the queue/keys | private |
| `.github/workflows/` | Medium | CI structure, secret names | private |
| `docs/reports/`, `SECURITY.md`, `CHANGELOG.md` | Medium | Posture reports list real open findings | private |
| `film/`, `assets/`, `blender/`, `kaggle/`, `template/`, `tts/`, render scripts | Low | Video work, no security value. Public Pages board needs some output | split out |
| `portable/` | Low | Bootstrap and vault code | public fine |
| Git history | YES | Old versions of everything above stay readable in a public repo even after deletion. Making the repo private fixes this for future readers, but anyone who already cloned or forked it keeps a copy | accept: treat everything already published as known |

Already public today: the whole repo, the APK, the Pages site. Assume the current detection logic has been seen.

## Proposed layout
- `sekhem-forge` (PRIVATE): everything above marked private, plus CI, secrets, the improvement loop.
- `sekhem-forge-dist` (PUBLIC, tiny): only the signed APK release and the video board. No source, no workflows beyond a release upload.
- `sekhem-open` (PUBLIC, optional): generic open tooling (assessor/clientkit/portable) if Zizo wants the credibility of open code.
- `forge-client-<id>` (PRIVATE, per client): see docs/DATA-HANDLING.md.

## Free hosting if the repo becomes private
- GitHub Free allows unlimited private repos. Actions minutes on private repos are limited on the free plan (check the current allowance at https://docs.github.com/en/billing/reference/product-usage-included before moving; I did not confirm the exact number). Public repos get free minutes without that limit.
- GitHub Pages from a private repo is, to my knowledge, a paid-plan feature: verify on the Pages docs before moving. Plan B: serve the board and APK from the small public `sekhem-forge-dist` repo (Pages + Releases), which stays free. Other free hosts: Cloudflare Pages (static site, free tier), GitLab Pages. APK links must be re-issued if the release moves; anyone who installed the current APK is unaffected (updates must be signed by the same keystore).
- Flutter APK build: CI in the private repo builds, then uploads the signed APK to the dist repo's Releases using a fine-scoped token stored as a secret.

## Steps (each needs Zizo's yes; all reversible except publishing history)
1. Create `sekhem-forge-dist`, move the APK release and board there, repoint links.
2. Create the private repo, push a copy of current main, re-set Actions secrets, confirm CI and the APK build.
3. Only then change visibility of (or archive) the old public repo. Rotate every token that was ever readable. Rotating the signing keystore is NOT possible without breaking updates, so keep it secret and backed up.
4. Re-run sword, audit and assessor against the new layout.

## Risks to know
- Going private reduces future exposure; it does not remove copies made while public.
- Closed code is not a defense by itself. The defenses must hold even if the code is read.
