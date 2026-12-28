#!/usr/bin/env python3
"""render.py project.json out.mp4 [--from s --to s] [--scale .5] [--still t1,t2,.. sheet.png]"""
import sys,os,json,math,glob,re,argparse,subprocess
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from collections import deque
import numpy as np,cv2,skia,uharfbuzz as hb
HERE=os.path.dirname(os.path.abspath(__file__));FD=HERE+'/../fonts/'
W,H=1080,1920;FOC=2400.
LIN=skia.SamplingOptions(skia.FilterMode.kLinear,skia.MipmapMode.kLinear)
def bez(o,i,p):   # منحنى AE: out/in influence
    if p<=0:return 0.
    if p>=1:return 1.
    lo,hi=0.,1.
    for _ in range(24):
        a=(lo+hi)/2;x=3*(1-a)**2*a*o+3*(1-a)*a*a*(1-i)+a**3
        if x<p:lo=a
        else:hi=a
    return 3*(1-a)*a*a+a**3
def outq(p):p=min(1,max(0,p));return 1-(1-p)**3.2
def back(p):p=min(1,max(0,p));c=1.9;return 1+(c+1)*(p-1)**3+c*(p-1)**2
def col(h,a=1.):h=h.lstrip('#');return skia.Color(int(h[:2],16),int(h[2:4],16),int(h[4:6],16),int(a*255))
AR=re.compile('[\u0600-\u06ff\u0750-\u077f\ufb50-\ufefc]')

# ---------- الخط ----------
@lru_cache(None)
def font(path):
    f=hb.Font(hb.Face(hb.Blob.from_file_path(path)));u=f.face.upem
    tf=skia.Typeface.MakeFromFile(path);return f,u,skia.Font(tf,1000)
def shape(txt,size,fonts,track):
    """يرجّع [(path, order, word, cx)] بخط أساس y=0 ومتمركز على x"""
    rtl=bool(AR.search(txt));words=txt.split();out=[];x=0.;order=0;R=[]
    for wi,w in enumerate(words):
        runs=[m.group() for m in re.finditer('[\u0600-\u06ff\u0750-\u077f\ufb50-\ufefc]+|[^\u0600-\u06ff\u0750-\u077f\ufb50-\ufefc]+',w)];g=[]
        for r in runs:
            ar=bool(AR.search(r));f,u,sf=font(fonts['ar' if ar else 'en']);b=hb.Buffer();b.add_str(r);b.guess_segment_properties();hb.shape(f,b,{'kern':True})
            k=size/u;L=[];px=0;tr=0 if ar else track*size
            for inf,pos in zip(b.glyph_infos,b.glyph_positions):
                L.append((sf,inf.codepoint,px+pos.x_offset*k,-pos.y_offset*k,inf.cluster));px+=pos.x_advance*k+tr
            g.append((L,px-tr,ar))
        if rtl:g=g[::-1]
        wx=0;gl=[]
        for L,adv,ar in g:gl+=[(sf,c,wx+a,y,(cl)) for sf,c,a,y,cl in L];wx+=adv+(0 if rtl else track*size)
        R.append((wi,gl,wx,rtl))
    sp=size*(.30 if rtl else .19)
    for wi,gl,wx,_ in (R[::-1] if rtl else R):out.append((wi,gl,x));x+=wx+sp
    tot=x-sp;G=[]
    for wi,gl,x0 in sorted(out):
        for sf,c,a,y,cl in (sorted(gl,key=lambda q:-q[2]) if rtl else gl):
            p=sf.getPath(c);p=p if p is not None else skia.Path()
            if p.isEmpty():continue
            m=skia.Matrix.Scale(size/1000,size/1000);m.postTranslate(x0+a-tot/2,y);q=skia.Path(p);q.transform(m);G.append((q,order,wi));order+=1
    return G,tot
def bend(p,R):
    """يحني الحروف نفسها على القوس (مش تدوير حرف حرف) عشان وصلات العربي ما تنفصلش"""
    o=[];q=skia.Path();q.setFillType(p.getFillType())
    pm=skia.PathMeasure(p,False)
    while True:
        L=pm.getLength()
        if L>0:
            n=max(6,int(L/2.5));pts=[]
            for i in range(n):
                P,_=pm.getPosTan(L*i/n);x,y=P.x(),P.y();th=x/R;pts.append(skia.Point((R+y)*math.sin(th),-R+(R+y)*math.cos(th)))
            q.addPoly(pts,True)
        if not pm.nextContour():break
    return q

BOOK=lambda s:skia.Path().addPoly([skia.Point(*p) for p in((-.36*s,-.5*s),(.36*s,-.5*s),(.36*s,.5*s),(0,.24*s),(-.36*s,.5*s))],True)

# ---------- مجموعة نص ----------
class Line:
    def __init__(s,pr,g,ln,i,y,R):
        s.size=ln.get('size',g.get('size',130));s.style=ln.get('style','white' if i%2==0 else 'accent');s.dir=ln.get('from',g.get('from','down'));s.y=y
        G,s.w=shape(ln['text'],s.size,pr['_fonts'],pr['tracking']);s.dx=ln.get('dx',0)
        if R:G=[(bend(p,R),o,w) for p,o,w in G]
        s.G=[];wt=ln.get('word_t');s.t=ln['t'];st=ln.get('stagger',pr['stagger'])
        cnt={}
        for p,o,w in G:
            if wt:k=cnt.get(w,0);cnt[w]=k+1;t=wt[min(w,len(wt)-1)]+k*st
            else:t=s.t+o*st
            b=p.getBounds();s.G.append((p,t-pr['lead'],b.centerX(),b.centerY()))
        B=skia.Rect.MakeEmpty()
        for p,*_ in s.G:B.join(p.getBounds())
        q=s.size*1.15;s.box=skia.Rect.MakeLTRB(B.left()-q,B.top()-q,B.right()+q,B.bottom()+q);s.t1=max(x[1] for x in s.G)+pr['letter_dur'] if s.G else 0
        s.pr=pr;s.cache={}
    def image(s,t,res,blur):
        done=t>=s.t1;key=(done,round(blur,1),res)
        if done and key in s.cache:return s.cache[key]
        w,h=int(s.box.width()*res)+1,int(s.box.height()*res)+1;pr=s.pr;z=s.size
        A=skia.Surface(w,h);c=A.getCanvas();c.scale(res,res);c.translate(-s.box.left(),-s.box.top())
        ac,a2=pr['brand']['accent'],pr['brand']['accent2']
        tops=[p.getBounds().top() for p,*_ in s.G];bot=[p.getBounds().bottom() for p,*_ in s.G];y0,y1=min(tops),max(bot)
        cs={'white':(pr['brand']['white'],pr['brand']['white_low']),'accent':(ac,a2),'outline':(a2,a2)}[s.style]
        sh=skia.GradientShader.MakeLinear([skia.Point(0,y0),skia.Point(0,y1)],[col(cs[0]),col(cs[1])],[.5,1.])
        off={'down':(0,1),'up':(0,-1),'right':(1,.12),'left':(-1,.12),'pop':(0,0)}[s.dir]
        for p,t0,cx,cy in s.G:
            q=(t-t0)/pr['letter_dur']
            if q<=0:continue
            e=outq(q);r=1-e;al=min(1,q*2.4);k=back(q) if s.dir=='pop' else 1
            P=skia.Paint(AntiAlias=True,Shader=sh,Alphaf=al)
            fl=skia.ImageFilters.Blur(r*z*(.16 if off[0] else .05)+.01,r*z*(.05 if off[0] else .16)+.01) if r>.02 else None
            if fl:P.setImageFilter(fl)
            c.save();c.translate(off[0]*r*z*.95,off[1]*r*z*.95);
            if k!=1:c.translate(cx,cy);c.scale(k,k);c.rotate((1-min(k,1))*-40);c.translate(-cx,-cy)
            if s.style=='outline':
                O=skia.Paint(AntiAlias=True,Color4f=skia.Color4f(1,1,1,al),Style=skia.Paint.kStroke_Style,StrokeWidth=z*.075,StrokeJoin=skia.Paint.kRound_Join)
                if fl:O.setImageFilter(fl)
                c.drawPath(p,O)
            c.drawPath(p,P);c.restore()
        im=A.makeImageSnapshot();B=skia.Surface(w,h);c=B.getCanvas();u=z*res;F=skia.ImageFilters
        def sh_(dy,sg,cl):c.drawImage(im,0,0,LIN,skia.Paint(ImageFilter=F.DropShadowOnly(0,dy,sg,sg,cl)))
        sh_(u*.03,u*.07,col('#000000',.55))
        if s.style!='white':
            gc=pr['brand']['glow'];sh_(0,u*.26,col(gc,.50*pr['glow']));sh_(0,u*.09,col(gc,.62*pr['glow']))
        c.drawImage(im,0,0)
        im=B.makeImageSnapshot()
        if blur>.05:
            B=skia.Surface(w,h);B.getCanvas().drawImage(im,0,0,LIN,skia.Paint(ImageFilter=F.Blur(blur*res,blur*res)));im=B.makeImageSnapshot()
        if done:s.cache={k:v for k,v in list(s.cache.items())[-3:]};s.cache[key]=im
        return im

# ---------- الكاميرا ----------
KEYS=('x','y','zoom','roll','yaw','pitch');DEF=dict(x=W/2,y=H/2,zoom=1,roll=0,yaw=0,pitch=0)
def cam_at(ks,t,pr,sh):
    v=[ks[0][k] for k in KEYS]
    for a,b in zip(ks,ks[1:]):
        d=b['dur'];o,i=b['ease'];e=bez(o,i,(t-(b['t']-d*.48))/d)
        for j,k in enumerate(KEYS):v[j]+=(b[k]-a[k])*e
    v[2]=math.exp(v[2]);q=t-sh['t_in'];v[2]*=math.exp(sh['drift']*q);v[3]+=.35*math.sin(q*.9);v[0]+=5*math.sin(q*.7);v[1]+=5*math.sin(q*.55+1)
    return v
def M(v,z=0,x=0,y=0,rot=0,yaw=0):
    """homography: محلي(مستوى عند z) -> شاشة"""
    cx,cy,s,r,ya,pi=v;r,ya,pi=map(math.radians,(r,ya,pi))
    Rz=np.array([[math.cos(r),-math.sin(r),0],[math.sin(r),math.cos(r),0],[0,0,1]]);Ry=np.array([[math.cos(ya),0,math.sin(ya)],[0,1,0],[-math.sin(ya),0,math.cos(ya)]]);Rx=np.array([[1,0,0],[0,math.cos(pi),-math.sin(pi)],[0,math.sin(pi),math.cos(pi)]])
    R=Rx@Ry@Rz*s;a,b=math.radians(rot),math.radians(yaw)
    L=np.array([[math.cos(a)*math.cos(b),-math.sin(a),x-cx],[math.sin(a)*math.cos(b),math.cos(a),y-cy],[-math.sin(b),0,z]])
    Q=R@L;return np.array([FOC*Q[0]+W/2*(np.array([0,0,FOC])-Q[2]),FOC*Q[1]+H/2*(np.array([0,0,FOC])-Q[2]),np.array([0,0,FOC])-Q[2]])/FOC
def sk(m):return skia.Matrix.MakeAll(*m.flatten().tolist())
def covers(v,rc):
    p=np.linalg.inv(M(v))@np.array([[0,W,W,0],[0,0,H,H],[1,1,1,1.]]);p=p[:2]/p[2]
    return p[0].min()>=rc[0]-1 and p[1].min()>=rc[1]-1 and p[0].max()<=rc[2]+1 and p[1].max()<=rc[3]+1

# ---------- حرقة الفيلم ----------
STOPS=np.array([[0,0,0],[70,8,0],[190,40,6],[255,120,30],[255,205,60],[255,250,130],[255,255,215]],float)
def burn_img(k,seed,first):
    """k = رقم الفريم نسبة للقطع. ذروة عند القطع ثم تطلع لفوق وتختفي"""
    a={-4:.72,-3:.95,-2:.86,-1:.97,0:1,1:.94,2:.80,3:.66,4:.58,5:.52,6:.42,7:.30,8:.16}.get(k,0)
    if a<=0:return None
    r=np.random.default_rng(seed*100+(k+10)//2 if k<0 else seed*100+50+k);h,w=480,270
    y=np.linspace(0,1,h)[:,None];x=np.linspace(0,1,w)[None]
    n=cv2.resize(r.random((5,3)),(w,h),interpolation=cv2.INTER_CUBIC);n2=cv2.resize(r.random((40,24)),(w,h),interpolation=cv2.INTER_CUBIC)
    edge=(.80+.1*r.random()) if k<=1 else .80-(k-1)*.105   # الحافة السفلى تطلع لفوق
    wav=edge+.03*np.sin(x*7+r.random()*6)+.02*(n2-.5)
    f=np.clip((wav-y)/.035,0,1);body=(.62+.38*n)*a+.10*(.5-y)
    I=body*f+(1-f)*np.clip(.30-(y-wav)*1.3,0,1)*a*.8
    if r.random()<.6:I+=np.clip(1-np.abs(x-r.random()-.5*(y-.5))*3.2,0,1)*.2*a*f
    I=np.clip(I,0,1)*(len(STOPS)-1);i=np.minimum(I.astype(int),len(STOPS)-2);u=(I-i)[...,None];im=(STOPS[i]*(1-u)+STOPS[i+1]*u).astype(np.float32)
    im=cv2.resize(im,(W//2,H//2),interpolation=cv2.INTER_CUBIC);im=np.clip(im,0,255)
    for _ in range(r.integers(1,4)):      # خدوش وخيوط الفيلم
        p=np.array([[r.random()*W/2,r.random()*H/2*edge] for _ in range(4)]);t=np.linspace(0,1,40)[:,None];c=(1-t)**3*p[0]+3*(1-t)**2*t*p[1]+3*(1-t)*t*t*p[2]+t**3*p[3]
        o=im.copy();cv2.polylines(o,[c.astype(np.int32)],False,(120,30,5),2,cv2.LINE_AA);im=cv2.addWeighted(o,.7*a,im,1-.7*a,0)
    yy=int(edge*H/2);im[max(0,yy-3):yy+2]*=.35
    im=cv2.GaussianBlur(im,(0,0),1.1);return skia.Image.fromarray(cv2.cvtColor(im.astype(np.uint8),cv2.COLOR_RGB2BGRA),colorType=skia.kBGRA_8888_ColorType)

# ---------- المشروع ----------
class Project:
    def __init__(s,path):
        P=json.load(open(path,encoding='utf8'));s.P=P;s.dir=os.path.dirname(os.path.abspath(path));rel=lambda p:p if os.path.isabs(p) else os.path.join(s.dir,p);s.rel=rel
        b=dict(accent='#FFEF03',accent2='#F8BE14',white='#FFFFFF',white_low='#D2D2D2');b.update(P.get('brand',{}));b.setdefault('glow',b['accent']);P['brand']=b
        for k,v in dict(tracking=-.07,stagger=.028,letter_dur=.27,glow=1.,fps=30,motion_blur=.5,lead=.10,sfx=1.,burn_person=.30).items():P.setdefault(k,v)
        f=dict(en='Inter-Bold.ttf',ar='Alexandria-ExtraBold.ttf');f.update(P.get('fonts',{}));P['_fonts']={k:(FD+v if os.path.exists(FD+v) else rel(v)) for k,v in f.items()}
        s.fps=P['fps'];s.ev=[];o=0.;s.S=[];P['grade']={**dict(bg=0,vignette=0,contrast=0),**P.get('grade',{})}
        for i,sh in enumerate(P['shots']):
            pp=rel(sh['prep']);me=json.load(open(pp+'/meta.json'));sh['_p']=pp;sh['_m']=me;sh['_t']=np.load(pp+'/track.npy') if os.path.exists(pp+'/track.npy') and sh.get('track',True) else None;sh.setdefault('in',0);sh.setdefault('out',me['n']/me['fps']);sh['o']=o;sh['clock']=sh.get('clock','out' if P.get('voice') else 'src')
            sh['t_in']=sh['in'] if sh['clock']=='src' else o;D=sh['out']-sh['in'];sh['n0']=round(o*s.fps);o+=D;sh['n1']=round(o*s.fps);sh['t_out']=sh['t_in']+D
            k=max(W/me['w'],H/me['h']);w,h=me['w']*k,me['h']*k;sh['rc']=((W-w)/2,(H-h)/2,(W+w)/2,(H+h)/2);sh.setdefault('drift',.018)
            ks=[];c=dict(DEF)
            for j,q in enumerate(sh.get('camera',[{}])):
                c={**c,**q};c['t']=q.get('t',sh['t_in']);c['dur']=q.get('dur',1.);c['ease']=q.get('ease',(.65,.75));ks.append(dict(c))
            sh['ks']=ks
            for q in ks:q['zoom']=math.log(q['zoom'])
            out=lambda t:t-sh['t_in']+sh['o']
            for q in ks[1:]:s.ev.append(('whoosh',out(q['t']),.30*min(1.3,.75+.5*abs(q['zoom']-ks[ks.index(q)-1]['zoom']))))
            # حماية الأطراف: أقل زووم إضافي يغطي الشاشة، منعّم
            N=sh['n1']-sh['n0'];need=np.zeros(N)
            for a in range(N):
                v=cam_at(ks,sh['t_in']+a/s.fps,P,sh)
                if not covers(v,sh['rc']):
                    lo,hi=0.,1.2
                    for _ in range(12):
                        m=(lo+hi)/2;u=list(v);u[2]*=math.exp(m)
                        if covers(u,sh['rc']):hi=m
                        else:lo=m
                    need[a]=hi
            if need.max()>.25:print(f'⚠ لقطة {i}: الكاميرا خارجة من حدود الفوتج، تزاد زووم لين {math.exp(need.max()):.2f}x عند {sh["t_in"]+need.argmax()/s.fps:.2f}s')
            if N>2:
                from scipy.ndimage import maximum_filter1d,gaussian_filter1d
                need=gaussian_filter1d(maximum_filter1d(need,21,mode='nearest'),5,mode='nearest')
            sh['need']=need
            sh['items']=[s.item(g,sh,out) for g in sh.get('items',[])]
            burn=sh.get('burn',True)
            if burn:s.ev.append(('burn',sh['o'],.34))
        s.dur=o;s.N=s.S and 0 or round(o*s.fps)
    def item(s,g,sh,out):
        P=s.P;g.setdefault('z',90);g['type']=g.get('type','text');g.setdefault('rot',0);g.setdefault('yaw',0)
        if g['type']=='text':
            L=[];y=0;R=g.get('arc',0)
            for i,ln in enumerate(g['lines']):
                sz=ln.get('size',g.get('size',130))
                if i:y+=sz*ln.get('lead',g.get('lead',1.12 if AR.search(ln['text']+g['lines'][i-1]['text']) else .6))
                l=Line(P,g,ln,i,y,R+y if R else 0);L.append(l)
                s.ev.append(('pop',out(ln['t'])+.03,.16 if l.style=='white' else .26))
            g['L']=L;g['res']=min(2.,max(1.,math.exp(max(k['zoom'] for k in sh['ks']))*1.15))
        elif g['type']=='icon':
            s.ev.append(('ding',out(g['t']),.16));g['_im']=skia.Image.open(s.rel(g['image'])) if g.get('image') else None
        elif g['type']=='card':
            s.ev.append(('hit',out(g['t'])+.25,.30));g['_im']=skia.Image.open(s.rel(g['logo'])) if g.get('logo') else None
            if g.get('text'):g['L']=[Line({**P,'glow':0},g,dict(text=g['text'],t=g['t']+.18,style='white',size=g.get('size',g['h']*.42)),0,0,0)]
        return g
    def cam(s,sh,t):
        v=cam_at(sh['ks'],t,s.P,sh);a=(t-sh['t_in'])*s.fps;v[2]*=math.exp(np.interp(a,np.arange(len(sh['need'])),sh['need']));return v

Z=None
def load(path,sc):
    global Z,SC;Z=Project(path);SC=sc;cv2.setNumThreads(1)
def grade(im,pp,i):
    g=Z.P['grade']
    if not any(g.values()):return im
    h,w=im.shape[:2];f=im.astype(np.float32)/255;y,x=np.mgrid[-1:1:h*1j,-1:1:w*1j].astype(np.float32);k=1-g['vignette']*np.clip((x*x*.8+y*y*.6),0,1)
    if g['bg']:
        m=cv2.imread(f'{pp}/matte/{i+1:05d}.png',0)
        if m is not None:m=cv2.GaussianBlur(cv2.resize(m,(w,h)),(0,0),w/300).astype(np.float32)/255;k*=1-g['bg']*(1-m)
    f=np.clip(f*k[...,None],0,1);c=g['contrast'];f=f*(1-c)+(f*f*(3-2*f))*c;return (f*255+.5).astype(np.uint8)
@lru_cache(3)
def foot(pp,i,cut):
    im=grade(cv2.imread(f'{pp}/frames/{i+1:05d}.jpg'),pp,i);im=cv2.cvtColor(im,cv2.COLOR_BGR2BGRA)
    if cut:
        m=cv2.imread(f'{pp}/matte/{i+1:05d}.png',0)
        if m is None:return None
        m=cv2.resize(m,im.shape[1::-1]);im=(im*(m[...,None]/255.)).astype(np.uint8);im[...,3]=m
    return skia.Image.fromarray(im,colorType=skia.kBGRA_8888_ColorType).withDefaultMipmaps()
def draw_item(c,g,v,t,sh,fr):
    P=Z.P;m=M(v,g['z'],g['x'],g['y'],g['rot'],g['yaw'])
    if sh['_t'] is not None:      # النص ملزوق في المكان حتى لو كاميرا التصوير تحركت
        fi=lambda q:min(len(sh['_t'])-1,max(0,int(round((sh['in']+q-sh['t_in'])*sh['_m']['fps']))))
        a=g.get('at',min([l.t for l in g['L']]) if 'L' in g else g['t']);D=sh['_t'][fi(t)]@np.linalg.inv(sh['_t'][fi(a)]);m=M(v,g['z'],0,0)@D@np.linalg.inv(M(v,g['z'],0,0))@m
    m=sk(m);df=g.get('defocus');bl=0;fade=1.
    if g.get('hide') is not None and t>g['hide']:
        fade=1-(t-g['hide'])/.3
        if fade<=0:return
    if df is not None and t>df:bl=outq((t-df)/.5)*g.get('defocus_px',7)
    if fade<1:bl=max(bl,(1-fade)*14)
    if g['type']=='text':
        for l in g['L']:
            if t<l.t-P['lead']:continue
            im=fr.setdefault(id(l),None) or l.image(fr['t'],g['res'],bl if bl<.05 else round(bl*2)/2);fr[id(l)]=im
        # الأكسنت فوق الأبيض
        for l in sorted((l for l in g['L'] if fr.get(id(l))),key=lambda l:l.style!='white'):
            c.save();c.concat(m);c.drawImageRect(fr[id(l)],l.box.makeOffset(l.dx,l.y),LIN,skia.Paint(Alphaf=fade));c.restore()
    elif g['type']=='icon':
        q=(t-g['t'])/.38
        if q<=0:return
        k=back(q);z=g['size'];c.save();c.concat(m);c.rotate((1-min(1,outq(q)))*45);c.scale(k,k)
        if g['_im']:
            w,h=g['_im'].width(),g['_im'].height();f=z/max(w,h);R=skia.Rect.MakeXYWH(-w*f/2,-h*f/2,w*f,h*f)
            pa=skia.Paint(ImageFilter=skia.ImageFilters.DropShadow(0,0,z*.1,z*.1,col(P['brand']['glow'],.6*P['glow'])));c.drawImageRect(g['_im'],R,LIN,pa)
        else:
            p=BOOK(z);gl=col(P['brand']['glow'],.8);c.drawPath(p,skia.Paint(AntiAlias=True,Color=gl,MaskFilter=skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle,z*.14)))
            c.drawPath(p,skia.Paint(AntiAlias=True,Color=col(P['brand']['accent'])));c.drawPath(p,skia.Paint(AntiAlias=True,Color=col(P['brand']['accent2']),Style=skia.Paint.kStroke_Style,StrokeWidth=z*.05,StrokeJoin=skia.Paint.kRound_Join))
        c.restore()
    else:                                  # كارت زجاجي + شعار
        q=(t-g['t']+.15)/.6
        if q<=0:return
        e=outq(q);w,h=g['w'],g['h'];c.save();c.concat(m);c.translate(-(1-e)*w*.55,0)
        rr=skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w/2,-h/2,w,h),h*.24,h*.24);c.save();c.clipRRect(rr,True)
        bg=c.getSurface().makeImageSnapshot();c.save();c.resetMatrix();sg=16*SC;c.drawImage(bg,0,0,LIN,skia.Paint(ImageFilter=skia.ImageFilters.Blur(sg,sg,skia.TileMode.kClamp)));c.restore();c.drawColor(col(g.get('tint','#FFFFFF'),.20*min(1,q*2)));c.restore()
        c.drawRRect(rr,skia.Paint(AntiAlias=True,Color=col('#FFFFFF',.32*min(1,q*2)),Style=skia.Paint.kStroke_Style,StrokeWidth=2))
        lw=0;gap=h*.12;tw=g['L'][0].w if g.get('L') else 0
        if g['_im']:
            iw,ih=g['_im'].width(),g['_im'].height();f=min(h*.62/ih,(w*.84-tw)/iw);lw=iw*f;k=back((t-g['t']-.05)/.4)
            if k>0 and t>g['t']+.05:
                x=-(lw+(gap+tw if tw else 0))/2+lw/2;c.save();c.translate(x,0);c.scale(k,k);c.drawImageRect(g['_im'],skia.Rect.MakeXYWH(-lw/2,-ih*f/2,lw,ih*f),LIN);c.restore()
        if tw and t>g['L'][0].t-P['lead']:
            l=g['L'][0];im=fr.get(id(l)) or l.image(fr['t'],1.5,0);fr[id(l)]=im;c.drawImageRect(im,l.box.makeOffset((lw+gap)/2 if lw else 0,l.size*(.25 if AR.search(g['text']) else .36)),LIN)
        c.restore()
def frame(n):
    sh=next(x for x in Z.P['shots'][::-1] if n>=x['n0']);i=Z.P['shots'].index(sh);t=sh['t_in']+(n-sh['n0'])/Z.fps;nx=Z.P['shots'][i+1] if i+1<len(Z.P['shots']) else None
    si=min(sh['_m']['n']-1,max(0,int(round((sh['in']+(n-sh['n0'])/Z.fps)*sh['_m']['fps']))));P=Z.P
    bk=None;bka=0
    if sh.get('burn',True) and n-sh['n0']<=8:bk=burn_img(n-sh['n0'],i+1,i==0);bka=max(0,1-(n-sh['n0'])/6)
    if nx and nx.get('burn',True) and nx['n0']-n<=4:bk=burn_img(n-nx['n0'],i+2,False);bka=1
    w,h=int(W*SC),int(H*SC);S=skia.Surface(w,h);c=S.getCanvas();mb=P['motion_blur']/Z.fps
    pts=np.array([[0,W,W/2,0,W],[0,0,H/2,H,H],[1]*5],float);f=lambda t:(lambda q:q[:2]/q[2])(M(Z.cam(sh,t))@np.linalg.inv(M(Z.cam(sh,t-1e-3 if t>sh['t_in'] else t)))@pts)
    a,b=(M(Z.cam(sh,x)) for x in(t-mb/2,t+mb/2));d=b@np.linalg.inv(a)@pts;sp=np.abs(d[:2]/d[2]-pts[:2]).max()*SC;N=int(np.clip(math.ceil(sp/2.5),1,14))
    im=foot(sh['_p'],si,False);beh=[g for g in sh['items'] if g.get('behind')];fro=[g for g in sh['items'] if not g.get('behind')];cut=foot(sh['_p'],si,True) if (beh or bk) else None
    if beh and cut is None:raise SystemExit('behind يحتاج العزل: شغّل prep.py بدون --no-matte')
    acc=None;fr={'t':t};rc=skia.Rect.MakeLTRB(*sh['rc']);CUB=skia.SamplingOptions(skia.CubicResampler.CatmullRom()) if N==1 else LIN
    for j in range(N):
        ts=t+((j+.5)/N-.5)*mb;v=Z.cam(sh,ts);c.resetMatrix();c.clear(0xFF000000);c.scale(SC,SC);m=sk(M(v))
        c.save();c.concat(m);c.drawImageRect(im,rc,CUB);c.restore()
        for g in beh:draw_item(c,g,v,t,sh,fr)
        if beh and any(t>=min([l.t for l in g['L']] if 'L' in g else [g['t']])-.2 for g in beh):c.save();c.concat(m);c.drawImageRect(cut,rc,CUB);c.restore()
        if bk:
            c.drawRect(skia.Rect.MakeWH(W,H),skia.Paint(Color=col('#1A0400',.62*bka)))
            c.drawImageRect(bk,skia.Rect.MakeWH(W,H),LIN,skia.Paint(BlendMode=skia.BlendMode.kScreen))
            if cut:c.save();c.concat(m);c.drawImageRect(cut,rc,LIN,skia.Paint(Alphaf=P['burn_person']));c.restore()
        for g in fro:draw_item(c,g,v,t,sh,fr)
        A=S.makeImageSnapshot().toarray(colorType=skia.kBGRA_8888_ColorType)[...,:3]
        if N>1:acc=A.astype(np.float32) if acc is None else cv2.accumulate(A,acc)
    return np.ascontiguousarray(A if N==1 else (acc/N+.5).astype(np.uint8))
def audio(Z,out):
    import soundfile as sf
    from sfx import track,SR
    def rd(p,ss=0,d=None):
        r=subprocess.run(['ffmpeg','-v','error','-ss',str(ss)]+(['-t',str(d)] if d else [])+['-i',p,'-f','f32le','-ac','2','-ar',str(SR),'-'],capture_output=True,check=True).stdout;return np.frombuffer(r,np.float32).reshape(-1,2).astype(float)
    n=int(Z.dur*SR);V=np.zeros((n,2))
    def put(x,s):s=int(s*SR);x=x[:max(0,n-s)];V[s:s+len(x)]+=x
    if Z.P.get('voice'):put(rd(Z.rel(Z.P['voice'])),0)
    else:
        for sh in Z.P['shots']:
            if sh['_m']['audio']:
                x=rd(sh['_m']['src'],sh['in'],sh['out']-sh['in']);k=min(len(x),240);r=np.linspace(0,1,k)[:,None]
                if k:x[:k]*=r;x[-k:]*=r[::-1];put(x,sh['o'])
    pk=np.abs(V).max()
    if pk>0:   # مستوى الكلام زي المرجع (rms ~.13) مع ليمتر ناعم
        q=np.abs(V).max(1);V*=.135/np.sqrt((V[q>.05*pk]**2).mean());V=np.where(np.abs(V)>.6,np.sign(V)*(.6+.3*np.tanh((np.abs(V)-.6)/.3)),V)
    X=track(Z.ev,Z.dur)*Z.P['sfx']*(1 if pk>0 else 1.4);X=np.pad(X,((0,max(0,n-len(X))),(0,0)))[:n];mix=V+X
    if Z.P.get('music') and Z.P.get('music_db') is not None:   # مستوى ثابت نسبة للصوت، زي المرجع
        m=rd(Z.rel(Z.P['music']),Z.P.get('music_in',0));m=np.tile(m,(n//len(m)+1,1))[:n];r=lambda a:np.sqrt((a[np.abs(a).max(1)>.02*np.abs(a).max()]**2).mean()) if np.abs(a).max()>0 else .2
        m*=r(V)*10**(Z.P['music_db']/20)/r(m);e=int(.35*SR);m[-e:]*=np.linspace(1,0,e)[:,None]**1.5;mix+=m
    elif Z.P.get('music'):
        m=rd(Z.rel(Z.P['music']));m=np.tile(m,(n//len(m)+1,1))[:n]
        from scipy.ndimage import uniform_filter1d
        e=np.sqrt(uniform_filter1d((V**2).mean(1),SR//5));mix+=m/max(1e-6,np.abs(m).max())*Z.P.get('music_gain',.22)*(1-.55*np.clip(e/.06,0,1))[:,None]
    mix=np.tanh(mix*1.05)/np.tanh(1.05)*.95;sf.write(out,mix,SR)
    lu=subprocess.run(['ffmpeg','-hide_banner','-i',out,'-af','ebur128','-f','null','-'],capture_output=True,text=True).stderr;L=float(re.findall(r'I:\s+(-?[\d.]+) LUFS',lu)[-1])
    return f"volume={min(12,-14-L) if L>-60 else 0:.2f}dB,alimiter=limit=0.89:attack=3:release=60:level=disabled"
def main():
    a=argparse.ArgumentParser();a.add_argument('project');a.add_argument('out');a.add_argument('--from',dest='a',type=float,default=0);a.add_argument('--to',dest='b',type=float);a.add_argument('--scale',type=float,default=1);a.add_argument('--still');a.add_argument('--jobs',type=int,default=os.cpu_count());A=a.parse_args();sys.path.insert(0,HERE)
    Q=Project(A.project);N=Q.N
    if A.still:
        ns=[min(N-1,round(float(x)*Q.fps)) for x in A.still.split(',')]
        with ProcessPoolExecutor(min(A.jobs,len(ns)),initializer=load,initargs=(A.project,A.scale)) as p:I=list(p.map(frame,ns))
        for i,n in zip(I,ns):cv2.putText(i,f'{n/Q.fps:.2f}',(8,int(40*A.scale)+10),0,1.3*A.scale+.2,(0,0,255),2)
        while len(I)%4 and len(I)>4:I.append(I[0]*0)
        cv2.imwrite(A.out,np.vstack([np.hstack(I[k:k+4]) for k in range(0,len(I),4)]) if len(I)>=4 else np.hstack(I));return
    n0,n1=round(A.a*Q.fps),min(N,round((A.b or Q.dur)*Q.fps));wav=A.out+'.wav';af=audio(Q,wav)
    w,h=int(W*A.scale),int(H*A.scale)
    ff=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(Q.fps),'-i','-','-ss',str(A.a),'-i',wav,'-c:v','libx264','-preset','medium','-crf','17','-pix_fmt','yuv420p','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-vf','scale=out_color_matrix=bt709','-af',af,'-ar','48000','-c:a','aac','-b:a','256k','-shortest','-movflags','+faststart',A.out],stdin=subprocess.PIPE)
    with ProcessPoolExecutor(A.jobs,initializer=load,initargs=(A.project,A.scale)) as p:
        def stream():
            q=deque()
            for n in range(n0,n1):
                q.append(p.submit(frame,n))
                if len(q)>=A.jobs*4:yield q.popleft().result()
            while q:yield q.popleft().result()
        for i,f in enumerate(stream()):
            ff.stdin.write(f.data)
            if i%60==0:print(f'{i}/{n1-n0}',flush=True)
    ff.stdin.close();rc=ff.wait();os.remove(wav);print(A.out if rc==0 else 'ffmpeg فشل');sys.exit(rc)
if __name__=='__main__':main()
