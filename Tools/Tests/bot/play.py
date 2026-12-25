import unreal, json, math, os, traceback
OUT=os.environ['BOT_OUT']; STYLE=os.environ.get('BOT_STYLE','good'); SHOTS=float(os.environ.get('BOT_SHOTS','0'))
V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; DT=1/60.0; S={}
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json')); log={'style':STYLE,'roofs':[],'fails':[],'gap':[],'events':[]}
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def save(): json.dump(log,open(OUT+'/log.json','w'))
def local(r,p):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); dx,dy=p.x/100-r['near'][0],p.y/100-r['near'][1]; return dx*c+dy*s,-dx*s+dy*c
def world(r,a,b):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return r['near'][0]+a*c-b*s,r['near'][1]+a*s+b*c
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement'); route=G.get_all_actors_of_class(w,unreal.ChaseRoute)[0]; heli=G.get_all_actors_of_class(w,unreal.ChaseHelicopter)[0]
    cmd('DisableAllScreenMessages')
    import time; h.disable_input(pc); cmd('chase.Film 1'); t0=time.time()
    while time.time()-t0<14: yield
    cmd('chase.Film 0'); lib=getattr(unreal,'AudioMixerLibrary',None) or unreal.AudioMixerBlueprintLibrary; lib.start_recording_output(w,200.0); S['live']=[]; FROM=int(os.environ.get('BOT_FROM','0')); STOP=int(os.environ.get('BOT_STOP','0'))
    for i in range(int(2.6*60)): yield
    log['kneel']=[h.get_move_name(),round(route.get_gap()/100)]
    h.press_launch(); h.release_launch()
    if STYLE!='jog': h.press_sprint()
    idx=-1; t=0.0; charging=False; pressed=0; jumped=-1; fails=0; nextgap=0; nextshot=1.0; charge=0; grabbed=None; wasair=True; order=0
    while t<230:
        t+=DT; p=h.get_actor_location(); st=route.get_state(); name=h.get_move_name(); speed=math.hypot(mv.velocity.x,mv.velocity.y)/100
        if route.get_fails()!=fails:
            fails=route.get_fails(); log['fails'].append({'t':round(t,1),'at roof':idx,'next':plan[idx+1]['kind'] if idx+1<len(plan) else 'final','m':round(route.get_hero_distance()/100),'gap':round(route.get_gap()/100)}); save()
            log['bad']='he fell'; return
        if name=='Ground' and p.z>600:
            for i,r in enumerate(plan):
                a,b=local(r,p)
                if -1<a<r['len']+1 and abs(b)<25 and abs(p.z/100-0.92-r['top'])<1.5:
                    if i!=idx:
                        if i>idx: log['roofs'].append([i,r['kind'],round(t,1),round(a,1),round(speed*3.6)])
                        idx=i; charging=False; jumped=-1
                    break
        if t>4 and p.z<900 and idx>=0 or t>8 and idx<0: log['bad']='off the roofs at %.1f s'%t; return
        if t>=nextgap: save();
        if t>=nextgap: log['gap'].append([round(t),round(route.get_gap()/100),round((heli.get_actor_location()-p).length()/100),name]); nextgap+=2.5
        if SHOTS and t>=nextshot: cmd('shot'); nextshot+=SHOTS
        if st==unreal.ChaseState.CAUGHT:
            log['caught']={'t':round(t,1),'run time':round(route.get_run_time(),1),'fails':fails}; save()
            for i in range(7*60):
                if i in (30,120,290): log['events'].append(['hang',i,h.get_move_name(),[round(q) for q in (h.get_editor_property('mesh').get_socket_location('middle_01_r')-heli.get_actor_location()).to_tuple()]])
                yield
            log['ms']=S['live']; S['live']=None; lib.stop_recording_output(w,unreal.AudioRecordingExportType.WAV_FILE,'play','film')
            for i in range(30): yield
            log['restart']=[h.get_move_name(),str(route.get_state()),round(route.get_gap()/100)]; break
        if st in (unreal.ChaseState.FAILED,unreal.ChaseState.LOST): h.release_launch() if charging else None; charging=False; jumped=-1; yield; continue
        r=plan[max(idx,0)]; n=plan[idx+1] if 0<=idx<len(plan)-1 else None; a,b=local(r,p); d=r['len']-a; aim=0.0
        kind='final' if idx==len(plan)-1 else n['kind'] if n else ''
        if kind=='wall_l': aim=-2.6
        if kind=='wall_r': aim=2.6
        if idx<0: tx,ty=world(plan[0],max(35,local(plan[0],p)[0]+30),0)
        elif kind=='final': tx,ty=heli.get_actor_location().x/100,heli.get_actor_location().y/100
        elif d>1.5 and name=='Ground': tx,ty=world(r,min(r['len'],a+18),aim)
        elif aim and name!='Ground' and local(n,p)[0]<-3: tx,ty=world(n,min(-2,local(n,p)[0]+12),aim*(1.6 if name!='WallRun' else 2.4))
        else: tx,ty=world(n,max(12,local(n,p)[0]+15),0)      # always ahead of him: aiming at a fixed spot turned him round when he flew past it
        way=V(tx-p.x/100,ty-p.y/100,0); L=max(0.01,way.length()); way=V(way.x/L,way.y/L,0)
        if not(STYLE=='stop' and idx==4 and fails==0): 
            if STYLE!='late' or name!='Ground' or int(t*60)%240>50: h.add_movement_input(way,1.0,False)     # late: hesitates now and then
        want=math.degrees(math.atan2(way.y,way.x)); was=S.get('yaw',want); S['yaw']=was+((want-was+180)%360-180)*.12; pc.set_control_rotation(R(roll=0,pitch=-6 if kind!='final' else 4,yaw=S['yaw']))      # a hand on a mouse, not a switch
        lead=2.0 if STYLE!='late' else 1.2+4*((idx*7)%5)/5
        if name=='Ground' and idx>=0 and jumped!=idx:
            if STYLE=='fall' and idx==5 and fails==0: pass
            elif kind in('launch','final'):
                want=0.33 if kind=='launch' else (0.6 if STYLE=='weak' else 1.0)
                if not charging and d<speed*0.8*want+3: h.press_launch(); charging=True; charge=0
                elif charging:
                    charge+=DT
                    if d<1.2 or (STYLE=='weak' and kind=='final' and charge>=0.48): h.release_launch(); charging=False; jumped=idx; order=0; log['events'].append(['launch',kind,round(charge,2)])
            elif d<lead: h.press_jump(); jumped=idx; pressed=t; order=0
        elif name!='Ground' and jumped==idx:
            if kind=='hook' and order==0 and t-pressed>0.3: h.press_grapple(); order=1; log['events'].append(['hook',h.get_move_name()])
            if kind=='final' and (heli.get_actor_location()-p).length()<3500: h.press_grapple()
        yield
    log['end']={'t':round(t,1),'roof':idx,'state':str(route.get_state()),'fails':fails}
def tick(dt):
    global DT
    DT=min(dt,.05); S.get('live') is not None and S['live'].append(round(dt*1000,1))
    try:
        if 'w' not in S:
            w=unreal.find_object(None,'/Game/Krrish/Maps/L_Chase.L_Chase')
            if not w or not G.get_player_character(w,0): return
            S['w']=w; S['run']=run()
        next(S['run'])
        if S.get('film'):
            cmd('shot'); S['n']=S.get('n',0)+1; cmd('au.nrt.RenderEveryTick %d'%(S['n']%2)); log['frames']=S['n']; log.setdefault('t0',G.get_time_seconds(S['w'])); log['t1']=G.get_time_seconds(S['w']); log.setdefault('f0',unreal.SystemLibrary.get_frame_count()); log['f1']=unreal.SystemLibrary.get_frame_count()
            if os.environ.get('BOT_STOP') and S['n']>=int(os.environ['BOT_STOP']):
                (getattr(unreal,'AudioMixerLibrary',None) or unreal.AudioMixerBlueprintLibrary).stop_recording_output(S['w'],unreal.AudioRecordingExportType.WAV_FILE,'chase','film'); S['film']=False; raise StopIteration
        return
    except StopIteration: open(OUT+'/done','w').write('ok')
    except Exception: open(OUT+'/done','w').write(traceback.format_exc())
    save(); unreal.unregister_slate_post_tick_callback(H); cmd('quit')
H=unreal.register_slate_post_tick_callback(tick)