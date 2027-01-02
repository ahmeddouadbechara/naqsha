#!/usr/bin/env python3
"""مسودة edit.json على البيت. بعدها عدلها بعينك.
python3 plan.py scan/clips.json edit.json --style beat|event [--order 3,1,5:2.4,...] [--len 30] [--music 0] [--logo logo.png] [--size 1080x1920]
order: رقم الكليب، و ":ثانية" لبداية اللقطة (بدونها best_in)"""
import sys, json, argparse
for _s in (sys.stdout, sys.stderr): _s.reconfigure(encoding="utf-8", errors="replace")     # ويندوز
a = argparse.ArgumentParser(); a.add_argument("clips"); a.add_argument("out"); a.add_argument("--style", default="event", choices=["beat", "event"]); a.add_argument("--order"); a.add_argument("--len", type=float, default=30)
a.add_argument("--music", type=int, default=0); a.add_argument("--start", type=float, default=0); a.add_argument("--drop", type=float, help="وقت الدروب في الأغنية (بالثواني)"); a.add_argument("--logo"); a.add_argument("--size", default="1080x1920"); a = a.parse_args()
J = json.load(open(a.clips, encoding="utf-8")); C = {c["id"]: c for c in J["clips"] if "error" not in c}; M = J["music"][a.music] if J["music"] else None; FPS = 30
order = [(int(x.split(":")[0]), float(x.split(":")[1]) if ":" in x else None) for x in a.order.split(",")] if a.order else [(i, None) for i in C]
B = [b-a.start for b in M["beats"] if b-a.start > .2] if M else []
if not B: B = [.65*i for i in range(1, 400)]; print("تنبيه: ما فيه موسيقى/بيت، استخدمت 92 BPM")
per = (B[-1]-B[0])/max(1, len(B)-1); n = 1
while B[-1] < a.len+5: B.append(B[-1]+per)
# نسب المرجع: 1=لقطة بيت واحد (المرجع الثاني)، والإيفنت وسيطه ~1 ث: خليط 1 و 2 بيت
LENS = [1, 1, 1, 1, 2, 1, 1, 1] if a.style == "beat" else [1, 1, 2, 1, 2, 2, 1, 2, 2, 1]
if per < .5: LENS = [2*x for x in LENS]                      # موسيقى سريعة: بيتين لكل لقطة
TR = ["cut"] if a.style == "beat" else ["flash", "cut", "leak", "flash", "cut", "whip", "flash", "cut", "flash", "leak"]
drop = (M["drop"] if a.drop is None else a.drop)-a.start if M else None; S = []; t = 0; bi = -1; used = {}
while t/FPS < a.len:
    cid, at = order[len(S) % len(order)]; c = C[cid]; L = LENS[len(S) % len(LENS)]; bi += L; end = round(B[bi]*FPS+.3); n = end-t
    if n < 6: continue
    s = dict(src=c["file"], frames=n, transition=TR[(len(S)-1) % len(TR)] if S else "cut"); need = n/FPS*1.6
    i0 = at if at is not None else c["best_in"]+used.get(cid, 0); i0 = max(0, min(i0, c["dur"]-need-.3)); s["in"] = round(i0, 2); used[cid] = used.get(cid, 0)+need
    if a.style == "beat": s.update(speed="pulse", fast=5.0 if c["fps"] >= 50 else 4.0)
    elif c["motion"] > 1.2: s["speed"] = "ramp_both" if n > 20 else "ramp_in"      # الرامب للكاميرا المتحركة بس
    else: s.update(speed=.5 if c["fps"] >= 50 else 1.0, zoom=[1, 1.05])
    nb = L//2 if per < .5 else L                                # موسيقى سريعة: رامب واحد على كل بيتين
    if a.style == "beat" and nb > 1: s["beats"] = nb
    if drop and a.style == "event" and abs(t/FPS-drop) < per*.6 and S: s["transition"] = "strobe"
    S.append(s); t = end
E = dict(size=[int(x) for x in a.size.split("x")], fps=FPS, motion_blur=.6, grade=dict(strength=.8, vignette=.35), shots=S)
if M:
    E["music"] = dict(file=M["file"], start=a.start, fade_out=1.2)      # كل اللعب في موسيقى المستخدم، بدون ووش ولا بوم
    if drop and drop < a.len and (a.drop is not None or (a.style == "event" and drop > 4)): E["music"]["lowpass"] = [{"from": 0, "to": round(min(B, key=lambda x: abs(x-drop)), 3), "hz": 900, "sweep": round(per*2, 2)}]
if a.style == "event": S[0]["speed"] = "ramp_both"; S[-1]["speed"] = "ramp_out"     # بداية ونهاية قوية
if a.logo: E["logo"] = dict(file=a.logo)
else: print("تنبيه: ما فيه لوقو. النهاية لازم لوقو المكان، اطلبه أو اختم بلقطة اللافتة")
json.dump(E, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(f"{len(S)} لقطة، {t/FPS:.1f} ث، بيت كل {per*FPS:.1f} فريم")
