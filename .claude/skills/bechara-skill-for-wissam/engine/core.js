/* Bechara engine — نواة: توقيت، خطوط، كشيدة زنبركية، خلفيات، نقلات. كل شي دالة في رقم الفريم (deterministic). */
(() => {
let W = 1080, H = 1920, D = Math.hypot(W, H); const FPS = 30, B = window.B = { W, H, FPS, vectors: {}, events: [] };
/* المقاس: ناديها في أول سطر من project.js — B.size(1920,1080) للعرض */
B.size = (w, h) => { B.W = W = w; B.H = H = h; D = Math.hypot(w, h); };
const PI = Math.PI, clamp = B.clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const lerp = B.lerp = (a, b, p) => a + (b - a) * p;
/* p خطي من فريم a ولمدة d */
const lin = B.lin = (t, a, d) => clamp((t - a) / d);
B.io = p => p < .5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2;
B.soft = p => .5 - Math.cos(PI * clamp(p)) / 2;
B.out = p => 1 - (1 - clamp(p)) ** 4;
/* زنبرك مخمّد حرج — متقاس من كشيدة «أنـا» (10%,24%,42%,58%,72%,81%,88% في أول 7 فريمات) */
const spring = B.spring = (t, w = .52) => t <= 0 ? 0 : 1 - (1 + w * t) * Math.exp(-w * t);
/* زنبرك بارتداد خفيف للفيكتور */
B.pop = (t, w = .34, z = .62) => { if (t <= 0) return 0; const d = w * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w * t) * (Math.cos(d * t) + z * w / d * Math.sin(d * t)); };
/* ارتخاء الكشيدة: تنزل لتحت (قمة ~ف5) وترجع فوق شوية (ف16) وتثبت */
const sag = t => t <= 0 ? 0 : Math.sin(PI * t / 11) * Math.exp(-t / 8) * 1.75;
B.rnd = i => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

/* ---------- ألوان ---------- */
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const rgba = B.rgba = (h, a = 1) => `rgba(${hex(h).join()},${a})`;
const mix = B.mix = (a, b, p) => '#' + hex(a).map((v, i) => Math.round(lerp(v, hex(b)[i], p)).toString(16).padStart(2, '0')).join('');
B.theme = { accent: '#EA0D11', accentOnDark: '#FF3228', dark: '#0E080A', glow: '#5A0305', cream: '#F4EFEA', ink: '#100A0A', white: '#F8F3EE' };
const palette = bg => {
  const T = B.theme, dark = bg !== 'cream';
  return { bg, dark, ink: bg === 'cream' ? T.ink : T.white, accent: bg === 'accent' ? T.white : dark ? T.accentOnDark : T.accent, a0: T.accent,
    sub: bg === 'accent' ? T.ink : dark ? mix(T.accentOnDark, T.white, .35) : T.accent, line: dark ? T.white : T.ink, T };
};
const mk = B.canvas = (w, h) => Object.assign(document.createElement('canvas'), { width: w, height: h });

/* ---------- خلفيات ---------- */
const hash = (x, y) => { const s = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453; return s - Math.floor(s); };
const noise = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
  return lerp(lerp(hash(i, j), hash(i + 1, j), a), lerp(hash(i, j + 1), hash(i + 1, j + 1), a), b); };
const fbm = (x, y) => .55 * noise(x, y) + .3 * noise(2.1 * x + 7, 2.1 * y + 3) + .15 * noise(4.3 * x + 1, 4.3 * y + 9);
const bgc = {};
function makeBg(k) {
  const T = B.theme, w = W / 4 | 0, h = H / 4 | 0, m = Math.min(w, h), s = mk(w, h), g = s.getContext('2d'), im = g.createImageData(w, h), base = hex(k === 'cream' ? T.cream : T.dark), gl = hex(k === 'cream' ? mix(T.cream, T.accent, .3) : T.glow), hot = hex(T.accent);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const u = x / m, v = y / m, a = (u * .78 + v * .62) * .62, b = (-u * .62 + v * .78) * 1.15; // تموّج حريري مايل
    const q = fbm(a * 2.2, b * 3.4), r = fbm(a * 2.4 + 2.6 * q + 5, b * 3.6 + 2.2 * q);
    const f = Math.pow(1 - Math.abs(2 * noise(a * 2 + 3.1 * r, b * 3.1 + 2.3 * q) - 1), 5) * clamp((noise(a * 3 + 9, b * 2.4) - .28) * 2.2);
    const fall = clamp((y / h - .3) * 1.9) * (.35 + .65 * x / w);
    const top = .85 * Math.exp(-((u - w / m) ** 2 * 3.4 + (v - .12) ** 2 * 4.6)), bl = .6 * Math.exp(-((u) ** 2 * 4 + (v - h / m + .08) ** 2 * 5));
    const i = (y * w + x) * 4;
    for (let c = 0; c < 3; c++) im.data[i + c] = k === 'cream' ? lerp(base[c], gl[c], f * .16 * fall) : k === 'black' ? 0
      : base[c] * .85 + gl[c] * (top + bl) * .8 + hot[c] * f * fall * .4 + gl[c] * r * .1;
    im.data[i + 3] = 255;
  }
  g.putImageData(im, 0, 0);
  const o = mk(W, H), c = o.getContext('2d'); c.imageSmoothingQuality = 'high'; c.filter = 'blur(3px)'; c.drawImage(s, -8, -8, W + 16, H + 16); c.filter = 'none';
  if (k === 'cream') for (const [y0, sg] of [[150, 1], [H - 150, -1]]) for (let i = 0; i < 13; i++) { // موجات خيوط في الزوايا
    c.strokeStyle = rgba(i % 3 ? T.accent : T.ink, .075); c.lineWidth = 1.4; c.beginPath();
    for (let x = -10; x <= W + 10; x += 14) { const p = x / W, z = Math.sin(p * 5.2 + sg) * 34 + (.5 - p) * 190 + (i - 6) * 9 * Math.sin(p * PI * 1.35 + .5); x < 0 ? c.moveTo(x, y0 + z) : c.lineTo(x, y0 + z); } c.stroke(); }
  { const d = c.getImageData(0, 0, W, H), a = d.data; let z = 1; for (let i = 0; i < a.length; i += 4) { z = (z * 16807) % 2147483647; const n = (z / 2147483647 - .5) * (k === 'cream' ? 5 : k === 'black' ? 0 : 7); a[i] += n; a[i + 1] += n * .8; a[i + 2] += n * .8; } c.putImageData(d, 0, 0); } // حبيبات خفيفة تمنع تدرّج الألوان
  return o;
}
function drawBg(c, k, t) {
  const T = B.theme;
  if (k === 'accent') {
    c.fillStyle = T.accent; c.fillRect(0, 0, W, H); c.lineWidth = 2;
    for (let i = 0; i < 7; i++) { c.strokeStyle = rgba(T.white, .055); c.beginPath(); for (let a = 0; a <= 64; a++) { const q = a / 64 * 2 * PI, r = 230 + i * 85 + 34 * Math.sin(q * 5 + i * .5 + t * .01); c.lineTo(W / 2 + r * Math.cos(q), H * .47 + r * 1.15 * Math.sin(q)); } c.stroke(); }
    return;
  }
  const im = bgc[k] ||= makeBg(k), z = 1.05 + .0004 * t; // زوم بطيء عمره ما يوقف
  c.drawImage(im, W / 2 - W * z / 2 + Math.sin(t / 90) * 8, H / 2 - H * z / 2, W * z, H * z);
  if (k === 'dark') for (let i = 0; i < 26; i++) { c.fillStyle = rgba(T.accentOnDark, .5 * B.rnd(i + 9) * (.5 + .5 * Math.sin(t / 14 + i))); c.beginPath(); c.arc(B.rnd(i) * W, (B.rnd(i + 50) * H - t * (.3 + B.rnd(i + 80)) + 9 * H) % H, 1 + 1.6 * B.rnd(i + 3), 0, 7); c.fill(); }
}

B.drawBg = drawBg;

/* ---------- نص عربي + كشيدة ---------- */
const FONT = B.FONT = { main: '700 %px BMain, BMainF', body: '500 %px BMain, BMainF', display: '900 %px BDisp, BDispF' };
const fnt = B.font = (k, s) => (FONT[k] || FONT.main).replace('%', s * (k === 'display' ? B.dispScale || 1 : 1));
const MARK = /[\u064B-\u065F\u0670]/, AR = /[\u0621-\u064A\u066E]/, DUAL = /[\u066Eئبتثجحخسشصضطظعغفقكلمنهي]/, Z = '\u200D', mc = mk(8, 8).getContext('2d');
const meas = (s, f) => { mc.font = f; mc.direction = 'rtl'; return mc.measureText(s).width; };
const clusters = s => { const o = []; for (const ch of s) MARK.test(ch) && o.length ? o[o.length - 1] += ch : o.push(ch); return o; };
/* مكان الكشيدة: صريح بـ «ـ» في النص، وإلا أحسن وصلة حسب عادات المرجع (بعد س/ص، قبل ا/د/ر/و، قبل آخر حرف) */
B.kashidaAt = cl => {
  let best = -1, bs = -9;
  for (let i = 0; i < cl.length - 1; i++) {
    const a = cl[i][0], b = cl[i + 1][0]; if (!DUAL.test(a) || !AR.test(b) || b === 'ء' || (a === 'ل' && /[اأإآ]/.test(b))) continue;
    const start = i === 0 || !AR.test(cl[i - 1][0]), end = i + 2 >= cl.length || !AR.test(cl[i + 2][0]), al = a === 'ل' && i > 0 && cl[i - 1][0] === 'ا' && (i < 2 || !AR.test(cl[i - 2][0]) || /[وفبك]/.test(cl[i - 2][0]));
    const s = (/[سشصض]/.test(a) ? 3.5 : 0) + (/[اأدذرزو]/.test(b) ? 3 : 0) + (end ? 2 : 0) + (/[يى]/.test(b) && end ? -2 : 0) + (start && end ? -6 : 0) + (al ? -4 : 0) + i * .05;
    if (s > bs) bs = s, best = i;
  } return best;
};
const tk = {};
function tatweel(k) { // سماكة ومكان الوصلة من الفونت نفسه
  return tk[k] ||= (() => { const c = mk(600, 700), g = c.getContext('2d', { willReadFrequently: true }); g.font = fnt(k, 400); g.direction = 'rtl'; g.textAlign = 'center'; g.fillText('ـــ', 300, 400); const d = g.getImageData(300, 0, 1, 700).data; let a = -1, b = 0; for (let y = 0; y < 700; y++) if (d[y * 4 + 3] > 128) { if (a < 0) a = y; b = y; } return a < 0 ? { t: -.15, b: 0 } : { t: (a - 400) / 400, b: (b + 1 - 400) / 400 }; })();
}
class Line {
  /* o: t نص، f خط، s مقاس، w العرض المستهدف (باش السطور تتساوى)، c لون */
  constructor(o) {
    Object.assign(this, { f: 'main', s: 120, w: 640 }, o);
    const raw = clusters(this.t), k0 = raw.findIndex(x => x[0] === 'ـ'); let cl = raw.filter(x => x[0] !== 'ـ');
    this.latin = !/[\u0621-\u064A]/.test(this.t); this.simple = this.latin || /[A-Za-z0-9]/.test(this.t);
    this.cl = cl; this.k = this.simple || o.k === false ? -1 : k0 > 0 ? k0 - 1 : B.kashidaAt(cl);
    const fit = () => { const f = this.font = fnt(this.f, this.s);
      if (this.k >= 0) { this.R = cl.slice(0, this.k + 1).join('') + Z; this.L = Z + cl.slice(this.k + 1).join(''); this.wR = meas(this.R, f); this.wL = meas(this.L, f); }
      else { this.R = cl.join(''); this.L = ''; this.wR = meas(this.R, f); this.wL = 0; }
      return this.wR + this.wL; };
    let n = fit(); const min = this.k >= 0 ? .28 * this.s : 0;
    if (n + min > this.w) { this.s *= this.w / (n + min); n = fit(); }
    else if (this.grow !== false && this.k >= 0 && this.w - n > 1.7 * this.s) { this.s = Math.min(this.s * 1.45, this.s * this.w / (n + 1.7 * this.s)); n = fit(); }
    this.K = this.k >= 0 ? clamp(this.w - n, .25 * this.s, 2.1 * this.s) : 0;
    this.nat = n; this.n = cl.filter(x => x !== ' ').length;
    this.bx = [0]; if (!this.simple) for (let i = 1; i <= cl.length; i++) { const j = i < cl.length && DUAL.test(cl[i - 1][0]) && AR.test(cl[i][0]) ? Z : ''; this.bx.push(i === cl.length ? n : meas(cl.slice(0, i).join('') + j, this.font)); }
    this.rev = clamp(1.25 * this.n, 7, 14); // زمن الكتابة ثابت تقريباً مهما طال السطر
  }
  draw(c, x, y, t, col) {
    if (t < 0) return; const { s, wR, wL } = this, kt = t - this.rev - 2, kw = this.K * spring(kt), tw = this.nat + kw, r = x + tw / 2;
    c.save(); c.font = this.font; c.direction = this.latin ? 'ltr' : 'rtl'; c.textAlign = 'right'; c.textBaseline = 'alphabetic'; c.fillStyle = col; if (this.track) c.letterSpacing = this.track + 'px';
    const glyphs = () => {
      c.fillText(this.R, r, y); if (!this.L) return; c.fillText(this.L, r - wR - kw, y);
      if (kw > .5) { const m = tatweel(this.f), a = r - wR + s * .012, b = r - wR - kw - s * .012, mid = (a + b) / 2, d = s * .062 * sag(kt) * clamp(kw / s), q = (a - b) * .24, T = y + m.t * s, U = y + m.b * s;
        c.beginPath(); c.moveTo(a, T); c.bezierCurveTo(a - q, T, mid + q, T + d, mid, T + d); c.bezierCurveTo(mid - q, T + d, b + q, T, b, T); c.lineTo(b, U); c.bezierCurveTo(b + q, U, mid - q, U + d, mid, U + d); c.bezierCurveTo(mid + q, U + d, a - q, U, a, U); c.closePath(); c.fill(); }
    };
    if (t >= this.rev + 2) {
      if (c.globalAlpha > .99 || !kw) glyphs();
      else { const l = B.tl ||= mk(W, H).getContext('2d'); l.setTransform(1, 0, 0, 1, 0, 0); l.clearRect(0, 0, W, H); l.setTransform(c.getTransform()); for (const k of ['font', 'direction', 'textAlign', 'textBaseline', 'fillStyle']) l[k] = c[k]; const o = c; c = l; glyphs(); c = o; c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(l.canvas, 0, 0); } // شفافية بدون تراكب عند الوصلات
    }
    else if (this.simple) { const p = t / this.rev; c.beginPath(); c.rect(this.latin ? r - tw - 30 : r - (tw + 60) * p, y - s * 1.5, (tw + 60) * p, s * 2.6); c.clip(); glyphs(); }
    else { // كل حرف: مسحة من اليمين + ظهور في 3 فريمات
      const N = this.cl.length, st = this.rev / N; let front = 0; const part = [];
      for (let i = 0; i < N; i++) { const p = clamp((t - i * st + .6) / 3); if (p >= 1) front = this.bx[i + 1]; else if (p > 0) part.push([this.bx[i], lerp(this.bx[i], this.bx[i + 1], Math.min(1, p * 1.5)), p]); }
      const seg = (a, b, al, e) => { c.save(); c.globalAlpha *= al; c.beginPath(); c.rect(r - b, y - s * 1.5, b - a + e, s * 2.6); c.clip(); glyphs(); c.restore(); };
      if (front) seg(0, front, 1, s * .3); for (const [a, b, al] of part) seg(a, b, al, a ? 0 : s * .3);
    }
    c.restore();
  }
}
B.Line = Line;
/* نص ثابت صغير داخل الفيكتور */
B.txt = (c, s, x, y, size, col, f = 'main', al = 'center') => { c.save(); c.font = fnt(f, size); c.direction = /[\u0600-\u06FF]/.test(s) ? 'rtl' : 'ltr'; c.textAlign = al; c.textBaseline = 'middle'; c.fillStyle = col; c.fillText(s, x, y); c.restore(); };

/* ---------- نقلات ---------- */
const rr = B.rr = (c, x, y, w, h, r) => { c.beginPath(); const q = v => Math.max(0, Math.min(v, w / 2, h / 2)); c.roundRect(x, y, Math.max(0, w), Math.max(0, h), Array.isArray(r) ? r.map(q) : q(r)); };
B.star = (c, x, y, r, col) => { c.save(); c.translate(x, y); c.fillStyle = col; c.beginPath(); for (let i = 0; i < 4; i++) { c.rotate(PI / 2); c.moveTo(0, -r); c.quadraticCurveTo(r * .12, -r * .12, r, 0); c.lineTo(0, 0); c.lineTo(-r * .0, -r); } c.fill(); c.restore(); };
B.petals = (c, r, n = 10, d = .13, rot = 0) => { c.beginPath(); for (let i = 0; i <= 180; i++) { const a = i / 180 * 2 * PI, q = r * (1 - d + d * 1.6 * Math.sqrt(Math.abs(Math.sin(a * n / 2)))); c.lineTo(q * Math.cos(a + rot), q * Math.sin(a + rot)); } c.closePath(); };
B.trans = { // f(c, A, Bd, p, o, P) — A يرسم القديم، Bd يرسم الجديد، p خطي 0..1
  cut: { d: 0 },
  fade: { d: 8, f(c, A, N, p) { A(); c.globalAlpha = p; N(); } },
  iris: { d: 10, f(c, A, N, p, o, P) { A(); const x = o.x ?? W / 2, y = o.y ?? H * .3, r = B.soft(p) * D * .78 + 8; c.save(); c.beginPath(); c.arc(x, y, r, 0, 7); c.clip(); N(); c.restore(); for (let i = 0; i < 5; i++) { c.strokeStyle = rgba(P.T.accent, i ? .4 - i * .07 : 1); c.lineWidth = i ? 2 : 7; c.beginPath(); c.arc(x, y, r + i * 14, 0, 7); c.stroke(); } } },
  bar: { d: 10, f(c, A, N, p, o, P) { A(); const y = o.y ?? H * (W > H ? .5 : .6), q = B.soft(clamp((p - .12) / .88)), a = lerp(y, 0, q), b = lerp(y, H, q); c.save(); c.beginPath(); c.rect(0, a - 1.5, W * clamp(p * 6), b - a + 3); c.clip(); N(); c.restore(); if (p < .55) { c.save(); c.globalAlpha *= 1 - p / .55; B.dot(c, W / 2, (a + b) / 2, 14, 1); c.restore(); } } },
  slash: { d: 13, f(c, A, N, p, o, P) { A(); const dir = o.dir ?? 1, k = o.k ?? .32, q = B.soft(p), x = dir > 0 ? lerp(-H * k - 120, W + 120, q) : lerp(W + H * k + 120, -120, q) - H * k * 0, L = (X, w, col) => { c.fillStyle = col; c.beginPath(); c.moveTo(X + H * k, 0); c.lineTo(X + H * k + w, 0); c.lineTo(X + w, H); c.lineTo(X, H); c.fill(); };
      c.save(); c.beginPath(); if (dir > 0) { c.moveTo(-D, 0); c.lineTo(x + H * k, 0); c.lineTo(x, H); c.lineTo(-D, H); } else { c.moveTo(D * 2, 0); c.lineTo(x + H * k, 0); c.lineTo(x, H); c.lineTo(D * 2, H); } c.clip(); N(); c.restore();
      L(x - 26, 12, P.T.ink); L(x - 16, 74, P.T.white); L(x - 6, 54, P.T.accent); const v = lerp(.35, .6, p); B.glow(c, x + H * k * (1 - v) + 20, H * v, 130, .8); B.star(c, x + H * k * (1 - v) + 20, H * v, 44, P.T.white); } },
  panel: { d: 12, f(c, A, N, p, o, P) { const q = B.soft(p), dx = o.dx ?? 1, dy = o.dy ?? 0; c.save(); c.translate(-dx * W * .45 * q, -dy * H * .3 * q); A(); c.restore(); const m = 1 - q, s = lerp(.72, 1, q); c.save(); c.translate(W / 2 + dx * W * 1.02 * m, H / 2 + dy * H * m); c.scale(s, s); c.translate(-W / 2, -H / 2); c.shadowColor = rgba(P.T.ink, .5); c.shadowBlur = 60; rr(c, 0, 0, W, H, 110 * m + 1); c.fillStyle = P.T.ink; c.fill(); c.shadowBlur = 0; c.clip(); N(); c.restore(); } },
  bloom: { d: 14, f(c, A, N, p, o, P) { A(); const x = o.x ?? W / 2, y = o.y ?? H * .3, e = p ** 2.1, R = 95 + D * 1.75 * e; c.save(); c.translate(x, y); for (const [r, col] of [[1, P.T.accent], [.62, P.T.ink]]) { c.fillStyle = col; B.petals(c, R * r, 10, .13, p * .8); c.fill(); } c.beginPath(); c.arc(0, 0, R * .36, 0, 7); c.strokeStyle = P.T.white; c.lineWidth = 6; c.stroke(); c.clip(); c.translate(-x, -y); N(); c.restore(); } },
  shrink: { d: 16, f(c, A, N, p, o, P) { N(); const q = B.io(p), x = o.x ?? W / 2, y = o.y ?? o.ny ?? H * .335, w = lerp(W, 26, q), h = lerp(H, 26, q), cx = lerp(W / 2, x, q), cy = lerp(H / 2, y, q), s = Math.max(w / W, .01); if (p >= .999) return; c.save(); rr(c, cx - w / 2, cy - h / 2, w, h, lerp(0, W * .5, clamp(q * 1.6))); c.clip(); c.fillStyle = P.T.accent; c.fillRect(0, 0, W, H); c.globalAlpha *= clamp((.95 - q) * 6); c.translate(cx, cy); c.scale(s, s); c.translate(-W / 2, -H / 2); A(); c.restore(); } },
  diamond: { d: 13, f(c, A, N, p, o, P) { A(); const e = p ** 2, a = lerp(PI / 4, -.25, p), s = 60 + D * 1.25 * e; c.save(); c.translate(W / 2, H * (W > H ? .5 : .4)); c.rotate(a); c.beginPath(); c.rect(-s / 2, -s / 2, s, s); c.strokeStyle = P.T.accent; c.lineWidth = 12; c.stroke(); c.clip(); c.rotate(-a); c.translate(-W / 2, -H * (W > H ? .5 : .4)); N(); c.restore(); } },
  wipe: { d: 10, f(c, A, N, p, o) { const x = B.soft(p) * (W + 160) - 80; A(); const l = B.layer(); l.clearRect(0, 0, W, H); B.into(l, N); l.globalCompositeOperation = 'destination-in'; const g = l.createLinearGradient(x - 70, 0, x + 70, 0); g.addColorStop(0, '#000'); g.addColorStop(1, 'transparent'); l.fillStyle = g; l.fillRect(0, 0, W, H); l.globalCompositeOperation = 'source-over'; if (o.rtl) { c.save(); c.translate(W, 0); c.scale(-1, 1); c.drawImage(l.canvas, 0, 0); c.restore(); } else c.drawImage(l.canvas, 0, 0); } },
  /* دخول من فتحة: المشهد القديم يكبر على الفتحة (o = {x,y,w,h,r}) والجديد جواها */
  portal: { d: 20, f(c, A, N, p, o, P) { const e = B.io(p), x = o.x ?? W / 2, y = o.y ?? H * .33, w = o.w ?? 260, h = o.h ?? 440, z = Math.pow(9, e), open = B.soft(clamp(p / .4)), cx = lerp(x, W / 2, e), cy = lerp(y, H / 2, e); c.save(); c.translate(cx, cy); c.scale(z, z); c.translate(-x, -y); A(); c.restore(); c.save(); rr(c, cx - w * z / 2 + w * z * (1 - open), cy - h * z / 2, w * z * open, h * z, (o.r ?? w / 2) * z); c.clip(); const s = lerp(.35, 1, e); c.translate(cx, cy); c.scale(s, s); c.translate(-W / 2, -H / 2); c.fillStyle = P.bg === 'cream' ? P.T.cream : P.T.dark; c.fillRect(-W * 2, -H * 2, W * 5, H * 5); N(); c.restore(); } },
};
B.glow = (c, x, y, r, a = 1, col = B.theme.accentOnDark) => { const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, rgba(col, .75 * a)); g.addColorStop(.35, rgba(col, .25 * a)); g.addColorStop(1, rgba(col, 0)); c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); };
/* النقطة الحمراء = الخيط اللي يربط المشاهد */
B.dot = (c, x, y, r, glow = 0) => { if (glow) B.glow(c, x, y, r * 7, glow); const g = c.createRadialGradient(x - r * .35, y - r * .4, r * .05, x, y, r), T = B.theme; g.addColorStop(0, mix(T.accentOnDark, '#ffffff', .35)); g.addColorStop(.35, T.accentOnDark); g.addColorStop(1, mix(T.accent, '#000000', .35)); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); };

/* ---------- المشهد ---------- */
let main, tmp; B.layer = () => tmp ||= mk(W, H).getContext('2d'); B.into = (ctx, fn) => { const o = cur; cur = ctx; ctx.save(); fn(); ctx.restore(); cur = o; }; let cur;
function drawScene(S, t) {
  const c = cur, P = S.P; c.save(); if (S.photo) B.photo(c, S, t, P); else drawBg(c, S.bg, t);
  const gone = S.last && !S.outro ? 0 : B.lin(t, S.dur - 4, 6), hold = 1 + .00045 * t;
  const V = [].concat(S.vector || []);
  for (const v of V) { const o = typeof v === 'function' ? { draw: v } : v, fn = o.draw || B.vectors[o.type]; if (!fn) throw Error('فيكتور غير موجود: ' + o.type); const vt = t - (o.at ?? S.vat);
    if (vt < 0) continue; const e = o.enter ?? 'pop', z = e === 'pop' ? lerp(.3, 1, B.pop(vt)) : e === 'zoomout' ? lerp(2.5, 1, spring(vt, .36)) : 1;
    c.save(); c.translate(o.x ?? S.vx, o.y ?? S.vy); const k = (o.scale ?? 1) * z * hold; c.scale(k, k); if (e === 'pop') c.globalAlpha *= clamp(vt / 3); if (o.exit !== 'stay') c.globalAlpha *= 1 - clamp(gone * 1.2); fn(c, vt + (S.i === 0 && o.type === 'orbitDot' ? 24 : 0), o, P, S); c.restore(); }
  c.save(); if (gone) { c.globalAlpha *= 1 - gone; c.translate(0, -16 * gone); } c.translate(W / 2, H / 2); c.scale(hold, hold); c.translate(-W / 2, -H / 2);
  for (const L of S.L) { const col = L.c ? P[L.c] || L.c : L.accent ? P.accent : P.ink; if (L.echo) { for (const i of [-2, -1, 1, 2]) { c.save(); c.globalAlpha *= .13; L.draw(c, L.x ?? S.tx, L.y + i * L.s * 1.5, t - L.at - 6 - 2 * Math.abs(i), P.ink); c.restore(); } } L.draw(c, L.x ?? S.tx, L.y, t - L.at, col); }
  c.restore(); c.restore();
}
B.load = async P => {
  Object.assign(B.theme, P.theme || {}); B.P = P; const imgs = B.img = {};
  await Promise.all(['700 80px BMain', '700 80px BMainF', '500 80px BMain', '500 80px BMainF', '900 80px BDisp', '900 80px BDispF'].map(f => document.fonts.load(f, 'أبجد Az09').catch(() => 0)));
  await Promise.all(Object.entries(P.images || {}).map(async ([k, u]) => { const i = new Image(); i.src = u; await i.decode(); imgs[k] = i; }));
  B.scenes0 = []; let at = 0; const Sx = B.scenes = P.scenes.map((s, i) => {
    const S = { bg: 'dark', dur: 78, ...s }; S.i = i; S.start = at; at += S.dur; S.last = i === P.scenes.length - 1; S.P = palette(S.photo ? 'dark' : S.bg);
    const T = typeof S.in === 'string' ? { type: S.in } : S.in || { type: i ? 'fade' : 'cut' }; S.T = T; if (!B.trans[T.type]) throw Error('نقلة غير موجودة: ' + T.type); S.td = i ? T.d ?? B.trans[T.type].d : 0;
    const d0 = i ? Math.round(S.td * .55) : 3; const ring = [].concat(S.vector || []).some(v => v.type === 'ring'); S.vat = S.vat ?? (!i ? 0 : T.type === 'shrink' ? S.td - 3 : T.type === 'portal' ? 0 : Math.round(d0 * .5)); const wide = W > H, side = wide && S.vector && !ring; S.vy = S.vy ?? H * (wide ? .5 : ring ? .47 : .335); S.vx = S.vx ?? W * (side ? .255 : .5); S.tx = S.tx ?? W * (side ? .72 : .5); if (ring) S.ty ??= H * .46, S.w ??= 440; T.ny = S.vy; if (wide) { const o = T.type === 'portal' ? B.scenes0[i - 1] : S; if (/iris|bloom|shrink|portal|aperture/.test(T.type)) T.x ??= o.vx, T.y ??= o.vy; } B.scenes0[i] = S;
    if (T.type === 'portal') [].concat(P.scenes[i - 1].vector || []).forEach(v => v.exit ??= 'stay');
    const ls = (S.lines || []).map(l => typeof l === 'string' ? { t: l } : l), w = S.w ?? (wide ? 720 : 660); let y = S.ty ?? (S.vector ? (ls.length > 2 ? H * .56 : H * .64) : S.photo ? H * .56 : H * .46), tt = d0 + (S.vector ? 4 : 1);
    S.L = ls.map((l, j) => { const small = l.small, L = new Line({ w: small ? 820 : w, s: small ? 46 : l.f === 'display' ? 190 : 122, f: small ? 'body' : 'main', k: small ? false : undefined, ...l }); if (l.y == null) { if (j) y += L.s * (small ? 1.7 : L.f === 'display' ? 1.02 : 1.28); L.y = y; } L.at = l.at ?? tt; tt = L.at + L.rev * .85; return L; });
    if (wide && S.ty == null && !ls.some(l => l.y != null) && S.L.length) { const d = H / 2 - (S.L[0].y + S.L.at(-1).y) / 2 + S.L[0].s * .3; S.L.forEach(L => L.y += d); } // توسيط رأسي في العرض
    if (i) B.events.push({ f: S.start, k: 'whoosh' }); S.L.forEach(L => { B.events.push({ f: S.start + L.at, k: 'tick', n: L.n, d: L.rev }); if (L.K) B.events.push({ f: S.start + L.at + L.rev + 2, k: 'stretch' }); }); (S.sfx || []).forEach(e => B.events.push({ ...e, f: S.start + e.f }));
    return S; });
  B.frames = at; main = document.querySelector('canvas'); main.width = W; main.height = H; B.acc = main.getContext('2d'); B.sub = mk(W, H).getContext('2d'); return { frames: at, events: B.events };
};
function draw(c, f) {
  c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = 1; c.clearRect(0, 0, W, H); cur = c; const i = Math.max(0, B.scenes.findLastIndex(s => f >= s.start)), S = B.scenes[i], t = f - S.start;
  if (i && t < S.td) { const A = B.scenes[i - 1], P = S.P; c.save(); B.trans[S.T.type].f(c, () => drawScene(A, f - A.start), () => drawScene(S, t), t / S.td, S.T, P); c.restore(); } else drawScene(S, t);
}
/* موشن بلر حقيقي: 8 عينات في نص فريم (شتر 180°) — بس وقت الحركة السريعة باش يكون الرندر سريع */
B.render = (f, mb = true) => { const S = B.scenes.findLast(s => f >= s.start) || B.scenes[0], n = mb && (f - S.start < Math.max(20, S.td + 2) || S.blur) ? 8 : 1; for (let k = 0; k < n; k++) { draw(B.sub, Math.max(S.start, f + (n > 1 ? (k - 3.5) * .0625 : 0))); B.acc.globalAlpha = 1 / (k + 1); B.acc.drawImage(B.sub.canvas, 0, 0); } B.acc.globalAlpha = 1; };
B.jpg = f => { B.render(f); return main.toDataURL('image/jpeg', .95).split(',')[1]; };
})();
