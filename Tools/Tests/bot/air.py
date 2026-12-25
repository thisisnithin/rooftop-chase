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
    stand(.5,.5)
    while time.time()-t<7: yield
    cmd('EnableCheats'); cmd('summon /Script/Engine.CameraActor'); cam=G.get_all_actors_of_class(w,unreal.CameraActor)[0]; cam.set_actor_enable_collision(False); cam.camera_component.set_editor_property('constrain_aspect_ratio',False); pc.set_view_target_with_blend(cam,0)
    # for photographs from the air only: the low cloud and rain haze are lifted, and street lamps keep shining however far off they are
    vol=G.get_all_actors_of_class(w,unreal.PostProcessVolume)[0]; st=vol.get_editor_property('settings'); wb=unreal.WeightedBlendables(); wb.set_editor_property('array',[]); st.set_editor_property('weighted_blendables',wb); st.set_editor_property('auto_exposure_bias',float(os.environ.get('BOT_EXP','2.2'))); st.set_editor_property('override_auto_exposure_bias',True); vol.set_editor_property('settings',st)
    fg=G.get_all_actors_of_class(w,unreal.ExponentialHeightFog)[0].component; fg.set_fog_density(float(os.environ.get('BOT_FOG','0.004'))); fg.set_volumetric_fog(False); fg.set_editor_property('fog_inscattering_luminance',unreal.LinearColor(.006,.010,.020,1)); k=0
    for a in G.get_all_actors_of_class(w,unreal.SkyLight): a.light_component.set_intensity(float(os.environ.get('BOT_SKY','0.5')))
    for a in G.get_all_actors_of_class(w,unreal.DirectionalLight): a.light_component.set_intensity(a.light_component.get_editor_property('intensity')*.35)
    names=[]
    for a in G.get_all_actors_of_class(w,unreal.ChaseWeather):
        for c in a.get_components_by_class(unreal.PrimitiveComponent): names.append(c.get_name()); c.set_hidden_in_game(True)
    res.append(names); st.set_editor_property('override_bloom_intensity',True); st.set_editor_property('bloom_intensity',1.5); vol.set_editor_property('settings',st)
    cmd('chase.FrontTrace 0'); cmd('chase.FrontReach %s'%os.environ.get('BOT_REACH','110000'))
    for a in G.get_all_actors_of_class(w,unreal.PointLight):
        l=a.point_light_component; l.set_visibility(False); l.set_editor_property('max_draw_distance',0.0); l.set_editor_property('max_distance_fade_range',0.0); l.set_visibility(True); k+=1
    res.append({'lamps':k}); cmd('r.ViewDistanceScale 4'); cmd('r.Shadow.Virtual.ResolutionLodBiasDirectional -1')
    for v in json.loads(os.environ['BOT_VIEWS']):
        at,to,fov=V(*[q*100 for q in v[0]]),V(*[q*100 for q in v[1]]),v[2]; len(v)>3 and stand(*v[3]); cam.set_actor_location_and_rotation(at,unreal.MathLibrary.find_look_at_rotation(at,to),False,True); cam.camera_component.set_field_of_view(fov)
        t=time.time()
        while time.time()-t<float(os.environ.get('BOT_WAIT','14')): yield
        fr=[]; last=time.perf_counter(); t=time.time()
        while time.time()-t<1.2:
            yield
            n=time.perf_counter(); fr.append((n-last)*1000); last=n
        city=G.get_all_actors_of_class(w,unreal.ChaseCity)[0].count_fronts(); res.append([city.x,city.y]); cmd('shot')
        for k in range(4): yield
        l=h.get_actor_location(); res.append({'hero':[round(l.x),round(l.y),round(l.z)],'mode':str(mv.movement_mode),'view':v[0],'ms':round(sum(fr)/len(fr),1),'fps':round(1000*len(fr)/sum(fr))})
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

