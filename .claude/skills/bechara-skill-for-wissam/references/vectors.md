# الفيكتورز

كلها ترسم حول (0,0) في مساحة ±300. خيارات عامة: `x,y,scale,at,enter,exit:'stay'`.

| النوع | الخيارات | ملاحظة |
|---|---|---|
| `orbitDot` | `R` | افتتاح/لوب، مع `enter:'zoomout'` |
| `flower` | | نقطة تتفتح، تسبق نقلة `bloom` |
| `eye` | | تنفتح من خط ثم تتلفت |
| `door` | `open` فريم الفتح، `click` فريم ضغطة الماوس | بعدها نقلة `portal` |
| `book` | | صفحة تتقلب كل 46 فريم |
| `atom`,`chip` | `label` (حتى 5 حروف) أو `icon` أو `img` | |
| `bars` | `values`,`labels`,`hot` رقم العمود الأحمر | من اليسار لليمين |
| `counter` | `value,prefix,suffix,label,pct` | `pct` = نسبة الحلقة |
| `checklist` | `items,from,every` | الصح الأول عند `from` |
| `card` | `title,icon,rows,button,click` | |
| `iconCards` | `items:[{icon,label}]` | 2–4 |
| `search` | `q,found` | سؤال ثم صح عند `found` |
| `pen` | `points:[[x,y]..]` مغلق، `d` | يرسم أي شكل مضلّع، شعار مبسط مثلاً |
| `graph` | | منحنى موشن |
| `timeline` | `items:[{y,t}]` 2–5 | من اليمين لليسار |
| `plane` | | |
| `carousel` | `images:[مفاتيح],hold,w,h` | `dur` ≥ العدد × hold |
| `ring` | `images,n` | النص يتحط في النص لوحده |
| `section` | `n:'01',d` | ضعه `x:540,y:960,enter:'none'` مع فيكتور ثاني |
| `frame` | `w,h` | إطار حول الاسم، `enter:'none'` وy = مركز سطر الاسم |
| `contact` | `phones,handle,icon` | `enter:'none'` |

الأيقونات: `cap store bag phone star pin camera code bolt heart user trophy calendar brush check`

## ابتكار فيكتور جديد
اكتبه دالة في `project.js`:
```js
const {rgba,mix,rr,dot,glow,pop,io,lin,trace,star,glass,theme:T} = B; // B متوفر قبل project.js
const pulse = (c, t, o, P) => {            // سماعة/نبض لطبيب
  c.lineWidth = 6; c.strokeStyle = P.accent;
  const e = trace(c, [[-290,0],[-90,0],[-50,-120],[0,130],[45,-60],[80,0],[290,0]], io(lin(t % 60, 4, 34)));
  c.stroke(); dot(c, e.x, e.y, 20, 1);     // النقطة الحمراء تقود الخط
};
```
القاعدة اللي تخليه من نفس العائلة:
1. **3 طبقات:** خطوط رفيعة شفافة (بناء هندسي) + كتلة صلبة واحدة بتدرّج خفيف + نقطة حمراء متوهجة.
2. **الألوان من `P` بس**، باش يخدم على الغامق والكريمي ومع أي ثيم.
3. **ثلاث لحظات:** دخول بـ `pop` (0–12)، فعل رئيسي بـ `io` (15–45)، وحركة صغيرة لا تنتهي بـ `sin`.
4. **دالة في t فقط**: بدون `Math.random` أو حالة محفوظة، لأن الرندر متوازي والبلر يعيد رسم أجزاء الفريم. استخدم `B.rnd(i)`.
5. على الكريمي: حد أسود 3px وظل صلب خفيف (إحساس ورق). على الغامق: `glass` وحد فاتح شفاف.
