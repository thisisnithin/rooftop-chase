import numpy as np, math
class Bvh:
    def __init__(s, path):
        t=open(path).read().split(); s.names=[];s.par=[];s.off=[];s.chan=[];st=[];i=0;cur=-1
        while t[i]!='MOTION':
            k=t[i]
            if k in('ROOT','JOINT'): s.names.append(t[i+1]); s.par.append(st[-1] if st else -1); s.off.append([0,0,0]); s.chan.append([]); cur=len(s.names)-1; i+=2
            elif k=='End': s.names.append(s.names[cur]+'_End'); s.par.append(cur); s.off.append([0,0,0]); s.chan.append([]); cur=len(s.names)-1; i+=2
            elif k=='{': st.append(cur); i+=1
            elif k=='}': st.pop(); cur=st[-1] if st else -1; i+=1
            elif k=='OFFSET': s.off[cur]=[float(v) for v in t[i+1:i+4]]; i+=4
            elif k=='CHANNELS': n=int(t[i+1]); s.chan[cur]=t[i+2:i+2+n]; i+=2+n
            else: i+=1
        s.n=int(t[i+2]); s.dt=float(t[i+5]); s.m=np.array(t[i+6:],float).reshape(s.n,-1); s.off=np.array(s.off)
    def pos(s,f):
        row=s.m[f]; c=0; R=[];P=[]
        for j,ch in enumerate(s.chan):
            r=np.eye(3); o=s.off[j].copy()
            for h in ch:
                v=row[c]; c+=1
                if h.endswith('position'): o['XYZ'.index(h[0])]+=v
                else:
                    a=math.radians(v); q=np.eye(3); x='XYZ'.index(h[0]); y,z=(x+1)%3,(x+2)%3
                    q[y,y]=q[z,z]=math.cos(a); q[y,z]=-math.sin(a); q[z,y]=math.sin(a); r=r@q
            p=s.par[j]
            if p<0: R.append(r);P.append(o)
            else: P.append(P[p]+R[p]@o); R.append(R[p]@r)
        return np.array(P),R
def line(im,a,b,col):
    n=int(max(abs(b[0]-a[0]),abs(b[1]-a[1]))*1.5)+2
    for u in np.linspace(0,1,n):
        x=int(a[0]+(b[0]-a[0])*u); y=int(a[1]+(b[1]-a[1])*u)
        if 1<=x<im.shape[1]-1 and 1<=y<im.shape[0]-1: im[y:y+2,x:x+2]=col
def save(im,path):
    import bpy
    h,w=im.shape[:2]; I=bpy.data.images.new('o',w,h); a=np.ones((h,w,4),np.float32); a[:,:,:3]=im[::-1]; I.pixels.foreach_set(a.ravel()); I.filepath_raw=path; I.file_format='PNG'; I.save()
