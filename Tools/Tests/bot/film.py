import unreal, json, os, time, traceback
OUT=os.environ['BOT_OUT']; G=unreal.GameplayStatics; S={}; res=[]
def cmd(c): unreal.SystemLibrary.execute_console_command(S['w'],c)
def run():
    w=S['w']; cmd('DisableAllScreenMessages'); t=time.time(); t0=G.get_time_seconds(w)
    for at in (2.85,4.9,6.3,7.45,8.6,9.3,12.4):
        while G.get_time_seconds(w)<at: yield
        cmd('shot'); res.append(round(G.get_time_seconds(w),1)); yield
    for k in range(20): yield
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
