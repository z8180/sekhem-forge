#!/data/data/com.termux/files/usr/bin/bash
# Self-check for YOUR OWN Android phone, run in Termux. Read-only: it reads device settings and prints a JSON the assessor can ingest.
# It changes nothing, sends nothing, and needs no root. Usage: bash termux_selfcheck.sh --i-own-this-device [label] > mobile_selfcheck.json
set -u
[ "${1:-}" = "--i-own-this-device" ] || { echo "Refused: pass --i-own-this-device to confirm this is your own phone (or one you are authorized in writing to check)." >&2; exit 2; }
label="${2:-phone}"
prop() { getprop "$1" 2>/dev/null; }
patch=$(prop ro.build.version.security_patch)
release=$(prop ro.build.version.release)
sdk=$(prop ro.build.version.sdk)
crypto=$(prop ro.crypto.state)
verified=$(prop ro.boot.verifiedbootstate)
secure=$(prop ro.secure)
debug=$(prop ro.debuggable)
adb=$(settings get global adb_enabled 2>/dev/null || echo unknown)
unknown=$(settings get secure install_non_market_apps 2>/dev/null || echo unknown)
lock=$(settings get secure lockscreen.password_type 2>/dev/null || echo unknown)
cat <<JSON
{"$label": {"android_release": "$release", "sdk": "$sdk", "os_patch_date": "$patch", "encrypted": $(case "$crypto" in encrypted) echo true;; "") echo null;; *) echo false;; esac),
 "verified_boot": "$verified", "ro_secure": "$secure", "ro_debuggable": "$debug", "adb_enabled": "$adb", "unknown_sources_setting": "$unknown",
 "lock_type_code": "$lock", "notes": "Values come from system properties and settings readable from Termux. Empty or 'unknown' means Android did not expose it; answer that item by hand in the app."}}
JSON
echo "Review: patch date older than 60 days, encrypted=false, adb_enabled=1, ro_debuggable=1 or verified_boot not green are worth fixing. This is a self-check, not a guarantee." >&2
