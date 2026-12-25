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
    snd=G.get_all_actors_of_class(w,unreal.ChaseSound); res.append({'actors':len(snd)}); f=V(1,0,0); h.press_sprint(); t=time.time(); seen={}; peak=0
    while time.time()-t<14:
        now=time.time()-t
        if now<9: h.add_movement_input(f,1.0)
        if 2<now<2.1 or 5<now<5.1: h.press_jump()
        if 9.5<now<9.6: h.press_launch()
        if 10.6<now<10.7: h.release_launch()
        n=0
        for c in snd[0].get_components_by_class(unreal.AudioComponent) if snd else []:
            if c.is_playing(): n+=1; k=str(c.sound.get_name()) if c.sound else '?'; seen[k]=max(seen.get(k,0),round(c.volume_multiplier,2))
        peak=max(peak,n); yield
    res.append({'most at once':peak,'heard':seen})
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

