#!/usr/bin/env python3
"""prep.py FOOTAGE OUTDIR [--script نص.txt] [--voice صوت.wav] [--fps 30]
يطلّع: frames/ (الفوتج) ، matte/ (عزل الشخصية) ، words.json (توقيت كل كلمة) ، grid.png (شبكة إحداثيات 1080x1920)"""
import sys,os,json,subprocess,argparse,re,glob
import numpy as np,cv2
a=argparse.ArgumentParser();a.add_argument('src');a.add_argument('out');a.add_argument('--script');a.add_argument('--voice');a.add_argument('--fps',type=float,default=30);a.add_argument('--no-matte',action='store_true');A=a.parse_args()
C=os.environ.get('WFB_CACHE',os.path.expanduser('~/.cache/work-for-bechara'));O=A.out
W,H=1080,1920
for d in('frames','matte'):
    os.makedirs(f'{O}/{d}',exist_ok=True)
    for f in glob.glob(f'{O}/{d}/[0-9]*.*'):os.remove(f)
subprocess.run(['ffmpeg','-v','error','-y','-i',A.src,'-vf',f"fps={A.fps},scale='if(gt(iw,ih),-2,min(iw,2160))':'if(gt(iw,ih),min(ih,2160),-2)'",'-q:v','2',f'{O}/frames/%05d.jpg'],check=True)
F=sorted(glob.glob(f'{O}/frames/*.jpg'));h,w=cv2.imread(F[0]).shape[:2]
has=subprocess.run(['ffprobe','-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',A.src],capture_output=True,text=True).stdout.strip()

def matte():
    import onnxruntime as ort
    so=ort.SessionOptions();so.intra_op_num_threads=max(1,(os.cpu_count() or 4)-1)
    s=ort.InferenceSession(f'{C}/rvm.onnx',so);r=[np.zeros((1,1,1,1),np.float32)]*4
    k=min(1,1080/min(w,h));sz=(int(w*k)//2*2,int(h*k)//2*2);ds=np.array([min(1,512/max(sz))],np.float32)
    for f in F:
        im=cv2.cvtColor(cv2.resize(cv2.imread(f),sz,interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2RGB)
        x=im.transpose(2,0,1)[None].astype(np.float32)/255
        _,p,*r=s.run(None,{'src':x,'r1i':r[0],'r2i':r[1],'r3i':r[2],'r4i':r[3],'downsample_ratio':ds})
        cv2.imwrite(f'{O}/matte/'+os.path.basename(f)[:-3]+'png',(p[0,0]*255).astype(np.uint8))
        
def clean(w):
    w=re.sub('[\u064b-\u0652\u0640]','',w.lower().replace('\u2019',"'"));return re.sub(r"[^\w']",'',w)
def words():
    """بالنص: مطابقة إجبارية (CTC Viterbi) للنص مع الصوت = توقيت دقيق حتى مع موسيقى. بلا نص: تفريغ تقريبي فقط"""
    import soundfile as sf,onnxruntime as ort
    subprocess.run(['ffmpeg','-v','error','-y','-i',A.voice or A.src,'-ac','1','-ar','16000',f'{O}/voice16.wav'],check=True)
    d=glob.glob(f'{C}/sherpa-onnx-omni*300M*')[0];y,sr=sf.read(f'{O}/voice16.wav',dtype='float32')
    so=ort.SessionOptions();so.intra_op_num_threads=max(1,(os.cpu_count() or 4)//2);s=ort.InferenceSession(f'{d}/model.int8.onnx',so)
    V={};[V.__setitem__(l.rstrip('\n').rsplit(' ',1)[0],int(l.rstrip('\n').rsplit(' ',1)[1])) for l in open(f'{d}/tokens.txt',encoding='utf8') if l.rstrip('\n').rsplit(' ',1)[-1].isdigit()]
    Ls=[];Ts=[];pos=0
    while pos<len(y):   # مقاطع ~25ث، القطع في أهدى نقطة
        e=min(len(y),pos+25*sr)
        if len(y)-e>2*sr:
            z=y[e-5*sr:e];n=sr//10;q=[np.square(z[i:i+n]).mean() for i in range(0,len(z)-n,n)];e=e-5*sr+int(np.argmin(q))*n+n//2
        else:e=len(y)
        x=y[pos:e];x=(x-x.mean())/(x.std()+1e-5);l=s.run(None,{'x':x[None].astype(np.float32)})[0][0]
        Ls.append(l-np.logaddexp.reduce(l,1,keepdims=True));Ts+=[(pos+(i+.5)*len(x)/len(l))/sr for i in range(len(l))];pos=e
    L=np.concatenate(Ls)
    if not A.script:
        R={v:k for k,v in V.items()};ws=[];pr=0;new=True
        for i,t in zip(L.argmax(1),Ts):
            if i and i!=pr:
                c=R.get(int(i),'')
                if c==' ':new=True
                else:
                    if new:ws.append(dict(w='',t=round(t,3),sure=False));new=False
                    ws[-1]['w']+=c
            pr=i
    else:
        tx=[x for x in re.findall(r'\S+',open(A.script,encoding='utf8').read()) if clean(x)];ids=[];own=[]
        for i,w in enumerate(tx):
            for c in clean(w):
                if c in V and not c.isdigit():ids.append(V[c]);own.append(i)
        if 2*len(ids)>len(L)*1.6:sys.exit('النص أطول من الصوت بكثير؛ تأكد إنه نص نفس الفيديو')
        S=2*len(ids)+1;lab=np.zeros(S,int);lab[1::2]=ids;D=np.full(S,-1e9);D[0]=L[0,0];D[1]=L[0,lab[1]];bp=np.zeros((len(L),S),np.int8)
        for t in range(1,len(L)):
            c=np.r_[-1e9,-1e9,D[:-2]];c[0::2]=-1e9;c[3::2][lab[3::2]==lab[1:-2:2]]=-1e9
            q=np.stack([D,np.r_[-1e9,D[:-1]],c]);k=q.argmax(0);bp[t]=k;D=q.max(0)+L[t,lab]
        st=S-1 if D[-1]>D[-2] else S-2;f={};g={}
        for t in range(len(L)-1,-1,-1):
            if st%2:i=own[st//2];f[i]=t;g.setdefault(i,t)
            st-=int(bp[t,st])
        ws=[]
        for i,w in enumerate(tx):
            ws.append(dict(w=w,t=round(Ts[f[i]],3),end=round(Ts[g[i]]+.03,3),sure=True) if i in f else dict(w=w,t=None,sure=False))
        for i,x in enumerate(ws):   # أرقام مكتوبة بالخانات: توقيت بين الجارتين
            if x['t'] is None:
                p=next((ws[k] for k in range(i-1,-1,-1) if ws[k]['t'] is not None),None);n=next((ws[k] for k in range(i+1,len(ws)) if ws[k]['t'] is not None),None)
                x['t']=round((p.get('end',p['t'])+n['t'])/2,3) if p and n else round(p['t']+.3,3) if p else round(n['t']-.3,3) if n else 0.
    json.dump(dict(words=ws),open(f'{O}/words.json','w'),ensure_ascii=False,indent=0)
    print('الكلمات:',' '.join(f"{x['w']}@{x['t']:.2f}"+('' if x['sure'] else '?') for x in ws))

def grid():
    n=len(F);k=max(W/w,H/h);T=[]
    for i in np.linspace(0,n-1,8).astype(int):
        im=cv2.resize(cv2.imread(F[i]),None,fx=k,fy=k);y0=(im.shape[0]-H)//2;x0=(im.shape[1]-W)//2;im=im[y0:y0+H,x0:x0+W].copy()
        for v in range(0,W,120):cv2.line(im,(v,0),(v,H),(255,255,255),1);cv2.putText(im,str(v),(v+4,34),0,1,(0,255,255),3)
        for v in range(120,H,120):cv2.line(im,(0,v),(W,v),(255,255,255),1);cv2.putText(im,str(v),(4,v-6),0,1,(0,255,255),3)
        cv2.putText(im,f'{i/A.fps:.2f}s',(700,1890),0,2.4,(0,0,255),6);T.append(cv2.resize(im,(480,853),interpolation=cv2.INTER_AREA))
    cv2.imwrite(f'{O}/grid.png',np.vstack([np.hstack(T[:4]),np.hstack(T[4:])]))
grid();json.dump(dict(fps=A.fps,w=w,h=h,n=len(F),src=os.path.abspath(A.src),audio=bool(has)),open(f'{O}/meta.json','w'))
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(2) as ex:
    J=[ex.submit(f) for f,ok in((words,has or A.voice),(matte,not A.no_matte)) if ok]
    [j.result() for j in J]
print(f'{len(F)} فريم {w}x{h}، الصوت: {"نعم" if has else "لا"} → {O}')
