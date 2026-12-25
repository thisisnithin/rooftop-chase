import unreal, json, math, os, traceback, random
OUT=os.environ['BOT_OUT']; CASES=json.loads(os.environ['BOT_CASES']); SHOTS=os.environ.get('BOT_SHOTS','0')=='1'
V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; S={}; res=[]
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json'))
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def world(r,a,b=0):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return r['near'][0]+a*c-b*s,r['near'][1]+a*s+b*c
def along(r,p):
    c,s=math.cos(math.radians(r['yaw'])),math.sin(math.radians(r['yaw'])); return (p.x/100-r['near'][0])*c+(p.y/100-r['near'][1])*s
T=lambda v:[round(v.x,1),round(v.y,1),round(v.z,1)]
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement'); m=h.get_editor_property('mesh')
    route=G.get_all_actors_of_class(w,unreal.ChaseRoute)[0]; heli=G.get_all_actors_of_class(w,unreal.ChaseHelicopter)[0]; cm=pc.get_editor_property('player_camera_manager')
    bars={c.get_name():c for c in heli.get_components_by_class(unreal.SceneComponent)}; bars=[bars['GrabBarRight'],bars['GrabBarLeft']]
    for i in range(40): yield
    for case in CASES:
        r=plan[case['roof']]; h.restart(); yield; h.press_launch(); yield; h.press_sprint()
        def put(x,y,z): mv.stop_movement_immediately(); h.set_actor_location(V(x*100,y*100,z*100),False,True)
        x,y=world(r,12); put(x,y,r['top']+1.2)
        for i in range(30): yield
        put(x+0,y+45*0,1.2) if False else put(*world(r,-r['gap']/2-0.1),1.2) if False else None
        n=route.get_fails(); xx,yy=world(r,r['len']/2,60); put(xx,yy,1.5); i=0
        while route.get_fails()==n and i<200: i+=1; yield
        while route.get_state()!=unreal.ChaseState.CHASING and i<400: i+=1; yield
        t0=G.get_time_seconds(w); fly=False; charge=False; c0=0; frames=[]; caught=-1; meet=0; low=0; fails=route.get_fails(); gapat=None; pressed=False
        while G.get_time_seconds(w)-t0<60:
            t=G.get_time_seconds(w)-t0; p=h.get_actor_location(); a=along(r,p); d=r['len']-a; q=heli.get_actor_location(); st=route.get_state()
            if caught<0:
                tx,ty=(q.x/100,q.y/100) if case.get('aim',1) else world(r,r['len']+100); wx,wy=tx-p.x/100,ty-p.y/100; L=math.hypot(wx,wy)
                if abs(case.get('side',0))>0 and a<r['len']: tx,ty=world(r,min(r['len']+5,a+15),case['side']); wx,wy=tx-p.x/100,ty-p.y/100; L=math.hypot(wx,wy)
                h.add_movement_input(V(wx/L,wy/L,0),1.0,False); u=max(-1,min(1,(q.z-p.z)/max(1,(q-p).length()))); pc.set_control_rotation(R(roll=0,pitch=math.degrees(math.asin(u))*0.7,yaw=math.degrees(math.atan2(wy,wx))))
            elif case.get('hold',1): h.add_movement_input(V(wx/L,wy/L,0),1.0,False)
            sp=math.hypot(mv.velocity.x,mv.velocity.y)/100
            if not fly:
                if not charge and d<case['back']+sp*0.8*case['charge']: h.press_launch(); charge=True; c0=t
                elif charge and (t-c0>=0.8*case['charge'] or d<0.8): h.release_launch(); fly=True; gapat=[round((q-p).length()/100),round(route.get_gap()/100),round(d,1),round((t-c0)/.8,2)]; tf=t
            if fly:
                g=heli.get_actor_location(); hand=m.get_socket_location('middle_01_r'); bar=min(bars,key=lambda b:(b.get_world_location()-hand).length()).get_world_location(); hung=h.get_move_name()=='Hang'
                frames.append([round(t-tf,4),T(p),T(g),T(bar),T(hand),T(m.get_socket_location('foot_l')),T(cm.get_camera_location()),int(hung),int(route.is_meeting()),round(route.get_meet_time(),2),round(h.get_actor_rotation().yaw,2),h.get_move_name()])
                if case.get('press',1) and route.is_meeting() and route.get_meet_time()<case.get('at',0.8) and not pressed and not hung: h.press_grapple(); pressed=True
                if hung and caught<0: caught=t
                if SHOTS and (caught<0 and route.is_meeting() and route.get_meet_time()<1.3 or 0<=caught and t-caught<2.6) and len(frames)%int(os.environ.get('BOT_EVERY','5'))==0: cmd('shot')
                if caught>=0:
                    for q in (.8,2.6,4.6,7.6,9.4,12.5,19.5):
                        if q<=t-caught<q+.02 and q not in S.setdefault('done',[]): S['done'].append(q); cmd('shot')
                    if t-caught>20.5: break
                if caught<0 and (t-tf>5.5 or route.get_fails()!=fails): break
            yield
        res.append({'case':case,'at leap: dist, gap, to edge, charge':gapat,'caught':caught>=0,'state':str(route.get_state())}); json.dump(frames,open(OUT+'/frames_%d.json'%(len(res)-1),'w')); json.dump(res,open(OUT+'/log.json','w'))
def tick(dt):
    try:
        if 'w' not in S:
            w=unreal.find_object(None,'/Game/Krrish/Maps/L_Chase.L_Chase')
            if not w or not G.get_player_character(w,0): return
            S['w']=w; S['run']=run()
        if os.environ.get('BOT_UNEVEN')=='1': __import__('time').sleep(random.choice((0,0.002,0.006,0.012)))
        next(S['run']); return
    except StopIteration: open(OUT+'/done','w').write('ok')
    except Exception: open(OUT+'/done','w').write(traceback.format_exc())
    unreal.unregister_slate_post_tick_callback(H); cmd('quit')
H=unreal.register_slate_post_tick_callback(tick)