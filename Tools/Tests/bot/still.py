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
    mesh=h.get_component_by_class(unreal.SkeletalMeshComponent); put(2); h.press_sprint(); was=[0,0]; hit=-100; count=0; spots=[]
    side=V(-f.y,f.x,0); put(26); x,y=world(r,15.5); g=V(x*100,y*100,z)
    A=unreal.load_asset('/Game/Krrish/City/Materials/M_SimWater'); B=unreal.load_asset('/Game/Krrish/City/Materials/M_TestWaterB'); things=[]
    for k,(m,frame) in enumerate(((A,12),(B,12),(A,20),(B,20))):
        cmd('summon /Script/Engine.StaticMeshActor'); a=[q for q in G.get_all_actors_of_class(w,unreal.StaticMeshActor) if q not in things and q.static_mesh_component.static_mesh is None][0]; things.append(a); c=a.static_mesh_component; c.set_mobility(unreal.ComponentMobility.MOVABLE); c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_static_mesh(unreal.load_asset('/Game/Krrish/City/Weather/Step/SM_Water_step_%02d'%frame)); d=c.create_dynamic_material_instance(0,m)
        a.set_actor_location_and_rotation(g+f*((k%2)*120-60)+side*(0 if k<2 else 260),unreal.Rotator(roll=0,pitch=0,yaw=r['yaw']),False,True)
    at=g-side*210+V(0,0,55); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,g+V(0,0,22)),False,True)
    for i in range(70):
        if i in (45,): cmd('shot')
        yield
    at=g-side*60-f*60+V(0,0,38); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,g-f*60+V(0,0,14)),False,True)
    for i in range(50):
        if i==40: cmd('shot')
        yield
    at=g-side*60+f*60+V(0,0,38); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,g+f*60+V(0,0,14)),False,True)
    for i in range(50):
        if i==40: cmd('shot')
        yield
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
