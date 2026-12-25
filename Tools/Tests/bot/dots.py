import unreal, json, math, os, time, traceback
OUT=os.environ['BOT_OUT']; ROOFS=json.loads(os.environ.get('BOT_ROOFS','[0,7,14,25]')); V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; S={}; res=[]
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json'))
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def world(r,a,b=0):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return r['near'][0]+a*c-b*s,r['near'][1]+a*s+b*c
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement')
    cmd('DisableAllScreenMessages'); cmd('ShowHUD'); t=time.time()
    while time.time()-t<5: yield
    down=lambda x,y,top=45000: unreal.SystemLibrary.line_trace_single(w,V(x,y,top),V(x,y,-900),unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[h],unreal.DrawDebugTrace.NONE,True).to_tuple()[4].z
    def stand(x,y,yaw=0,top=450): h.set_actor_location_and_rotation(V(x*100,y*100,down(x*100,y*100,top*100)+110),R(roll=0,pitch=0,yaw=yaw),False,True); mv.set_editor_property('velocity',V(0,0,0))
    cmd('EnableCheats'); cmd('summon /Script/Engine.CameraActor'); cam=G.get_all_actors_of_class(w,unreal.CameraActor)[0]; cam.set_actor_enable_collision(False); cam.camera_component.set_editor_property('constrain_aspect_ratio',False)
    h.press_launch(); t=time.time()
    while time.time()-t<.4: yield
    h.release_launch(); t=time.time()
    while time.time()-t<4: yield
    vol=G.get_all_actors_of_class(w,unreal.PostProcessVolume)[0]
    def expose(b): s=vol.get_editor_property('settings'); s.set_editor_property('auto_exposure_bias',b); vol.set_editor_property('settings',s)
    base=h.get_actor_location(); stand0=(base.x/100,base.y/100)
    def wait(n):
        t=time.time()
        while time.time()-t<n: yield
    def shot(cp,look,fov,name):
        o=h.get_actor_location(); f,r=h.get_actor_forward_vector(),h.get_actor_right_vector(); at=lambda q: V(o.x+(f.x*q[0]+r.x*q[1])*100,o.y+(f.y*q[0]+r.y*q[1])*100,o.z-92+q[2]*100)
        cam.set_actor_location_and_rotation(at(cp),unreal.MathLibrary.find_look_at_rotation(at(cp),at(look)),False,True); cam.camera_component.set_field_of_view(fov); pc.set_view_target_with_blend(cam,0); yield from wait(.9); cmd('shot')
        for k in range(4): yield
        res.append(name)
    if os.environ.get('BOT_EXPOSE'): expose(float(os.environ['BOT_EXPOSE']))
    f=V(math.cos(math.radians(plan[0]['yaw'])),math.sin(math.radians(plan[0]['yaw'])),0); h.press_sprint()
    for name,cs in (('off',['showflag.MotionBlur 0']),('now',['showflag.MotionBlur 1','r.MotionBlurSeparable 1']),('one pass',['r.MotionBlurSeparable 0']),('two ways',['r.MotionBlur.Directions 2']),('no half input',['r.MotionBlur.Directions 1','r.MotionBlur.HalfResInput 0']),('filter',['r.MotionBlur.HalfResInput 1','r.MotionBlurFiltering 1','r.MotionBlurSeparable 1'])):
        for c in cs: cmd(c)
        x,y=world(plan[0],8); mv.stop_movement_immediately(); h.set_actor_location(V(x*100,y*100,plan[0]['top']*100+100),False,True); pc.set_control_rotation(R(roll=0,pitch=-6,yaw=plan[0]['yaw'])); t=time.time()
        while time.time()-t<1.6: h.add_movement_input(f,1.0); yield
        cmd('shot'); res.append(name)
        for k in range(4): h.add_movement_input(f,1.0); yield
    if os.environ.get('BOT_GPU'):
        cmd('ProfileGPU')
        for k in range(5): yield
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

