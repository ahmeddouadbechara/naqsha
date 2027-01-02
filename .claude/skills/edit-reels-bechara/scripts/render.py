#!/usr/bin/env python3
"""يرندر المونتاج من edit.json.   python3 render.py edit.json out.mp4 [--preview] [--range 2.0 6.0] [--still 3.2 x.png]"""
import sys, os, json, math, subprocess, hashlib, argparse, collections, functools
import multiprocessing as mp
import cv2, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fx
from fx import ease, clamp, SPAN, FX
def imread(p, flag=1): return cv2.imdecode(np.fromfile(p, np.uint8), flag)      # يقرا المسارات العربية على ويندوز
def Pool(n, path, prev): return mp.get_context("spawn").Pool(n, _init, (path, prev))
def _init(path, prev):
    global _P; _P = Project(path, prev)
for _s in (sys.stdout, sys.stderr): _s.reconfigure(encoding="utf-8", errors="replace")     # ويندوز
IMG = (".png", ".jpg", ".jpeg", ".webp")

@functools.lru_cache(None)
def probe(p):
    s = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=avg_frame_rate,width,height,color_transfer:format=duration", "-of", "json", p]))
    v = s["streams"][0]; a, b = v["avg_frame_rate"].split("/")
    return dict(fps=min(120, float(a)/max(1, float(b))), dur=float(s["format"].get("duration", 0)), trc=v.get("color_transfer", ""))

def speed_curve(shot, n, srcfps, fps):
    """سرعة كل فريم (1 = سرعة حقيقية). قياس المرجع: الأطراف أسرع من النص بـ 8 مرات تقريبا، والتهدئة 10-14 فريم"""
    sp = shot.get("speed", 1.0)
    if isinstance(sp, (int, float)): return np.full(n, float(sp))
    if isinstance(sp, list):
        x = [p[0]*(n-1) for p in sp]; o = np.zeros(n)
        for i in range(n):
            j = max(0, min(len(x)-2, int(np.searchsorted(x, i, "right"))-1)); t = clamp((i-x[j])/max(1e-6, x[j+1]-x[j])); t = t*t*(3-2*t)
            o[i] = sp[j][1]+(sp[j+1][1]-sp[j][1])*t
        return o
    if sp == "pulse":
        # متقاس من فيديو الأحذية: القمة على البيت، القاع عند 57% من البيت وقريب من الوقوف، هبوط أس 3.4 وصعود أس 2
        # beats = كم بيت داخل اللقطة (كل بيت له قمة بدون قطع)
        hi = shot.get("fast", 5.0); lo = shot.get("slow", .12); nb = shot.get("beats", 1); u = (np.arange(n)+.5)/n*nb % 1
        e = np.where(u < .57, (1-u/.57).clip(0)**3.4, ((u-.57)/.43).clip(0)**2.0); return lo+(hi-lo)*e
    slow = shot.get("slow", max(.4, min(1, fps/srcfps))); fast = shot.get("fast", slow*8); r = min(shot.get("ramp", 13), max(4, n//2)); o = np.full(n, slow)
    for i in range(r):
        v = slow+(fast-slow)*(1-(i+.5)/r)**2.2
        if sp in ("ramp_in", "ramp_both"): o[i] = max(o[i], v)
        if sp in ("ramp_out", "ramp_both"): o[n-1-i] = max(o[n-1-i], v)
    return o

class Project:
    def __init__(s, path, preview=False):
        s.root = os.path.dirname(os.path.abspath(path)); e = s.e = json.load(open(path, encoding="utf-8"))
        s.W, s.H = e.get("size", [1080, 1920])
        if preview: s.W, s.H = s.W//2, s.H//2
        s.fps = e.get("fps", 30); s.cache = os.path.join(s.root, ".cache"); os.makedirs(s.cache, exist_ok=True)
        t = 0; s.shots = []; s.warn = []
        for i, q in enumerate(e["shots"]):
            q = dict(q); n = q.get("frames") or round(q["dur"]*s.fps); q.update(n=n, start=t, i=i); t += n; s.shots.append(q)
        s.total = t; s.logo = e.get("logo"); s.logo_at = None
        if s.logo:
            s.slam = s.logo.get("style", "slam") == "slam"; s.logo_at = t-(0 if s.slam else round(s.logo.get("overlap", .35)*s.fps)); s.total = s.logo_at+round(s.logo.get("dur", 2.8 if s.slam else 4.5)*s.fps)
        for q in s.shots: s.timemap(q)
    def path(s, p): return p if os.path.isabs(p) else os.path.join(s.root, p)
    def timemap(s, q):
        p = s.path(q["src"]); q["still"] = p.lower().endswith(IMG); q["path"] = p
        if not os.path.exists(p): sys.exit(f"الملف مش موجود: {p}")
        if q["still"]: return
        m = probe(p); q["sfps"] = m["fps"]; q["trc"] = m["trc"]; v = speed_curve(q, q["n"], m["fps"], s.fps)
        need = v.sum()/s.fps; avail = m["dur"]-q.get("in", 0)-.05
        if avail <= .1: sys.exit(f"لقطة {q['i']}: نقطة البداية in={q.get('in')} بعد نهاية الملف ({m['dur']:.2f}s)")
        if need > avail:
            s.warn.append(f"لقطة {q['i']} ({q['src']}): تحتاج {need:.2f}s والمتاح {avail:.2f}s، بطأتها {need/avail:.2f}x"); v = v*avail/need
        v = v/s.fps                                # ثواني مصدر لكل فريم
        q["pre"] = min(q.get("in", 0), 8*v[0]); q["t"] = np.r_[0, np.cumsum(v)]; q["v"] = v
        q["post"] = min(max(0, m["dur"]-q.get("in", 0)-q["t"][-1]-.05), 9*v[-1])
        key = json.dumps([p, os.path.getmtime(p), q.get("in", 0), round(q["pre"], 4), round(q["t"][-1]+q["post"], 4), q.get("crop"), s.W, s.H, s.e.get("lut")])
        q["conf"] = os.path.join(s.cache, hashlib.md5(key.encode()).hexdigest()+".mp4")
    def conform(s, q):
        if q["still"] or os.path.exists(q["conf"]): return
        c = q.get("crop", {}); z = c.get("zoom", 1); W, H = s.W, s.H; f = []
        if q["trc"] in ("arib-std-b67", "smpte2084"):
            f += ["zscale=t=linear:npl=203", "format=gbrpf32le", "zscale=p=bt709", "tonemap=hable:desat=0", "zscale=t=bt709:m=bt709:r=tv"]
        f += [f"fps={q['sfps']:.5f}", f"scale={int(W*z)}:{int(H*z)}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={W}:{H}:(iw-ow)*{c.get('x', .5)}:(ih-oh)*{c.get('y', .5)}"]
        if s.e.get("lut"): f.append("lut3d=" + s.path(s.e["lut"]))
        f.append("format=yuv420p"); tmp = q["conf"]+f".{os.getpid()}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{q.get('in', 0)-q['pre']:.4f}", "-t", f"{q['pre']+q['t'][-1]+q['post']+.1:.4f}", "-i", q["path"],
            "-an", "-vf", ",".join(f), "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-g", "12", "-threads", "2", tmp], check=True); os.replace(tmp, q["conf"])

class Reader:
    def __init__(s, path): s.c = cv2.VideoCapture(path); s.n = int(s.c.get(7)); s.pos = 0; s.buf = collections.OrderedDict()
    def __call__(s, i):
        i = max(0, min(s.n-1, int(i)))
        if i not in s.buf:
            if i < s.pos or i > s.pos+30: s.c.set(1, i); s.pos = i
            while s.pos <= i:
                ok, f = s.c.read()
                if not ok: s.n = max(1, s.pos); return s(s.n-1)
                s.buf[s.pos] = f; s.pos += 1
                while len(s.buf) > 14: s.buf.popitem(last=False)
        return s.buf[i]

_dis = None
def flow(a, b):
    global _dis
    if _dis is None: _dis = cv2.DISOpticalFlow_create(1)
    h, w = a.shape[:2]; g = [cv2.cvtColor(cv2.resize(x, (270, 270*h//w), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for x in (a, b)]
    f = cv2.GaussianBlur(_dis.calc(g[0], g[1], None), (0, 0), 3); return cv2.resize(f, (w, h))*(w/270)
def along(im, f, k):
    h, w = im.shape[:2]; y, x = np.mgrid[:h, :w].astype(np.float32)
    return cv2.remap(im, x+f[..., 0]*k, y+f[..., 1]*k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

class Renderer:
    def __init__(s, pr): s.p = pr; s.r = collections.OrderedDict(); s.memo = collections.OrderedDict(); s.match = {}; s.caps = {}
    def reader(s, q):
        if q["i"] not in s.r:
            s.r[q["i"]] = Reader(q["conf"])
            while len(s.r) > 4: s.r.popitem(last=False)
        return s.r[q["i"]]
    def src(s, q, k):
        """فريم المصدر عند الفريم المحلي k (ممكن سالب أو أكبر من الطول) مع موشن بلر حسب السرعة"""
        if q["still"]:
            im = imread(q["path"]); h, w = im.shape[:2]; z = max(s.p.W/w, s.p.H/h); im = cv2.resize(im, (math.ceil(w*z), math.ceil(h*z)), interpolation=cv2.INTER_AREA)
            y, x = (im.shape[0]-s.p.H)//2, (im.shape[1]-s.p.W)//2; return im[y:y+s.p.H, x:x+s.p.W].astype(np.float32)/255
        n = q["n"]; T, V = q["t"], q["v"]
        t = k*V[0] if k < 0 else T[n-1]+(k-n+1)*V[-1] if k >= n else T[k]; v = V[int(clamp(k, 0, n-1))]
        R = s.reader(q); x = clamp((t+q["pre"])*q["sfps"], 0, R.n-1); st = v*q["sfps"]; i = int(x); fr = x-i
        if st < .95 and .15 < fr < .85 and i+1 < R.n:          # سلو موشن: فريمات بينية بالأوبتكال فلو
            a, b = R(i), R(i+1); f = flow(a, b); return ((1-fr)*along(a, f, -fr)+fr*along(b, f, 1-fr)).astype(np.float32)/255
        i = round(x); a = R(i); im = a.astype(np.float32)/255; mb = s.p.e.get("motion_blur", .6)
        if st > 1.4 and mb > 0:
            j = min(R.n-1, i+max(1, round(st))); j, sg = (j, 1) if j > i else (max(0, i-round(st)), -1); f = flow(a, R(j))*sg
            m = float(np.percentile(np.hypot(f[::8, ::8, 0], f[::8, ::8, 1]), 90))*mb
            if m > 2:
                N = int(min(17, max(5, m/7))); im = sum(along(im, f, mb*((c+.5)/N-.5)) for c in range(N))/N
        return im
    def shot(s, q, k):
        st = q.get("step", 1); kk = k//st*st; key = (q["i"], kk)
        if key in s.memo: return s.memo[key]
        im = s.src(q, kk); n = q["n"]
        def tf(j):
            z0, z1 = q.get("zoom", [1, 1]); z = z0+(z1-z0)*clamp(j/max(1, n-1))
            for c in q.get("punch", []): z *= 1+(c.get("to", 1.25)-1)*ease(.32, 1, (j-c["at"]*n)/c.get("frames", 9))
            rot = 0
            if "roll" in q: d = min(n, q.get("roll_frames", 28)); rot = q["roll"]*max(0, (j-(n-d))/d)**2.6; z *= 1+.5*math.sin(math.radians(min(90, abs(rot))))*.8
            return (z, rot, 0, 0)
        im = fx.warp_blur(im, tf(kk-1), tf(kk))
        im = np.ascontiguousarray(im, np.float32)
        im = np.clip(fx.grade(im, *((lambda g: (g.get("strength", .8), g.get("vignette", .35)))({**s.p.e.get("grade", {}), **q.get("grade", {})}))), 0, 1).astype(np.float32)
        for e in q.get("fx", []):
            e = {"name": e} if isinstance(e, str) else dict(e); a = e.get("at", 0)*n; d = max(1, e.get("frames") or e.get("dur", 1)*n)
            if not a <= kk < a+d and not (a == 0 and kk < 0) and not (a+d >= n and kk >= n): continue
            if e["name"] == "exclusion" and "with" in e:
                o = s.p.shots[e["with"]]; e["_layer"] = s.src(o, int(kk-a) % o["n"])
            im = np.clip(FX[e["name"]](im, clamp((kk-a+.5)/d), kk, e), 0, 1).astype(np.float32)
        s.memo[key] = im
        while len(s.memo) > 6: s.memo.popitem(last=False)
        return im
    def match_tf(s, a, b):
        """ماتش كت: يطابق مكان وحجم العنصر في أول فريم جديد مع آخر فريم قديم"""
        if b["i"] not in s.match:
            A, B = s.shot(a, a["n"]-1), s.shot(b, 0); r = None
            if "match" in b:
                (ax, ay, ah), (bx, by, bh) = b["match"]; r = 1
            else:
                ma, mb = fx.mask(A), fx.mask(B)
                if fx.mask_ok(ma) and fx.mask_ok(mb): (ax, ay, ah), (bx, by, bh) = fx.bbox(ma), fx.bbox(mb); r = 1
            if r:                                        # الزوم 1 فأكثر والإزاحة داخل حدود الصورة، عشان ما تبان حواف معكوسة
                z = clamp(max(ah/bh, 1+2*max(abs(ax-bx), abs(ay-by))), 1, 1.6); m = (z-1)/2
                r = (z, clamp(ax-(.5+(bx-.5)*z), -m, m), clamp(ay-(.5+(by-.5)*z), -m, m))
            s.match[b["i"]] = r
        return s.match[b["i"]]
    def caption(s, im, c, k, n):
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
        c = {"text": c} if isinstance(c, str) else c; W, H = s.p.W, s.p.H; key = c["text"]
        if key not in s.caps:
            ar = any("\u0600" <= x <= "\u06ff" for x in key); S = round(W*c.get("size", .041)); f = c.get("font")
            if not f:
                here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts"); opts = ([here+"/Cairo.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if ar else
                    ["/usr/share/fonts/truetype/liberation/LiberationSans-BoldItalic.ttf", "/usr/share/fonts/opentype/inter/Inter-BoldItalic.otf", "C:/Windows/Fonts/arialbi.ttf", here+"/Cairo.ttf"])
                f = next((x for x in opts if os.path.exists(x)), None)
                if not f: sys.exit("حط خط للكابشن في caption.font")
            F = ImageFont.truetype(s.p.path(f), S)
            try: F.set_variation_by_axes([700])
            except Exception: pass
            m = Image.new("L", (W, H)); ImageDraw.Draw(m).text((W/2, H*c.get("y", .795)), key, font=F, fill=255, anchor="mm", **({"direction": "rtl"} if ar else {}))
            m = np.asarray(m, np.float32)/255; xs = np.where(m.max(0) > .1)[0]; s.caps[key] = (m, int(xs[0]), int(xs[-1]), ar, S)
        m, x0, x1, ar, S = s.caps[key]; a0 = c.get("at", 0)*n; p = clamp((k-a0+1)/8); out = clamp((n*c.get("to", 1)-k)/3)
        if p <= 0 or out <= 0: return im
        x = np.linspace(0, 1, x1-x0+1); x = x[::-1] if ar else x; r = np.ones(W, np.float32); r[x0:x1+1] = np.clip(p*1.6-x*.6, 0, 1)
        t = m*r; t = cv2.GaussianBlur(t, (0, 0), (1-p)*S*.25) if p < 1 else t
        y0, y1 = int(H*c.get("y", .795))-3*S, int(H*c.get("y", .795))+3*S; y0, y1 = max(0, y0), min(H, y1); im = im.copy(); z = im[y0:y1]; tt = t[y0:y1]*out
        sh = np.clip(cv2.GaussianBlur(tt, (0, 0), S*.45)*.9, 0, 1)[..., None]; z = z*(1-.5*sh); im[y0:y1] = fx.mix(z, np.float32(c.get("color", [.20, .74, .91])), tt[..., None]); return im
    def frame(s, g):
        S = s.p.shots; end = S[-1]["start"]+S[-1]["n"]; last = S[-1]
        i = next((j for j, q in enumerate(S) if q["start"] <= g < q["start"]+q["n"]), None)
        if i is None: im = np.zeros((s.p.H, s.p.W, 3), np.float32)
        else:
            q = S[i]; k = g-q["start"]; im = None
            for j in (i+1, i):                      # ترانزيشن القطع الجاي ثم الماضي
                if 0 < j < len(S):
                    o = S[j].get("transition", "cut"); o = {"name": o} if isinstance(o, str) else dict(o); d = g-S[j]["start"]; a, b = SPAN[o["name"]]
                    if a <= d < b and im is None:
                        if o["name"] == "match": o["_match"] = s.match_tf(S[j-1], S[j])
                        A, B = S[j-1], S[j]; im = fx.transition(o["name"], d, lambda x: s.shot(A, A["n"]+x), lambda x: s.shot(B, x), o)
            if im is None: im = s.shot(q, k)
            im = np.clip(im, 0, 1).astype(np.float32)
            if q.get("caption"): im = s.caption(im, q["caption"], k, q["n"])
        if s.p.logo and s.p.slam:                        # ضربة: اللقطة تتوهج، فلاش أبيض، واللوقو يخبط من كبير لحجمه
            d = g-s.p.logo_at
            if d < 0: return fx.expose(im, [1.5, 3.6][d+2], [.05, .35][d+2], [0, .12][d+2]) if d >= -2 else im
            z = lambda j: (1+.9*(1-ease(.01, 1, j/18)))*(1+.05*j/max(1, s.p.total-s.p.logo_at))
            im = s.logo(im, g, 1.0); im = fx.warp_blur(im, (z(max(0, d-1)), 0, 0, 0), (z(d), 0, 0, 0), 14)
            return np.clip(im+max(0, 1-d/5)**1.6, 0, 1)*clamp((s.p.total-g)/10)
        if s.p.logo:
            f = s.p.logo.get("fade", 1.1)*s.p.fps; im = im*(clamp((end-g)/f)**1.3 if i is not None else 0)
            if g >= s.p.logo_at: im = s.logo(im, g)
        return im
    def logo(s, im, g, a=None):
        L = s.p.logo; d = s.p.total-s.p.logo_at; a = a or clamp((g-s.p.logo_at)/15)*clamp((s.p.total-g)/21)
        if "logo" not in s.caps:
            if "file" in L:
                l = imread(s.p.path(L["file"]), -1); w = int(s.p.W*L.get("width", .52)); l = cv2.resize(l, (w, l.shape[0]*w//l.shape[1]), interpolation=cv2.INTER_AREA).astype(np.float32)/255
                al = l[..., 3] if l.ndim == 3 and l.shape[2] == 4 else None; col = l[..., :3] if l.ndim == 3 else np.dstack([l]*3)
                if al is None: al = col.max(2) if col[0, 0].mean() < .5 else 1-col.min(2)
                if L.get("white", True): col = np.ones_like(col)
                A = np.zeros((s.p.H, s.p.W, 4), np.float32); y, x = (s.p.H-l.shape[0])//2, (s.p.W-w)//2; A[y:y+l.shape[0], x:x+w, :3] = col*al[..., None]; A[y:y+l.shape[0], x:x+w, 3] = al
            else:
                from PIL import Image, ImageDraw, ImageFont
                m = Image.new("L", (s.p.W, s.p.H)); F = ImageFont.truetype(s.p.path(L.get("font", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "Cairo.ttf"))), int(s.p.W*L.get("size", .085)))
                ImageDraw.Draw(m).text((s.p.W/2, s.p.H/2), L.get("text", ""), font=F, fill=255, anchor="mm"); m = np.asarray(m, np.float32)/255; A = np.dstack([m]*4)
            s.caps["logo"] = A, fx.soft(A[..., :3].copy(), s.p.W*.01)*.5
        A, gl = s.caps["logo"]; return fx.screen(im*(1-A[..., 3:]*a)+A[..., :3]*a, gl*a)

_P = None                                       # كل عملية فرعية تبنيه بنفسها (يشتغل على ويندوز وماك ولينكس)
def _conf(i): _P.conform(_P.shots[i])
def _chunk(a):
    prev, f0, f1, out = a; cv2.setNumThreads(1); p = _P; R = Renderer(p)
    e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{p.W}x{p.H}", "-r", str(p.fps), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast" if prev else "medium", "-crf", "22" if prev else "17", "-threads", "1", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", out], stdin=subprocess.PIPE)
    for g in range(f0, f1): e.stdin.write((np.clip(R.frame(g), 0, 1)*255+.5).astype(np.uint8).tobytes())
    e.stdin.close()
    if e.wait(): raise RuntimeError("فشل الترميز")
    return out

def main():
    a = argparse.ArgumentParser(); a.add_argument("edit"); a.add_argument("out"); a.add_argument("--preview", action="store_true"); a.add_argument("--range", nargs=2, type=float); a.add_argument("--still", type=float)
    a.add_argument("--jobs", type=int, default=max(1, min(os.cpu_count() or 2, 8))); a = a.parse_args(); global _P; p = _P = Project(a.edit, a.preview)
    for w in p.warn: print("تنبيه:", w)
    with Pool(max(1, a.jobs//2), a.edit, a.preview) as pool: pool.map(_conf, range(len(p.shots)), 1)
    if a.still is not None: cv2.imwrite(a.out, (np.clip(Renderer(p).frame(round(a.still*p.fps)), 0, 1)*255+.5).astype(np.uint8)); return
    f0, f1 = (round(x*p.fps) for x in a.range) if a.range else (0, p.total); f1 = min(f1, p.total)
    parts = [(a.preview, i, min(i+40, f1), os.path.join(p.cache, f"seg_{os.getpid()}_{i:06d}.mp4")) for i in range(f0, f1, 40)]
    with Pool(a.jobs, a.edit, a.preview) as pool:
        for i, _ in enumerate(pool.imap(_chunk, parts)): print(f"\r{min(i*40+40, f1-f0)}/{f1-f0} فريم", end="", flush=True)
    print(); lst = os.path.join(p.cache, f"l{os.getpid()}.txt"); open(lst, "w", encoding="utf-8").write("".join(f"file '{os.path.basename(x[3])}'\n" for x in parts))
    import audio; wav = audio.build(p, f0, f1)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", a.out], check=True)
    for x in [y[3] for y in parts]+[lst, wav]: os.remove(x)
    print("جاهز:", a.out)
if __name__ == "__main__": main()
