import unreal, json, math, os, time, traceback, random
OUT=os.environ['BOT_OUT']; V,R,G,SL=unreal.Vector,unreal.Rotator,unreal.GameplayStatics,unreal.SystemLibrary; S={}; res=[]; bad=[]; early=[]
spots=json.loads(os.environ['BOT_SPOTS'])
def cmd(c): SL.execute_console_command(S['w'],c)
def down(x,y,top,h,cplx=False):
    q=SL.line_trace_single(S['w'],V(x,y,top),V(x,y,-900),unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,cplx,[h],unreal.DrawDebugTrace.NONE,True)
    if not q: return None
    t=q.to_tuple(); return round(t[4].z),(t[9].get_actor_label() if hasattr(t[9],'get_actor_label') and t[9] else str(t[9])),t[7].z
def sweep(x,y,z,h):
    q=SL.capsule_trace_single(S['w'],V(x,y,z+300),V(x,y,z-300),38,92,unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[h],unreal.DrawDebugTrace.NONE,True)
    return round(q.to_tuple()[4].z) if q else None
def run():
    h=G.get_player_character(S['w'],0); mv=h.get_editor_property('character_movement'); t=time.time(); bad.append(['starts',[(a.get_name(),str(a.get_actor_location())[-45:]) for a in G.get_all_actors_of_class(S['w'],unreal.PlayerStart)],'over',[a.get_name() for a in (SL.capsule_overlap_actors(S['w'],V(0,0,130),38,92,[unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1,unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2,unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY3],None,[]) or [])]])
    while time.time()-t<3:
        l=h.get_actor_location(); early.append([round(time.time()-t,2),round(l.z),round(mv.get_editor_property('velocity').z),str(mv.movement_mode)[14:22]]); yield
    for k,(x,y,*u) in enumerate(spots):
        top=down(x*100,y*100,45000,h)
        if not top: bad.append([x,y,'nothing there']); continue
        h.set_actor_location(V(x*100,y*100,top[0]+(u[0] if u else 112)),False,True); mv.set_editor_property('velocity',V(0,0,0)); t=G.get_time_seconds(S['w'])
        while G.get_time_seconds(S['w'])-t<.45: yield
        z=h.get_actor_location().z-92; ok=-14<z-top[0]<330; res.append(ok)
        if not ok or k<4 or u: bad.append([x,y,top,'sweep',sweep(x*100,y*100,top[0],h),'feet',round(z),'ok' if ok else 'FELL'])
def tick(dt):
    try:
        if 'w' not in S:
            w=unreal.find_object(None,'/Game/Krrish/Maps/L_Chase.L_Chase')
            if not w or not G.get_player_character(w,0): return
            S['w']=w; S['run']=run()
        next(S['run']); return
    except StopIteration: open(OUT+'/done','w').write('ok')
    except Exception: open(OUT+'/done','w').write(traceback.format_exc())
    json.dump({'spots':len(res),'held':sum(res),'early':early[::max(1,len(early)//30)],'bad':bad[:24]},open(OUT+'/log.json','w')); unreal.unregister_slate_post_tick_callback(H); cmd('quit')
H=unreal.register_slate_post_tick_callback(tick)


