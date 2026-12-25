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
    h.press_launch(); h.release_launch(); h.press_sprint()
    for i in ROOFS:
        r=plan[i]; x,y=world(r,8); mv.stop_movement_immediately(); h.set_actor_location(V(x*100,y*100,r['top']*100+120),False,True); pc.set_control_rotation(R(roll=0,pitch=-5,yaw=r['yaw']))
        t=time.time()
        while time.time()-t<4: yield
        fr=[]; last=time.perf_counter(); f=V(math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])),0); t=time.time(); shot=False; far=r['len']-10
        while time.time()-t<2.2:
            p=h.get_actor_location(); a=math.hypot(p.x/100-r['near'][0],p.y/100-r['near'][1])
            if a<far: h.add_movement_input(f,1.0,False)
            yield
            n=time.perf_counter(); fr.append((n-last)*1000); last=n
        cmd('shot'); 
        for k in range(4): yield
        fr=sorted(fr[3:]); res.append({'roof':i,'ms':round(sum(fr)/len(fr),1),'worst 1% ms':round(fr[int(len(fr)*.99)-1],1),'fps':round(1000*len(fr)/sum(fr))})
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
