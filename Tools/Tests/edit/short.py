import subprocess, json, math, os, wave, sys, numpy as np
W=os.path.dirname(os.path.abspath(__file__)).replace('\\','/')+'/'; B=W+'../bot/'; A='C:/Users/nithi/Documents/Unreal Projects/ClaudeGame/ArtSource/Audio/Chase/'; OUT=sys.argv[1]; SR=48000; F=24
run=B+sys.argv[2]+'/f/%04d.png'; names=json.load(open(B+sys.argv[2]+'/log.json'))['shots']; first={k:names.index(k) for k in 'acdeg'}; count={k:names.count(k) for k in 'acdeg'}; print(count)
fly=B+'fly2/ScreenShot%05d.png'
g0=int(sys.argv[3]) if len(sys.argv)>3 else 0
# (picture, first frame, frames, join into it, frames of the join)
C=[(fly,96,72,None,0),(B+'mask1/f/%04d.png',62,40,'fade',12),(run,first['c'],96,None,0),(run,first['d'],count['d'],None,0),(run,first['e']+4,min(52,count['e']-6),None,0),(run,first['g']+g0,count['g']-g0,'fade',5)]
inputs=[]; flt=[]; L=0; at=[]; last=None
for i,(p,s,n,k,d) in enumerate(C):
    inputs+=['-framerate','24','-start_number',str(s),'-t','%.4f'%(n/F),'-i',p]
    flt.append("[%d:v]%sscale=1920:1080,crop=1920:816:0:%d,format=yuv420p,setsar=1,settb=1/24,fps=24[c%d]"%(i,'eq=gamma=1.05,' if i==0 else 'eq=gamma=1.10:contrast=1.02:saturation=1.06,',170 if i==0 else 132,i))
    if last is None: last='c0'; at.append(0); L=n
    else:
        if k: flt.append('[%s][c%d]xfade=transition=%s:duration=%.5f:offset=%.5f,settb=1/24[j%d]'%(last,i,k,d/F,(L-d)/F,i)); at.append((L-d)/F); L+=n-d
        else: flt.append('[%s][c%d]concat=n=2:v=1:a=0,settb=1/24[j%d]'%(last,i,i)); at.append(L/F); L+=n
        last='j%d'%i
end=L/F; END=end+2.4; print('cuts',[round(q,2) for q in at],'pictures end',round(end,2),'film',round(END,2))
FB,FL="C\\:/Windows/Fonts/bahnschrift.ttf","C\\:/Windows/Fonts/segoeuil.ttf"
def text(t,font,size,y,a,b,fi,fo): return "drawtext=fontfile='%s':text='%s':fontsize=%d:fontcolor=white:x=(w-text_w)/2:y=%d:alpha='if(between(t,%g,%g),min(1,min((t-%g)/%g,(%g-t)/%g)),0)'"%(font,t,size,y,a,b,a,fi,b,fo)
sp=lambda s,n=1:(' '*n).join(s)
flt.append("[%s]tpad=stop_mode=add:stop_duration=2.6:color=black,fade=t=in:d=0.9,fade=t=out:st=%.3f:d=1.3,pad=1920:1080:0:132:black,%s,%s[v]"%(last,end-1.3,text(sp('KRRISH',2),FB,140,440,end-.15,END-.1,.6,.7),text('A FAN-MADE GAME',FL,40,612,end+.2,END-.1,.6,.7)))
N=int(END*SR); mix=np.zeros((N,2)); db=lambda v:10**(v/20)
def wav(n): w=wave.open(A+'S_'+n+'.wav'); x=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,w.getnchannels())/32768; return np.repeat(x,2,1) if x.shape[1]==1 else x
def put(n,t,g=0,frm=0,to=None,fi=.005,fo=.03,loop=False,rate=1):
    x=wav(n)
    if rate!=1: i=np.arange(0,len(x)-1,rate); x=np.stack([np.interp(i,np.arange(len(x)),x[:,c]) for c in (0,1)],1)
    m=int(((to-frm) if to is not None else len(x)/SR-frm)*SR); a=int(frm*SR)
    if loop: x=np.concatenate([x]*(1+(a+m)//len(x)))
    x=x[a:a+m].copy(); m=len(x); e=np.ones(m); p,q=min(m,int(fi*SR)),min(m,int(fo*SR)); e[:p]*=np.linspace(0,1,p)**1.5; e[m-q:]*=np.linspace(1,0,q)**1.5; x*=e[:,None]*db(g); s=int(t*SR); x=x[:max(0,N-s)]; mix[s:s+len(x)]+=x
c,d,e,g=at[2:6]; grab=g+float(sys.argv[4] if len(sys.argv)>4 else 3.9)
put('City_Loop',0,-4,0,at[1]+.6,fi=.9,fo=.8); put('WindHigh_Loop',0,-7,0,c,fi=1.2,fo=.25); put('Rotor_Loop',.4,-15,0,3.2,fi=1.6,fo=1.0); put('ThunderFar_2',.9,0,fo=2)
put('RainRoof_Loop',at[1],-7,0,END-at[1],fi=.5,fo=2.2,loop=True); put('ThunderNear_2',at[1]+.35,-2,fo=1.5); put('StompCharge_Loop',c-1.15,-9,0,1.13,fi=.9,fo=.04)
put('StompLaunch',c-.02,0); put('MusicChase_Loop',c,1.5,38.4,38.4+(g-c)+.05,fi=.004,fo=.12); put('Coat_Loop',c,-11,0,g-c,loop=True,fi=.1)      # the drums start on the cut, and the picture never cuts again without reason
for i in range(int((e-c)/.30)):
    t=c+.1+i*.30; u=t-c
    if not(1.0<u<1.9 or 3.15<u<3.9): put('Step_%d'%(1+i%8),t,-9)
for t in (c+1.0,c+3.15): put('Leap',t,-6)
for t in (c+1.9,c+3.9): put('Land_2',t,-6)
put('RopeStrain_Loop',e,-7,0,1.2,fo=.5); put('FallWind_Loop',e,-7,0,g-e,fi=.3,fo=.2)
put('StompLaunch',g-.05,2); put('ThunderNear_1',g+.1,-4,fo=3); put('FallWind_Loop',g,-6,0,grab-g+.1,fi=.8,fo=.2,loop=True); put('Rotor_Loop',g+.8,-6,0,END-g-.8,fi=grab-g,fo=2.4,loop=True); put('RotorSlap_Loop',grab-.6,-12,0,END-grab,fi=.8,fo=2.2,loop=True)
put('Grab',grab-.02,3); put('MusicEnd',grab-1.2,4.5); put('CoatSnap_1',grab+.15,-5); put('WindHigh_Loop',grab,-9,0,END-grab,fi=.8,fo=2)
w=wave.open(W+'mixs.wav','wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix/abs(mix).max()*.98*32767).astype('<i2').tobytes()); w.close()
r=subprocess.run(['ffmpeg','-hide_banner','-i',W+'mixs.wav','-af','ebur128','-f','null','-'],capture_output=True,text=True).stderr; I=float(r.split('I:')[-1].split('LUFS')[0])
open(W+'graphs.txt','w',encoding='utf-8').write(';\n'.join(flt)+';\n[%d:a]volume=%.2fdB,alimiter=limit=0.84:attack=3:release=80:level=false,aresample=48000[a]'%(len(C),-14-I))
r=subprocess.run(['ffmpeg','-v','error','-y']+inputs+['-i',W+'mixs.wav','-/filter_complex',W+'graphs.txt','-map','[v]','-map','[a]','-t','%g'%END,'-c:v','libx264','-preset','slow','-crf','14','-maxrate','24M','-bufsize','40M','-pix_fmt','yuv420p','-profile:v','high','-g','48','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart','-c:a','aac','-b:a','256k',OUT],capture_output=True,text=True); print(r.returncode,r.stderr[-1200:])
