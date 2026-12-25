import unreal, json, math, os, time, traceback
OUT=os.environ['BOT_OUT']; ROOFS=json.loads(os.environ.get('BOT_ROOFS','[0,7,14,25]')); V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; S={}; res=[]
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json'))
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def world(r,a,b=0):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return r['near'][0]+a*c-b*s,r['near'][1]+a*s+b*c
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0)
    cmd('DisableAllScreenMessages'); t=time.time()
    while time.time()-t<5: yield
    cmd('showflag.MotionBlur 0'); cmd('EnableCheats'); cmd('summon /Script/Engine.CameraActor'); cam=G.get_all_actors_of_class(w,unreal.CameraActor)[0]; cam.set_actor_enable_collision(False); cam.camera_component.set_editor_property('constrain_aspect_ratio',False); pc.set_view_target_with_blend(cam,0)
    town=G.get_all_actors_of_class(w,unreal.ChaseCity)[0]; path=[]
    for r in plan:
        for a in (0,r['len']): x,y=world(r,a); path.append(V(x*100,y*100,r['top']*100+260))
    G.set_global_time_dilation(w,0.0001)       # cars, rain and people freeze, so only late arrivals differ
    def wait(s):
        t=time.time()
        while time.time()-t<s: yield
    def shot():
        cmd('shot')
        for k in range(4): yield
    stop=[p for p in ROOFS]; seg=stop[0]*2; cam.set_actor_location_and_rotation(path[seg],unreal.MathLibrary.find_look_at_rotation(path[seg],path[seg+1]),False,True); yield from wait(4)
    for n in stop:
        start=max(0,n*2-4); at=path[start]; cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,path[start+1]),False,True); yield from wait(3)
        last=time.perf_counter(); worst=[]
        for k in range(start,n*2+1):
            a,b=path[k],path[k+1]; long=(b-a).length(); u=0.0
            while u<long*(.5 if k==n*2 else 1):
                yield
                now=time.perf_counter(); worst.append((now-last)*1000); u+=2300*min(.05,now-last); last=now; p=a+(b-a)*min(1,u/long); cam.set_actor_location(p,False,True)
                want=unreal.MathLibrary.find_look_at_rotation(a,b); cam.set_actor_rotation(unreal.MathLibrary.r_interp_to(cam.get_actor_rotation(),want,.016,6),True)
        c=town.count_fronts(); yield from shot(); yield from wait(4); d=town.count_fronts(); yield from shot(); rec={'roof':n,'fronts moving':[c.x,c.y],'settled':[d.x,d.y],'worst ms':round(max(worst[5:]),1)}
        for far in (110,400):
            cmd('chase.FrontReach %d'%(far*100)); yield from wait(5); fr=[]; l=time.perf_counter()
            for q in range(50):
                yield
                m=time.perf_counter(); fr.append((m-l)*1000); l=m
            e=town.count_fronts(); rec[str(far)]=[e.x,e.y,round(sum(fr)/len(fr),1)]
        yield from shot(); cmd('chase.FrontReach 0'); yield from wait(1); res.append(rec)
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
