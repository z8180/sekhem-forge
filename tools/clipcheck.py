#!/usr/bin/env python3
"""Video-quality gate for finished clips (needs ffprobe/ffmpeg).
Checks: decodes, duration 2..20s, width>=640, not mostly black, not frozen. Prints a table; exit 1 on FAIL."""
import glob, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def probe(p):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', p], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None

def mean_luma(p):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-vf', 'fps=2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-', '-f', 'null', '-'], capture_output=True, text=True)
    v = [float(x) for x in re.findall(r'YAVG=([\d.]+)', r.stdout)]
    return v

def frozen(p):
    r = subprocess.run(['ffmpeg', '-v', 'info', '-i', p, '-vf', 'freezedetect=n=-60dB:d=2', '-an', '-f', 'null', '-'], capture_output=True, text=True)
    return len(re.findall(r'freeze_start', r.stderr))

def main(files):
    bad = 0
    for p in files:
        name = os.path.relpath(p, ROOT)
        info = probe(p)
        if not info:
            print('FAIL', name, 'cannot decode'); bad += 1; continue
        vs = [s for s in info['streams'] if s['codec_type'] == 'video'][0]
        dur = float(info['format']['duration']); w = int(vs['width'])
        luma = mean_luma(p); avg = sum(luma) / max(1, len(luma)); fz = frozen(p)
        issues = []
        if not 2 <= dur <= 20: issues.append(f'duration {dur:.1f}s')
        if w < 640: issues.append(f'width {w}')
        if avg < 20: issues.append(f'too dark (luma {avg:.0f})')
        if fz: issues.append(f'{fz} frozen segment(s)')
        print(('FAIL ' if issues else 'PASS '), name, f'{w}px {dur:.1f}s luma {avg:.0f}', '; '.join(issues))
        bad += bool(issues)
    return 1 if bad else 0

if __name__ == '__main__':
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, 'film', 'clips', '*.mp4')))
    sys.exit(main(files))
