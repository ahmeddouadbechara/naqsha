# project.json
المسارات نسبة لمكان الملف. الإحداثيات على 1080×1920 (نفس شبكة grid.png). الأوقات بالثواني.

**عام:** `brand{accent,accent2,white,white_low,glow}` · `voice` (صوت منفصل؛ وقتها كل الأوقات على زمن الفيديو النهائي) · `music`,`music_gain`(.22) · `music_db` (مستوى ثابت نسبة للكلام، ‎-7 زي المرجع؛ بدونه يستعمل music_gain) · `music_in` · `grade{bg,vignette,contrast}` · `sfx`(1، صفر = بلا مؤثرات) · `fonts{en,ar}` · `fps`(30) · `glow`(1) · `motion_blur`(.5) · `lead`(.10) · `stagger`(.028) · `letter_dur`(.27) · `burn_person`(.30 كم تبان الشخصية قدام الحرقة)

**shots[]:** `prep` · `in`,`out` · `clock` (`src` = الأوقات من زمن الفوتج/words.json، الافتراضي؛ `out` = زمن الفيديو النهائي) · `burn`(true حرقة عند بداية اللقطة) · `drift`(.018 زووم زاحف/ث) · `camera[]` · `items[]`
- **camera[]:** الأولى وضع البداية. البقية `t` (قمة الحركة) · `x,y` (النقطة اللي في نص الشاشة) · `zoom` · `roll` · `yaw` · `pitch` · `dur`(1.0) · `ease`([.65,.75]). الناقص ياخذ من اللي قبله. لو خرجت من حدود الفوتج يزيد زووم ناعم لوحده.
- **items[]** مشترك: `x,y,rot,yaw` · `z`(90 قدام؛ سالب ورا) · `behind`(true ورا الشخصية) · `defocus`(وقت التغبيش) · `defocus_px`(7) · `hide`(وقت الإخفاء) · `at`(اللحظة اللي x,y مقاسين عليها في الفوتج، الافتراضي أول كلمة)
  - **text** (الافتراضي): `size` · `arc` (نصف القطر؛ موجب = الأطراف لفوق، سالب = لتحت) · `lead` · `from` · `lines[{text,t,style,from,size,dx,lead,word_t[],stagger}]`. `style`: white / accent / outline (الافتراضي يتبدل أبيض ثم ملون). `from`: down / up / right / left / pop. `word_t` توقيت لكل كلمة في السطر.
  - **icon**: `t,size,image` (بدون image = أيقونة حفظ)
  - **card**: `t,w,h,logo,text,tint,size` كارت زجاجي للشعار. لو الشعار فيه الاسم، خلّي `text` فاضي.
