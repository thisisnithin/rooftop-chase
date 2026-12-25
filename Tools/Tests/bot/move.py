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
    x,y,yaw=json.loads(os.environ['BOT_VIEWS']); stand(x,y,yaw); t=time.time()
    while time.time()-t<2: yield
    def look(p,q,fov):
        cam.detach_from_actor(unreal.DetachmentRule.KEEP_WORLD,unreal.DetachmentRule.KEEP_WORLD,unreal.DetachmentRule.KEEP_WORLD)
        o=h.get_actor_location(); f,r=h.get_actor_forward_vector(),h.get_actor_right_vector(); at=lambda q: V(o.x+(f.x*q[0]+r.x*q[1])*100,o.y+(f.y*q[0]+r.y*q[1])*100,o.z-92+q[2]*100)
        cam.set_actor_location_and_rotation(at(p),unreal.MathLibrary.find_look_at_rotation(at(p),at(q)),False,True); cam.camera_component.set_field_of_view(fov); k=unreal.AttachmentRule.KEEP_WORLD; cam.attach_to_actor(h,'',k,k,k,False); pc.set_view_target_with_blend(cam,0)
    way=h.get_actor_forward_vector()
    def go(sec,on=True):
        t=time.time()
        while time.time()-t<sec:
            if on: h.add_movement_input(way,1.0)
            yield
    def snap(name):
        cmd('shot'); res.append({'shot':name,'speed':round(h.get_velocity().length()),'z':round(h.get_actor_location().z)})
        for k in range(3): h.add_movement_input(way,1.0 if 'run' in name or 'air' in name else 0.0); yield
    look([.5,2.0,1.6],[.2,0,1.35],42); h.press_sprint()
    yield from go(1.3); yield from snap('run1'); yield from go(.35); yield from snap('run2')
    h.press_launch(); yield from go(.45); h.release_launch(); yield from go(.35); yield from snap('air up'); yield from go(.45); yield from snap('air down'); h.release_sprint()
    yield from go(1.2,False); yield from snap('landed'); look([1.0,-.75,1.7],[0,0,1.6],30); yield from go(2.0,False); yield from snap('settled')
    def rate(sec=2.0):
        fr=[]; last=time.perf_counter(); t=time.time()
        while time.time()-t<sec:
            yield
            n=time.perf_counter(); fr.append((n-last)*1000); last=n
        S['ms']=round(sum(fr)/len(fr),2)
    for turn in range(3):
        for name,c in (('physics on',('r.HairStrands.Enable 1','r.HairStrands.Simulation 1')),('physics off',('r.HairStrands.Enable 1','r.HairStrands.Simulation 0')),('no hair',('r.HairStrands.Enable 0',))):
            [cmd(q) for q in c]; yield from go(.6,False); yield from rate(1.6); res.append({name:S['ms']})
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

