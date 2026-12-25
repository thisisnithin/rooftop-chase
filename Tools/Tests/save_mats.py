import unreal
n=0
for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages():
    if p.get_name().startswith('/Game/Krrish/City/'): n+=unreal.EditorAssetLibrary.save_asset(p.get_name(),False)
str(n)