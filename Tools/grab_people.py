"""Step 1 for the people, run inside Unreal: takes one MetaHuman preset (ONE = 'Aoi', and so on) and writes its head, body and skin pictures to Saved/Chase/People/NAME, plus the hair strips to Saved/Chase/People/Hair.
The preset must first be copied to /Game/Krrish/People/Source/MHC_NAME and its joined body made (see ArtSource/City/README.md). Then people_models.py in Blender, then make_people.py."""
import unreal, json, traceback, os
SAVED=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())+'Chase/People/'
N=globals().get('ONE','Aoi'); o={}; OUT=SAVED+N+'/'; os.makedirs(OUT,exist_ok=True)
E=unreal.EditorAssetLibrary; s=unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem); ch=unreal.load_asset('/Game/Krrish/People/Source/MHC_'+N); D='/Game/Krrish/People/'+N
s.is_object_added_for_editing(ch) or s.try_add_object_to_edit(ch)
g=unreal.MetaHumanGeometryExportParams(); g.project_path=D; g.head_skeletal_mesh=True; g.body_skeletal_mesh=False; g.full_body_skeletal_mesh=False; g.overwrite_existing_assets=True; unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(ch,g)
hd=unreal.load_asset(D+'/MHC_%s_Head'%N); o['headslots']=[str(m.material_slot_name) for m in hd.get_editor_property('materials')]
for q,n in ((hd,'head'),(unreal.load_asset(D+'/MHC_%s_FullBody'%N),'body')):
    t=unreal.AssetExportTask(); t.object=q; t.filename=OUT+n+'.fbx'; t.automated=True; t.prompt=False; t.replace_identical=True; op=unreal.FbxExportOption(); op.level_of_detail=False; op.collision=False; t.options=op; o[n]=unreal.Exporter.run_asset_export_task(t)
s.assemble_for_preview(character=ch); a=s.spawn_meta_human_actor(ch,True); T=unreal.AssetToolsHelpers.get_asset_tools()
for k in a.get_components_by_class(unreal.SkeletalMeshComponent):
    for i,m in enumerate(k.get_materials()[:1]):
        if not isinstance(m,unreal.MaterialInstanceDynamic): continue
        for t in m.get_editor_property('texture_parameter_values'):
            p=str(t.parameter_info.name); v=t.parameter_value
            if p not in ('Basecolor','Normal') or not v: continue
            tag='%s_%s'%(k.get_name(),'BC' if p=='Basecolor' else 'N'); w=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
            try:
                z=1024 if k.get_name()=='Face' else 2048; v.set_force_mip_levels_to_be_resident(30.0); rt=unreal.RenderingLibrary.create_render_target2d(w,z,z,unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB if p=='Basecolor' else unreal.TextureRenderTargetFormat.RTF_RGBA8); cv,size,ctx=unreal.RenderingLibrary.begin_draw_canvas_to_render_target(w,rt); cv.draw_texture(v,unreal.Vector2D(0,0),unreal.Vector2D(z,z),unreal.Vector2D(0,0),unreal.Vector2D(1,1),unreal.LinearColor(1,1,1,1),unreal.BlendMode.BLEND_OPAQUE); unreal.RenderingLibrary.end_draw_canvas_to_render_target(w,ctx); unreal.RenderingLibrary.export_render_target(w,rt,OUT,tag+'.png'); o[tag]=[v.get_path_name()[:70],os.path.exists(OUT+tag+'.png')]
            except Exception: o[tag]=traceback.format_exc()[-300:]
o['grooms']=[k.get_editor_property('groom_asset').get_path_name() for k in a.get_components_by_class(unreal.GroomComponent) if k.get_editor_property('groom_asset')]
a.destroy_actor(); s.remove_object_to_edit(ch); E.delete_asset(D+'/MHC_%s_Head'%N) ; person=o
# --- hair strips ---
OUT=SAVED+'Hair/'; os.makedirs(OUT,exist_ok=True); H='/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/'
for n in ('Hair_S_UpdoBuns','Hair_M_BobStraight','Hair_S_Casual','Hair_S_SideSweptFringe','Hair_S_LowPonytail','Hair_S_Clean','Hair_M_BobSlick','Hair_S_SlickBack','Hair_M_Layered'):
    m=None; names=[a for a in unreal.EditorAssetLibrary.list_assets(H+n,False)]; o[n]=[a.split('.')[-1].replace(n,'') for a in names]
    for l in (1,0,2):
        q=[a for a in names if 'CardsMesh_Group0_LOD%d.'%l in a]
        if q: m=unreal.load_asset(q[0]); break
    if not m: continue
    t=unreal.AssetExportTask(); t.object=m; t.filename=OUT+n+'.fbx'; t.automated=True; t.prompt=False; t.replace_identical=True; op=unreal.FbxExportOption(); op.level_of_detail=False; op.collision=False; t.options=op; b=m.get_bounding_box(); o[n]=[unreal.Exporter.run_asset_export_task(t),m.get_num_triangles(0),str(b.min),str(b.max),o[n]]
json.dumps([person,o])
