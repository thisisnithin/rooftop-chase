"""The helicopter, "Kestrel 07", modelled by Astra from our brief. Run with Blender in the background, once plain and once with -- split.
Writes to Saved/Chase/Helicopter/. build_city.py takes it into Unreal. Metres, +X nose, +Y port, +Z up."""
import bpy, sys, os, json, time
from pathlib import Path
from math import pi, sin, cos, sqrt, atan2, tau
import numpy as np
from mathutils import Vector
OUT=Path(__file__).resolve().parent.parent/'Saved'/'Chase'/'Helicopter'
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from panel_kit import Parts, Skin, shape, step, curve
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
mode=args[0] if args else 'final'
assert mode in ('final','split','check','proof','r1','r2','r3','r4','r5','preview','distance')
dest=OUT if mode=='final' else OUT/mode
dest.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
A=np.asarray
L=np.linspace
def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)
def vec(*xyz):return np.stack(np.broadcast_arrays(*xyz),axis=-1)
X,Y,Z=np.eye(3)
# linear RGB, metalness, perceptual roughness and use
slots={
'Petrol':((.011,.056,.078),0,.205,'Lower enamel and tail'),
'Pearl':((.73,.77,.73),0,.24,'Ceramic white topcoat'),
'Flame':((.94,.088,.018),0,.22,'Vermilion identification band'),
'Honey':((.99,.51,.062),0,.26,'Tip warning and service marks'),
'Glass':((.87,.954,.976),0,.016,'Clear laminated glazing including lenses'),
'Rubber':((.008,.011,.015),0,.48,'Weather strips, boots and joints'),
'Carbon':((.018,.026,.034),0,.418,'Composite housings and blades'),
'Blade':((.022,.031,.041),0,.52,'Matte composite blade skins'),
'Alloy':((.45,.51,.55),1,.285,'Machined aluminium and trim'),
'Steel':((.195,.231,.27),1,.34,'Gunmetal, skids and dark hardware'),
'Nickel':((.69,.73,.76),1,.17,'Bright fittings, abrasion and reflectors'),
'Grip':((.029,.032,.033),0,.71,'Abrasive tape'),
'Seat':((.092,.124,.139),0,.56,'Marine hide and interior padding'),
'Webbing':((.26,.218,.15),0,.68,'Woven restraints'),
'Hot':((.38,.223,.133),1,.39,'Oxide on exhausts'),
'BlueHeat':((.139,.143,.225),1,.34,'Hot rim temper'),
'Red':((1,.012,.003),0,.16,'Red beacon and port light'),
'Ice':((.57,.85,1),0,.17,'Diodes and display marks'),
'Jade':((.012,.92,.51),0,.2,'Starboard light and status'),
}
# One metre repeating surface in UV0. Normal map stored in DirectX convention.
def write_png(path,rgb):
    # Encode linear data channels directly so no display transform touches masks or normals.
    import zlib,struct
    h,w=rgb.shape[:2]
    def be(n):return struct.pack('>I',n)
    def chunk(k,v):return be(len(v))+k+v+be(zlib.crc32(k+v))
    b=np.clip(np.rint(rgb[::-1]*255),0,255).astype('uint8')
    scan=b''.join(bytes([0])+row.tobytes() for row in b)
    path.write_bytes(bytes.fromhex('89504e470d0a1a0a')+chunk(b'IHDR',be(w)+be(h)+bytes([8,2,0,0,0]))+chunk(b'IDAT',zlib.compress(scan,5))+chunk(b'IEND',b''))
def raster(name,rgb,save=False):
    h,w=rgb.shape[:2];im=bpy.data.images.new(name,w,h,float_buffer=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.dstack([rgb,np.ones((h,w))]).astype('f').ravel());im.update()
    if save and mode in ('check','final'):
        write_png(dest/(name+'.png'),rgb)
    return im
def rain():
    rng=np.random.default_rng(371)
    n=2048 if mode=='final' else 1024
    grid=np.arange(n)/n
    def octave(k):
        p=rng.random((k,k))
        i=grid*k;f=i%1;i=i.astype(int)
        s=p[i]*(1-f[:,None])+p[(i+1)%k]*f[:,None]
        return s[:,i]*(1-f)+s[:,(i+1)%k]*f
    b=.54*octave(9)+.21*octave(48)+.25*octave(340)
    h=np.zeros_like(b)
    for i in range(5600):
        x,y=rng.integers(0,n,2);r=rng.uniform(.0008,.0037)*n
        length=r*rng.uniform(1,1.8) if i>175 else r*6
        u=np.arange(-int(r),int(r)+1);v=np.arange(-int(length),int(length)+1)[:,None]
        d=(u/r)**2+(v/length)**2
        idx=(y+v)%n,(x+u)%n
        h[idx]=np.maximum(h[idx],np.maximum(1-d,0)*r*.35)
    dy,dx=np.gradient(h+b*.12)
    nr=unit(vec(-dx,dy,1))
    return raster('T_Rain_N',nr*.5+.5,True),raster('T_Rain_M',vec(b,np.clip(h,0,1),rng.random((n,n))),True)
normal,mask=rain()
def weather(tree,bs,name,rough):
    def node(k):return tree.nodes.new('ShaderNode'+k)
    link=tree.links.new
    def mul(x,q,op='MULTIPLY'):
        a=node('Math');a.operation=op;link(x,a.inputs[0])
        if isinstance(q,(int,float)):a.inputs[1].default_value=q
        else:link(q,a.inputs[1])
        return a.outputs[0]
    tex=node('TexImage');tex.image=mask
    c=node('SeparateColor');link(tex.outputs[0],c.inputs[0]);r,g,b=c.outputs
    roughmap=mul(mul(mul(r,.85),.575,'ADD'),rough)
    if name in ('Grip','Seat','Webbing'):
        bump=node('Bump');bump.inputs['Distance'].default_value=.0011
        link(b,bump.inputs['Height']);link(bump.outputs[0],bs['Normal'])
    else:
        nm=node('TexImage');nm.image=normal
        split=node('SeparateColor');link(nm.outputs[0],split.inputs[0])
        rgb=node('CombineColor')
        for i in range(3):
            q=split.outputs[i];link(mul(mul(q,-1),1,'ADD') if i==1 else q,rgb.inputs[i])
        nn=node('NormalMap');link(rgb.outputs[0],nn.inputs['Color'])
        nn.inputs[0].default_value=.049 if name=='Glass' else .59
        link(nn.outputs[0],bs['Normal']);link(nn.outputs[0],bs['Coat Normal'])
        link(mul(mul(r,.164),.036,'ADD'),bs['Coat Roughness'])
        roughmap=mul(roughmap,mul(g,rough*.44),'SUBTRACT')
    link(roughmap,bs['Roughness'])
def sky():
    w=2048;h=w//2
    v=L(0,1,h)[:,None,None]
    rgb=(.22+.76*np.cos((v-.56)*pi)**8)*A([.12,.176,.27])*np.ones((1,w,1))
    rng=np.random.default_rng(7)
    for x in range(0,w,148):
        top=rng.integers(536,731)
        rgb[200:top,x:x+122]*=.22
        for y in range(250,top-20,19):
            for j in range(0,113,14):
                if rng.random()<.39:rgb[y:y+10,x+j:x+j+11]=rng.uniform(.24,2.1)*A(([1,.63,.33],[.52,.83,1])[rng.integers(0,2)])
    return raster('Offices',rgb)

def materials():
    for name,(col,metal,rough,desc) in slots.items():
        m=bpy.data.materials.new(name)
        m.diffuse_color=(*col,1);m.metallic=metal;m.roughness=rough

        tree=m.node_tree;bs=tree.nodes.get('Principled BSDF').inputs
        def put(k,v):bs[k].default_value=v
        put('Base Color',(*col,1));put('Metallic',metal);put('Roughness',rough)
        if name in ['Pearl','Petrol','Flame','Carbon','Honey']:
            put('Coat Weight',.48);put('Coat Roughness',.115)
        if name in ['Red','Jade','Ice']:
            put('Emission Color',(*col,1));put('Emission Strength',4 if name=='Ice' else 7)
        if name=='Glass':
            put('Transmission Weight',1);put('IOR',1.37)
        if name not in ('Red','Ice','Jade'):weather(tree,bs,name,rough)
materials()
def ring(n):return L(0,tau,n,endpoint=False)
def basis(d):
    u=unit(np.cross(d,Z if abs(d[2])<.95 else Y))
    return u,np.cross(d,u)
class Model(Parts):
    def loft(self,G,m,cap=True,flat=False):
        G=A(G);a,b=G.shape[:2]
        i,j=np.indices((a-1,b));h=(i*b+j).flatten();k=(i*b+(j+1)%b).flatten()
        f=vec(h,k,k+b,h+b)[:,[0,1,2,0,2,3]].reshape(-1,3)
        N=None if flat else unit(np.cross(np.roll(G,-1,1)-np.roll(G,1,1),np.gradient(G,axis=0))).reshape(-1,3)
        cols=m if isinstance(m,str) else np.repeat(m,b*2)
        self.add(G.reshape(-1,3),f,N,cols)
        if cap:
            t=np.arange(1,b-1);f=vec(0,t,t+1)
            self.add(G[0],f[:,::-1],None,m if isinstance(m,str) else m[0])
            self.add(G[-1],f,None,m if isinstance(m,str) else m[-1])
    def tube(self,path,r,m,n=16):
        p=A(path,float);d=unit(np.gradient(p,axis=0))
        u,v=basis(d[0]);us=[]
        for a in d:
            u=unit(u-a*(a@u));us.append(u)
        us=A(us);vs=np.cross(d,us);ang=ring(n)
        self.loft(p[:,None,:]+A(r).reshape(-1,1,1)*(us[:,None]*np.cos(ang)[:,None]+vs[:,None]*np.sin(ang)[:,None]),m,flat=n<=6)
    def strap(self,path):
        p=A(path);d=unit(np.gradient(p,axis=0));v=unit(np.cross(d,Y));u=np.cross(v,d)
        uv=A([[-.021,-.004],[.021,-.004],[.024,-.002],[.024,.002],[.021,.004],[-.021,.004],[-.024,.002],[-.024,-.002]])
        self.loft(p[:,None,:]+u[:,None,:]*uv[:,0,None]+v[:,None,:]*uv[:,1,None],'Webbing')
    def rod(self,a,b,r,m='Steel',n=16):self.tube([a,b],r,m,n)
    def turn(self,o,d,profile,m,n=40,cap=True):
        d=unit(d);u,v=basis(d);ang=ring(n)
        self.loft([A(o)+d*x+r*(np.cos(ang)[:,None]*u+np.sin(ang)[:,None]*v) for x,r in profile],m,cap)
    def tor(self,o,d,R,r,m,n=32,k=10):
        self.turn(o,d,[(r*sin(t),R+r*cos(t)) for t in L(0,tau,k+1)],m,n,False)
    def bolt(self,p,n=Z,r=.014):
        n=unit(n)
        self.rod(p-.003*n,p+n*r*.22,r*1.32,'Steel',12)
        self.rod(p,p+n*r*.92,r,'Nickel',6)
    def ball(self,p,r,m,n=16):
        v=L(-1.56,1.56,n//2+1)[:,None];a=ring(n)
        self.loft(p+vec(np.cos(v)*np.cos(a),np.cos(v)*np.sin(a),np.sin(v))*r,m)
    def box(self,p,s,m='Carbon',r=.01,n=2,**kw):self.block(p,s,m,r,n=n,**kw)
    def copy(self,g,R,t=(0,0,0)):
        self.p.extend([p@R.T+t for p in g.p]);self.n.extend([n@R.T for n in g.n]);self.s.extend(g.s);self.uv.extend(g.uv)
def mirror(g):
    a=Model();a.join(g);a.join(g,True);return a
def rot(a):return A([[cos(a),-sin(a),0],[sin(a),cos(a),0],[0,0,1]])
def arc(a,b,c,n=16):
    t=L(0,1,n)[:,None]
    return A(a)*(1-t)**2+2*A(b)*t*(1-t)+A(c)*t*t

# Flattened half hull. u follows the planform around both ends, v follows the frames.
U0,U1=-3.34,4.06
def hull(u,v):
    h=np.sin(v);c=np.cos(v)
    a=np.clip((u-1.3)/(U1-1.3),0,1)*pi/2
    b=np.clip((-u-1.24)/(-U0-1.24),0,1)*pi/2
    x=np.clip(u,-1.24,1.3)+np.sin(a)*c*(1.87-.59*h)-np.sin(b)*c*(1.51+.84*h)
    y=1.125*c*(1+.41*h*h)*np.cos(a)*np.cos(b)*(1-.021*(x-.15)**2)
    z=-.128+1.114*h*(1+.24*c*c)+.038*((x-.2)/2)**2
    return vec(x,y,z)
def norm(u,v):
    return unit(np.cross(hull(u,v+.0002)-hull(u,v-.0002),hull(u+.0002,v)-hull(u-.0002,v)))
def H(u,v,off=0):
    return hull(u,v)+norm(u,v)*off
def shell():
    sk=Skin.__new__(Skin);sk.F=lambda p:p[:,2]
    u,v=np.meshgrid(L(U0,U1,242),L(-pi/2,pi/2,111))
    sk.P=vec(u,v,0).reshape(-1,3);sk.update()
    h=np.arange(u.size).reshape(u.shape)[:-1,:-1].flatten()
    sk.T=vec(h,h+242,h+243,h+1)[:,[0,1,2,0,2,3]].reshape(-1,3)
    cabin=shape([(-1.39,-.66),(.26,-.66),(.26,.815),(-1.36,.815)],.126)
    pilot=shape([(.37,-.66),(2.27,-.66),(2.51,-.38),(1.89,.828),(.37,.828)],.125)
    cargo=shape([(-3.312,-.73),(-1.72,-.73),(-1.78,.24),(-3.312,.24)],.095)
    def doors(x,y):return np.minimum(np.minimum(cabin(x,y),pilot(x,y)),cargo(x,y))
    panes=[shape(p,r) for p,r in [
       ([(-1.255,-.16),(.126,-.16),(.126,.687),(-1.255,.687)],.14),
       ([(.49,-.158),(1.62,-.158),(2.251,-.097),(1.807,.698),(.49,.698)],.11),
       ([(.59,-.547),(2.15,-.547),(2.33,-.328),(2.289,-.26),(.59,-.295)],.08),
       ([(2.03,.871),(3.995,.97),(4.007,-.24),(2.685,-.358)],.11),
       ([(2.57,-.435),(3.64,-.347),(3.57,-.813),(2.31,-.748)],.087),
       ([(-3.14,-.16),(-2.028,-.16),(-2.01,.14),(-3.14,.14)],.085)]]
    def window(x,y):return np.minimum.reduce([p(x,y) for p in panes])
    stripe=lambda u,v:v+.433-.22*step(-.2,-2.94,u)+.127*step(1.2,3.95,u)
    def cut(fn,t):
        for value in t:sk.cut(lambda p,n:fn(p[:,0],p[:,1])-value)
    cut(doors,[-.006,.006])
    for pane in panes:cut(pane,[.032,0])
    cut(stripe,[-.128,-.106,-.073,.045])
    p=sk.P;f=sk.T;u,v=p[f].mean(1)[:,:2].T
    win=window(u,v);gap=np.abs(doors(u,v))<.006;s=stripe(u,v)
    mat=np.select([win<0,win<.032,gap,s<-.128,s<-.106,s<-.073,s<.045],['Glass','Rubber','Rubber','Petrol','Alloy','Petrol','Flame'],'Pearl')
    dep=np.select([win<0,win<.032,gap],[-.019,.006,-.023],0.)
    back=np.where(win<0,-.026,-.049)
    u,v=p[:,:2].T;P=hull(u,v);N=norm(u,np.clip(v,-1.568,1.568))
    g=Model()
    # Independent inside and outside surfaces with vertical reveals wherever depths change.
    for deep,col,faces,sign in [(dep,mat,f,1),(back,np.where(win<0,'Glass','Seat'),f[:,::-1],-1)]:
        for z in np.unique(deep):
            mask=deep==z;g.add(P+z*N,faces[mask],N*sign,col[mask])
        e=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]);ds=np.tile(deep,3)
        key=np.sort(e,1);idx=np.lexsort(key.T);i,j=idx[:-1],idx[1:]
        keep=(key[i]==key[j]).all(1)&(ds[i]!=ds[j]);i,j=i[keep],j[keep]
        a,b=e[i].T
        wall=np.stack([P[b]+N[b]*ds[i,None],P[a]+N[a]*ds[i,None],P[a]+N[a]*ds[j,None],P[b]+N[b]*ds[j,None]],1)
        g.add(wall.reshape(-1,3),np.arange(4*len(a)).reshape(-1,4)[:,[0,1,2,0,2,3]].reshape(-1,3),None,'Rubber')
    return g

def skid(g):
    # Keep the whole span between x -2.2 and 2.2 on the grab line
    p=A([0,1.30,-2.10]);r=.054
    g.loft([p+x*X+r*vec(0,np.cos(ring(40)),np.sin(ring(40))) for x in [-2.47,-2.2,0,2.2,2.24]],'Steel')
    a=L(0,1.05,25)
    # Exact horizontal tangent at the start of the upsweep
    a=a[:,None];theta=ring(40)
    g.loft(p+vec(2.24+.535*np.sin(a),0,.535*(1-np.cos(a)))+r*vec(-np.sin(a)*np.sin(theta),np.cos(theta),np.cos(a)*np.sin(theta)),'Steel',False)
    g.ball((2.704,1.30,-1.832),(.054,.054,.054),'Rubber',24)
    g.turn(p,-X,[(2.445,.055),(2.49,.055),(2.51,.045),(2.516,.028)],'Rubber')
    rng=np.random.default_rng(19)
    for j in range(92):
        t=rng.choice([-1.36,-.21,.69,1.75])+rng.normal(0,.13)
        a=rng.uniform(-1.1,1.53)
        q=p+t*X+.0539*vec(0,cos(a),sin(a))
        g.rod(q,q+rng.uniform(.01,.095)*X,.00059,'Alloy',6)
    for x in [-1.13,1.53]:
        g.turn(p+X*x,X,[(-.127,.055),(-.12,.064),(-.115,.066),(.115,.066),(.12,.064),(.127,.055)],'Carbon')
        for dx in [-.086,.086]:
            g.tor(p+X*(x+dx),X,.064,.005,'Alloy')
            g.bolt(p+X*(x+dx)+.064*Y,Y)
        g.tube(arc([x,.43,-1.135],[x,1.11,-1.158],[x,1.3,-2.085],26),.062,'Steel',28)
        g.tube(arc([x,1.252,-1.894],[x,1.28,-1.964],[x,1.3,-2.073]),[.064]*3+[.076]*11+[.071]*2,'Carbon',24)
        g.box([x,.603,-1.21],[.34,.37,.125],'Carbon',.052)
        for xx in (x-.125,x+.125):
            g.box([xx,.597,-1.254],[.054,.307,.043],'Steel')
            for y in (.5,.69):g.bolt(A([xx,y,-1.273]),-Z,.016)
        g.tor((x,1.189,-1.78),X,.051,.009,'Alloy')
        g.rod([x,1.21,-1.75],[x,1.264,-1.68],.022)
        g.box([x,1.218,-1.533],[.098,.33,.065],'Steel',.02)
        g.rod([x,1.25,-1.97],[x,1.08,-1.535],.019,'Alloy')
    # narrow boarding step, replaceable abrasive inserts
    g.box([.2,1.29,-1.487],[2.99,.204,.053],'Alloy',.021)
    g.box([.2,1.29,-1.517],[2.87,.137,.026],'Carbon',.012)
    for i in range(6):
        x=-1.025+i*.49
        g.box([x,1.29,-1.457],[.454,.169,.012],'Grip',.005)
        g.box([x,1.392,-1.484],[.447,.003,.02],'Carbon',.001,n=1)
        for j in [-1,1]:
            g.bolt(A([x+.194*j,1.29,-1.533]),-Z,.008)
    for x in (-1.257,1.657):
        g.box([x,1.29,-1.487],[.037,.206,.054],'Honey',.007)
    for x in (-2.16,-1.87,1.91,2.16):
        g.box([x,1.3,-2.152],[.215,.082,.015],'Alloy',.007)
        for dx in [-.075,.075]:g.rod([x+dx,1.3,-2.159],[x+dx,1.3,-2.161],.009,'Steel',8)
    for x in (-2.29,2.23):
        g.turn(p+X*x,X,[(-.03,.055),(.03,.055)],'Honey')
    # Door gear follows the hull
    for u in (-1.12,.606):
        q=H(u,-.279 if u<0 else -.208,.004)
        g.box(q,[.246,.029,.067],'Rubber',.014)
        for side in (-1,1):g.rod(q+side*.077*X,q+side*.077*X+.058*Y,.022,'Steel')
        g.box(q+.063*Y,[.202,.033,.031],'Alloy',.014)
        g.rod(q+.078*Y-.068*X,q+.078*Y+.059*X,.009,'Nickel')
    for v in (-.483,.49):
        u=2.51-.513*(v+.38) if v>0 else 2.41
        slope=-.513 if v>0 else .91
        def leaf(a,b,h):return H(u+a+slope*b,v+b,h)
        for t in (-1,1):
            for h in (-.024,.024):
                g.bolt(leaf(t*.067,h,.014),norm(u+t*.067,v),.009)
            g.tube([leaf(t*.06,h,.006) for h in L(-.031,.031,6)],.018,'Steel')
            for h in (-.019,0,.019):g.tube([leaf(t*x,h,.005) for x in L(0,.065,6)],.016,'Steel')
        for k,m in enumerate(('Alloy','Steel','Alloy')):
            g.tube([leaf(0,t,.026) for t in L(-.056+.038*k,-.02+.038*k,7)],.019,m,24)
        g.tube([leaf(0,t,.026) for t in L(-.062,.062,12)],.012,'Nickel')
    for v in [-.728,.846]:
        g.tube(H(L(-2.04,.23,60),v,.011),.023,'Carbon')
        g.tube(H(L(-2.04,.23,60),v,.03),.009,'Alloy')
    for v in [-.774,-.615]:
        for u in L(-1.45,2.11,32):
            q=H(u,v);g.rod(q,q+.004*norm(u,v),.009,'Alloy',10)
    for u in [-1.48,.316]:
        for v in L(-.53,.766,15):
            q=H(u,v);g.rod(q,q+.005*norm(u,v),.009,'Steel',10)
    for u in [-.31,1.17]:
        g.tube(H(L(u-.265,u+.265,18),-.666,.02),.014,'Alloy')
def belly(g):
    for x,w in [(-1.303,.205),(-.67,.93),(.33,.976)]:
        g.box([x,0,-1.224],[w,.848,.072],'Rubber',.031)
        g.box([x,0,-1.252],[w-.02,.819,.035],'Petrol',.017)
        for s in (-1,1):
            for xx in L(x-w/2+.056,x+w/2-.056,round(w*7)):
                g.bolt(A([xx,s*.362,-1.268]),-Z,.01)
        for dx in [-1,1]:
            for y in (-.21,0,.21):
                g.bolt(A([x+dx*(w/2-.055),y,-1.268]),-Z,.01)
    for i in range(9):
        g.box([-.974+i*.069,0,-1.272],[.041,.442,.021],'Steel',.009,pitch=.32)
    for y in [-.225,.225]:
        g.turn((.31,y,-1.264),-Z,[(0,.136),(.015,.141),(.024,.12),(.029,.117)],'Steel')
        g.tor((.31,y,-1.292),Z,.097,.006,'Alloy')
        for a in ring(8):g.bolt(A([.31+.112*cos(a),y+.112*sin(a),-1.29]),-Z,.007)
    # Searchlight optic, reflector, mounting fork
    p=A([1.20,0,-1.50])
    g.turn(p,Z,[(.101,.187),(.111,.197),(.176,.193),(.224,.151),(.24,.107),(.331,.107)],'Carbon',64)
    for i in range(6):
        g.tor(p+Z*(.106+i*.017),Z,.195,.006,'Steel',48)
    g.turn(p,Z,[(0,.17),(.006,.209),(.02,.211),(.036,.201),(.043,.192),(.12,.195),(.12,.179),(.023,.179),(.002,.17)],['Steel','Steel','Alloy','Steel','Carbon','Carbon','Rubber','Rubber'],64,False)
    g.turn(p,Z,[(-.006,.01),(-.005,.128),(.001,.18),(.009,.18),(.003,.009)],'Glass',64)
    g.turn(p,-Z,[(-.089,.037),(-.077,.091),(-.042,.137),(-.009,.172)],'Nickel',64,False)
    g.tor(p-.004*Z,Z,.168,.013,'Carbon',64)
    for a in ring(7):
        g.rod(p+vec(.091*cos(a),.091*sin(a),.018),p+vec(.091*cos(a),.091*sin(a),.05),.019,'Ice')
    g.rod(p+.01*Z,p+.097*Z,.036,'Ice')
    g.tor(p+.022*Z,Z,.045,.009,'Steel')
    for a in ring(12):g.bolt(p+vec(.19*cos(a),.19*sin(a),.005),-Z,.009)
    for s in (-1,1):
        g.rod(p+.137*Z,p+.137*Z+Y*.259*s,.065,'Steel')
        g.box(p+.22*Z+Y*.231*s,[.12,.04,.238],'Carbon',.019)
        g.bolt(p+.137*Z+Y*.257*s,s*Y,.036)
    g.box(p+.335*Z,[.357,.529,.113],'Steel',.045)
def finish(g,name,t=(0,0,0)):
    print('Making',name,len(g.s),flush=True)
    ob=g.to_mesh(name,slots)
    assert not ob.data.validate(verbose=True,clean_customdata=False), name
    ob.location=t
    return ob

def studio():
    sc.render.engine='CYCLES';sc.cycles.device='CPU'
    sc.cycles.samples=6;sc.cycles.max_bounces=10;sc.cycles.transmission_bounces=8
    sc.cycles.use_denoising=True;sc.cycles.sample_clamp_indirect=6
    sc.render.resolution_percentage=100;sc.render.image_settings.file_format='PNG'
    sc.render.use_persistent_data=True
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    w=sc.world=bpy.data.worlds.new('Monsoon')
    tree=w.node_tree;b=tree.nodes['Background']
    env=tree.nodes.new('ShaderNodeTexEnvironment');env.image=sky()
    mix=tree.nodes.new('ShaderNodeMixRGB');lp=tree.nodes.new('ShaderNodeLightPath')
    tree.links.new(lp.outputs[0],mix.inputs[0]);tree.links.new(env.outputs[0],mix.inputs[1])
    # Continuous blue-grey horizon for silhouette checks
    tex=tree.nodes.new('ShaderNodeTexCoord');sep=tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(tex.outputs['Normal'],sep.inputs[0])
    scale=tree.nodes.new('ShaderNodeMapRange')
    scale.inputs[1].default_value=-.42;scale.inputs[2].default_value=.54
    tree.links.new(sep.outputs['Z'],scale.inputs[0])
    ramp=tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(.014,.027,.062,1)
    ramp.color_ramp.elements[1].color=(.186,.272,.34,1)
    tree.links.new(scale.outputs[0],ramp.inputs[0]);tree.links.new(ramp.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],b.inputs[0])
    def light(p,target,w,col,size,h):
        data=bpy.data.lights.new('Window','AREA');data.energy=w;data.color=col;data.shape='RECTANGLE';data.size=size;data.size_y=h
        o=bpy.data.objects.new('Window',data);sc.collection.objects.link(o);o.location=p
        o.rotation_euler=(Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    light((4,-6,7),(0,0,0),1700,(.68,.83,1),7,3)
    light((-4,5,5),(-2,0,0),2400,(.45,.73,1),9,1.9)
    light((-5,-5,-3),(-3,0,0),1050,(1,.53,.275),6,1.4)
    light((4,2,-5),(0,0,-1),810,(.57,.81,1),4,2)
    light((6,3,2),(1,0,0),560,(1,.84,.66),1,4)
    light((.94,0,.719),(1,0,-.4),14,(.52,.81,1),.62,.19)
    light((-.55,0,.72),(-.64,0,-.38),9,(1,.68,.38),.42,.21)
    cam=bpy.data.cameras.new('Prime');o=bpy.data.objects.new('Camera',cam);sc.collection.objects.link(o);sc.camera=o
    return o
views={
'Hang':((-.84,-2.77,-3.48),(.21,-.91,-1.306),23),
'Front':((12,-13,3.64),(-1.2,0,.02),48),
'Side':((-2.43,-23,.95),(-2.05,0,.02),49),
'Rear':((-15,-11,4.5),(-3,0,.1),43),
'Hub':((1.42,-2.41,2.94),(0,0,1.98),54),
'Cockpit':((2.39,-3.57,.496),(1.224,-.18,-.038),52)}
def render():
    o=studio()
    cameras=views
    if mode=='distance':
        # Chase camera, eye to body origin exactly 60 m
        cameras={'Chase':(unit(vec(-1,-.58,-.19))*60,(0,0,0),56)}
    for name,(p,t,lens) in cameras.items():
        if mode=='proof' and name!='Hang':continue
        o.location=p;o.rotation_euler=(Vector(t)-Vector(p)).to_track_quat('-Z','Y').to_euler();o.data.lens=lens
        w=688 if mode=='proof' else 640
        sc.cycles.samples=24 if name=='Cockpit' else 12
        if mode=='final':
            w=1440;sc.cycles.samples=48 if name=='Cockpit' else 28
        sc.render.resolution_x=w;sc.render.resolution_y=w*9//16
        sc.render.filepath=str(dest/(name+'.png'))
        bpy.ops.render.render(write_still=True)
        print('Saved',name,flush=True)
def pod(g,keys,m,n=56):
    # sections x, y, z, lateral and vertical radii
    keys=sorted(keys)
    x=L(keys[0][0],keys[-1][0],86)
    y,z,w,h=[curve([(row[0],row[k]) for row in keys],.065)(x)[:,None] for k in range(1,5)]
    a=ring(n)
    g.loft(vec(x[:,None],y+w*np.cos(a),z+h*np.sin(a)),m)
    def point(t,angle,off=0):
        cy,cz,wy,hz=[np.interp(t,x,q[:,0]) for q in (y,z,w,h)]
        return vec(t,cy+(wy+off)*np.cos(angle),cz+(hz+off)*np.sin(angle))
    return point
def section(t=.12):
    a=ring(52)
    x=(1-np.cos(a))*.5
    y=5*t*(.2969*np.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1036*x**4)*np.sign(np.sin(a))
    return .5-x,y
def fin(g,y,keys,m):
    # span increases upwards, leading edge at +X
    u,v=section(.135)
    g.loft([vec(x+c*u,y+c*v,z) for z,x,c in keys],m)
def lettering(g,words,size,place,mat='Pearl'):
    c=bpy.data.curves.new('Stencil','FONT')
    c.body=words;c.size=size;c.space_character=1.125;c.align_x='CENTER';c.align_y='CENTER'
    o=bpy.data.objects.new('Stencil',c);sc.collection.objects.link(o)
    me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    font=c
    uv=A([(v.co.x,v.co.y) for v in me.vertices])
    tris=uv[A([tuple(t.vertices) for t in me.loop_triangles])]
    if size>.1:
        for _ in range(3):
            a,b,c=tris.transpose(1,0,2);d,e,f=(a+b)/2,(b+c)/2,(c+a)/2
            tris=np.stack([[a,d,f],[d,b,e],[f,e,c],[d,e,f]]).transpose(0,2,1,3).reshape(-1,3,2)
        P=place(*tris.reshape(-1,2).T)
    else:P=[place(*v) for v in tris.reshape(-1,2)]
    g.add(P,np.arange(len(P)).reshape(-1,3),None,mat)
    bpy.data.objects.remove(o,do_unlink=True);bpy.data.meshes.remove(me);bpy.data.curves.remove(font)
def tail_detail(g,boom):
    # circumferential frames, fin guard, drive tunnel, formation lights
    for x in [-8.003,-7.421,-6.13,-5.167,-4.166,-3.087]:
        g.tube(boom(x,L(0,tau,65)),.007,'Steel')
        g.tube(boom(x+.039,L(0,tau,65)),.004,'Rubber')
        for a in ring(24):
            p=boom(x+.02,a)
            g.rod(p,p+vec(0,cos(a),sin(a))*.005,.008,'Alloy',8)
    g.tube(boom(L(-8.556,-2.451,63),pi/2),.048,'Petrol',24)
    for x in (-7.845,-6.52,-4.297,-3.617):
        g.tube(boom(L(x,x+.063,6),pi/2),.053,'Steel')
    for x,w,m in [(-7.848,.079,'Flame'),(-7.746,.037,'Pearl'),(-5.876,.15,'Flame'),(-5.682,.043,'Pearl')]:
        a=ring(64)
        g.loft([boom(x+t,a,.003) for t in L(0,w,7)],m,False)
    for s in (-1,1):
        def label(u,v):return boom(-4.658-u*s-.139*v,v/.279 if s>0 else pi-v/.279,.005)
        lettering(g,'07',.445,label)
        lettering(g,'KEEP CLEAR',.078,lambda u,v:boom(-7.056-u*s,v/.18 if s>0 else pi-v/.18,.003),'Honey')
        g.ball([-6.768,s*1.565,.797],[.118,.068,.065],'Carbon')
        g.ball([-6.736,s*1.605,.802],[.075,.046,.043],'Red' if s==1 else 'Jade')
        g.rod([-6.803,s*1.549,.767],[-6.817,s*1.591,.773],.043,'Steel')
        for z in L(.484,1.331,12):
            x=-6.792-.106*(z-.6)
            g.rod([x,1.517*s,z],[x,(1.569-.025*abs(z-.765))*s,z],.007,'Alloy',8)
    g.tube(arc([-8.22,0,.074],[-8.497,0,-.571],[-9.441,0,-.71]),.025,'Alloy')
    g.rod([-8.354,0,-.082],[-8.865,0,-.539],.016,'Steel')
    g.turn([-8.8,0,1.3],Y,[(-.198,.087),(-.172,.147),(-.119,.168),(.097,.161),(.152,.117),(.156,.072)],['Carbon','Steel','Petrol','Steel','Alloy'])
    for a in ring(10):g.bolt(vec(-8.8+.114*cos(a),-.179,1.3+.114*sin(a)),-Y,.011)
    for x,h in [(-5.624,.28),(-3.287,.365)]:
        p=boom(x,pi/2,.034)
        g.ball(p,[.171,.081,.062],'Carbon')
        g.rod(p,p+vec(-.171,0,h),[.025,.007],'Steel')
    g.rod([-8.28,0,.728],[-8.875,0,1.274],.095,'Petrol')

def aft(g):
    boom=pod(g,[(-9.16,0,1.22,.035,.085),(-8.9,0,1.12,.124,.201),(-8.42,0,.894,.14,.207),(-7.95,0,.758,.167,.18),(-4,0,.658,.278,.257),(-3.03,0,.645,.362,.342),(-2.55,0,.64,.478,.398),(-1.9,0,.565,.714,.417),(-1.26,0,.515,.86,.38)],'Petrol')
    tail_detail(g,boom)
    fin(g,0,[(-.17,-8.302,.329),(.05,-8.3,.39),(.79,-8.46,.98),(1.23,-8.696,1),(2,-9.016,.615),(2.13,-9.054,.53)],['Steel','Petrol','Petrol','Pearl','Flame'])
    u,v=section(.13)
    g.loft([vec(-6.46-.224*abs(y)+u*c,y,.639+.078*abs(y)-v*c) for y,c in [(-1.55,.608),(-1.31,.674),(0,.91),(1.31,.674),(1.55,.608)]],'Pearl')
    for s in (-1,1):
        fin(g,1.517*s,[(.323,-6.801,.343),(.419,-6.795,.456),(.789,-6.771,.749),(1.339,-6.935,.418),(1.427,-6.971,.351)],['Flame','Petrol','Petrol','Flame'])
    g.turn([-8.8,0,1.3],-Y,[(0,.159),(.17,.131),(.198,.084),(.321,.072)],'Steel')
    g.turn([-9,0,2.2],Z,[(-.091,.066),(-.04,.074),(-.034,.062),(0,.061),(.022,.06),(.043,.043)],['Carbon','Alloy','Red','Red','Red'])
def deck(g):
    pod(g,[(-2.83,0,.672,.131,.13),(-1.51,0,.797,.853,.433),(-.45,0,.951,.904,.435),(.56,0,1,.761,.349),(1.473,0,.895,.39,.08)],'Pearl')
    for s in (-1,1):
        side=pod(g,[(-2.571,.231*s,.721,.063,.077),(-2.295,.358*s,.831,.197,.129),(-2.103,.431*s,.969,.255,.186),(-1.81,.514*s,1.073,.344,.359),(-.87,.52*s,1.182,.421,.395),(-.16,.522*s,1.222,.39,.369),(.564,.542*s,1.208,.329,.267),(.71,.543*s,1.193,.301,.227)],'Petrol')
        p=vec(.712,.543*s,1.193)
        a=ring(64);el=vec(0,np.cos(a),.772*np.sin(a))
        g.loft([p+X*t+el*r for t,r in [(-.161,.318),(-.023,.31),(.024,.309),(.062,.302),(.076,.291),(.08,.269),(.066,.254),(.008,.247)]],['Petrol','Petrol','Petrol','Petrol','Alloy','Steel','Rubber'])
        for k in range(-9,10):
            d=.024*k;h=.759*sqrt(.25**2-d*d);q=p+.031*X+d*Y
            g.rod(q-h*Z,q+h*Z,.005,'Steel',8)
        for k in range(-6,7):
            d=.026*k;h=sqrt(.25**2-(d/.77)**2);q=p+.042*X+d*Z
            g.rod(q-h*Y,q+h*Y,.006,'Carbon',8)
        for a in ring(20):
            g.bolt(p+.077*X+.281*vec(0,cos(a),.772*sin(a)),X,.006)
        # Louver cooling bank
        g.box([-.88,s*.907,1.176],[.68,.071,.263],'Rubber',.034)
        for x in L(-1.179,-.59,13):
            g.box([x,s*.947,1.176],[.021,.031,.201],'Steel',.01,pitch=-.184)
        for z in (1.047,1.305):
            g.rod([-1.19,s*.923,z],[-.58,s*.923,z],.012,'Alloy')
        for x in (-1.44,-.287,.328):
            g.tube(side(x,L(-.47,2.33,52) if s>0 else pi-L(-.47,2.33,52)),.005,'Rubber')
            for a in L(-.366,1.316,11):
                p=side(x-.024,a if s>0 else pi-a)
                g.rod(p,p+vec(0,s*cos(a),sin(a))*.004,.008,'Alloy',10)
        for x in (-1.245,-.488):
            for z in (1.09,1.239):
                a=(z-1.18)/.393
                g.bolt(side(x,a if s>0 else pi-a),s*Y,.013)
        g.turn([-1.648,.547*s,1.195],[-1,.34*s,.12],[(0,.244),(.213,.235),(.245,.233),(.279,.227),(.318,.22),(.43,.194),(.5,.201),(.51,.189),(.48,.182),(.244,.171)],['Steel','Alloy','Hot','BlueHeat','Hot','BlueHeat','Hot','Steel','Rubber'],52)
        for i in (.204,.224,.482):
            d=unit(vec(-1,.34*s,.12));g.tor(vec(-1.648,.547*s,1.195)+d*i,d,.235 if i<.4 else .2,.008,'Steel')

    g.turn([0,0,1.27],Z,[(0,.39),(.21,.32),(.272,.28),(.29,.154),(.63,.115)],'Steel')
def rotor(tail=False):
    g=Model()
    R=1.013 if tail else 5.5
    f=.33 if tail else 1.
    g.turn([0,0,0],Z,[(-.33,.156),(-.24,.16),(-.14,.15),(-.112,.232),(.076,.246),(.128,.188),(.153,.15)],['Steel','Nickel','Carbon','Steel','Alloy','Steel'])
    g.turn([0,0,0],Z,[(-.441,.29),(-.425,.321),(-.366,.316),(-.354,.291)],'Alloy')
    g.turn([0,0,0],Z,[(.135,.14),(.155,.138),(.158,.121),(.171,.121),(.179,.104),(.18,.064),(.193,.06)],['Carbon','Carbon','Steel','Steel','Alloy','Steel'])
    g.tor([0,0,.179],Z,.072,.006,'Rubber')
    for a in ring(12):
        g.bolt(vec(.155*cos(a),.155*sin(a),.124),Z,.015)
        g.bolt(vec(.28*cos(a),.28*sin(a),-.356),Z,.011)
    for z,r,m in [(-.457,.283,'Steel'),(-.429,.316,'Steel'),(-.394,.319,'Carbon'),(-.365,.314,'Nickel'),(-.319,.155,'Carbon'),(-.308,.155,'Steel'),(-.248,.16,'Rubber'),(-.104,.226,'Alloy')]:
        g.tor([0,0,z],Z,r,.009,m,48)
    for j in range(2 if tail else 4):
        b=Model()
        b.turn([0,0,0],X,[(.108,.115),(.303,.121),(.394,.088),(.516,.086),(.551,.086),(.741,.066)],['Steel','Alloy','Carbon','Steel','Alloy'])
        b.rod([.48,.039,0],[.432,.234,-.039],.044,'Steel')
        # Slotted blade sockets and through-pins
        for s in (-1,1):
            b.box([.683,0,.05*s],[.316,.214,.071],'Steel',.03,n=3)
            b.box([.664,0,.087*s],[.257,.153,.016],'Alloy',.008)
            for x in (.6,.752):
                b.rod([x,0,.079*s],[x,0,.121*s],.052,'Steel',28)
                b.bolt(A([x,0,.119*s]),s*Z,.031)
                b.rod([x,0,.139*s],[x,0,.154*s],.014,'Carbon',12)
                b.rod([x-.018,0,.149*s],[x+.019,0,.149*s],.003,'Honey',8)
            b.rod([.6,.095*s,.003],[.825,.088*s,.003],.009,'Carbon')
        for s in (-1,1):
            b.box([.728,0,.022*s],[.211,.183,.03],'Rubber',.012,pitch=.013)
            b.box([.742,0,.035*s],[.173,.198,.009],'Alloy',.004)
        for x in (.6,.752):b.rod([x,0,-.083],[x,0,.083],.042,'Alloy',24)
        b.turn([0,0,0],X,[(.248,.117),(.251,.127),(.283,.127),(.295,.114)],'Steel')
        for i in range(5):b.tor([.369+.026*i,0,0],X,.091,.01,'Rubber',32)
        b.turn([0,0,0],X,[(.487,.084),(.496,.107),(.512,.107),(.524,.096)],['Steel',('Flame','Honey','Pearl','Jade')[j],'Alloy'])
        for a in ring(8):
            b.bolt(vec(.282,.106*cos(a),.106*sin(a)),X,.01)
        # Rod ends, adjustment flats, scissors and anti-chafe hose
        low=vec(.215,.245,-.364);high=vec(.432,.234,-.039)
        b.turn(low,high-low,[(0,.018),(.044,.019),(.062,.026),(.097,.026),(.104,.021),(.284,.021),(.294,.017),(.357,.016)],['Nickel','Steel','Steel','Alloy','Alloy','Steel','Nickel'])
        for t in (.13,.28,.67,.82):
            p=low+(high-low)*t
            b.rod(p,p+unit(high-low)*.017,.029,'Steel',6)
        for p in (low,high):
            b.ball(p,.044,'Steel')
            b.rod(p-Y*.056,p+Y*.054,.029,'Alloy',24)
            b.bolt(p+.052*Y,Y,.021)
            b.bolt(p-.052*Y,-Y,.021)
        b.box([.209,.213,-.395],[.122,.159,.062],'Steel',.024)
        b.tube(arc([.071,.03,.155],[.316,.179,.223],[.556,.085,.072]),.008,'Rubber',10)
        if j%2==0:
            for q in ([.152,0,-.308],[.125,0,-.116]):
                b.rod(q,[.234,0,-.247],.022,'Steel')
            b.bolt(vec(.236,-.021,-.247),-Y,.017)
        for r in (.34,.535):b.tor([r,0,0],X,.098,.015,'Steel')
        u,v=section(.139);rows=[];colors=[]
        for t in sorted(set([0,.03,.085,.921,.946,.958,.988,1]+list(L(.105,.893,23)))):
            r=.673+(R/f-.673)*t
            c=np.interp(t,[0,.06,.15,.89,.988,1],[.184,.292,.353,.304,.272,.233])*(1.47 if tail else 1.)
            q=.26-.234*t
            y=c*(u*np.cos(q)-v*np.sin(q))-.089*step(.878,1,t)
            z=c*(v*np.cos(q)+u*np.sin(q))-.115*t*t
            rows.append(vec(r+np.minimum(0,np.sqrt((R/f)**2-y*y)-r),y,z))
            if t>0:colors.append('Honey' if .921<t<=.946 or t>.958 else 'Blade')
        rows=A(rows)
        if not tail:
            rows=rows[:,::-1]*[1,-1,1]
        b.loft(rows,colors)
        for side in (-1,1):
            # abrasion strip, following the twisted leading edge
            edge=rows[3:-3,side%52 if tail else -1-side]
            b.tube(edge,.0029,'Alloy',8)
        g.copy(b,rot(j*(pi if tail else pi/2)))
    if tail:
        clocked=Model();clocked.copy(g,rot(1.09));g=clocked
        a=Model();a.copy(g,A([[1,0,0],[0,0,-1],[0,1,0]]));a.p=[p*f for p in a.p];g=a
    return g
def cabin(g):
    g.box([.272,0,-.931],[3.901,1.699,.144],'Carbon',.06)
    for y in (-.486,.486):
        for x in (-.679,1.045):
            g.box([x,y,-.663],[.41,.41,.414],'Steel',.065)
            g.box([x,y,-.467],[.576,.524,.138],'Seat',.059)
            g.box([x-.263,y,-.094],[.174,.514,.753],'Seat',.081,pitch=-.132)
            g.box([x-.318,y,.389],[.176,.344,.254],'Seat',.084)
            for s in (-1,1):
                g.rod([x-.308,y+s*.084,.213],[x-.308,y+s*.084,.372],.014,'Alloy')
        g.tube([[1.406,y,-.885],[1.363,y,-.54],[1.255,y,-.457],[1.261,y,-.239]],.023,'Steel')
        g.box([1.261,y,-.214],[.079,.074,.178],'Carbon',.032)
    g.box([1.928,0,-.35],[.411,1.256,.774],'Carbon',.067)
    g.box([1.878,0,.026],[.59,1.344,.11],'Rubber',.048)
    g.box([1.249,0,-.637],[1.24,.347,.479],'Carbon',.048)

def equipment(g):
    for x in (-.679,1.045):
        for y in (-.486,.486):
            # Cushion, edge bolsters, piped seams and four point harness
            for s in (-1,1):
                g.box([x-.179,y+s*.225,-.085],[.164,.084,.641],'Rubber',.041,pitch=-.132)
                g.box([x+.011,y+s*.224,-.379],[.499,.089,.088],'Rubber',.041)
                g.tube([[x-.097,y+s*.193,-.34],[x-.114,y+s*.193,-.21],[x-.168,y+s*.193,.188]],.005,'Webbing',8)
                g.strap([[x-.35,y+s*.11,.168],[x-.302,y+s*.112,.279],[x-.226,y+s*.127,.267],[x-.177,y+s*.151,.192],[x-.112,y+s*.124,-.037],[x-.067,y+s*.052,-.279],[x+.013,y+s*.009,-.351]])
                g.box([x-.137,y+s*.144,.096],[.039,.078,.079],'Steel',.006,pitch=-.17)
                g.box([x-.116,y+s*.144,.096],[.007,.048,.046],'Webbing',.003,pitch=-.17)
                g.strap([[x+.066,y+s*.282,-.498],[x+.055,y+s*.221,-.311],[x+.017,y,-.345]])
                g.rod([x-.45,y+s*.17,-.843],[x+.324,y+s*.17,-.843],.023,'Alloy')
            g.box([x-.234,y,.395],[.031,.281,.174],'Rubber',.014)
            g.rod([x+.017,y,-.345],[x+.063,y,-.325],.055,'Steel')
            g.rod([x+.05,y,-.33],[x+.073,y,-.318],.027,'Flame')
            for dz in L(-.261,.194,6):
                g.box([x-.157-dz*.132,y,dz],[.043,.361,.072],'Seat',.019,pitch=-.132)
    # Both pilot stations
    for y in (-.486,.486):
        g.rod([.867,y+.299,-.595],[1.423,y+.299,-.328],.025,'Steel')
        g.rod([1.266,y+.299,-.406],[1.467,y+.299,-.31],.044,'Rubber')
        g.box([1.449,y+.299,-.31],[.122,.107,.114],'Steel',.02)
        for s in (-1,1):
            p=vec(1.693,y+s*.122,-.688)
            g.rod(p+X*.138-Z*.164,p,.017,'Steel')
            g.box(p,[.062,.185,.113],'Grip',.018,pitch=-.31)
            g.rod([1.222,y+s*.019,-.163],[1.208,y+s*.019,-.163],.012,'Flame')
        for dz in L(-.771,-.66,5):g.tor([1.345,y,dz],Z,.066-(dz+.772)*.211,.013,'Rubber',20)
        # Display sun hood and side vents
        g.box([1.848,y,-.156],[.254,.345,.334],'Steel',.048)
        g.box([1.712,y,-.126],[.033,.29,.234],'Rubber')
        g.box([1.692,y,-.121],[.011,.247,.188],'Petrol',.005)
        for j in range(8):
            g.box([1.68,y-.1+.029*j,-.214],[.013,.015,.008],'Ice',.003,n=1)
            g.box([1.68,y-.1+.029*j,-.103+.024*sin(j)],[.013,.023,.003],'Jade',.001,n=1)
        for z in L(-.253,-.081,6):
            g.box([1.889,np.sign(y)*.666,z],[.141,.013,.013],'Rubber',.005,n=1)
        g.tube([[1.925,y,.053],[1.925,y,.126],[2.057,y,.126],[2.057,y,.034]],.011,'Steel')
    for y in (-.202,0,.202):
        g.rod([1.673,y,-.132],[1.75,y,-.132],.086,'Steel',24)
        g.rod([1.667,y,-.132],[1.7,y,-.132],.074,'Rubber',24)
        for a in ring(12):
            q=vec(0,cos(a),sin(a))
            g.rod(vec(1.666,y,-.132)+q*.053,vec(1.666,y,-.132)+q*.063,.003,'Pearl',6)
        g.rod([1.664,y,-.132],[1.664,y+.041,-.098],.004,'Honey',6)
    for x in (.94,1.204,1.473):
        g.box([x,0,-.387],[.24,.301,.029],'Steel')
        g.box([x+.031,0,-.369],[.115,.22,.01],'Petrol',.003)
        for y in L(-.116,.116,6):
            g.rod([x-.072,y,-.378],[x-.072,y,-.341],.016,'Rubber')
            g.box([x+.062,y,-.362],[.029,.02,.007],'Ice',.002,n=1)
    g.box([.493,0,.811],[2.282,.434,.134],'Carbon',.051)
    for x in (-.55,.94):
        g.box([x,0,.742],[.381,.217,.029],'Alloy')
        g.box([x,0,.722],[.349,.185,.016],'Ice',.008)
    for y in (-.733,.733):
        g.rod([.314,y,-.866],[.314,y,.666],.046,'Seat')
        g.rod([.315,y,.66],[.315,y*.5,.828],.046,'Seat')
    for s in (-1,1):
        # Slim articulating pantograph wipers follow the windshield
        def W(t,d=0):return H(2.78+t*.959+d,-.32+t*.74,.038)
        for d in [0,.047]:
            g.tube([W(t,d) for t in L(0,.596,26)] if s>0 else [W(t,d)*[1,-1,1] for t in L(0,.596,26)],.012,'Steel')
        for d,r,m in [(0,.019,'Carbon'),(-.019,.011,'Rubber')]:
            g.tube([H(3.021+t*.826,-.196+t*.695,.033+d)*[1,s,1] for t in L(0,1,34)],r,m)
        p=H(2.78,-.336,.009)*[1,s,1]
        g.rod(p-.07*X,p+.058*X,.043,'Steel')
        g.bolt(p+.053*X,X,.02)
        g.rod(W(.596)*[1,s,1],H(3.402,.11,.035)*[1,s,1],.02,'Carbon')

def exterior(g):
    # cable deflector glued down the central windshield mullion
    g.tube(H(U1,L(-.415,1.094,60),.025),.022,'Steel')
    for high in [False,True]:
        s=1 if high else -1
        p=H(U1,1.041 if high else -.92,.002)
        def at(x,z):return p+vec(x,0,z*s)
        g.rod(at(-.241,-.121),at(.052,.039),.043,'Carbon')
        g.rod(at(-.248,-.094),at(.054,.285),[.042,.021],'Steel')
        g.rod(at(.011,.147),at(.216,.429),[.046,.009],'Steel')
        g.rod(at(.051,.201),at(.234,.164),[.042,.008],'Alloy')
        g.rod(at(.036,.179),at(-.023,-.125),[.036,.067],'Steel')
        for d in (.086,.172):
            for a in (-1,1):g.bolt(at(.024,d)+Y*.032*a,Y*a,.012)
        for j in range(6):
            g.rod(at(.084+j*.016,.234+j*.023),at(.102+j*.016,.231+j*.023),.009,'Nickel',6)
    for s in (-1,1):
        def side(u,v,d=0):return H(u,v,d)*[1,s,1]
        def outward(u,v):return norm(u,v)*[1,s,1]
        # Rear door locks and handholds
        for u in [-3.136,-1.818]:
            p=side(u,-.323);n=outward(u,-.323)
            g.rod(p-.019*n,p+.032*n,.047,'Steel')
            g.rod(p+.033*n,p+.052*n-.131*Z,.019,'Alloy')
            g.bolt(p+.039*n,n)
        for v in [-.411,.089]:
            g.tube(side(-1.742,L(v-.114,v+.079,11),.008),.024,'Steel')
            for u in (-1.812,-1.671):
                g.bolt(side(u,v,.011),outward(u,v),.012)
        for v in [.307,-.564]:
            for u in L(-3.17,-1.61,18):
                g.rod(side(u,v),side(u,v,.005),.009,'Alloy',10)
        # Four tie-down eyes and tread attachment clips
        for x in (-1.13,1.53):
            p=vec(x,s*.838,-1.279)
            g.rod(p-.096*s*Y,p+.032*s*Y,.05,'Steel')
            g.tor(p+.054*s*Y-.034*Z,X,.062,.011,'Alloy')
            g.rod(p-.049*X,p+.049*X,.025,'Alloy')
            g.bolt(p+.046*X,X,.016)
            g.rod([x,s*.843,-1.269],[x,s*1.141,-1.513],.027,'Steel')
        for u in (-.318,.817):
            p=side(u,-.82)
            g.tube([side(u+t,-.822,.009 if abs(t)>.107 else .071) for t in L(-.15,.15,14)],.015,'Steel')
        # Service markings and warning outlines on each side
        for u,v,txt,w in [(-.491,-.28,'SLIDE',.058),(.895,-.225,'OPEN',.041),(-.576,-.88,'NO STEP',.054),(1.016,-.862,'JACK',.046)]:
            lettering(g,txt,w,lambda a,b:side(u-s*a,v+b*.897,.002),'Petrol' if v>-.4 else 'Pearl')
        for i in range(3):
            middle=-1.549-.084*i
            def flag(a,b):return side(middle+a+.28*b,.53+b,.003)
            g.grid([[flag(a,b) for a in (-.028*s,.028*s)] for b in L(-.124,.124,16)],'Flame' if i==0 else 'Petrol')
        # Forward landing lamps, recessed metal parabola, central chip and front cover
        p=side(3.733,-.779,.009);d=outward(3.733,-.779)
        g.turn(p,d,[(-.059,.081),(.018,.089),(.042,.084),(.043,.07),(.009,.028)],['Carbon','Alloy','Rubber','Nickel'])
        g.rod(p+.011*d,p+.034*d,.021,'Ice')
        g.turn(p,d,[(.043,.072),(.048,.069),(.057,.035),(.058,.005)],'Glass')
    g.box([-.103,0,-1.301],[.29,.091,.053],'Steel',.022)
    g.rod([-.086,0,-1.301],[-.274,0,-1.676],[.026,.007],'Carbon')
    for x in (-1.13,1.53):
        # Rough cast collars carrying the transverse spring to the saddle
        for s in (-1,1):
            p=vec(x,s*1.30,-2.10)
            for a in (-1,1):
                g.rod(p+.079*a*X+.047*Z,p+.039*a*X+.144*Z-.029*s*Y,.018,'Steel')
                g.bolt(p+.082*a*X+.043*Z+.045*s*Y,Y*s,.011)
    # Searchlight power loop
    g.tube(arc([.808,-.247,-1.19],[.754,-.23,-1.528],[1.139,-.21,-1.387]),.019,'Rubber')
    for i in (-1,1):
        g.bolt(vec(1.191,i*.243,-1.214),-Z,.014)

def points(ob):
    arr=np.empty(len(ob.data.vertices)*3,dtype='f')
    ob.data.vertices.foreach_get('co',arr)
    return arr.reshape(-1,3).astype(float)
def measure(ob):
    me=ob.data;pts=points(ob)
    assert np.isfinite(pts).all() and len(me.uv_layers)
    n=len(me.polygons)
    assert n*3==len(me.loops)
    tri=np.empty(n*3,dtype=np.int32);me.loops.foreach_get('vertex_index',tri)
    tri=tri.reshape(-1,3)
    a,b,c=pts[tri].transpose(1,0,2)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
    print('Triangle check',ob.name,n,'min area',area.min(),'zero',sum(area==0),flush=True)
    assert area.min()>0
    info=dict(triangles=n,vertices=len(pts),min=pts.min(0).round(6).tolist(),max=pts.max(0).round(6).tolist(),
              dimensions=np.ptp(pts,axis=0).round(6).tolist(),slots=[m.name.split('.')[0] for m in me.materials])
    if ob.name.startswith('SM_Heli'):
        assert n<1500000 and 'Glass' in info['slots']
        def check_circle(c,axes,r,k):
            rel=pts-c;cross=rel[:,axes]
            sel=(np.abs(rel[:,3-sum(axes)])<.00001)&(np.abs(np.linalg.norm(cross,axis=1)-r)<.00001)
            assert sel.sum()>=k,(c,r,sel.sum())
            center=pts[sel].mean(0)
            assert np.max(np.abs(center-c))<.00001,(c,center)
            return center.round(6).tolist()
        info['rail_sections']=[check_circle([x,y,-2.1],[1,2],.054,40) for y in (-1.3,1.3) for x in (-2.47,-2.2,0,2.2,2.24)]
        info['beacon']=check_circle([-9,0,2.2],[0,1],.061,40)
        info['searchlight']=check_circle([1.2,0,-1.5],[0,1],.17,64)
    else:
        tail=ob.name.startswith('SM_Tail')
        flat=pts[:,[0,2] if tail else [0,1]]
        diameter=2*np.linalg.norm(flat,axis=1).max()
        assert abs(diameter-(2.026 if tail else 11))<.00001,diameter
        info['swept_diameter']=round(float(diameter),6)
    return info
def deliver(objects):
    data=dict(source='Original procedural model, out/build.py and project kit/panel_kit.py',seed=371,licence='Private project. No external model or texture assets.',blender=bpy.app.version_string,meshes={},materials=slots)
    for ob in objects:
        info=data['meshes'][ob.name]=measure(ob)
        info['assembly_in_blender']=list(np.round(A(ob.location,dtype=float),5))
        pos=ob.location.copy();ob.location=(0,0,0)
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True);bpy.context.view_layer.objects.active=ob;bpy.context.view_layer.update()
        path=str(dest/(ob.name+'.fbx'))
        result=bpy.ops.export_scene.fbx(filepath=path,object_types={'MESH'},use_selection=True,
            mesh_smooth_type='FACE',apply_unit_scale=True,axis_forward='-Z',axis_up='Y',bake_anim=False,add_leaf_bones=False)
        assert 'FINISHED' in result
        ob.location=pos
        bpy.ops.object.select_all(action='DESELECT')
        assert 'FINISHED' in bpy.ops.wm.fbx_import(filepath=path,use_anim=False)
        other,=bpy.context.selected_objects
        print('Roundtrip',ob.name,other.matrix_world,flush=True)
        assert np.max(np.abs(A(other.matrix_world)-np.eye(4)))<1e-5
        readback=measure(other)
        assert readback['triangles']==info['triangles']
        assert readback['slots']==info['slots'],readback['slots']
        assert np.allclose(readback['dimensions'],info['dimensions'],atol=1e-5)
        info['fbx_round_trip']=True
        bpy.data.objects.remove(other,do_unlink=True)
    (dest/'asset.json').write_text(json.dumps(data,indent=2),encoding='utf8')
    print('Verified all FBXs',flush=True)

def sheet():
    # 2 by 3. Read the written frames as display RGB and average 2x2.
    w,h,pad=720,405,10
    sheet=np.ones((3*h+pad*4,2*w+pad*3,3),dtype='f')*A([.036,.062,.098])
    for i,name in enumerate(('Front','Rear','Side','Hang','Cockpit','Hub')):
        im=bpy.data.images.load(str(dest/(name+'.png')),check_existing=False)
        im.colorspace_settings.name='Non-Color'
        assert tuple(im.size)==(2*w,2*h)
        raw=np.empty(2*w*2*h*4,dtype='f');im.pixels.foreach_get(raw)
        row,col=divmod(i,2);x=pad+col*(w+pad);y=pad+(2-row)*(h+pad)
        sheet[y:y+h,x:x+w]=raw.reshape(h,2,w,2,4).mean(axis=(1,3))[:,:,:3]
        bpy.data.images.remove(im)
    write_png(dest/'Sheet.png',sheet)
    print('Sheet complete',flush=True)

def split_glass(g):
    """Optional opaque body plus separate glazing for a two-component assembly."""
    slots_array=np.asarray(g.s)
    count=0
    for name,pick in [('SM_Airframe',slots_array!='Glass'),('SM_Glazing',slots_array=='Glass')]:
        piece=Model()
        for k in ('p','n','uv'):
            setattr(piece,k,[np.concatenate(getattr(g,k))[pick]])
        piece.s=slots_array[pick].tolist()
        ob=finish(piece,name)
        n=len(ob.data.polygons);count+=n
        bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
        path=str(dest/(name+'.fbx'))
        assert 'FINISHED' in bpy.ops.export_scene.fbx(filepath=path,use_selection=True,object_types={'MESH'},mesh_smooth_type='FACE',bake_anim=False)
        bpy.ops.object.select_all(action='DESELECT')
        assert 'FINISHED' in bpy.ops.wm.fbx_import(filepath=path,use_anim=False)
        other,=bpy.context.selected_objects
        assert len(other.data.polygons)==n and np.max(np.abs(A(other.matrix_world)-np.eye(4)))<1e-5
        print(name,n,'triangles')
    assert count==len(bpy.data.objects['SM_Helicopter'].data.polygons)
    print('Verified split',count,flush=True)

def build():
    half=shell();skid(half)
    g=mirror(half);belly(g)
    deck(g);aft(g);cabin(g);equipment(g);exterior(g)
    finish(g,'SM_Helicopter')
    if mode=='split':
        split_glass(g)
        return
    finish(rotor(),'SM_Rotor',(0,0,2.1))
    finish(rotor(True),'SM_TailRotor',(-8.8,-.35,1.3))
    if mode in ('final','check'):deliver(list(sc.objects))
    if mode!='check':render()
    if mode=='final':sheet()
build()
