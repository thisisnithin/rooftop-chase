import unreal
p=unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())+'Tools/make_city_materials.py'
exec(compile(open(p,encoding='utf-8').read(),p,'exec'),{'ONLY':['M_LowCloud'],'__name__':'x','__file__':p})
