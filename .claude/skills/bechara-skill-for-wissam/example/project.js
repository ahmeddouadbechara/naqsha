/* مثال كامل: تعريف بشخص. البيانات كلها مؤقتة — بدّلها ببيانات حقيقية من المستخدم. */
window.PROJECT = {
  images: { person: 'person.png' },
  // theme: { accent: '#0B5BFF', accentOnDark: '#3F86FF', glow: '#04153F', dark: '#070A12' },
  scenes: [
    { bg: 'cream', dur: 74, vector: { type: 'orbitDot', enter: 'zoomout' }, lines: ['ورا كل اسـم', { t: 'حكـاية', accent: 1, f: 'display' }] },
    { bg: 'dark', dur: 84, in: 'bar', vector: { type: 'pen', enter: 'none' }, lines: ['تبدا بفكـرة', { t: 'وتكبر بالشـغل', accent: 1 }] },
    { bg: 'cream', dur: 84, in: { type: 'panel', dx: 1 }, vector: { type: 'timeline', enter: 'none', items: [{ y: '2019', t: 'البداية' }, { y: '2022', t: 'أول فريق' }, { y: '2024', t: 'شركة' }, { y: '2027', t: 'اليوم' }] }, lines: ['سنـة بعد سنة', { t: 'خطـوة بخطوة', accent: 1 }] },
    { photo: { img: 'person', cut: true, h: 1240, bottom: 1330 }, dur: 100, in: 'bloom', ty: 1090, w: 700, vector: { type: 'frame', enter: 'none', y: 1240, h: 240 }, lines: ['أنـا', { t: 'الاسـم هنا', s: 128 }, { t: 'المسمّى الوظيفي', small: 1, s: 58, y: 1440 }] },
    { bg: 'dark', dur: 78, in: { type: 'slash', dir: -1 }, vector: { type: 'counter', value: 120, suffix: '+', label: 'مشروع', pct: .86 }, lines: ['أرقـام تحكي', { t: 'قبل الكـلام', accent: 1 }] },
    { bg: 'cream', dur: 88, in: { type: 'slash', dir: 1 }, vector: { type: 'checklist', items: ['هوية بصرية', 'تصاميم إعلانية', 'موشن جرافيك'], from: 20 }, lines: ['شنو نقـدّم؟', { t: 'كل اللي تحتـاجه', accent: 1 }], sfx: [{ f: 26, k: 'click' }, { f: 40, k: 'click' }, { f: 54, k: 'click' }] },
    { bg: 'accent', dur: 74, in: 'wipe', lines: [{ t: 'ومن الشغـل', s: 84, c: '#100A0A', w: 420, y: 790 }, { t: 'حضـوراً', f: 'display', s: 230, w: 740, y: 1010, echo: true }] },
    { photo: { img: 'person', cut: true, h: 1160, bottom: 1240 }, dur: 120, in: { type: 'shrink', y: 700 }, ty: 1130, w: 700, vector: { type: 'contact', enter: 'none', y: 1520, at: 34, phones: ['+218 00 000 0000', '+218 00 000 0001'] }, lines: [{ t: 'الاسـم هنا', f: 'display' }, { t: 'تواصـل معي', accent: 1, s: 92, w: 480 }] },
  ],
};
