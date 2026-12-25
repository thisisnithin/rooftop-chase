import unreal, json, math, os, traceback
OUT=os.environ['BOT_OUT']; STYLE=os.environ.get('BOT_STYLE','good'); SHOTS=float(os.environ.get('BOT_SHOTS','0'))
V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; DT=1/60.0; S={'d':1.0,'n':0}; M=unreal.MathLibrary; ONLY=[q for q in os.environ.get('BOT_ONLY','').split(',') if q]
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json')); log={'style':STYLE,'roofs':[],'fails':[],'gap':[],'events':[]}
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def save(): json.dump(log,open(OUT+'/log.json','w'))
def local(r,p):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); dx,dy=p.x/100-r['near'][0],p.y/100-r['near'][1]; return dx*c+dy*s,-dx*s+dy*c
def world(r,a,b):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return r['near'][0]+a*c-b*s,r['near'][1]+a*s+b*c
def ease(u): u=max(0,min(1,u)); return u*u*(3-2*u)
def mix(a,b,u): return a+(b-a)*u
def slow(d): G.set_global_time_dilation(S['w'],d); S['d']=d
def bone(n): return S['h'].get_editor_property('mesh').get_socket_location(n)
def setup():
    w=S['w']; cmd('EnableCheats'); cmd('summon /Script/CinematicCamera.CineCameraActor'); S['cam']=c=G.get_all_actors_of_class(w,unreal.CineCameraActor)[0]; c.set_actor_enable_collision(False)
    k=S['k']=c.get_cine_camera_component(); fb=k.get_editor_property('filmback'); fb.set_editor_property('sensor_width',36.0); fb.set_editor_property('sensor_height',20.25); k.set_editor_property('filmback',fb); k.set_constraint_aspect_ratio(False); pp=k.get_editor_property('post_process_settings')
    for n,v in (('motion_blur_amount',.5),('motion_blur_max',4.0),('vignette_intensity',.5),('film_grain_intensity',.1),('auto_exposure_bias',float(os.environ.get('BOT_EXP','2.0')))): pp.set_editor_property('override_'+n,True); pp.set_editor_property(n,v)
    k.set_editor_property('post_process_settings',pp)
    for c in ('r.MotionBlurQuality 4','r.DepthOfFieldQuality 4','r.TSR.History.ScreenPercentage 200','DisableAllScreenMessages'): cmd(c)
    S['pc'].get_hud().set_editor_property('show_hud',False)
    vol=G.get_all_actors_of_class(w,unreal.PostProcessVolume)[0]; st=vol.get_editor_property('settings'); wb=st.get_editor_property('weighted_blendables'); arr=list(wb.get_editor_property('array'))      # the cloud hangs a little higher for the film, so he is not lost in it
    for q in arr:
        o=q.get_editor_property('object')
        if o and 'LowCloud' in o.get_name(): m=unreal.MaterialLibrary.create_dynamic_material_instance(w,o); m.set_scalar_parameter_value('Base',175.0); q.set_editor_property('object',m); log['cloud']='raised'
    wb.set_editor_property('array',arr); st.set_editor_property('weighted_blendables',wb); vol.set_editor_property('settings',st)
def look(at,frm,mm,focus=None,f=2.8,shake=0.0):
    t=S['n']*DT; q=lambda a,b: math.sin(t*a+b)*.6+math.sin(t*a*2.3+b*2)*.4; r=M.find_look_at_rotation(frm,at); r=R(roll=shake*.4*q(3.1,1),pitch=r.pitch+shake*q(4.3,2),yaw=r.yaw+shake*q(3.7,5))
    S['pc'].set_view_target_with_blend(S['cam'],0); S['cam'].set_actor_location_and_rotation(frm,r,False,True); k=S['k']; k.set_editor_property('current_focal_length',mm); k.set_editor_property('current_aperture',f)
    fs=k.get_editor_property('focus_settings'); fs.set_editor_property('focus_method',unreal.CameraFocusMethod.MANUAL); fs.set_editor_property('manual_focus_distance',((focus or at)-frm).length()); k.set_editor_property('focus_settings',fs)
def take(name,on=True):
    if on and (not ONLY or name in ONLY): S['snap']=name
class Rig:                                             # a camera that glides: it follows him softly and never jerks with his feet
    def __init__(q,p,way): q.p=p; q.v=V(0,0,0); q.w=way
    def follow(q,p,way,side=.55,up=.16):
        q.p=V(p.x,p.y,mix(q.p.z,p.z,up)); q.w=(q.w*(1-.10)+way*.10).normal(); return q.p
T=['','r.MegaLights.HairStrands 0','r.MegaLights.HairVoxelTraces 0','r.MegaLights.HairStrands.ScreenTraces 0','r.MegaLights.HairStrands.Transmittance.ScreenTrace 0','r.HairStrands.SkyLighting 0']; BACK=['']+[q[:-1]+'1' for q in T[1:]]
def sw(t):
    if t<2.9: return
    k=S.get('sw',-1)
    if k>=0: cmd(BACK[k]) if BACK[k] else None
    k=(k+1)%6; S['sw']=k; cmd(T[k]) if T[k] else None
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement'); route=G.get_all_actors_of_class(w,unreal.ChaseRoute)[0]; heli=G.get_all_actors_of_class(w,unreal.ChaseHelicopter)[0]
    S['h'],S['pc']=h,pc; h.disable_input(pc); f0=V(1,0,0); up=V(0,0,1)
    for i in range(8): yield
    for kv in filter(None,os.environ.get('BOT_HAIR','').split(',')): k_,v_=kv.split('='); h.set_editor_property(k_,float(v_))
    setup(); [cmd(c_) for c_ in os.environ.get('BOT_CMD','').split(';') if c_]; start=h.get_actor_location(); g=start-V(0,0,92)
    while G.get_time_seconds(w)<6.9: look(g+V(0,0,95),g+V(200,60,60),50); yield
    n=int(2.0/DT)                                         # 1: the mask, lit by lightning
    for i in range(n):
        u=ease(i/n); q=bone('head'); look(q+V(4,0,2),q+V(mix(150,118,u),mix(78,52,u),mix(-22,-10,u)),60,focus=q+V(8,0,0),f=2.0,shake=.10); take('a',i%10==0); yield
    h.press_launch(); h.release_launch(); S['rig']=None; cut=dict(); hz=None
    if STYLE!='jog': h.press_sprint()
    idx=-1; t=0.0; charging=False; pressed=0; jumped=-1; fails=0; nextgap=0; nextshot=1.0; charge=0; grabbed=None; wasair=True; order=0
    while t<230:
        t+=DT*S['d']; p=h.get_actor_location(); st=route.get_state(); name=h.get_move_name(); speed=math.hypot(mv.velocity.x,mv.velocity.y)/100
        if route.get_fails()!=fails:
            fails=route.get_fails(); log['fails'].append({'t':round(t,1),'at roof':idx,'next':plan[idx+1]['kind'] if idx+1<len(plan) else 'final','m':round(route.get_hero_distance()/100),'gap':round(route.get_gap()/100)}); save()
            if fails>=6: break
        if name=='Ground' and p.z>600:
            for i,r in enumerate(plan):
                a,b=local(r,p)
                if -1<a<r['len']+1 and abs(b)<25 and abs(p.z/100-0.92-r['top'])<1.5:
                    if i!=idx:
                        if i>idx: log['roofs'].append([i,r['kind'],round(t,1),round(a,1),round(speed*3.6)])
                        idx=i; charging=False; jumped=-1
                    break
        if t>=nextgap: log['gap'].append([round(t),round(route.get_gap()/100),round((heli.get_actor_location()-p).length()/100),name]); nextgap+=2.5
        if SHOTS and t>=nextshot: cmd('shot'); nextshot+=SHOTS
        rr=plan[max(idx,0)]; cy,sy=math.cos(math.radians(rr['yaw'])),math.sin(math.radians(rr['yaw'])); fw,rt=V(cy,sy,0),V(-sy,cy,0); a_=p+mv.velocity*(DT*S['d']); left=rr['len']-local(rr,p)[0]
        S['i']=S.get('i',0)+1; a_=p+mv.velocity*DT
        if t<4.6: q_=bone('head')+mv.velocity*DT; look(q_+V(0,0,-6),q_-fw*15-rt*230+V(0,0,-8),55,focus=q_,f=8); sw(t); take('h',2.95<t<3.65)
        elif t<6.6: look(a_+V(0,0,-20),a_-fw*330-rt*260+V(0,0,10),30,focus=a_,f=8); take('w',False)
        elif t<9.2: S['pc'].set_view_target_with_blend(h,0); return
        else: return
        if st==unreal.ChaseState.CAUGHT:
            log['caught']={'t':round(t,1),'run time':round(route.get_run_time(),1),'fails':fails}; save()
            v0=S['view']; b0=heli.get_actor_location(); v0=S['cam'].get_actor_location()-b0; ang=math.atan2(v0.y,v0.x); rad=math.hypot(v0.x,v0.y); hh=v0.z; aim=S['aim']-b0; was=b0; n=int(5.8/DT)
            for i in range(n):
                b1=heli.get_actor_location(); move=b1-was; was=b1; b1=b1+move; u=ease(i/n); k_=ease(i/30); slow(mix(.5,1.0,ease(i/34))); q=bone('spine_03')-heli.get_actor_location(); aim=aim*(1-.08)+(q*.66+V(0,0,-10))*.08
                an=ang+math.radians(100)*u; d_=mix(rad,900,ease(i/60)); look(b1+aim,b1+V(d_*math.cos(an),d_*math.sin(an),mix(hh,-330,ease(i/90))),mix(30,34,u),focus=b1+q,f=3.5,shake=.05); take('g'); yield
            break
        if st in (unreal.ChaseState.FAILED,unreal.ChaseState.LOST): h.release_launch() if charging else None; charging=False; jumped=-1; yield; continue
        r=plan[max(idx,0)]; n=plan[idx+1] if 0<=idx<len(plan)-1 else None; a,b=local(r,p); d=r['len']-a; aim=0.0
        kind='final' if idx==len(plan)-1 else n['kind'] if n else ''
        if kind=='wall_l': aim=-2.6
        if kind=='wall_r': aim=2.6
        if idx<0: tx,ty=world(plan[0],35,0)
        elif kind=='final': tx,ty=heli.get_actor_location().x/100,heli.get_actor_location().y/100
        elif d>1.5 and name=='Ground': tx,ty=world(r,min(r['len'],a+18),aim)
        elif aim and name!='Ground' and local(n,p)[0]<-3: tx,ty=world(n,min(-2,local(n,p)[0]+12),aim*(1.6 if name!='WallRun' else 2.4))
        else: tx,ty=world(n,max(12,local(n,p)[0]+15),0)      # always ahead of him: aiming at a fixed spot turned him round when he flew past it
        way=V(tx-p.x/100,ty-p.y/100,0); L=max(0.01,way.length()); way=V(way.x/L,way.y/L,0)
        if not(STYLE=='stop' and idx==4 and fails==0): 
            if STYLE!='late' or name!='Ground' or int(t*60)%240>50: h.add_movement_input(way,1.0,False)     # late: hesitates now and then
        pc.set_control_rotation(R(roll=0,pitch=-6 if kind!='final' else 4,yaw=math.degrees(math.atan2(way.y,way.x))))
        lead=2.0 if STYLE!='late' else 1.2+4*((idx*7)%5)/5
        if name=='Ground' and idx>=0 and jumped!=idx:
            if STYLE=='fall' and idx==5 and fails==0: pass
            elif kind in('launch','final'):
                want=0.33 if kind=='launch' else (0.6 if STYLE=='weak' else 1.0)
                if not charging and d<speed*0.8*want+3: h.press_launch(); charging=True; charge=0
                elif charging:
                    charge+=DT
                    if d<1.2 or (STYLE=='weak' and kind=='final' and charge>=0.48): h.release_launch(); charging=False; jumped=idx; order=0; log['events'].append(['launch',kind,round(charge,2)])
            elif d<lead: h.press_jump(); jumped=idx; pressed=t; order=0
        elif name!='Ground' and jumped==idx:
            if kind=='hook' and order==0 and t-pressed>0.3: h.press_grapple(); order=1; log['events'].append(['hook',h.get_move_name()])
            if kind=='final' and (heli.get_actor_location()-p).length()<3500: h.press_grapple()
        yield
    log['end']={'t':round(t,1),'roof':idx,'state':str(route.get_state()),'fails':fails}
def tick(dt):
    try:
        if 'w' not in S:
            w=unreal.find_object(None,'/Game/Krrish/Maps/L_Chase.L_Chase')
            if not w or not G.get_player_character(w,0): return
            S['w']=w; S['run']=run()
        S['snap']=None; next(S['run']); S['n']+=1
        if S['snap']: cmd('shot'); log.setdefault('shots',[]).append(S['snap'])
        return
    except StopIteration: open(OUT+'/done','w').write('ok')
    except Exception: open(OUT+'/done','w').write(traceback.format_exc())
    save(); unreal.unregister_slate_post_tick_callback(H); cmd('quit')
H=unreal.register_slate_post_tick_callback(tick)