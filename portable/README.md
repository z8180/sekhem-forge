# Portable bundle

Move the whole system to a new phone, laptop or WSL box in a few commands. Free tools only.

## Restore
1. `curl -fsSL https://raw.githubusercontent.com/z8180/sekhem-forge/main/portable/bootstrap.sh -o bootstrap.sh && bash bootstrap.sh`
   (Termux, Linux, macOS, Windows WSL). It installs git/python3/curl (ffmpeg optional), clones the repo, creates `~/.sekhem/config.env`.
2. Restore private data (keystore, tokens, client data): `python3 ~/sekhem-forge/portable/vault.py import --file backup.sfv --dest ~/.sekhem/private`
3. Verify: `bash ~/sekhem-forge/portable/verify.sh` (runs all tests, the sword, the audit, the data guard; exit 0 only if everything passes).

## Back up (do this after any change to private data)
`python3 portable/vault.py export --src ~/.sekhem/private --out backup.sfv` then copy `backup.sfv` somewhere safe (cloud drive, USB). It is encrypted; the passphrase is held only by Zizo. Lose the passphrase and the data is gone. Keep an offline copy of the APK signing keystore in it: without that keystore the app cannot be updated.

## What is where
- Repo: code, tests, config template. No secrets.
- `~/.sekhem/config.env`: documented settings, no secrets.
- `~/.sekhem/private/` (outside the repo): keystore, tokens, client data. Only ever stored encrypted when it leaves the device.
- GitHub Actions secrets: FORGE_KEYSTORE_B64, FORGE_KEYSTORE_PASS (recreate from the backup on a new GitHub account).

## Limits
- `vault.py` is a small stdlib construction (scrypt + HMAC-SHA256 keystream + HMAC tag), reviewed by tests, not by an outside auditor. For the strongest option encrypt the tar with `gpg -c --cipher-algo AES256`.
- The Android app still needs a new install of the APK on a new phone; app data (queue) is rebuilt from the repo/queue, not copied.
- The bootstrap has been tested on Linux only. Termux, macOS and WSL paths are written but untested.

## ملخص بالعربي
الحزمة دي بتخليك تنقل النظام كله لأي موبايل أو لابتوب. شغّل `bootstrap.sh` (يشتغل على Termux وLinux وmacOS وWSL)، وبعدين استرجع بياناتك الخاصة من النسخة المشفرة بـ `vault.py import` والباسورد اللي معاك انت بس، وبعدين شغّل `verify.sh` عشان يجرب كل الاختبارات. الأسرار (مفتاح توقيع التطبيق والتوكنات) عمرها ما بتتحط في الريبو، بتتحفظ بس في النسخة المشفرة. لو ضاع الباسورد، البيانات بتضيع، ولو ضاع مفتاح التوقيع مش هتقدر تحدّث التطبيق. الاختبار اتعمل على Linux بس، وباقي الأنظمة مكتوبة لكن لسه مجرّبتش.
