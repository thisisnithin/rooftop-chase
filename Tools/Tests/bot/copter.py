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
    c=G.get_all_actors_of_class(w,unreal.ChaseHelicopter)[0]
    for name,p,q,fov in (('three quarter',(9,8,1),(0,0,0),50),('below',(1.5,3.4,-4.0),(0,.4,-1.2),65),('cockpit',(4.2,3.0,.6),(1.6,0,0),45),('rear',(-13,-7,2),(-2,0,.3),50),('far',(30,38,-14),(0,0,0),40),('hub',(2.2,1.8,3.2),(0,0,2.1),45)):
        t=time.time(); fr=[]; last=time.perf_counter()
        cam.detach_from_actor(unreal.DetachmentRule.KEEP_WORLD,unreal.DetachmentRule.KEEP_WORLD,unreal.DetachmentRule.KEEP_WORLD); cam.camera_component.set_field_of_view(fov); pc.set_view_target_with_blend(cam,0)
        while time.time()-t<2.5:
            o=c.get_actor_location(); f,r=c.get_actor_forward_vector(),c.get_actor_right_vector(); at=lambda a: V(o.x+(f.x*a[0]+r.x*a[1])*100,o.y+(f.y*a[0]+r.y*a[1])*100,o.z+a[2]*100)
            cam.set_actor_location_and_rotation(at(p),unreal.MathLibrary.find_look_at_rotation(at(p),at(q)),False,False); yield
            n=time.perf_counter(); fr.append((n-last)*1000); last=n
        cmd('shot'); res.append({'shot':name,'ms':round(sum(fr[20:])/max(1,len(fr[20:])),1)})
        for k in range(3): yield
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

