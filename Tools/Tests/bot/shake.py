import json,sys,math
F=json.load(open(sys.argv[1])); h=[f for f in F if f[7]]; t0=h[0][0]; h=[f for f in h if f[0]>t0+0.8]
def wobble(get):
    """How far each frame sits off a smooth curve through its neighbours, judged by real time."""
    r=[]
    for i in range(3,len(h)-3):
        pts=[(h[j][0]-h[i][0],get(h[j])) for j in range(i-3,i+4) if j!=i]; e=0
        for z in range(3):
            A=[[0]*4 for _ in range(3)]
            for x,s in pts:
                b=[1,x*50,(x*50)**2]
                for q in range(3):
                    for w in range(3): A[q][w]+=b[q]*b[w]
                    A[q][3]+=b[q]*s[z]
            for q in range(3):
                pv=max(range(q,3),key=lambda k:abs(A[k][q])); A[q],A[pv]=A[pv],A[q]
                for k in range(3):
                    if k!=q and A[q][q]: m=A[k][q]/A[q][q]; A[k]=[a-m*b for a,b in zip(A[k],A[q])]
            e+=(get(h[i])[z]-A[0][3]/A[0][0])**2
        r.append(math.sqrt(e))
    r.sort(); return 'mean %.2f p99 %.2f max %.2f'%(sum(r)/len(r),r[int(len(r)*.99)],r[-1])
d=lambda a,b:(lambda x:[p-q for p,q in zip(x[a],x[b])])
print('fps',round(len(h)/(h[-1][0]-h[0][0])),'| cm: hand-bar',wobble(d(4,3)),'| foot-bar',wobble(d(5,3)),'| body-heli',wobble(d(1,2)),'| body-cam',wobble(d(1,6)),'| heli-cam',wobble(d(2,6)))
if len(sys.argv)>2:
    i=[k for k,f in enumerate(F) if f[7]][0]
    for f in F[i-3:i+40:int(sys.argv[2])]: print(f[0],'body',f[1],'heli',f[2],'hand-bar',[round(a-b) for a,b in zip(f[4],f[3])],'yaw',f[10])