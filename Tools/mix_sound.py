import numpy as np,sys,os,wave
from sound_sheet import load
SR=48000; R='../raw/'; OUT='../out/'; os.makedirs(OUT,exist_ok=True); rng=np.random.default_rng(7)
db=lambda v:10**(v/20)
def filt(x,lo=None,hi=None,order=2):
    n=len(x); X=np.fft.rfft(x,axis=0); f=np.fft.rfftfreq(n,1/SR)[:,None]; g=np.ones_like(f)
    if lo: g=g/np.sqrt(1+(lo/np.maximum(f,1e-3))**(2*order))
    if hi: g=g/np.sqrt(1+(f/hi)**(2*order))
    return np.fft.irfft(X*g,n,axis=0)
def get(n,a=0,b=None,mono=True):
    x=load(R+n+'.opus'); x=x[int(a*SR):int(b*SR) if b else None]
    if mono: x=x.mean(1,keepdims=True)
    return x-x.mean(0)
def pitch(x,semi):
    r=2**(semi/12); n=int(len(x)/r); return np.stack([np.interp(np.arange(n)*r,np.arange(len(x)),x[:,c]) for c in range(x.shape[1])],1)
def fade(x,i=.002,o=.03):
    x=x.copy(); a,b=int(i*SR),int(o*SR); x[:a]*=np.linspace(0,1,a)[:,None]; x[-b:]*=(np.cos(np.linspace(0,np.pi,b))*.5+.5)[:,None]; return x
def trim(x,pre=.004,top=-34,tail=-58):
    e=np.abs(x).max(1); p=e.max(); i=np.argmax(e>p*db(top)); j=len(e)-np.argmax(e[::-1]>p*db(tail)); return x[max(0,i-int(pre*SR)):j]
def loop(x,s=1.5):
    n=int(s*SR); t=np.linspace(0,np.pi/2,n)[:,None]; y=x[:-n].copy(); y[:n]=x[:n]*np.sin(t)+x[-n:]*np.cos(t); return y
def beat_loop(x,s=.3,find=1.2):      # the end is cut where its beats fall on those of the start
    n=int(s*SR); w=SR; m=filt(np.abs(filt(x,20,900).mean(1,keepdims=True)),3,30)[:,0]; a=m[SR//4:SR//4+w]; L=len(m); best=(-2,0)
    for p in range(L-w-SR//4-int(find*SR),L-w-SR//4,48):
        c=np.corrcoef(a,m[p:p+w])[0,1]
        if c>best[0]: best=(c,p)
    print('beat match',round(float(best[0]),2)); return loop(x[:best[1]-SR//4+n],s)          # sample best+t sounds like sample SR/4+t
def level(x,win=8.,most=40.):      # evens out slow swells, wrapping round so a loop stays a loop
    n=len(x); f=np.fft.rfftfreq(n,1/SR); p=np.fft.irfft(np.fft.rfft((x**2).mean(1))*np.exp(-(f*win/2)**2),n); g=np.sqrt(p.mean()/np.maximum(p,p.mean()*1e-3)); return x*np.clip(g,1/db(most),db(most))[:,None]
def kw(x):
    X=np.fft.rfft(x,axis=0); f=np.fft.rfftfreq(len(x),1/SR)[:,None]; g=(f**2/(f**2+38.**2))*(1+(db(4)-1)/(1+(1500/np.maximum(f,1))**2)); return np.fft.irfft(X*g,len(x),axis=0)
def loud(x,win=None):
    p=(kw(x)**2).sum(1)*(2 if x.shape[1]==1 else 1)
    if win: c=np.cumsum(np.r_[np.zeros(1),np.pad(p,(0,int(win*SR)))]); w=int(win*SR); p=(c[w:]-c[:-w]).max()/w
    else: p=p.mean()
    return -.691+10*np.log10(p+1e-12)
def limit(x,top,wrap):
    c=db(top); a=np.abs(x).max(1); g=np.minimum(1,c/np.maximum(a,1e-9)); w=240
    q=np.pad(g,w,mode='wrap' if wrap else 'edge'); m=np.lib.stride_tricks.sliding_window_view(q,w+1).min(1); m=np.convolve(m,np.ones(w+1)/(w+1),'valid'); m=m[:len(x)] if len(m)>=len(x) else np.pad(m,(0,len(x)-len(m)),mode='edge'); return x*m[:,None]
info=[]
def save(name,x,target,is_loop=False,win=.4,top=-1.5):
    x=x-x.mean(0)
    if not is_loop: x=filt(np.pad(x,((SR//4,SR),(0,0))),22)[SR//4:SR//4+len(x)]; x=fade(x,.0015,min(.06,len(x)/SR/4))
    for _ in range(3): x=limit(x*db(np.clip(target-loud(x,None if is_loop else win),-60,60)),top,is_loop)
    y=np.clip(np.round(x*32767+(rng.random(x.shape)-rng.random(x.shape))*.5),-32768,32767).astype('<i2')
    with wave.open(OUT+'S_'+name+'.wav','wb') as w: w.setnchannels(x.shape[1]); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
    info.append((name,len(x)/SR,x.shape[1],loud(x,None if is_loop else win)))
def mix(*p):
    n=max(int(at*SR)+len(x) for x,g,at in p); o=np.zeros((n,max(x.shape[1] for x,_,_ in p)))
    for x,g,at in p: i=int(at*SR); o[i:i+len(x)]+=x*db(g)
    return o
unit=lambda x:x/np.abs(x).max()
# --- beds, stereo
def sfx():
    a,b=get('Rain_Loop_a',mono=False),get('Rain_Loop_b',mono=False)[:20*SR]; save('RainRoof_Loop',level(loop(mix((b,0,0),(filt(a,900),-1,0)),1.5),6),-20,True)
    w=get('Wind_Loop_b',mono=False); l=get('Wind_Loop_a',mono=False)[:len(w)]; save('WindHigh_Loop',level(loop(mix((filt(w,45),0,0),(filt(level(l,6),35,160),-9,0)),2.5),10,5),-20,True)
    save('City_Loop',level(loop(filt(get('City_Loop_b',mono=False),40),2.5),5),-20,True)
    save('FallWind_Loop',level(loop(filt(get('FallWind_Loop_b',mono=False),35),1.5),3),-18,True)
    # --- loops with a place
    save('Rotor_Loop',level(beat_loop(filt(get('RotorClose_Loop_a'),25)),5),-17,True)
    save('RotorSlap_Loop',level(beat_loop(filt(get('RotorClose_Loop_b'),120)),5),-18,True)
    save('Turbine_Loop',level(loop(filt(get('Turbine_Loop_a'),250),1.5),5),-20,True)
    save('Coat_Loop',level(loop(filt(get('Coat_Loop_b'),50),.8),4),-19,True)
    save('RopeStrain_Loop',level(loop(filt(get('RopeStrain_Loop_b'),70),.6),3,9),-20,True)
    c,d=get('StompCharge_Loop_b',2.1),get('StompCharge_Loop_a',2.1); save('StompCharge_Loop',level(loop(mix((filt(c,45),0,0),(filt(d,28,300),-8,0)),.8),1.5),-18,True)
    # --- one-shots
    save('ThunderNear_1',trim(get('ThunderNear_c')),-9); save('ThunderNear_2',trim(get('ThunderNear_a',1.0)),-9)
    save('ThunderFar_1',trim(get('ThunderFar_b')),-17); f=trim(get('ThunderFar_a')); save('ThunderFar_2',mix((f,0,0),(unit(filt(get('ThunderNear_b',1.2),60,420)),-15,.6)),-17)
    steps=[('Steps_a',3.77),('Steps_a',4.97),('Steps_a',6.22),('Steps_b',1.73),('Steps_b',3.565),('Steps_b',5.39),('Steps_c',1.85),('Steps_c',6.025)]
    body=filt(trim(get('LandWater_b')),40,170)[:int(.16*SR)]
    for i,(n,t) in enumerate(steps): x=trim(get(n,t-.03,t+.52),.003,-20,-45)[:int(.5*SR)]; x=fade(x,.001,.12); save('Step_%d'%(i+1),mix((unit(x),0,0),(fade(unit(body),.001,.08),-11,0)),-16,win=.1,top=-2)
    save('Land_1',mix((trim(get('LandWater_a')),0,0),(filt(trim(get('StompLaunch_a')),28,140)[:int(.9*SR)],-9,0)),-13,win=.2)
    save('Land_2',mix((trim(get('LandWater_b')),0,0),(filt(get('LandWater_a',.45),500),-9,.05)),-13,win=.2)
    save('Plunge',trim(get('WaterPlunge_a')),-13)
    s=get('WaterSlide_a',.05,2.0); t=np.arange(len(s))[:,None]/SR; save('WaterSlide',s*np.minimum(1,t/.03)*np.exp(-t*1.1)*np.clip((1.95-t)/.6,0,1),-17,win=.2)
    a,b=trim(get('StompLaunch_a')),trim(get('StompLaunch_b')); save('StompLaunch',mix((unit(a),0,0),(unit(b),-2,.004),(unit(filt(trim(get('LandWater_a')),700)),-10,.18)),-9,win=.4)
    save('CoatSnap_1',trim(get('CoatSnap_a')),-18,win=.1); save('CoatSnap_2',trim(get('CoatSnap_b')),-18,win=.1)
    save('Leap',trim(get('Leap_a')),-18,win=.2); save('RopeThrow',mix((fade(unit(get('RopeThrow_b',.03,.40)),.02,.12),0,0),(fade(unit(get('RopeThrow_a',.0,.45)),.05,.2),-10,.05)),-17,win=.2)
    clank=trim(get('GrabMetal_a')); save('RopeCatch',mix((pitch(unit(clank),5),0,0),(fade(unit(trim(get('RopeCatch_d',0,.95),top=-20)),.002,.6),-8,.02),(pitch(unit(trim(get('GrabMetal_b'))),3),-9,0)),-15,win=.1)
    save('Grab',mix((unit(trim(get('GrabMetal_b'))),0,0),(unit(clank),-5,.006)),-11,win=.2)
    for i,(n,t) in enumerate((('WallSteps_a',.195),('WallSteps_a',.965),('WallSteps_a',3.805))): save('WallStep_%d'%(i+1),fade(trim(get(n,t-.03,t+.4),.003,-20,-45),.001,.1),-17,win=.1,top=-2)
# --- the music: 150 beats a minute, D minor, 36 bars, every note placed by hand from single recorded hits
BPM=150.; BEAT=60/BPM; S16=BEAT/4
def tone(n,semi=0,a=0,b=None,g=0,lo=None,hi=None):
    x=pitch(trim(get(n,a,b),.002),semi); x=filt(np.pad(x,((0,2400),(0,0))),lo,hi)[:len(x)] if lo or hi else x; return fade(unit(x),.0008,.04)*db(g)
def hall(x,sec=1.9,wrap=False,wet=-13):
    n=int(sec*SR); t=np.arange(n)/SR; h=rng.standard_normal((n,2))*np.exp(-t*6.9/sec)[:,None]; h[:int(.018*SR)]=0; h=filt(h,180,5200,1); h/=np.sqrt((h**2).sum(0)); L=len(x) if wrap else len(x)+n
    return np.pad(x,((0,L-len(x)),(0,0)))+np.fft.irfft(np.fft.rfft(x,L,axis=0)*np.fft.rfft(h,L,axis=0),L,axis=0)*db(wet)
def music():
    BARS=36; N=int(round(BARS*4*BEAT*SR)); dry=np.zeros((N,2))
    def put(x,at,g=0,pan=0,human=.003):
        i=int((at+rng.normal(0,human))*SR)%N; k=np.arange(i,i+len(x))%N; a=(pan+1)*np.pi/4; v=db(g+rng.normal(0,.7)); np.add.at(dry[:,0],k,x[:,0]*np.cos(a)*v*1.41); np.add.at(dry[:,1],k,x[:,0]*np.sin(a)*v*1.41)
    low=tone('M_StringStab_c',-.09,lo=45); bite=tone('M_StringStab_a',1.96,lo=120)
    S={}
    def string(s):
        if s not in S: n=int(.34*SR); a=np.zeros((n,1)); 
        if s not in S:
            for y,g in ((pitch(low,s),0),(pitch(bite,s+12),-5),(pitch(low,s+12.06),-7)): y=y[:n]; a[:len(y)]+=y*db(g)
            S[s]=fade(a,.0008,.12)
        return S[s]
    dl=tone('M_DholLow_b',lo=45); dl2=tone('M_DholLow_a',3); dh=tone('M_DholHigh_b',5,b=.3); dh2=tone('M_DholHigh_b',8,b=.25,lo=350); tk=tone('M_Taiko_a',lo=32); na=tone('M_TablaNa_a',1.8,b=.5); ge=tone('M_TablaGe_a',-5,b=.6); mj=tone('M_Shaker_a',0,b=.5,lo=2500); br=tone('M_Brass_a',-1.02); sw=unit(get('M_Swell_a')); rl=tone('M_FrameRoll_a',lo=32)
    ost=[0,None,0,12, 0,None,1,0, 0,None,0,10, 0,8,7,None]; ost2=[0,0,12,0, 0,10,0,0, 8,0,0,7, 0,5,3,1]
    roots=[0]*8+[0,0,-4,-4,-2,-2,0,0]+[0]*4+[-4,-2,1,1]+[0,0,-4,-2,0,0,1,1,-4,-2,3,1]
    part=lambda b:'A' if b<8 else 'B' if b<16 else 'C' if b<24 else 'D'
    for b in range(BARS):
        t=b*4*BEAT; p=part(b); r=roots[b]; last=b in (7,15,23,35)
        for s in range(16):          # strings
            o=(ost2 if p=='D' or (p=='B' and b%2) else ost)[s]
            if o is not None and not (p=='C' and b<20 and s%4): put(string(r+o),t+s*S16,{'A':-9,'B':-7,'C':-10,'D':-6}[p]+(3 if s%4==0 else 0)-(2 if s%2 else 0),-.35 if o<7 else .3)
        if p!='A' or b>=4:           # taiko
            for s,g in {'A':((0,0),),'B':((0,0),(6,-5),(10,-3)),'C':((0,0),(8,-6)),'D':((0,1),(3,-6),(6,-3),(10,-2),(14,-5))}[p]: put(tk,t+s*S16,g-4,(-.25,.25)[s%4==2])
        if p in 'BD':                # dhol: a rolling chaal, long short-short long
            for s,g in ((0,0),(3,-4),(6,-2),(8,-1),(11,-4),(14,-3)): put(dl if s%8==0 else dl2,t+s*S16,g-6,-.1)
            for s,g in ((2,-3),(4,0),(5,-6),(7,-3),(10,-3),(12,0),(13,-6),(15,-2)): put(dh if s%4==0 else dh2,t+s*S16,g-9,.22)
        if p in 'ACD':               # tabla keeps talking in the quiet parts
            for s in range(16):
                q='n.gn.ngnn.gngnng'[(s+(b%2)*3)%16]
                if q!='.': put(na if q=='n' else ge,t+s*S16,(-13 if p!='D' else -18)+(2 if s%4==0 else 0),.45 if q=='n' else -.45)
        if p!='C':
            for s in (0,4,8,12) if p=='A' else range(0,16,2): put(mj,t+s*S16,-21 if s%4 else -18,.55)
        if p=='D' and b%2==0 or b in (8,12,20): put(pitch(br,r),t,-9 if p=='D' else -11,.1)
        if last:                     # a fill into the next part
            for s in range(8,16): put(dl2 if s%2 else dl,t+s*S16,-10+(s-8)*.9,-.2); put(dh2,t+s*S16+S16/2,-15+(s-8)*.9,.25)
            put(sw,t+4*BEAT-4.0,-13,0,0)
    # low strings hold underneath, joined round the end
    for n,a,b,semi,g in (('M_Drone_a',4.2,9.0,.03,-17),('M_Drone_b',5.9,9.9,.06,-13)):
        d=get(n,a,b); d=level(unit(d),1.5,8); L=len(d); h=L//2; w=np.hanning(L)[:,None]; bar=int(4*BEAT*SR)
        for k in range(N//h+1):
            if k*h>=N: break
            i=k*h; z=np.arange(i,i+L)%N; r=roots[min(BARS-1,i//bar)]; y=pitch(d,semi+(r if r in(0,) else 0)); y=np.pad(y,((0,max(0,L-len(y))),(0,0)))[:L]*w*db(g); np.add.at(dry[:,0],z,y[:,0]*(1.15 if k%2 else .85)); np.add.at(dry[:,1],z,y[:,0]*(.85 if k%2 else 1.15))
    put(rl,0,-8); put(rl,8*4*BEAT,-8); put(rl,24*4*BEAT,-6)
    x=hall(dry,2.0,True); save('MusicChase_Loop',filt(x,28),-15,True,top=-1.5)
    # the ending: everybody on one beat, then it opens to D major
    P=[]; stereo=lambda x,p:np.hstack([x*np.cos((p+1)*np.pi/4),x*np.sin((p+1)*np.pi/4)])*1.41
    st={k:v for k,v in (('br',br),)}
    def chord(at,notes,g,ln):
        for k,n in enumerate(notes):
            q=pitch(level(unit(get('M_Drone_b',5.9,9.9)),1.2,8),n+.06); q=np.vstack([q,q[::-1]])[:int(ln*SR)]; q=fade(q,.03,.75*ln*.8); P.append((stereo(q,-.6+1.2*k/max(1,len(notes)-1)),g,at))
    for at,g in ((0,-3),(.2,-6),(.4,-1),(1.2,1)):
        P.append((stereo(tk,-.1),g-2,at)); P.append((stereo(dl,.1),g-4,at)); P.append((stereo(dh,.3),g-8,at)); P.append((stereo(string(0),-.3),g-5,at))
    P.append((stereo(pitch(br,0),0),-7,0)); P.append((stereo(pitch(br,0),-.2),-3,1.2)); P.append((stereo(pitch(br,7),.3),-7,1.2)); P.append((stereo(pitch(br,12),.1),-8,1.2)); P.append((stereo(rl,0),-2,1.2)); P.append((stereo(mj,.4),-12,1.2)); P.append((stereo(sw[int(2.8*SR):],0),-9,0))
    chord(0,(0,3),-12,1.15); chord(1.2,(0,4,7,12,16),-11,4.6)
    y=hall(mix(*P),3.0,False,-9); save('MusicEnd',trim(filt(y,28),.002,-60,-55),-13)
if len(sys.argv)<2 or 's' in sys.argv[1]: sfx()
if len(sys.argv)<2 or 'm' in sys.argv[1]: music()
for i in info: print('%-18s %6.2f s  ch %d  %6.1f LUFS'%i)
