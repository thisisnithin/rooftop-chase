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
    for v in json.loads(os.environ['BOT_VIEWS']):      # [place or null, where the camera is from his feet (ahead, right, up), what it looks at, fov]
        if v[0]: stand(*v[0])
        t=time.time()
        while time.time()-t<(2.5 if v[0] else .2): yield
        if v[0]:
            t=time.time()
            while time.time()-t<.5: h.add_movement_input(h.get_actor_forward_vector(),.4); yield
            t=time.time()
            while time.time()-t<2: yield
        o=h.get_actor_location(); f,r=h.get_actor_forward_vector(),h.get_actor_right_vector(); at=lambda q: V(o.x+(f.x*q[0]+r.x*q[1])*100,o.y+(f.y*q[0]+r.y*q[1])*100,o.z-92+q[2]*100)
        cam.set_actor_location_and_rotation(at(v[1]),unreal.MathLibrary.find_look_at_rotation(at(v[1]),at(v[2])),False,True); cam.camera_component.set_field_of_view(v[3]); pc.set_view_target_with_blend(cam,0); t=time.time()
        while time.time()-t<2.2: yield
        fr=[]; last=time.perf_counter(); t=time.time()
        while time.time()-t<.8:
            yield
            n=time.perf_counter(); fr.append((n-last)*1000); last=n
        cmd('shot')
        for k in range(4): yield
        an=h.mesh.get_anim_instance(); mo=an.get_current_active_montage(); seq=None
        try: seq=str(mo.get_editor_property('slot_anim_tracks')[0].get_editor_property('anim_track').get_editor_property('anim_segments')[0].get_editor_property('anim_reference').get_name())
        except Exception as e: seq=str(e)[:80]
        res.append({'pose':seq,'speed':round(h.get_velocity().length()),'charge':'','hero':[round(o.x),round(o.y),round(o.z)],'view':v[1],'fps':round(1000*len(fr)/sum(fr))}); pc.set_view_target_with_blend(h,0)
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

