import unreal, json
json.dumps({'play':unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).is_in_play_in_editor(),'dirty':[p.get_name() for p in list(unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages())+list(unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages())]})
