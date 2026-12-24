"""Run inside Unreal: bring the recordings of ArtSource/Audio/Chase into the game and set the loops to loop.
Then call place_sound() with the chase level open: it puts one ChaseSound in it, or updates the one that is there. It does not save the level unless asked.
Safe to run twice. Only files that are new or were made again are imported; REIMPORT = ('S_Step_1',) before running forces some."""
import unreal, json, os
EAL = unreal.EditorAssetLibrary
SRC = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'ArtSource/Audio/Chase/'
CONTENT = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_content_dir())
AUDIO = '/Game/Krrish/Audio'
FORCE = globals().get('REIMPORT', ())

def bring_sounds():
    """Import every S_*.wav. A name that ends in _Loop plays round and round, and keeps its place while it is too soft to hear."""
    names = sorted(f[:-4] for f in os.listdir(SRC) if f.startswith('S_') and f.endswith('.wav')); tasks = []
    for n in names:
        disk = CONTENT + AUDIO[6:] + '/' + n + '.uasset'
        if n not in FORCE and EAL.does_asset_exist(AUDIO + '/' + n) and os.path.exists(disk) and os.path.getmtime(disk) > os.path.getmtime(SRC + n + '.wav'): continue
        t = unreal.AssetImportTask(); t.filename, t.destination_path, t.destination_name, t.automated, t.replace_existing, t.save = SRC + n + '.wav', AUDIO, n, True, True, False; tasks.append(t)
    if tasks: unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    failed = []
    for n in names:
        w = unreal.load_asset(AUDIO + '/' + n) if EAL.does_asset_exist(AUDIO + '/' + n) else None
        if not isinstance(w, unreal.SoundWave): failed.append(n); continue
        loop = n.endswith('_Loop')
        w.set_editor_property('looping', loop)
        w.set_editor_property('virtualization_mode', unreal.VirtualizationMode.PLAY_WHEN_SILENT if loop else unreal.VirtualizationMode.DISABLED)
        EAL.save_loaded_asset(w, False)
    return {'files': len(names), 'imported': len(tasks), 'failed': failed}

def place_sound(save=False):
    """One ChaseSound in the open level, with every recording in it. The loudness you set by hand on it is kept."""
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    here = [a for a in eas.get_all_level_actors() if isinstance(a, unreal.ChaseSound)]
    for a in here[1:]: eas.destroy_actor(a)
    a = here[0] if here else eas.spawn_actor_from_class(unreal.ChaseSound, unreal.Vector(0, 0, 0))
    a.set_actor_label('Sound'); a.set_folder_path('NightCity')
    waves = {}
    for path in EAL.list_assets(AUDIO, recursive=False):
        w = unreal.load_asset(path)
        if isinstance(w, unreal.SoundWave) and w.get_name().startswith('S_'): waves[unreal.Name(w.get_name()[2:])] = w
    a.set_editor_property('sounds', waves)
    saved = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level() if save else False
    return {'sounds': len(waves), 'was there': bool(here), 'saved': saved}

json.dumps(bring_sounds())
