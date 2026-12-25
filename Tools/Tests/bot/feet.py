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
    ism=[c for c in h.get_components_by_class(unreal.InstancedStaticMeshComponent)]; mesh=h.get_component_by_class(unreal.SkeletalMeshComponent); rows=[]
    put(2); h.press_sprint()
    for i in range(110):
        h.add_movement_input(f,1.0,False); p=h.get_actor_location(); half=h.capsule_component.get_scaled_capsule_half_height()
        rows.append((i,round(mv.velocity.length()),[round(mesh.get_socket_location(n).z-(p.z-half),1) for n in ('foot_l','foot_r')],{c.get_name():c.get_instance_count() for c in ism},round(p.z-z,1)))
        yield
    open(r'C:/Users/nithi/AppData/Local/Temp/claude/s/694855720433/scratchpad/bot/feet.txt','w').write('\n'.join(map(str,rows)))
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
