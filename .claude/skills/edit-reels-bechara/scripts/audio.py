"""الصوت: موسيقى المستخدم بس، واللعب كله فيها (لو باس، هاي باس، سكتة، تكرار، تيب ستوب، صدى).
مؤثرات الووش/البوم مقفولة افتراضيا: المستخدم ما يبيها. ما تشتغل إلا لو طلبها بنفسه ("sfx":{"auto":true})."""
import os, subprocess, numpy as np
from scipy.signal import butter, sosfiltfilt, sosfilt
SR = 48000
def load(p, ss=0.0, t=None):
    c = ["ffmpeg", "-v", "error", "-ss", str(ss)]+(["-t", str(t)] if t else [])+["-i", p, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    return np.frombuffer(subprocess.check_output(c), np.float32).reshape(-1, 2).copy()
def bp(x, lo, hi): return sosfilt(butter(2, [lo, min(hi, SR/2*.95)], "band", fs=SR, output="sos"), x, axis=0)
def noise(s, seed=1): return np.random.default_rng(seed).normal(0, .3, (int(s*SR), 2))
def hump(n, peak, a=2.0, b=3.0):
    t = np.arange(n)/n; return np.where(t < peak, (t/peak)**a, ((1-t)/(1-peak))**b)

def sfx(name):
    """يرجع (الصوت, زمن القمة بالثواني)"""
    if name == "flash":     # 'تشك' كاميرا عالي التردد، عرضه ~7 فريمات مثل المرجع
        x = bp(noise(.30), 3500, 15000); n = len(x); x *= hump(n, .36, 2.5, 4)[:, None]*1.2; i = int(.36*n); c = bp(noise(.03, 2), 1500, 9000)
        x[i:i+len(c)] += c*np.linspace(1, 0, len(c))[:, None]**2*1.6; return x, .108
    if name == "click":
        x = bp(noise(.05, 3), 2000, 12000); return x*np.linspace(1, 0, len(x))[:, None]**3*1.3, 0.0
    if name in ("whoosh", "low_whoosh"):
        L = .7 if name == "whoosh" else .9; x = noise(L, 4); n = len(x); e = hump(n, .5, 2.2, 2.2); o = np.zeros_like(x)
        cs = (300, 700, 1500, 3200) if name == "whoosh" else (60, 120, 240, 480)
        for j, c in enumerate(cs): o += bp(x, c*.7, c*1.6)*(hump(n, .30+.07*j, 2, 2.5)*(1.6 if name == "whoosh" else 3))[:, None]
        pan = np.linspace(.25, .75, n); return o*e[:, None]**.3*np.c_[1-pan, pan]*1.6, L*.5
    if name == "boom":
        t = np.arange(int(1.3*SR))/SR; s = np.sin(2*np.pi*(44*t+14*(1-np.exp(-t*16))))*np.exp(-t*3.2); return np.c_[s, s]*.9, 0.0
    if name == "riser":
        t = np.arange(int(2*SR))/SR; x = bp(noise(2, 5), 1500, 9000)*.5; s = np.sin(2*np.pi*(500*t+450*t**2))*.10; return (x+s[:, None])*((t/2)**2.5)[:, None], 2.0
    raise KeyError(name)
AUTO = dict(flash=[("flash", -.5, 0)], leak=[("low_whoosh", 0, 0)], strobe=[("click", -5, 0), ("click", -3, 0), ("click", -1, 0), ("whoosh", 0, -6)], silhouette=[("click", -4, 0), ("click", -2, 0), ("flash", -1, -3)],
            silhouette_double=[("click", -5, 0), ("click", -2, 0), ("flash", -1, -3)], silhouette_invert=[("click", -5, 0), ("click", -3, 0), ("flash", -2, -3)], whip=[("whoosh", 0, 0)], closer=[("whoosh", 0, 0), ("boom", 0, -6)])

def build(p, f0, f1):
    e = p.e; N = int(p.total/p.fps*SR)+SR; mix = np.zeros((N, 2)); T = np.arange(N)/SR; m = e.get("music"); end = p.total/p.fps
    def put(x, at, db=0.0, dst=None):
        dst = mix if dst is None else dst; i = int(at*SR); x = x[max(0, -i):]; i = max(0, i); x = x[:N-i]; dst[i:i+len(x)] += x*10**(db/20)
    if m:
        x = load(p.path(m["file"]), m.get("start", 0), end+.5); x = np.r_[x, np.zeros((max(0, N-len(x)), 2))][:N]
        for r in m.get("stutter", []):           # تكرار: يعيد أول len ثانية times مرات (len = نص أو ربع بيت)
            i, L = int(r["at"]*SR), int(r["len"]*SR); g = x[i:i+L].copy(); k = min(L//4, int(.004*SR)); g[:k] *= np.linspace(0, 1, k)[:, None]; g[-k:] *= np.linspace(1, 0, k)[:, None]
            for j in range(r.get("times", 4)):
                y = x[i+j*L:i+(j+1)*L]; y[:] = g[:len(y)]
        for r in m.get("tape_stop", []):         # الموسيقى تبطأ وتوقف مثل الشريط
            i, L = int(r["at"]*SR), int(r.get("len", .5)*SR); u = np.arange(L)/L; p2 = i+(u-u*u/2)*L; g = np.c_[[np.interp(p2, np.arange(i, i+L), x[i:i+L, c]) for c in (0, 1)]].T; x[i:i+L] = g*(1-u[:, None]**4)
        F = [(r, "low") for r in m.get("lowpass", [])]+[(r, "high") for r in m.get("highpass", [])]
        if m.get("fx_lowpass", True):            # الموسيقى تنكتم مع الإفكت القوي وتفتح معاه
            for q in p.shots:
                for o in q.get("fx", []):
                    o = dict(name=o) if isinstance(o, str) else o
                    if o["name"] in ("xray", "bw", "exclusion", "distortion"):
                        s0 = q["start"]+o.get("at", 0)*q["n"]; s1 = min(q["start"]+q["n"], s0+(o.get("frames") or o.get("dur", 1)*q["n"])); F.append((dict([("from", s0/p.fps), ("to", s1/p.fps)], hz=900, fade=.04), "low"))
        for r, kind in F:                        # from/to بالثواني، hz، fade. to = لحظة الفتح بالضبط (حطها على بيت). sweep = ثواني فتح تدريجي قبل to
            f = r.get("fade", .06); f0h = r.get("hz", 900 if kind == "low" else 400); sw = r.get("sweep", 0)
            filt = lambda hz: sosfiltfilt(butter(4, min(hz, SR*.45), kind, fs=SR, output="sos"), x, axis=0)
            w = (np.clip((T-r["from"])/f, 0, 1)*np.clip((r["to"]-T)/f, 0, 1))[:, None]; y = filt(f0h)
            if sw and kind == "low":
                u = np.clip((T-(r["to"]-sw))/sw, 0, 1)*4
                y = sum(filt(f0h*(14000/f0h)**(j/4))*np.clip(1-np.abs(u-j), 0, 1)[:, None] for j in range(5))
            x = x*(1-w)+y*w
        for c in m.get("cuts", []):              # سكتات: تقطع الموسيقى لحظة قبل الدروب
            x *= 1-(np.clip((T-c[0])/.02, 0, 1)*np.clip((c[1]-T)/.02, 0, 1))[:, None]
        if m.get("echo_out"):                    # توقف الموسيقى على البيت ويبقى صداها (تحت اللوقو)
            i = int(m["echo_out"]*SR); R = int(1.8*SR); ir = noise(1.8, 9)*np.exp(-np.arange(R)/SR*3.2)[:, None]; src = x[max(0, i-int(.6*SR)):i]
            from scipy.signal import fftconvolve
            t = fftconvolve(src, ir, axes=0)[len(src):]; t *= .5*np.sqrt((src**2).mean())/(np.sqrt((t[:SR//4]**2).mean())+1e-9); x[i:] = 0; t = t[:N-i]; x[i:i+len(t)] += t
        q = m.get("fade_out", 1.5); x *= (np.clip((end-.3-T)/q, 0, 1)**1.5)[:, None]; v = np.zeros((N, 2))
        for o in e.get("voice", []): put(load(p.path(o["file"])), o["at"], o.get("gain", 0), v)
        if e.get("voice"):
            k = int(.05*SR); en = np.sqrt(np.convolve(v.mean(1)**2, np.ones(k)/k, "same")); d = np.convolve((en > .01).astype(float), np.ones(k*3)/(k*3), "same"); x *= (1-.55*np.clip(d*1.5, 0, 1))[:, None]
        mix += x*10**(m.get("gain", 0)/20)+v
    else:
        for o in e.get("voice", []): put(load(p.path(o["file"])), o["at"], o.get("gain", 0))
    S = e.get("sfx", {}); g = S.get("gain", -10) if m else S.get("gain", -6)
    def hit(name, at, db):
        d = S.get("dir"); f = d and next((os.path.join(p.path(d), name+x) for x in (".wav", ".mp3", ".m4a") if os.path.exists(os.path.join(p.path(d), name+x))), None)
        if f: x = load(f); pk = np.abs(x).max(1).argmax()/SR
        else: x, pk = sfx(name)
        put(x, at-pk, g+db)
    if S.get("auto", False):
        for q in p.shots[1:]:
            o = q.get("transition", "cut"); o = o if isinstance(o, str) else o["name"]
            for n, k, db in AUTO.get(o, []): hit(n, (q["start"]+k)/p.fps, db)
    if S.get("auto", False) and p.logo and p.slam: hit("flash", p.logo_at/p.fps, 0); hit("boom", p.logo_at/p.fps, 3); hit("riser", p.logo_at/p.fps, -6)
    for o in S.get("extra", []): hit(o["name"], o["at"], o.get("gain", 0))
    mix = mix[int(f0/p.fps*SR):int(f1/p.fps*SR)]; r = np.sqrt((mix**2).mean()) if len(mix) else 0
    if r > 1e-5: mix *= 10**(-15/20)/r
    mix = np.where(np.abs(mix) > .7, np.sign(mix)*(.7+.19*np.tanh((np.abs(mix)-.7)/.19)), mix)
    out = os.path.join(p.cache, f"a{os.getpid()}.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", out], input=mix.astype(np.float32).tobytes(), check=True); return out
