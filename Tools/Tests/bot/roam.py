# Off the path: drops him on roofs of buildings all over the map, sprints him over the edge towards a wall, and watches that nothing lets him through.
import unreal, json, math, os, time, traceback, random
OUT=os.environ['BOT_OUT']; V,R,G,SL=unreal.Vector,unreal.Rotator,unreal.GameplayStatics,unreal.SystemLibrary; S={}; res=[]
city=json.load(open(unreal.Paths.project_saved_dir()+'Chase/city.json')); rng=random.Random(int(os.environ.get('BOT_SEED') or 3))
def cmd(c): SL.execute_console_command(S['w'],c)
def down(x,y,top,h):
    q=SL.line_trace_single(S['w'],V(x,y,top),V(x,y,-900),unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[h],unreal.DrawDebugTrace.NONE,True)
    return q.to_tuple()[4].z if q else None
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement'); t=time.time()
    while time.time()-t<2: yield
    h.press_launch(); h.release_launch(); h.press_sprint(); yield
    B=[b for b in city['buildings'] if not b.get('off') and 8<b['h']<90]; rng.shuffle(B)
    for b in B[:18]:
        c=[sum(p[k] for p in b['p'])/len(b['p']) for k in (0,1)]; z=down(c[0]*100,c[1]*100,45000,h)
        if z is None: res.append({'h':b['h'],'fault':'no roof'}); continue
        yaw=rng.uniform(0,360); h.set_actor_location_and_rotation(V(c[0]*100,c[1]*100,z+112),R(roll=0,pitch=0,yaw=yaw),False,True); mv.set_editor_property('velocity',V(0,0,0)); pc.set_control_rotation(R(roll=0,pitch=-5,yaw=yaw)); t=G.get_time_seconds(w); d=V(math.cos(math.radians(yaw)),math.sin(math.radians(yaw)),0); r={'h':b['h'],'roof':round(z),'moves':[],'low':1e9}; jumped=False
        while G.get_time_seconds(w)-t<2.6:
            h.add_movement_input(d,1.0,True); a=h.get_actor_location(); m=h.get_move_name() if hasattr(h,'get_move_name') else str(mv.movement_mode); r['moves'][-1:]==[m] or r['moves'].append(m); r['low']=min(r['low'],a.z-92)
            if G.get_time_seconds(w)-t>.9 and not jumped: jumped=True; h.press_jump()
            under=down(a.x,a.y,a.z+60,h)
            if under is None or a.z-92<under-25: r['fault']='under the ground at %d %d %d'%(a.x,a.y,a.z)
            yield
        a=h.get_actor_location(); r['end']=[round(a.x/100),round(a.y/100),round(a.z-92)]; r['low']=round(r['low']); res.append(r)
def tick(dt):
    try:
        if 'w' not in S:
            w=unreal.find_object(None,'/Game/Krrish/Maps/L_Chase.L_Chase')
            if not w or not G.get_player_character(w,0): return
            S['w']=w; S['run']=run()
        next(S['run']); return
    except StopIteration: open(OUT+'/done','w').write('ok')
    except Exception: open(OUT+'/done','w').write(traceback.format_exc())
    json.dump({'tries':len(res),'faults':[r for r in res if 'fault' in r],'all':[(r['h'],r.get('roof'),r.get('end'),r.get('moves')) for r in res]},open(OUT+'/log.json','w')); unreal.unregister_slate_post_tick_callback(H); cmd('quit')
H=unreal.register_slate_post_tick_callback(tick)
