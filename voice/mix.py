"""Original synthesised music + effects under the voice (no third-party audio, so no copyright claim). python mix.py script.json WORK"""
import numpy as np,json,sys,re
from scipy.io import wavfile
from scipy.signal import butter,sosfilt
J=json.load(open(sys.argv[1]));W=sys.argv[2];TL=json.load(open(f"{W}/tl.json"));SR=48000;D=TL["total"]+.5;N=int(D*SR);rng=np.random.default_rng(sum(map(ord,J["id"])))
bp=lambda x,a,b:sosfilt(butter(2,[a,b],'bp',fs=SR,output='sos'),x)
v=np.zeros(N);w=wavfile.read(f"{W}/voice.wav")[1].astype(float)[:N];v[:len(w)]=sosfilt(butter(2,75,'hp',fs=SR,output='sos'),w);v/=np.percentile(np.abs(v),99.95);voice=np.where(np.abs(v)>.6,np.sign(v)*(.6+.4*np.tanh((np.abs(v)-.6)/.4)),v)*.85
m=np.zeros(N)
def note(t,f,d,a,k):
    n=int(d*SR);i=int(t*SR)
    if i>=N:return
    x=np.arange(n)/SR
    if k=='pl':s=(np.sin(2*np.pi*f*x)+.35*np.sin(4*np.pi*f*x)*np.exp(-x*9)+.12*np.sin(8*np.pi*f*x)*np.exp(-x*18))*np.exp(-x*5)
    if k=='ba':s=np.tanh(1.6*np.sin(2*np.pi*f*x))*np.exp(-x*3)
    if k=='ki':s=np.sin(2*np.pi*(48*x+9*(1-np.exp(-x*32))))*np.exp(-x*11)
    if k=='hh':s=rng.normal(size=n)*np.exp(-x*70)
    if k=='pad':s=sum(np.sin(2*np.pi*f*r*x) for r in(1,1.003,2))/3*np.minimum(1,x*2)*np.minimum(1,(d-x)*2)
    s=s[:N-i].copy();s[:48]*=np.linspace(0,1,len(s[:48]));m[i:i+len(s)]+=a*s
hz=lambda n:440*2**((n-69)/12);beat=60/(108+rng.integers(0,12));tr=int(rng.integers(-3,4))
ch=[[57,60,64,69],[53,57,60,65],[48,52,55,60],[55,59,62,67]]
for b in range(int(D/beat)):
    c=[q+tr for q in ch[b//4%4]];t=b*beat
    if b%4==0:[note(t,hz(q),4*beat,.05,'pad') for q in c[:3]]
    note(t,hz(c[0]-12-(12 if c[0]>54 else 0)),.45,.2,'ba')
    if b>=4:note(t,0,.3,.34,'ki');note(t+beat/2,0,.06,.05,'hh')
    for h in range(2):note(t+h*beat/2,hz(c[[0,2,1,3,2,3,1,2][(b*2+h)%8]]+12),.5,.1,'pl')
sf=np.zeros(N)
def nz(t,d,lo,hi,a,sh):
    n=int(d*SR);i=int(max(0,t)*SR);x=bp(rng.normal(size=n),lo,hi);x/=np.abs(x).max();x*=sh(np.linspace(0,1,n))*a;x=x[:max(0,N-i)];sf[i:i+len(x)]+=x
for l in TL["lines"][1:]:nz(l["t"]-.3,.5,500,5000,.3,lambda u:np.sin(np.pi*u)**2)
at=lambda i,f:next(z["t"] for q in TL["lines"][i]["q"] for z in q["words"] if re.sub(r"\W","",z["w"]).lower()==f.lower())
fade=lambda u:np.minimum(1,np.minimum(u*8,(1-u)*8))
for s in J.get("sfx",[]):
    t=at(s["line"],s["at"]);d=s.get("dur",.6)
    if s["type"]=="thud":nz(t+.3,.5,40,300,.8,lambda u:np.exp(-u*7))
    if s["type"]=="water":nz(t,d,200,2600,.24,fade)
    if s["type"]=="rain":nz(t,d,1500,9000,.18,fade)
    if s["type"]=="wind":nz(t,d,120,900,.3,fade)
env=np.convolve(np.abs(voice)[::480],np.ones(25)/25,'same');duck=1-.62*np.clip(np.interp(np.arange(N),np.arange(len(env))*480,env)*6,0,1)
bed=(m*.32+sf*.34)*duck;sp=np.interp(np.arange(N),np.arange(len(env))*480,env)>env.max()*.12
r=lambda q:20*np.log10(np.sqrt((q[sp]**2).mean())+1e-9);gap=r(voice)-r(bed)
if gap<18:bed*=10**((gap-18)/20)       # while the voice speaks, music and effects stay at least 18 dB below it
print("voice above music while speaking: %.1f dB"%max(gap,18));mix=voice+bed;mix[-12000:]*=np.linspace(1,0,12000);mix/=np.abs(mix).max()*1.05
wavfile.write(f"{W}/mix.wav",SR,(mix*32767).astype(np.int16))
