#!/usr/bin/env python3
"""يفحص فولدر فايلات: python3 scan.py FOLDER OUT  -> OUT/clips.json + شيت لكل مجموعة كليبات (8 فريمات لكل كليب) + تحليل الموسيقى"""
import sys, os, json, subprocess
from multiprocessing import Pool
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import probe
VID = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts", ".webm"); AUD = (".mp3", ".wav", ".m4a", ".aac", ".flac")
def clip(p):
    try:
        cv2.setNumThreads(1); m = probe(p); w, h = 160, 284; R = 6
        raw = subprocess.run(["ffmpeg", "-v", "error", "-threads", "1", "-i", p, "-an", "-vf", f"fps={R},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE).stdout
        F = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3); G = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in F]
        sh = np.array([cv2.Laplacian(g, cv2.CV_32F).var() for g in G]); fl = [cv2.calcOpticalFlowFarneback(a, b, None, .5, 3, 21, 2, 5, 1.1, 0) for a, b in zip(G[::2], G[1::2])]
        mv = np.array([np.hypot(f[..., 0], f[..., 1]).mean() for f in fl] or [0]); d = np.array([[f[..., 0].mean(), f[..., 1].mean()] for f in fl] or [[0, 0]])
        n = min(len(F), 9); best = 0
        if len(F) > n: c = np.convolve(sh/(sh.max()+1e-6), np.ones(n)/n, "valid"); best = int(c.argmax())
        idx = np.linspace(0, len(F)-1, 8).astype(int); dx, dy = d.mean(0)
        kind = "ثابت" if mv.mean() < .8 else ("بان " + ("يسار" if dx > 0 else "يمين") if abs(dx) > abs(dy) else "تلت " + ("فوق" if dy > 0 else "تحت")) if np.hypot(dx, dy) > .5*mv.mean() else "دخول/حركة حرة"
        return dict(file=os.path.abspath(p), dur=round(m["dur"], 2), fps=round(m["fps"], 2), hdr=m["trc"] in ("arib-std-b67", "smpte2084"), luma=round(float(F.mean())), sharp=round(float(np.median(sh))), motion=round(float(mv.mean()), 1), camera=kind,
                    best_in=round(best/R, 2)), F[idx], idx/R
    except Exception as e: return dict(file=p, error=str(e)[:200]), None, None
def music(p):
    import librosa
    sr = 22050       # عن طريق ffmpeg عشان m4a/aac
    y = np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]), np.float32); t, b = librosa.beat.beat_track(y=y, sr=sr, units="time"); r = librosa.feature.rms(y=y, hop_length=512)[0]; k = int(sr/512)
    s = np.convolve(r, np.ones(k)/k, "valid"); j = s[k:]-s[:-k]; n = int(np.argmax(j))+k if len(j) else 0; drop = librosa.frames_to_time(n, sr=sr)
    o = librosa.onset.onset_strength(y=y, sr=sr); ot = librosa.times_like(o, sr=sr); near = [float(x) for x in ot[(abs(ot-drop) < 1)]]; drop = max(near, key=lambda x: o[int(np.argmin(abs(ot-x)))]) if near else float(drop)
    b = np.asarray(b); k = np.arange(len(b))
    if len(b) > 16:                                   # سرعة ثابتة؟ شبكة منتظمة بدل بيتات مهزوزة
        q = np.polyfit(k, b, 1); res = b-np.polyval(q, k)
        if res.std() < .035: b = np.polyval(q, np.arange(-int(q[1]/q[0]), len(b)+int((len(y)/sr-b[-1])/q[0]))); t = 60/q[0]
    h = 64; e = np.log1p(50*np.sqrt(np.add.reduceat(y**2, np.arange(0, len(y), h))/h)); e = np.maximum(np.diff(e, prepend=e[0]), 0); et = np.arange(len(e))*h/sr   # توقيت الضربة من الموجة نفسها
    off = np.arange(-.09, .09, .003); b = b+off[int(np.argmax([np.interp(b+x, et, e).mean() for x in off]))]; b = b[(b >= 0) & (b < len(y)/sr)]
    return dict(file=os.path.abspath(p), dur=round(len(y)/sr, 2), bpm=round(float(np.atleast_1d(t)[0]), 1), drop=round(drop, 2), beats=[round(float(x), 3) for x in b])
def main():
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); fs = sorted(os.path.join(d, f) for d, _, x in os.walk(src) for f in x if not f.startswith("."))
    with Pool(os.cpu_count()) as p: R = p.map(clip, [f for f in fs if f.lower().endswith(VID)], 1)
    rows = []
    for i, (m, F, t) in enumerate(R):
        m["id"] = i
        if F is None: print("تعذر:", m); continue
        row = np.hstack(F); row = cv2.copyMakeBorder(row, 22, 0, 0, 0, cv2.BORDER_CONSTANT); cv2.putText(row, f"#{i} {os.path.basename(m['file'])[:40]}  {m['dur']}s {m['fps']}fps motion {m['motion']}", (4, 16), 0, .5, (0, 255, 255), 1, cv2.LINE_AA)
        for j, x in enumerate(t): cv2.putText(row, f"{x:.1f}", (j*160+4, 40), 0, .45, (0, 255, 0), 1, cv2.LINE_AA)
        rows.append(row)
    for s in range(0, len(rows), 5): cv2.imencode(".jpg", np.vstack(rows[s:s+5]))[1].tofile(f"{out}/sheet_{s//5:02d}.jpg")
    M = [music(f) for f in fs if f.lower().endswith(AUD)]; I = [os.path.abspath(f) for f in fs if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
    json.dump(dict(clips=[r[0] for r in R], music=M, images=I), open(f"{out}/clips.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in R: print(r[0])
    for m in M: print({k: v for k, v in m.items() if k != "beats"})
if __name__ == "__main__": main()
