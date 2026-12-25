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
    wx=G.get_all_actors_of_class(w,unreal.ChaseWeather)[0]
    def water(): return [(c.get_name(),round((c.get_world_location()-V(world(r,0)[0]*100,world(r,0)[1]*100,z)).dot(f)/100,1),round(c.get_world_scale().x,2)) for c in wx.get_components_by_class(unreal.StaticMeshComponent) if c.is_visible() and c.static_mesh and 'SM_Water' in c.static_mesh.get_name()]
    cam.camera_component.set_field_of_view(62); g=put(22.4); put(2); h.press_sprint(); at=g+V(f.y*330,-f.x*330,95); seen={}
    for i in range(80):
        h.add_movement_input(f,1.0,False); p=h.get_actor_location(); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,g+V(0,0,50)),False,True)
        for n,u,s in water(): seen.setdefault((n,u),s)
        if abs((p-g).dot(f))<330 or 330<=(p-g).dot(f)<700: cmd('shot')
        yield
    res.append(sorted((u,s) for (n,u),s in seen.items()))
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
