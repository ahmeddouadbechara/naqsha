#!/usr/bin/env python3
"""قصّ الشخص من الخلفية: cutout.py in.jpg out.png  — موديل ISNet (Apache-2.0) ينزل مرة وحدة (~179MB) في ~/.cache/bechara.
يحتاج: pip install onnxruntime opencv-python-headless numpy"""
import os, sys, urllib.request
import cv2, numpy as np, onnxruntime as ort
M = os.path.expanduser("~/.cache/bechara/isnet.onnx")
if not os.path.exists(M):
    os.makedirs(os.path.dirname(M), exist_ok=True); urllib.request.urlretrieve("https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx", M + ".part"); os.rename(M + ".part", M)
im = cv2.imread(sys.argv[1], cv2.IMREAD_COLOR); h, w = im.shape[:2]
x = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), (1024, 1024)).astype(np.float32) / 255 - .5
s = ort.InferenceSession(M, providers=["CPUExecutionProvider"]); a = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0].squeeze()
a = cv2.resize((a - a.min()) / (np.ptp(a) + 1e-6), (w, h), interpolation=cv2.INTER_CUBIC).clip(0, 1); a = np.clip((a - .12) / .6, 0, 1)
# تنظيف لون الحافة: نسحب لون الداخل للشعر والأطراف باش ما يبانش الخلفية القديمة
core = (a > .92).astype(np.float32); k = max(9, w // 60) | 1; den = cv2.GaussianBlur(core, (k, k), 0)[..., None]; fg = cv2.GaussianBlur(im * core[..., None], (k, k), 0) / np.maximum(den, 1e-3)
edge = ((a < .92) & (den[..., 0] > .02))[..., None]; rgb = np.where(edge, im * a[..., None] + fg * (1 - a[..., None]), im)
ys, xs = np.where(a > .1); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
cv2.imwrite(sys.argv[2], np.dstack([rgb, a * 255]).clip(0, 255).astype(np.uint8)[y0:y1, x0:x1])
print(sys.argv[2], f"{x1-x0}x{y1-y0}", "الشخص مقطوع من تحت (عادي، نخفيه بالتدرّج)" if y1 >= h - 2 else "الشخص كامل")
