"""مؤثرات صوتية مولّدة بالكود (بلا حقوق)."""
import numpy as np
from scipy.signal import butter,sosfilt
SR=48000
def _bp(x,lo,hi):return sosfilt(butter(2,[lo,min(hi,SR*.45)],'band',fs=SR,output='sos'),x)
def _env(n,pk,a=2.,b=3.):
    t=np.linspace(0,1,n);return np.where(t<pk,(t/pk)**a,((1-t)/(1-pk))**b)
def _st(l,r=None):return np.stack([l,l if r is None else r],1)
def whoosh(rng,d=.6,power=1.):
    n=int(d*SR);x=rng.standard_normal(n);o=np.zeros(n);e=_env(n,.45);t=np.linspace(0,1,n)
    B=[(180,500),(500,1200),(1200,2800),(2800,6000)];c=1-np.abs(t-.45)/.55
    for i,(l,h) in enumerate(B):o+=_bp(x,l,h)*np.exp(-((c*3-i)/1.)**2)*(1.,.9,.6,.3)[i]
    o*=e*.55*power;p=np.clip((t-.45)*2,-1,1)*.5;return _st(o*np.sqrt((1-p)/2)*1.41,o*np.sqrt((1+p)/2)*1.41),.45*d
def burn(rng,d=.55):
    n=int(d*SR);t=np.arange(n)/SR;x=rng.standard_normal(n)
    hiss=_bp(x,900,7000)*_env(n,.25,1,2)*.28;cr=np.zeros(n)
    for i in rng.integers(0,n-400,38):cr[i:i+400]+=rng.uniform(.1,.6)*rng.choice([-1,1])*np.exp(-np.arange(400)/45)
    th=np.sin(2*np.pi*(48*t+9*(1-np.exp(-t*18))))*np.exp(-t*8)*.6
    return _st(hiss+_bp(cr,700,9000)*.6+th),.12
def pop(rng):
    n=int(.09*SR);t=np.arange(n)/SR;f=rng.uniform(.92,1.1);return _st(np.sin(2*np.pi*(520*f*t+14*(1-np.exp(-t*70))))*np.exp(-t*60)*.4+rng.standard_normal(n)*np.exp(-t*700)*.12),.005
def ding(rng):
    n=int(1.1*SR);t=np.arange(n)/SR;o=sum(a*np.sin(2*np.pi*f*t)*np.exp(-t*k) for f,a,k in((1568,.3,5),(2349,.2,6),(3136,.14,8),(4704,.06,11)))
    return _st(o+_bp(rng.standard_normal(n),6000,14000)*np.exp(-t*9)*.1),.003
def hit(rng):
    n=int(.7*SR);t=np.arange(n)/SR;return _st(np.sin(2*np.pi*(42*t+7*(1-np.exp(-t*25))))*np.exp(-t*6)*.8+_bp(rng.standard_normal(n),300,2500)*np.exp(-t*30)*.25),.004
KIND=dict(whoosh=whoosh,burn=burn,pop=pop,ding=ding,hit=hit)
def track(events,dur):
    """events: (kind,t,gain) - t لحظة الذروة"""
    o=np.zeros((int(dur*SR)+SR*2,2))
    for i,(k,t,g) in enumerate(events):
        x,pk=KIND[k](np.random.default_rng(i+7));s=int((t-pk)*SR)
        if s<0:x=x[-s:];s=0
        if s<len(o):x=x[:len(o)-s];o[s:s+len(x)]+=x*g
    return o[:int(dur*SR)]
