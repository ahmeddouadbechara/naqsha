"""كل الإفكتات والترانزيشنات. الصور float32 BGR من 0 لـ 1."""
import os, math, urllib.request
import cv2, numpy as np

MODEL_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
MODEL = os.path.expanduser("~/.cache/event-reel/isnet.onnx")
_sess = None

def clamp(x, a=0.0, b=1.0): return float(max(a, min(b, x)))
def lum(im): return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
def screen(a, b): return 1 - (1 - a) * (1 - np.clip(b, 0, 1))
def mix(a, b, t): return a * (1 - t) + b * t

def ease(o, i, p):
    """cubic-bezier(o,0,1-i,1) = Influence خروج/دخول في افتر افكتس"""
    p = clamp(p); lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2
        x = 3*(1-m)**2*m*o + 3*(1-m)*m*m*(1-i) + m**3
        if x < p: lo = m
        else: hi = m
    return float(3*(1-lo)*lo*lo + lo**3)

def soft(im, sigma):
    """بلر كبير سريع: تصغير ثم بلر ثم تكبير"""
    h, w = im.shape[:2]; k = max(1, int(sigma / 4))
    s = cv2.resize(im, (max(2, w//k), max(2, h//k)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(s, (0, 0), max(.6, sigma/k)), (w, h), interpolation=cv2.INTER_LINEAR)

def dirblur(im, px, angle=0.0):
    px = int(abs(px))
    if px < 3: return im
    if angle % 180 == 0: return cv2.blur(im, (px, 1), borderType=cv2.BORDER_REFLECT)
    if angle % 180 == 90: return cv2.blur(im, (1, px), borderType=cv2.BORDER_REFLECT)
    px = min(px, 161); k = np.zeros((px, px), np.float32); c = (px-1)/2; a = math.radians(angle)
    cv2.line(k, (round(c-c*math.cos(a)), round(c-c*math.sin(a))), (round(c+c*math.cos(a)), round(c+c*math.sin(a))), 1)
    return cv2.filter2D(im, -1, k/k.sum(), borderType=cv2.BORDER_REFLECT)

def warp(im, zoom=1.0, rot=0.0, dx=0.0, dy=0.0, cx=.5, cy=.5):
    if abs(zoom-1) < 1e-4 and abs(rot) < 1e-3 and abs(dx)+abs(dy) < 1e-3: return im
    h, w = im.shape[:2]; M = cv2.getRotationMatrix2D((w*cx, h*cy), rot, zoom); M[:, 2] += (dx*w, dy*h)
    return cv2.warpAffine(im, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

def warp_blur(im, a, b, n=8):
    """ترانسفورم مع موشن بلر حقيقي: متوسط عينات بين وضعين (zoom, rot, dx, dy)"""
    w = im.shape[1]
    move = abs(b[0]-a[0])*w/2 + abs(b[1]-a[1])*w/90 + (abs(b[2]-a[2]) + abs(b[3]-a[3]))*w
    if move < 3: return warp(im, *b)
    n = int(min(24, max(n, move/10))); acc = np.zeros_like(im)
    for k in range(n):
        t = (k+.5)/n*.7 + .3
        acc += warp(im, *[x+(y-x)*t for x, y in zip(a, b)])
    return acc/n

# ---------- عزل العنصر ----------
def mask(im):
    global _sess
    if _sess is None:
        import onnxruntime as ort
        if not os.path.exists(MODEL):
            os.makedirs(os.path.dirname(MODEL), exist_ok=True)
            tmp = MODEL + f".{os.getpid()}"; urllib.request.urlretrieve(MODEL_URL, tmp); os.replace(tmp, MODEL)
        o = ort.SessionOptions(); o.intra_op_num_threads = 2
        _sess = ort.InferenceSession(MODEL, o, providers=["CPUExecutionProvider"])
    h, w = im.shape[:2]
    x = cv2.cvtColor(cv2.resize(im, (1024, 1024)), cv2.COLOR_BGR2RGB)
    x = (x/max(float(x.max()), 1e-6) - .5).transpose(2, 0, 1)[None].astype(np.float32)
    m = _sess.run(None, {_sess.get_inputs()[0].name: x})[0][0, 0]
    m = (m-m.min())/(m.max()-m.min()+1e-6)
    return np.clip((cv2.resize(m, (w, h))-.35)/.3, 0, 1).astype(np.float32)

def mask_ok(m): return .02 < float(m.mean()) < .75
def bbox(m):
    ys, xs = np.where(m > .5); h, w = m.shape
    return (xs.min()+xs.max())/2/w, (ys.min()+ys.max())/2/h, (ys.max()-ys.min())/h

# ---------- لون ----------
_cache = {}
def vignette(h, w):
    if ("v", h, w) not in _cache:
        y, x = np.mgrid[:h, :w].astype(np.float32); r = np.hypot((x/w-.5)/.62, (y/h-.5)/.66)
        _cache["v", h, w] = np.clip((r-.45)/.65, 0, 1)[..., None]**1.6
    return _cache["v", h, w]

def grade(im, s=.8, vig=.35):
    """لوك المرجع: ظلال مرفوعة شوي، سماء تيل، هايلايت دافي، فينييت، وهج خفيف"""
    if s <= 0: return im
    o = im*.96 + .018; o = o + .10*s*(o-.5)*(1-np.abs(2*o-1))*2
    L = lum(o)[..., None]
    o = o + s*((1-L)**2*np.float32([.022, .010, -.014]) + L**2*np.float32([-.035, -.004, .022]))
    hsv = cv2.cvtColor(np.clip(o, 0, 1), cv2.COLOR_BGR2HSV); H, S = hsv[..., 0], hsv[..., 1]
    b = np.clip(1-np.abs(H-212)/38, 0, 1)*np.clip(S*3, 0, 1)
    hsv[..., 0] = H - 20*s*b; hsv[..., 1] = S*(1-.10*s*b); hsv[..., 2] *= 1-.07*s*b
    o = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    o = screen(o, soft(np.clip(o-.62, 0, 1), o.shape[1]*.02)*.35*s)
    return o*(1-vig*vignette(*o.shape[:2]))

# ---------- إفكتات على اللقطة: f(im, p 0..1, k رقم الفريم, options) ----------
def env(p, a=.15): return min(1, p/a, (1-p)/a) if 0 < p < 1 else 0.0

def fx_bw(im, p, k, o):
    g = lum(im)[..., None]; g = np.clip((g-.5)*o.get("contrast", 1.25)+.5, 0, 1)
    return mix(im, np.repeat(g, 3, 2), o.get("amount", 1))

def fx_film(im, p, k, o):
    """فيلم 8/16mm: حبيبات، غبار، خدوش، رجفة بوابة، فليكر، إطار مدور"""
    a = o.get("amount", 1); h, w = im.shape[:2]; r = np.random.default_rng(1000+k//2)
    im = warp(im, 1.012, 0, *(r.normal(0, .0012, 2)*a)); u = w/1080
    n = cv2.resize(r.normal(0, 1, (h//2, w//2)).astype(np.float32), (w, h))[..., None]
    im = im*np.float32([.90, .99, 1.05])*.93 + .035
    im = im*(1+r.normal(0, .025)*a) + n*.045*a*(1-.5*lum(im)[..., None])
    d = np.zeros((h, w), np.float32)
    for _ in range(r.integers(3, 9)):
        x, y = int(r.integers(0, w)), int(r.integers(0, h))
        cv2.ellipse(d, (x, y), (int(r.integers(1, 6)*u)+1, int(r.integers(1, 4)*u)+1), float(r.integers(0, 180)), 0, 360, float(r.choice([-.7, .8])), -1)
    if r.random() < .6:
        x = int((.2+.6*((k//14*.37) % 1))*w); cv2.line(d, (x, 0), (x+int(r.integers(-3, 4)), h), .30, max(1, int(u*1.5)))
    im = im + cv2.GaussianBlur(d, (0, 0), .8*u+.3)[..., None]*a
    if o.get("frame", True):
        if ("f", h, w) not in _cache:
            f = np.zeros((h, w), np.float32); m, R = int(w*.028), int(w*.05)
            cv2.rectangle(f, (m+R, m), (w-m-R, h-m), 1, -1); cv2.rectangle(f, (m, m+R), (w-m, h-m-R), 1, -1)
            for x in (m+R, w-m-R):
                for y in (m+R, h-m-R): cv2.circle(f, (x, y), R, 1, -1)
            _cache["f", h, w] = cv2.GaussianBlur(f, (0, 0), 2.5*u)[..., None]
        im = im*_cache["f", h, w]
    return im

def _blob(h, w, x, y, rx, ry, pw=2.0):
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    return np.exp(-(((xx/w-x)/rx)**2 + ((yy/h-y)/ry)**2)**(pw/2))

def fx_flare(im, p, k, o):
    """style: 'sun' (هالة + أشباح ملونة) أو 'anamorphic' (خط أزرق عرضي)"""
    h, w = im.shape[:2]; sh, sw = 240, max(2, 240*w//h); a = o.get("amount", 1)*env(p, .2)
    if "pos" in o: x, y = o["pos"]
    else:
        s = cv2.GaussianBlur(cv2.resize(lum(im), (54, 96)), (0, 0), 3); iy, ix = np.unravel_index(s.argmax(), s.shape); x, y = ix/54, iy/96
    x += o.get("drift", .12)*(p-.5); ar = w/h; L = np.zeros((sh, sw, 3), np.float32)
    def add(px, py, r, col, pw=2.0, rx=None): L[...] += _blob(sh, sw, px, py, rx or r/ar, r, pw)[..., None]*np.float32(col)
    if o.get("style", "sun") == "sun":
        add(x, y, .05, (.9, 1, 1)); add(x, y, .20, (.18, .42, .75)); add(x, y, .5, (.05, .12, .28))
        for t, r, c in ((.45, .035, (.10, .28, .10)), (.8, .06, (.25, .14, .05)), (1.25, .03, (.05, .15, .32)), (1.6, .09, (.16, .08, .14)), (2, .05, (.06, .2, .2))):
            add(x+(.5-x)*t, y+(.5-y)*t, r, c, 8)
    else:
        add(x, y, .03, (1, .95, .85)); add(x, y, .16, (.35, .2, .1))
        add(x, y, .0055, (1, .6, .25), rx=.9); add(x, y, .02, (.35, .15, .05), rx=1.2)
    return screen(im, cv2.resize(L, (w, h), interpolation=cv2.INTER_CUBIC)*a)

def fx_glow(im, p, k, o):
    """mode: 'bloom' توهج الإضاءات، 'subject' هالة حول الشخص"""
    a = o.get("amount", .8); w = im.shape[1]
    if o.get("mode") == "subject":
        m = mask(im); g = np.clip(soft(m, w*.022)*1.5-m, 0, 1)[..., None]
        return screen(im, g*np.float32(o.get("color", [1, 1, 1]))*a*env(p, .2))
    hi = np.clip((im-.5)*2, 0, 1)
    return screen(im, (soft(hi, w*.015)*.5+soft(hi, w*.05)*.5)*np.float32([.85, .95, 1.05])*a)

def fx_distortion(im, p, k, o):
    """انتفاخ عدسة + موجة + انفصال ألوان، أقواه في البداية ويهدى"""
    a = o.get("amount", 1)*(1-ease(.01, 1, p)); h, w = im.shape[:2]
    if a < .01: return im
    y, x = np.mgrid[:h, :w].astype(np.float32); nx, ny = x/w*2-1, y/h*2-1; r2 = nx*nx+ny*ny
    f = 1-.38*a*np.clip(1-r2/2, 0, 1); wv = .03*a*np.sin(ny*9+k*1.3)
    mx, my = ((nx*f+wv)+1)/2*w, ((ny*f)+1)/2*h; s = float(.022*a*w); mx, my = mx.astype(np.float32), my.astype(np.float32)
    return np.dstack([cv2.remap(im[..., c], mx+d, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101) for c, d in ((0, -s), (1, 0), (2, s))])

def fx_xray(im, p, k, o):
    """نيجاتيف أزرق مع حواف مضيئة. only='subject' يطبقه على الشخص بس"""
    g = lum(im); inv = np.clip((1-g-.5)*1.5+.45, 0, 1)
    s = cv2.GaussianBlur(g, (0, 0), 2); e = np.clip(np.hypot(cv2.Sobel(s, -1, 1, 0), cv2.Sobel(s, -1, 0, 1))*2.2, 0, 1)
    v = (inv**1.4*.8+e*.5)[..., None]; out = np.clip(v*np.float32([1.12, .88, .62])+np.float32([.07, .03, .01]), 0, 1)
    if o.get("only") == "subject": m = mask(im)[..., None]; return mix(im*.5, out, m)
    return mix(im, out, o.get("amount", 1))

def fx_exclusion(im, p, k, o):
    """Exclusion: a+b-2ab. الطبقة الثانية 'with' (يمررها render) أو نسخة مكبرة معكوسة"""
    b = o.get("_layer"); b = warp(im[:, ::-1], 1.35+.15*p) if b is None else b
    a = o.get("amount", 1)*min(1, env(p, .12)); return mix(im, im+b-2*im*b, a)

FX = dict(bw=fx_bw, film=fx_film, flare=fx_flare, glow=fx_glow, distortion=fx_distortion, xray=fx_xray, exclusion=fx_exclusion)

# ---------- ترانزيشنات: المدى بالفريمات حول القطع (0 = أول فريم من اللقطة الجديدة) ----------
SPAN = dict(cut=(0, 0), flash=(-2, 2), leak=(-4, 8), strobe=(-5, 0), silhouette=(-4, 0), silhouette_invert=(-5, 0),
            silhouette_double=(-5, 0), whip=(-7, 7), dissolve=(-2, 1), closer=(-7, 9), match=(0, 14))

def expose(im, g, desat=0.0, lift=0.0):
    o = np.clip(im*g+lift, 0, 1); o = screen(o, soft(np.clip(im*g-.7, 0, 1), im.shape[1]*.02)*.6)
    return mix(o, lum(o.astype(np.float32))[..., None], desat) if desat else o

# كل بقعة: x, y, rx, ry, (B,G,R), شدة — متقاسة من فريمات 341..352
LEAK = {-4: ((.85, .35, .5, .35, (.95, .5, .5), .55),),
        -3: ((.85, .38, .5, .36, (.95, .5, .5), .60),),
        -2: ((.5, .28, .8, .36, (1, .92, 1), 1.3), (.5, .5, 1.2, .5, (1, .55, .75), .6)),
        -1: ((.45, .2, 1.3, .6, (1, .95, 1), 1.7), (.5, .8, 1.3, .6, (.95, .6, .7), .6)),
         0: ((.3, .25, .9, .75, (1, .95, 1), 1.6), (.95, .6, .6, .7, (.25, .55, 1), .9)),
         1: ((.15, .2, .5, .6, (1, .95, 1), 1.5), (.6, .15, .5, .4, (.3, .95, 1), 1.0), (.8, .6, .7, .7, (.15, .4, 1), .95)),
         2: ((.15, .2, .36, .36, (1, .95, 1), 1.6), (.05, .7, .12, .4, (1, .9, 1), 1.1), (.8, .5, .8, .8, (.08, .42, 1), .95)),
         3: ((.15, .2, .36, .36, (1, .95, 1), 1.5), (.05, .7, .12, .4, (1, .9, 1), 1.0), (.8, .5, .8, .8, (.08, .40, 1), .9)),
         4: ((.0, .3, .2, .5, (1, .9, 1), 1.4), (.85, .48, .35, .2, (.1, .9, 1), .8), (.6, .4, .8, .6, (.08, .22, 1), .8)),
         5: ((.0, .25, .16, .45, (1, .85, 1), 1.3), (.6, .35, .75, .5, (.05, .25, 1), .75)),
         6: ((.0, .25, .13, .4, (1, .85, .95), 1.1), (.65, .35, .65, .45, (.05, .25, 1), .65)),
         7: ((.9, .35, .4, .45, (.12, .25, 1), .55),)}

def leak(im, k):
    h, w = im.shape[:2]; L = np.zeros((160, 90, 3), np.float32)
    for x, y, rx, ry, c, a in LEAK[k]: L += _blob(160, 90, x, y, rx, ry, 2.6)[..., None]*np.float32(c)*a
    L = np.minimum(L, np.float32([.985, .915, .99]))           # الأبيض في المرجع وردي مو أبيض صافي
    return screen(im, np.clip(cv2.GaussianBlur(cv2.resize(L, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), 3), 0, 1))

def sil(bg, fg, inverted=False, blur=0):
    m = mask(fg)
    if not mask_ok(m): return None
    if blur: m = cv2.blur(m, (1, blur))
    w = fg.shape[1]; g = np.clip(soft(m, w*.02)*1.3, 0, 1)
    if inverted: return np.repeat(((1-m)*(1-.25*g))[..., None], 3, 2)
    return mix(screen(bg, g[..., None]*.9), np.ones_like(bg), m[..., None])

DIRS = dict(left=(-1, 0), right=(1, 0), up=(0, -1), down=(0, 1))

def transition(name, k, A, B, opt):
    """A و B دوال: A(k) ترجع فريم اللقطة القديمة عند الأوفست k، و B(k) الجديدة."""
    white = lambda: np.ones_like(B(0))
    if name == "flash":
        if k == -2: return expose(A(k), 1.5, .05)
        if k == -1: return expose(A(k), 3.6, .35, .12)
        if k == 0: return expose(B(k), 3.4, .85, .34)
        return expose(B(k), 2.1, .25, .10)
    if name == "leak": return leak(A(k) if k < 0 else B(k), k)
    if name == "strobe":
        return white() if k % 2 else dirblur(warp(B(0), 1.5, 0, .2*(-1)**(k//2)), B(0).shape[1]*.14, 20)
    if name.startswith("silhouette"):
        s = sil(A(k), B(0)); W = white()
        if s is None: return transition("flash", k, A, B, opt) if -2 <= k else A(k)
        if name == "silhouette": return [s, A(k), s, W][k+4]
        if name == "silhouette_double": return [s, W, A(k), s, W][k+5]
        return [s, A(k), s][k+5] if k < -2 else sil(W, B(0), True, 0 if k == -2 else int(W.shape[0]*.12))
    if name == "dissolve": return mix(A(k), B(k), (k+3)/4)
    if name == "whip":
        p, q = (ease(.7, .75, (j+7)/14) for j in (k, k+1)); dx, dy = DIRS[opt.get("dir", "left")]; s = opt.get("turns", 1.6)
        h, w = B(0).shape[:2]; im = A(k) if p < .5 else B(k); off = (p if p < .5 else p-1)*s
        im = warp(im, 1.02, 0, dx*off, dy*off)
        if abs(p-.5) < .3: im = mix(im, warp(B(k) if p < .5 else A(k), 1.02, 0, dx*(off-s if p < .5 else off+s), dy*(off-s if p < .5 else off+s)), .5-abs(p-.5)/.6)
        return dirblur(im, (q-p)*s*(w if dx else h)*.9, 0 if dx else 90)
    if name == "closer":
        z = lambda j: 1+1.3*ease(1, .01, (j+8)/8) if j < 0 else 1+.55*(1-ease(.01, 1, (j+1)/10))
        return warp_blur(A(k) if k < 0 else B(k), (z(k-1) if k else 1.55, 0, 0, 0), (z(k), 0, 0, 0), 14)
    if name == "match":
        t = opt.get("_match")
        if not t: return B(k)
        r = 1-ease(.32, 1, k/14); return warp(B(k), 1+(t[0]-1)*r, 0, t[1]*r, t[2]*r)
    return B(k)
