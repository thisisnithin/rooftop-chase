import subprocess,numpy as np,sys,os
def load(p,ch=2):
    o=subprocess.run(['ffmpeg','-v','error','-i',p,'-f','f32le','-ac',str(ch),'-ar','48000','-'],capture_output=True)
    if o.returncode: print(p,o.stderr[:200]); return np.zeros((1,ch))
    return np.frombuffer(o.stdout,'f4').reshape(-1,ch).astype(float)
if __name__=='__main__':
    d=sys.argv[1]
    print('%-22s %6s %6s %6s %6s %6s %7s %5s %s'%('name','s','peak','rms','width','centHz','dc','jump','env per 1/20 (dB)'))
    for f in sorted(os.listdir(d)):
        if f.endswith(('.opus','.wav')):
            x=load(d+'/'+f); m=x.mean(1); n=len(m)
            db=lambda v:20*np.log10(max(v,1e-7))
            env=[db(np.sqrt((q**2).mean())) for q in np.array_split(m,20)]
            sp=np.abs(np.fft.rfft(m*np.hanning(n)))**2; fr=np.fft.rfftfreq(n,1/48000)
            side=(x[:,0]-x[:,1])/2
            jump=abs(m[0]-m[-1])/(np.abs(np.diff(m)).max()+1e-9)
            print('%-22s %6.2f %6.1f %6.1f %6.1f %6.0f %7.4f %5.2f %s'%(f.rsplit('.',1)[0],n/48000,db(abs(x).max()),db(np.sqrt((m**2).mean())),db(np.sqrt((side**2).mean())),(sp*fr).sum()/sp.sum(),m.mean(),jump,' '.join('%d'%e for e in env)))
