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
    cam.camera_component.set_field_of_view(50); r=plan[2]; h.press_launch(); h.release_launch()
    for i in range(150): yield
    f=V(math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])),0); z=r['top']*100
    def put(u):
        x,y=world(r,u); mv.stop_movement_immediately(); h.set_actor_location(V(x*100,y*100,z+100),False,True); return V(x*100,y*100,z)
    rows=[]; put(2); g=V(*[getattr(put(24),k) for k in 'xyz']); put(4); at=g+V(f.y*420,-f.x*420,230); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,g+V(0,0,60)),False,True)
    def cost(n):
        q=[]; last=time.perf_counter()
        for i in range(n):
            yield
            now=time.perf_counter(); q.append((now-last)*1000); last=now
        q.sort(); rows.append((name,round(q[len(q)//2],1),round(q[int(len(q)*.95)],1)))
    for i in range(60): yield
    name='nothing'; yield from cost(60)
    L=unreal.EditorAssetLibrary if hasattr(unreal,'EditorAssetLibrary') else None
    for name in ('3D/Systems/Grid3D_Flip_Splash','3D/Systems/Grid3D_Flip_Pool'):
        s=unreal.load_asset('/NiagaraFluids/Templates/Liquid/'+name)
        c=unreal.NiagaraFunctionLibrary.spawn_system_at_location(h,s,g+V(0,0,5),unreal.Rotator(0,0,0),V(1,1,1),False,True); t0=time.time(); n=0
        while time.time()-t0<14: n+=1; yield                 # real seconds, for its shaders
        rows.append((name,'frames waited',n,'active',c.is_active())); c.reinitialize_system()
        for i in range(150):
            if i in (6,20,45,90,140): cmd('shot')
            yield
        yield from cost(50); c.destroy_component(h)
        for i in range(10): yield
    open(r'C:/Users/nithi/AppData/Local/Temp/claude/s/694855720433/scratchpad/bot/sim.txt','w').write('\n'.join(map(str,rows)))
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
