"""Make M_LandingDust: the soft puffs at his feet when he lands or stomps. Each puff is a flat card; its shape comes from noise, so no picture is needed. Safe to run twice."""
import unreal, json
EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
DIR, NAME = '/Game/Krrish/Materials', 'M_LandingDust'
COLOUR = unreal.LinearColor(0.55, 0.53, 0.50, 1)               # dry concrete dust
SOLID = 0.75                                                   # how thick one puff is at its middle, 0 to 1
SOFT = 25.0                                                    # cm over which a puff fades out where it meets the ground
m = unreal.load_asset(DIR + '/' + NAME) if EAL.does_asset_exist(DIR + '/' + NAME) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, DIR, unreal.Material, unreal.MaterialFactoryNew())
MEL.delete_all_material_expressions(m)
m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property('translucency_lighting_mode', unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
m.set_editor_property('two_sided', True)
m.set_editor_property('used_with_instanced_static_meshes', True)
def node(cls, x, y, **props):
    e = MEL.create_material_expression(m, cls, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e
def link(a, b, pin='', out=''):
    if not MEL.connect_material_expressions(a, out, b, pin): raise RuntimeError('could not join %s to %s %s' % (a.get_name(), b.get_name(), pin))
colour = node(unreal.MaterialExpressionConstant3Vector, -300, -200, constant=COLOUR); MEL.connect_material_property(colour, '', P.MP_BASE_COLOR)
rough = node(unreal.MaterialExpressionConstant, -300, -100, r=1.0); MEL.connect_material_property(rough, '', P.MP_ROUGHNESS)
fade = node(unreal.MaterialExpressionPerInstanceCustomData, -1100, 300, data_index=0, const_default_value=1.0)
seed = node(unreal.MaterialExpressionPerInstanceCustomData, -1100, 450, data_index=1, const_default_value=0.0)
uv = node(unreal.MaterialExpressionTextureCoordinate, -1100, 100)
shape = node(unreal.MaterialExpressionCustom, -700, 150, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1, description='Puff')
pins = []
for n in ('UV', 'Fade', 'Seed'):
    i = unreal.CustomInput(); i.set_editor_property('input_name', n); pins.append(i)
shape.set_editor_property('inputs', pins)
shape.set_editor_property('code', """
struct F
{
	float hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
	float noise(float2 p)
	{
		float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f);
		return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + float2(1, 1)), f.x), f.y);
	}
} N;
float2 q = UV * 3 + Seed * 61;
float cloud = N.noise(q) * 0.5 + N.noise(q * 2.1 + 7) * 0.3 + N.noise(q * 4.3 + 13) * 0.2;
float edge = 1 - length(UV - 0.5) * 2;
return smoothstep(0.0, 0.75, saturate(edge * 1.3 + (cloud - 0.6) * 1.3)) * smoothstep(0, 0.25, edge) * Fade;
""")
link(uv, shape, 'UV'); link(fade, shape, 'Fade'); link(seed, shape, 'Seed')
solid = node(unreal.MaterialExpressionMultiply, -450, 150, const_b=SOLID); link(shape, solid, 'A')
soft = node(unreal.MaterialExpressionDepthFade, -250, 150, fade_distance_default=SOFT); link(solid, soft, 'Opacity')
MEL.connect_material_property(soft, '', P.MP_OPACITY)
MEL.recompile_material(m); ok = EAL.save_asset(DIR + '/' + NAME, False)
json.dumps({'saved': ok, 'nodes': MEL.get_num_material_expressions(m)})