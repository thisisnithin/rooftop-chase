import unreal
src=open(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+'Tools/make_sound.py',encoding='utf-8').read(); exec(compile(src[:src.rindex('json.dumps(bring_sounds())')],'s','exec'))
str(place_sound(save=True))
