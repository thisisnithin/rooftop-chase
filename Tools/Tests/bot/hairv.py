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
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement'); route=G.get_all_actors_of_class(w,unreal.ChaseRoute)[0]; heli=G.get_all_actors_of_class(w,unreal.ChaseHelicopter)[0]
    S['h'],S['pc']=h,pc; h.disable_input(pc)
    for i in range(8): yield
    setup(); g_=h.get_component_by_class(unreal.GroomComponent); log['props']=[]
    def put(obj,**k):
        for n,v in k.items():
            try: obj.set_editor_property(n,v)
            except Exception as e: log['props'].append(str(e)[:120])
    def sim(**k):
        q=g_.get_editor_property('simulation_settings'); u=q.get_editor_property('simulation_setup'); put(u,**k); q.set_editor_property('simulation_setup',u); g_.set_editor_property('simulation_settings',q)
    def run(kind):
        put(h,hair_top_speed=600.0,hair_speed_share=.4); h.restart()
        for i in range(50): yield
        if kind=='still': put(h,hair_top_speed=0.0,hair_speed_share=0.0)
        if kind=='turn': sim(angular_velocity_scale=0.0)
        if kind=='nohit': g_.reset_collision_components()
        h.press_launch(); h.release_launch()
        for i in range(24):
            if kind=='reset': sim(reset_simulation=i<3)
            q_=bone('head')+mv.velocity*DT; look(q_,q_+V(230,70,5),50,focus=q_,f=8); take('w',i%2==0); yield
    for kind in ('base','base2','base3'): yield from run(kind)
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