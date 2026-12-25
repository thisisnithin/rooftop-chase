import unreal, json, math, os, time, traceback
OUT=os.environ['BOT_OUT']; ROOFS=json.loads(os.environ.get('BOT_ROOFS','[0,7,14,25]')); V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; S={}; res=[]
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json'))
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def world(r,a,b=0):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return r['near'][0]+a*c-b*s,r['near'][1]+a*s+b*c
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement')
    cmd('DisableAllScreenMessages'); t=time.time()
    while time.time()-t<5: yield
    cmd('EnableCheats'); cmd('summon /Script/Engine.CameraActor'); cam=G.get_all_actors_of_class(w,unreal.CameraActor)[0]; cam.set_actor_enable_collision(False); cam.camera_component.set_editor_property('constrain_aspect_ratio',False); pc.set_view_target_with_blend(cam,0)
    def timed(name):
        t=time.time()
        while time.time()-t<1.1: yield
        fr=[]; last=time.perf_counter(); t=time.time()
        while time.time()-t<1.0:
            yield
            n=time.perf_counter(); fr.append((n-last)*1000); last=n
        res.append((name,round(sum(fr)/len(fr),1)))
    smc=G.get_all_actors_of_class(w,unreal.Actor); comps=[c for a in smc for c in a.get_components_by_class(unreal.PrimitiveComponent)]
    def named(*k): return [c for c in comps if isinstance(c,unreal.StaticMeshComponent) and c.static_mesh and any(q in c.static_mesh.get_name() for q in k)]
    lights=[c for a in smc for c in a.get_components_by_class(unreal.PointLightComponent)]
    res.append(('counts',{'actors':len(smc),'prims':len(comps),'lights':len(lights),'skel':len([c for c in comps if isinstance(c,unreal.SkeletalMeshComponent)])}))
    crowd=G.get_all_actors_of_class(w,unreal.ChaseCrowd); traffic=G.get_all_actors_of_class(w,unreal.ChaseTraffic)
    v=json.loads(os.environ['BOT_VIEWS'])[0]; at,to=V(*[q*100 for q in v[0]]),V(*[q*100 for q in v[1]]); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,to),False,True); cam.camera_component.set_field_of_view(v[2]); t=time.time()
    while time.time()-t<3: yield
    yield from timed('all')
    def hide(cs,on):
        for c in cs: c.set_visibility(on)
    for name,cs in (('trees',named('RainTree')),('hedges',named('Hedge','Tropic')),('linkway',named('Linkway')),('cubes',named('Cube')),('lights',lights),('rooms',named('Room_','Blind')),('people',[c for a in crowd for c in a.get_components_by_class(unreal.PrimitiveComponent)]),('cars',[c for a in traffic for c in a.get_components_by_class(unreal.PrimitiveComponent)]),('traffic lights',[c for a in traffic for c in a.get_components_by_class(unreal.LightComponent)])):
        hide(cs,False); yield from timed('no '+name+' (%d)'%len(cs)); hide(cs,True)
    for a in crowd: a.set_actor_tick_enabled(False)
    yield from timed('crowd not ticking')
    for a in crowd: a.set_actor_tick_enabled(True)
    for on,off in (('r.VolumetricCloud 0','r.VolumetricCloud 1'),('r.VolumetricFog 0','r.VolumetricFog 1'),('r.ScreenPercentage 25','r.ScreenPercentage 60'),('r.RayTracing.Culling 3','r.RayTracing.Culling 0'),('showflag.Translucency 0','showflag.Translucency 1')):
        cmd(on); yield from timed(on); cmd(off)
    yield from timed('all again')
def tick(dt):
    try:
        if 'w' not in S:
            w=unreal.find_object(None,'/Game/Krrish/Maps/L_Chase.L_Chase')
            if not w or not G.get_player_character(w,0): return
            S['w']=w; S['run']=run()
        next(S['run']); return
    except StopIteration: open(OUT+'/done','w').write('ok')
    except Exception: open(OUT+'/done','w').write(traceback.format_exc())
    json.dump(res,open(OUT+'/log.json','w')); unreal.unregister_slate_post_tick_callback(H); cmd('quit')
H=unreal.register_slate_post_tick_callback(tick)
