"""Voice + timing. Writes voice.wav and tl.json in the work folder.
  python voice.py script.json WORK --kokoro am_michael [--speed 0.95]   generate with Kokoro (needs `kokoro`, or kokoro-onnx + model files)
  python voice.py script.json WORK --audio a.wav [b.wav ...]              use existing recordings, in the order of the script
Word times come from faster-whisper when installed, otherwise from the pauses (approximate; the result says which)."""
import argparse,json,re,subprocess,difflib,os,sys
import numpy as np
from scipy.io import wavfile
SR=48000
def load(p):
    r=subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar",str(SR),"-f","f32le","-"],capture_output=True,check=True).stdout
    return np.frombuffer(r,np.float32).astype(float)
def trim(x):                       # several recordings are joined in the order given, at the same level
    e=np.flatnonzero(np.abs(x)>np.abs(x).max()*.02);x=x[max(0,e[0]-480):e[-1]+4800];return x/np.sqrt((x**2).mean())*.1
def kokoro(lines,voice,speed):
    from kokoro import KPipeline   # Apache-2.0
    pipe=KPipeline(lang_code=voice[0]);out=[np.zeros(int(.25*SR))]
    for l in lines:                # one line at a time: very short inputs sound weak
        a=np.concatenate([np.asarray(r.audio) for r in pipe(l,voice=voice,speed=speed)]);e=np.flatnonzero(np.abs(a)>np.abs(a).max()*.02);a=a[max(0,e[0]-600):e[-1]+3600]
        wavfile.write("_k.wav",24000,(np.clip(a,-1,1)*32767).astype(np.int16));out+=[load("_k.wav"),np.zeros(int(.4*SR))];os.remove("_k.wav")
    return np.concatenate(out)
norm=lambda w:re.sub(r"[^a-z0-9]","",w.lower())
NUM={"0":"zero","1":"one","2":"two","3":"three","4":"four","5":"five","6":"six","7":"seven","8":"eight","9":"nine","10":"ten"}
def spoken(w):
    w=norm(w);t={"2":"twenty","3":"thirty","4":"forty","5":"fifty","6":"sixty","7":"seventy","8":"eighty","9":"ninety"}
    if w in NUM:return [NUM[w]]
    if re.fullmatch(r"[2-9]\d",w):return [t[w[0]]]+([NUM[w[1]]] if w[1]!="0" else [])
    return [w] if w else []
def pcm16k(p):                     # decoded by ffmpeg, so Whisper does not depend on the version of the av package
    return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True,check=True).stdout,np.float32).copy()
def whisper_words(wav,model):
    from faster_whisper import WhisperModel
    seg,_=WhisperModel(model,device="cpu",compute_type="int8").transcribe(pcm16k(wav),language="en",word_timestamps=True)
    o=[]
    for s in seg:
        for w in s.words:
            p=[q for x in re.split(r"[-\s]",w.word) for q in spoken(x)]
            for k,q in enumerate(p):o.append((q,w.start+(w.end-w.start)*k/len(p),w.start+(w.end-w.start)*(k+1)/len(p)))
    return o
def align_whisper(words,hw):
    a=[norm(w) for w in words];b=[h[0] for h in hw];T=[None]*len(a)
    for i,j,n in difflib.SequenceMatcher(None,a,b,autojunk=False).get_matching_blocks():
        for k in range(n):T[i+k]=(hw[j+k][1],hw[j+k][2])
    ok=sum(t is not None for t in T)/len(T);missed=[words[i] for i in range(len(T)) if T[i] is None]
    i=0
    while i<len(T):
        if T[i] is None:
            j=i
            while j<len(T) and T[j] is None:j+=1
            s=T[i-1][1] if i else 0;e=T[j][0] if j<len(T) else hw[-1][2]
            for k in range(i,j):T[k]=(s+(e-s)*(k-i)/(j-i),s+(e-s)*(k-i+1)/(j-i))
            i=j
        else:i+=1
    return T,ok,missed
def align_pauses(sents,x):
    n=int(.01*SR);e=np.sqrt(np.convolve(x**2,np.ones(n)/n,'same')[::n]);on=e>max(e.max()*.02,1e-4);idx=np.flatnonzero(on);a,b=idx[0],idx[-1]+1
    gaps=[];i=a
    while i<b:
        if not on[i]:
            j=i
            while not on[j]:j+=1
            if j-i>=7:gaps.append((i,j))
            i=j
        else:i+=1
    wt=lambda s:sum(len(norm(w))+1.2+(2.2 if w.endswith(",") else 0) for w in s.split());S=[wt(s) for s in sents];tot=sum(S)
    speech=(b-a)-.0;N=len(sents);G=len(gaps)
    if G<N-1:sys.exit(f"Only {G} pauses for {N} sentences: record again with a short pause after each sentence, or install faster-whisper.")
    cum=np.cumsum(S)[:-1]/tot;INF=1e18;C=np.full((N,G+1),INF);P=np.zeros((N,G+1),int);C[0,0]=0
    for k in range(1,N):       # choose pauses that are long and near the expected place
        for g in range(k,G+1):
            s,f=gaps[g-1];pos=((s+f)/2-a)/speech;best=int(np.argmin(C[k-1,:g]));prev=C[k-1,best]
            C[k,g]=prev+((pos-cum[k-1])*40)**2-min(f-s,45)*.12;P[k,g]=best
    g=int(np.argmin(C[N-1]));cut=[]
    for k in range(N-1,0,-1):cut.append(gaps[g-1]);g=P[k,g]
    cut=cut[::-1];st=[a]+[c[1] for c in cut];en=[c[0] for c in cut]+[b];T=[]
    for s,p,q in zip(sents,st,en):
        ws=s.split();w=np.array([len(norm(z))+1.2+(2.2 if z.endswith(",") else 0) for z in ws]);c=np.concatenate([[0],np.cumsum(w)])/w.sum()
        T+=[((p+(q-p)*c[i])/100,(p+(q-p)*c[i+1])/100) for i in range(len(ws))]
    return T
def snap(T,words,x):              # Whisper is loose around pauses: move phrase starts/ends to where the sound really starts/stops
    n=int(.01*SR);e=np.sqrt(np.convolve(x**2,np.ones(n)/n,'same')[::n]);on=e>e.max()*.03;g=[];i=0
    while i<len(on):
        if not on[i]:
            j=i
            while j<len(on) and not on[j]:j+=1
            if j-i>=9 or i==0:g.append((i/100,j/100))
            i=j
        else:i+=1
    T=[list(t) for t in T];last=0
    for i in range(len(T)):
        if i and words[i-1][-1] not in ".,?!":continue
        c=[q for q in g if q[1]>=last and abs(q[1]-T[i][0])<.7 and (i+1>=len(T) or q[1]<T[i+1][1])]
        if not c:continue
        a,b=min(c,key=lambda q:abs(q[1]-T[i][0])-min(q[1]-q[0],.6)*.5)
        if i:T[i-1][1]=max(a,T[i-1][0]+.05)
        T[i][0]=b;T[i][1]=max(T[i][1],b+.08);last=b
    for i in range(1,len(T)):T[i][0]=max(T[i][0],T[i-1][0]+.04);T[i-1][1]=min(max(T[i-1][1],T[i-1][0]+.04),T[i][0]) if T[i-1][1]>T[i][0] else T[i-1][1];T[i][1]=max(T[i][1],T[i][0]+.04)
    return T
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("script");p.add_argument("work");p.add_argument("--kokoro");p.add_argument("--audio",nargs="+");p.add_argument("--speed",type=float,default=.95);p.add_argument("--whisper",default="small.en");o=p.parse_args()
    J=json.load(open(o.script));os.makedirs(o.work,exist_ok=True)
    x=np.concatenate([np.concatenate([trim(load(a)),np.zeros(int(.35*SR))]) for a in o.audio]) if o.audio else kokoro(J["lines"],o.kokoro or "am_michael",o.speed)
    e=np.flatnonzero(np.abs(x)>np.abs(x).max()*.02);x=np.concatenate([np.zeros(int(.2*SR)),x[max(0,e[0]-480):e[-1]+4800]])
    wav=f"{o.work}/voice.wav";wavfile.write(wav,SR,(x/np.abs(x).max()*.9*32767).astype(np.int16))
    S=[[q.strip() for q in re.findall(r"[^.?!]+[.?!]",l)] for l in J["lines"]];sents=[q for l in S for q in l];words=[w for q in sents for w in q.split()]
    try:
        import faster_whisper
        T,ok,miss=align_whisper(words,whisper_words(wav,o.whisper));info=dict(method="whisper",words_heard=round(ok,3),not_heard=miss)
    except ImportError:
        T=align_pauses(sents,x);info=dict(method="pauses",words_heard=None,not_heard=None)
    T=snap(T,words,x)
    D={k.split()[0]:(k.split(),v) for k,v in J.get("display",{}).items()}
    i=0;L=[]
    for l in S:
        Q=[]
        for q in l:
            ws=q.split();W=[];k=0
            while k<len(ws):
                h=D.get(norm(ws[k]))
                if h and [norm(z) for z in ws[k:k+len(h[0])]]==h[0]:
                    m=len(h[0]);tail=re.search(r"[.,?!]*$",ws[k+m-1])[0];W.append(dict(w=h[1]+tail,t=round(T[i+k][0],3),e=round(T[i+k+m-1][1],3)));k+=m
                else:W.append(dict(w=ws[k],t=round(T[i+k][0],3),e=round(T[i+k][1],3)));k+=1
            Q.append(dict(t=W[0]["t"],d=round(W[-1]["e"]-W[0]["t"],3),s=q,words=W));i+=len(ws)
        L.append(dict(t=Q[0]["t"],d=round(Q[-1]["t"]+Q[-1]["d"]-Q[0]["t"],3),s=" ".join(l),q=Q))
    json.dump(dict(lines=L,total=round(len(x)/SR+.35,2),highlight=J.get("highlight",[]),timing=info),open(f"{o.work}/tl.json","w"),indent=1)
    print(json.dumps(info),"duration",round(len(x)/SR+.35,2),"s")
