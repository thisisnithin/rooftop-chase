import subprocess, json, math, os, wave, sys, numpy as np
W=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')+'/'; O='C:/Users/nithi/Documents/Unreal Projects/ClaudeGame-Build/For Twitter/'; SRC=O+'2 Krrish chase - full, 2 min 13.mp4'; A='C:/Users/nithi/Documents/Unreal Projects/ClaudeGame/ArtSource/Audio/Chase/'
OUT=sys.argv[1]; SR=48000
# (starts at, source from, speed, join into it: kind and seconds). Joins are centred on the start.
C=[(0.0,None,1,'cut',0),(0.9,1.4,1,'fade',1.4),(4.4,5.7,1,'fadeblack',.7),(8.1,10.05,1,'fade',.7),(12.35,None,1,'fade',.45),
 (12.8,14.60,1,'cut',0),(15.2,20.8,1,'cut',0),(16.8,23.6,1,'cut',0),(18.4,25.6,1,'cut',0),(20.0,30.2,1,'cut',0),(21.6,39.55,1,'cut',0),(23.2,46.3,1,'cut',0),(24.4,49.6,1,'cut',0),
 (25.6,53.2,1,'fade',.4),(28.8,68.6,1,'fade',.4),(32.0,88.9,1,'fade',.3),(34.4,99.6,1,'cut',0),(35.6,104.6,1,'cut',0),(36.8,108.8,1,'cut',0),
 (38.4,110.42,.5,'cut',0),(41.4,111.92,1,'cut',0),(48.4,None,1,'fade',1.6)]
END=54.4; F=60
clips=[]; inputs=[]; flt=[]
for i,(t,s,sp,k,d) in enumerate(C):
    nxt=C[i+1] if i+1<len(C) else (END,None,1,'cut',0); a=t-(d/2 if d else 0); b=nxt[0]+(nxt[4]/2 if nxt[4] else 0); n=round((b-a)*F)
    if s is None: flt.append('color=black:s=1920x1080:r=60,format=yuv420p,trim=end_frame=%d,setpts=PTS-STARTPTS,settb=1/60[c%d]'%(n,i))
    else:
        s0=s-(t-a)*sp; j=len(inputs); inputs+=['-ss','%.4f'%s0,'-t','%.4f'%((b-a)*sp+.3),'-i',SRC]; j=sum(x=='-i' for x in inputs)-1
        flt.append('[%d:v]setpts=(PTS-STARTPTS)/%g,fps=60,trim=end_frame=%d,setpts=PTS-STARTPTS,eq=gamma=1.13:contrast=1.03:saturation=1.08,drawbox=0:0:iw:124:black:fill,drawbox=0:ih-124:iw:124:black:fill,format=yuv420p,settb=1/60[c%d]'%(j,sp,n,i))
    clips.append((a,b,n))
last='c0'; L=clips[0][2]
for i in range(1,len(C)):
    k,d=C[i][3],C[i][4]
    if d: dn=round(d*F); flt.append('[%s][c%d]xfade=transition=%s:duration=%.5f:offset=%.5f,settb=1/60[j%d]'%(last,i,k,dn/F,(L-dn)/F,i)); L+=clips[i][2]-dn
    else: flt.append('[%s][c%d]concat=n=2:v=1:a=0,settb=1/60[j%d]'%(last,i,i)); L+=clips[i][2]
    last='j%d'%i
FB,FL="C\\:/Windows/Fonts/bahnschrift.ttf","C\\:/Windows/Fonts/segoeuil.ttf"
def text(t,font,size,x,y,a,b,fi,fo): return "drawtext=fontfile='%s':text='%s':fontsize=%d:fontcolor=white:x=%s:y=%s:alpha='if(between(t,%g,%g),min(1,min((t-%g)/%g,(%g-t)/%g)),0)'"%(font,t,size,x,y,a,b,a,fi,b,fo)
sp=lambda s,n=1:(' '*n).join(s)
flt.append('[%s]'%last+','.join([text(sp('SINGAPORE',2),FL,42,'(w-text_w)/2','996',1.7,4.1,.7,.5),text(sp('KRRISH',2),FB,150,'(w-text_w)/2','430',49.2,53.6,.7,1.1),text(sp('A FAN-MADE GAME',1),FL,46,'(w-text_w)/2','612',49.9,53.6,.7,1.1)])+'[v]')
print('picture',round(L/F,2),'s')
# --- sound -------------------------------------------------------------------------------------------------------------
N=int(END*SR); mix=np.zeros((N,2)); db=lambda v:10**(v/20)
def wav(n):
    w=wave.open(A+'S_'+n+'.wav'); x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,w.getnchannels())/32768; return np.repeat(x,2,1) if x.shape[1]==1 else x
def put(n,t,g=0,frm=0,to=None,fi=.005,fo=.03,loop=False,pan=0,rate=1):
    x=wav(n)
    if rate!=1: i=np.arange(0,len(x)-1,rate); x=np.stack([np.interp(i,np.arange(len(x)),x[:,c]) for c in (0,1)],1)
    ln=(to-frm) if to is not None else len(x)/SR-frm; m=int(ln*SR); a=int(frm*SR); x=np.concatenate([x]*(1+(a+m)//len(x))) if loop else x; x=x[a:a+m].copy(); m=len(x)
    e=np.ones(m); p,q=min(m,int(fi*SR)),min(m,int(fo*SR)); e[:p]*=np.linspace(0,1,p)**1.5; e[m-q:]*=np.linspace(1,0,q)**1.5; x*=e[:,None]*db(g); x[:,0]*=min(1,1-pan); x[:,1]*=min(1,1+pan)
    s=int(t*SR); x=x[:max(0,N-s)]; mix[s:s+len(x)]+=x
put('RainRoof_Loop',0,-5,0,12.5,fi=1.2,fo=.35,loop=True); put('WindHigh_Loop',.4,-7,0,12.1,fi=2,fo=.5,loop=True); put('City_Loop',.6,-8,0,4.2,fi=1,fo=1)
put('ThunderFar_2',1.9,2,fo=2); put('ThunderNear_2',6.0,-1,fo=1.5); put('ThunderFar_1',7.3,0,0,4.6,fo=1.2); put('Rotor_Loop',7.9,-9,0,4.4,fi=1.2,fo=.4); put('Turbine_Loop',7.9,-14,0,4.4,fi=1.2,fo=.4)
put('MusicChase_Loop',0,-7,0,12.35,fi=3,fo=.35)
put('StompCharge_Loop',10.9,-9,0,1.35,fi=1,fo=.12); put('StompLaunch',12.8,1.5); put('ThunderNear_1',12.85,-8,fo=3); put('ThunderNear_1',9.6,-5,0,2.6,fo=1.6)
put('MusicChase_Loop',12.8,1.5,12.8,25.62,fi=.004,fo=.03); put('MusicChase_Loop',25.6,1.5,38.4,51.2,fi=.004,fo=.05)
put('RainRoof_Loop',12.8,-9,0,25.6,loop=True); put('Coat_Loop',12.9,-11,0,25.4,loop=True,fi=.3); put('FallWind_Loop',12.9,-10,0,2.3,fi=.2,fo=.2)
# steps and landings, from where he really was
plan=json.load(open('C:/Users/nithi/Documents/Unreal Projects/ClaudeGame/Saved/Chase/plan.json')); log=json.loads(open('C:/Users/nithi/AppData/Local/Temp/claude/s/694855720433/scratchpad/bot/movie2/log.json').read()); ground=[]
for r in log['roofs'][1:]: land=14.6+r[2]; run=max(.2,(plan[r[0]]['len']-r[3]-2)/max(15,r[4]/3.6)); ground.append((land,land+run))
k=0
for i,(t,s,spd,_,_) in enumerate(C[5:19]):
    e=C[6+i][0]; f0,f1=s,s+(e-t)
    for a,b in ground:
        if f0-.02<=a<f1-.1: put('Land_1' if k%2 else 'Land_2',t+a-f0,-5); k+=1
        if f0<b<f1-.1: put('Leap',t+b-f0,-5)
        q=a+.33
        while q<b:
            if f0<q<f1-.05: put('Step_%d'%(1+k%8),t+q-f0,-8,pan=.12*(-1)**k); k+=1
            q+=.31
for q in range(5): put('WallStep_%d'%(1+q%3),21.75+.29*q,-5)
for q in range(4): put('WallStep_%d'%(1+q%3),23.35+.29*q,-5)
for t in (25.7,28.9): put('RopeCatch',t,-2); put('RopeStrain_Loop',t+.1,-9,0,1.5,fo=.4); put('FallWind_Loop',t,-9,0,3,fi=.5,fo=.6)
put('ThunderNear_2',34.8,-4,fo=2); put('StompCharge_Loop',37.0,-6,0,1.38,fi=.9,fo=.03)
# the last leap: the music is gone, only air
put('StompLaunch',38.4,2.5); put('ThunderNear_1',39.3,-2,fo=2); put('FallWind_Loop',38.6,-5,0,3.4,fi=1.2,fo=.25); put('Coat_Loop',38.8,-9,0,3,fi=.6,fo=.2,rate=.6)
GRAB=41.9; put('Grab',GRAB-.02,3); put('MusicEnd',GRAB-1.2,3.5); put('CoatSnap_1',GRAB+.1,-4)
put('Rotor_Loop',40.2,-6,0,9.2,fi=1.6,fo=2.6,loop=True); put('RotorSlap_Loop',41.2,-11,0,8,fi=.6,fo=2.6); put('RainRoof_Loop',41.4,-10,0,END-41.4,fi=1,fo=2.2); put('WindHigh_Loop',41.6,-9,0,END-41.6,fi=1,fo=2.4)
put('ThunderFar_2',48.9,1,0,5.4,fo=2.2); put('Land_1',49.25,-6,rate=.6)
w=wave.open(W+'mix.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); pk=abs(mix).max(); w.writeframes((mix/pk*.98*32767).astype('<i2').tobytes()); w.close()
r=subprocess.run(['ffmpeg','-hide_banner','-i',W+'mix.wav','-af','ebur128','-f','null','-'],capture_output=True,text=True).stderr; I=float(r.split('I:')[-1].split('LUFS')[0]); g=-14-I; print('loudness',I,'gain',round(g,1))
open(W+'graph.txt','w',encoding='utf-8').write(';\n'.join(flt)+';\n[%d:a]volume=%.2fdB,alimiter=limit=0.84:attack=3:release=80:level=false,aresample=48000[a]'%(sum(x=='-i' for x in inputs),g))
cmd=['ffmpeg','-v','error','-y']+inputs+['-i',W+'mix.wav','-/filter_complex',W+'graph.txt','-map','[v]','-map','[a]','-t','%g'%END,'-c:v','libx264','-preset','medium','-crf','16','-maxrate','24M','-bufsize','40M','-pix_fmt','yuv420p','-profile:v','high','-g','60','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart','-c:a','aac','-b:a','256k',OUT]
e=subprocess.run(cmd,capture_output=True,text=True); print(e.returncode,e.stderr[-1500:])
