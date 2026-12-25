import json,sys,math,glob
d=sys.argv[1]; log=json.load(open(d+'/log.json')); sub=lambda a,b:[x-y for x,y in zip(a,b)]; n=lambda v:math.sqrt(sum(x*x for x in v))
for k,c in enumerate(log):
    F=json.load(open(d+'/frames_%d.json'%k)); hung=[i for i,f in enumerate(F) if f[7]]; o=[str({a:b for a,b in c['case'].items()}),'leap',c['at leap: dist, gap, to edge, charge'],'CAUGHT' if c['caught'] else 'missed']
    met=[i for i,f in enumerate(F) if f[8]]
    if met: o+=['met from %.2fs'%F[met[0]][0]]
    near=min(range(len(F)),key=lambda i:n(sub(F[i][4],F[i][3]))); o+=['nearest hand-bar cm',round(n(sub(F[near][4],F[near][3])))]
    if hung:
        i0=hung[0]; v=lambda i,j:[x/max(1e-4,F[i][0]-F[i-1][0])/100 for x in sub(F[i][j],F[i-1][j])]
        o+=['at %.2fs'%F[i0][0],'his m/s before',[round(x) for x in v(i0,1)],'after 1..12 frames',[round(n(v(i0+q,1))) for q in (1,3,6,9,12,16,24) if i0+q<len(F)],'heli m/s',[round(x) for x in v(i0,2)]]
        S=F[i0+30:]                      # settled: jitter is the frame to frame wobble that does not go anywhere
        def jit(f):
            s=[f(x) for x in S]; a=[n([s[i+1][z]-2*s[i][z]+s[i-1][z] for z in range(3)]) for i in range(1,len(s)-1)]; return round(sum(a)/len(a),2),round(max(a),2)
        o+=['shake cm mean,max: hand-bar',jit(lambda x:sub(x[4],x[3])),'foot-bar',jit(lambda x:sub(x[5],x[3])),'body-heli',jit(lambda x:sub(x[1],x[2])),'body-camera',jit(lambda x:sub(x[1],x[6])),'heli-camera',jit(lambda x:sub(x[2],x[6])),'yaw',jit(lambda x:[x[10],0,0])]
    print(*o)