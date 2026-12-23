import sys,json; sys.path.insert(0,__file__.replace('\\','/').rsplit('/',1)[0]); from bvh_reader import *
D=sys.argv[sys.argv.index('--')+1]; b=Bvh(D+'/43_02.bvh'); J={n:i for i,n in enumerate(b.names)}
def ang(f):
    p,_=b.pos(f); g=lambda n:p[J[n]]; l=g('LeftUpLeg')-g('RightUpLeg'); fw=np.cross(l,[0,1,0]); fw/=np.linalg.norm(fw)
    dn=lambda a,c:math.degrees(math.atan2((g(c)-g(a))@fw,-(g(c)-g(a))[1])); up=lambda v:math.degrees(math.atan2(-(v@fw),v[1]))
    arm=up((g('LeftHand')+g('RightHand')-g('LeftArm')-g('RightArm'))/2)
    o={'arm':arm,'pelvis':up(g('Spine')-g('Hips')),'chest':up(g('Neck')-g('Spine1')),'head':up(g('Head_End')-g('Neck1'))}
    for s in('Left','Right'): o['thigh_'+s[0].lower()]=dn(s+'UpLeg',s+'Leg'); o['calf_'+s[0].lower()]=dn(s+'Leg',s+'Foot')
    return o
rows=[ang(f) for f in range(420,680)]
for i in range(0,260,10): print(420+i,{k:round(v) for k,v in rows[i].items()})
json.dump({'first_frame':420,'rows':rows},open(D+'/swing_43_02_angles.json','w'))
