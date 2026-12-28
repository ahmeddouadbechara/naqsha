#!/bin/bash
# يجهّز الأدوات والنماذج. آمن لو تعاود تشغيله.
set -e
C=${WFB_CACHE:-$HOME/.cache/work-for-bechara}; mkdir -p "$C"
python3 -c "import cv2,skia,uharfbuzz,onnxruntime,scipy,soundfile" 2>/dev/null || {
  pip install -q opencv-python-headless numpy scipy pillow skia-python uharfbuzz fonttools onnxruntime soundfile
  python3 -c "import skia" 2>/dev/null || { apt-get update -q >/dev/null; apt-get install -y -q libegl1 libgl1 >/dev/null; }
}
[ -f "$C/rvm.onnx" ] || { curl -sfL -o "$C/rvm.tmp" https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx; mv "$C/rvm.tmp" "$C/rvm.onnx"; }
N=sherpa-onnx-omnilingual-asr-1600-languages-300M-ctc-int8-2025-11-12
[ -f "$C/$N/tokens.txt" ] && [ -f "$C/$N/model.int8.onnx" ] || curl -sfL https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$N.tar.bz2 | tar xj -C "$C"
python3 -c "import cv2,skia,uharfbuzz,onnxruntime,scipy,soundfile"; echo "جاهز: $C"
