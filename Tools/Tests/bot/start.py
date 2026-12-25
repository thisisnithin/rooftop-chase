import unreal, json, math, os, traceback
OUT=os.environ['BOT_OUT']; V,R,G=unreal.Vector,unreal.Rotator,unreal.GameplayStatics; S={}; res=[]
plan=json.load(open(unreal.Paths.project_saved_dir()+'Chase/plan.json')); SH=os.environ.get('BOT_SHIELD')=='1'
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def run():
    w=S['w']; h=G.get_player_character(w,0); pc=G.get_player_controller(w,0); mv=h.get_editor_property('character_movement')
    for i in range(30): yield
    if SH: h.disable_input(pc)
    for wait,turn in ((60,0),(876,0),(876,25),(876,60),(876,180)):
        h.restart()
        for i in range(wait): yield
        if turn: pc.set_control_rotation(R(roll=0,pitch=pc.get_control_rotation().pitch,yaw=turn))
        yaw=pc.get_control_rotation().yaw; h.press_launch(); h.release_launch(); h.press_sprint(); n=0
        for i in range(420):
            yield
            p=h.get_actor_location(); f=mv.velocity; h.add_movement_input(V(1,0,0),1.0,False)
            if i>20 and h.get_move_name()=='Ground': break
        res.append({'waited s':round(wait/60,1),'view turned':turn,'yaw at stomp':round(yaw,1),'landed at':[round(p.x/100),round(p.y/100),round(p.z/100,1)],'on the roof':p.z>2900,'flight s':round(i/60,1)})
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
