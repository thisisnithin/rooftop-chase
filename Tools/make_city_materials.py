"""Make every material of the rainy night city. Run inside Unreal. Safe to run twice.
Brightness: 1.0 is white on screen, because the level fixes its exposure. All distances in the shader code are cm unless said otherwise."""
import unreal, json, os
EAL, MEL, P = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.MaterialProperty
AT = unreal.AssetToolsHelpers.get_asset_tools()
DIR, TEX = '/Game/Krrish/City/Materials', '/Game/Krrish/City/Textures'
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), 'ArtSource', 'City', 'PolyHaven')
F1, F2, F3, F4 = (getattr(unreal.CustomMaterialOutputType, 'CMOT_FLOAT%d' % n) for n in (1, 2, 3, 4))

# --- photo-scanned surfaces ------------------------------------------------------
jobs = []
for f in sorted(os.listdir(SRC)):
    if f.endswith('.jpg') and not EAL.does_asset_exist(TEX + '/T_' + f[:-4]):
        t = unreal.AssetImportTask(); t.filename, t.destination_path, t.destination_name = os.path.join(SRC, f), TEX, 'T_' + f[:-4]
        t.automated, t.save, t.replace_existing = True, False, True; jobs.append(t)
if jobs: AT.import_asset_tasks(jobs)
for t in jobs:
    x = unreal.load_asset(TEX + '/' + t.destination_name)
    if 'nor_dx' in t.destination_name: x.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
    if 'Rough' in t.destination_name: x.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS)
    if 'Diffuse' not in t.destination_name: x.set_editor_property('srgb', False)
    EAL.save_loaded_asset(x, False)

# --- numbers ChaseWeather.cpp writes every frame -----------------------------------
SHARED = DIR + '/MPC_Weather'
shared = unreal.load_asset(SHARED) if EAL.does_asset_exist(SHARED) else AT.create_asset('MPC_Weather', DIR, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
VECTORS, SCALARS = ['RainFall', 'RainGone', 'Eye', 'EyeSpeed'] + ['Step%d' % i for i in range(8)] + ['Blast'], ['Now', 'Flash']
if len(shared.get_editor_property('vector_parameters')) != len(VECTORS):
    v, s = [], []
    for n in VECTORS:
        q = unreal.CollectionVectorParameter(); q.set_editor_property('parameter_name', n); q.set_editor_property('default_value', unreal.LinearColor(0, 0, -100 if n[:4] == 'Step' or n == 'Blast' else 0, 0)); v.append(q)
    for n in SCALARS:
        q = unreal.CollectionScalarParameter(); q.set_editor_property('parameter_name', n); s.append(q)
    shared.set_editor_property('vector_parameters', v); shared.set_editor_property('scalar_parameters', s); EAL.save_loaded_asset(shared, False)

class Mat:
    def __init__(self, name, **props):
        path = DIR + '/' + name; self.path = path
        self.m = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
        MEL.delete_all_material_expressions(self.m); self.y = 0
        for k, v in props.items(): self.m.set_editor_property(k, v)
    def node(self, cls, **props):
        self.y += 90; e = MEL.create_material_expression(self.m, getattr(unreal, 'MaterialExpression' + cls), -900, self.y)
        for k, v in props.items(): e.set_editor_property(k, v)
        return e
    def link(self, a, b, pin='', out=''):
        if not MEL.connect_material_expressions(a, out, b, pin): raise RuntimeError('%s: no join %s' % (self.path, pin))
    def uv(self, i=0, scale=1.0): return self.node('TextureCoordinate', coordinate_index=i, u_tiling=scale, v_tiling=scale)
    def tex(self, name, uv, kind='Color'):
        e = self.node('TextureSample', texture=unreal.load_asset(TEX + '/T_' + name), sampler_type=getattr(unreal.MaterialSamplerType, 'SAMPLERTYPE_' + kind.upper())); self.link(uv, e, 'UVs'); return e
    def shared(self, name): return self.node('CollectionParameter', collection=shared, parameter_name=name)
    def number(self, name, v): return self.node('ScalarParameter', parameter_name=name, default_value=v)
    def vector(self, name, v): return self.node('VectorParameter', parameter_name=name, default_value=unreal.LinearColor(*v))
    def code(self, kind, text, extra=(), **inputs):
        e = self.node('Custom', output_type=kind); pins = []
        for n in inputs:
            i = unreal.CustomInput(); i.set_editor_property('input_name', n); pins.append(i)
        e.set_editor_property('inputs', pins); outs = []
        for n, k in extra:
            o = unreal.CustomOutput(); o.set_editor_property('output_name', n); o.set_editor_property('output_type', k); outs.append(o)
        e.set_editor_property('additional_outputs', outs); e.set_editor_property('code', text)
        for n, src in inputs.items():
            src, pin = src if isinstance(src, tuple) else (src, ''); self.link(src, e, n, pin)
        return e
    def out(self, src, prop, pin=''):
        if not MEL.connect_material_property(src, pin, getattr(P, 'MP_' + prop)): raise RuntimeError('%s: %s' % (self.path, prop))
    def done(self): MEL.recompile_material(self.m); return EAL.save_asset(self.path, False)

NOISE = """
struct FN
{
	float hash(float2 p) { p = frac(p * float2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return frac((p.x + p.y) * p.x); }
	float2 hash2(float2 p) { return float2(hash(p), hash(p + 71.7)); }
	float noise(float2 p) { float2 i = floor(p), f = frac(p); f = f * f * (3 - 2 * f); return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + 1), f.x), f.y); }
	float cloud(float2 p) { return noise(p) * 0.5 + noise(p * 2.03 + 17) * 0.27 + noise(p * 4.1 + 5) * 0.15 + noise(p * 8.3 + 9) * 0.08; }
	// Slopes of the little rings where raindrops land in standing water.
	float2 rings(float2 cm, float now, float size)
	{
		float2 sum = 0;
		for (int k = 0; k < 3; ++k)
		{
			float2 q = cm / (size * (1 + 0.37 * k)) + k * 13.7, id = floor(q); float2 h = hash2(id + k * 31);
			float t = now * (1.3 + 0.5 * h.x) + h.y; float go = floor(t); t -= go; float2 at = (hash2(id + go * 7.1 + k * 3) - 0.5) * 0.5;
			float2 d = frac(q) - 0.5 - at; float r = length(d) + 1e-4, w = r - t * 0.45;
			sum += d / r * sin(w * 75) * smoothstep(0.07, 0.0, abs(w)) * (1 - t) * (1 - t);
		}
		return sum;
	}
	// The same from his feet: a few strong rings that run outwards.
	float2 step(float2 cm, float now, float4 s)
	{
		float age = now - s.z; if (age < 0 || age > 1.8 || s.w <= 0) return 0;
		float2 d = cm - s.xy; float r = length(d) + 1e-3, w = r - 30 - age * 210;
		return d / r * sin(w * 0.22) * exp(-abs(w) * 0.045) * exp(-age * 2.6) * s.w * 1.6;
	}
	// How far his sole has pushed the water aside here. It flows back within a second.
	float gone(float2 cm, float now, float4 s)
	{
		float age = now - s.z; if (age < 0 || age > 1.5 || s.w <= 0) return 0;
		float r = length(cm - s.xy) / (11 + 26 * s.w * sqrt(age + 0.02)); return exp(-r * r * r) * exp(-age * 2.8) * saturate(s.w * 1.6);
	}
	// The stomp. Where the simulated wave has got to, in cm: fitted to what splash_frames.py prints. Size as StompSmall and StompLarge in ChaseWeather.cpp.
	float front(float age, float power) { float size = 3.0 * power; return size * 100 * min(4.9, 1.2 * saturate(age / 0.04) + 12.5 * (1 - exp(-0.8 * age / sqrt(size)))); }
	// 1 where the roof has been blown dry: only the circle whose water is now in the wave. It creeps back from the outside in.
	float dry(float2 cm, float now, float4 b)
	{
		float age = now - b.z; if (age < 0 || age > 9 || b.w <= 0) return 0;
		float2 d = cm - b.xy; float a = atan2(d.y, d.x);		// ragged, pulled out a little the way the water went
		float r = length(d) + 260 * (cloud(cm / 110) - 0.5) + 60 * (noise(float2(a * 5 + 40, length(d) / 120)) - 0.5), edge = 360 * b.w * saturate(age / 0.04) * lerp(1, 0, saturate((age - 1.2) / 7));
		return smoothstep(edge, edge * 0.55 - 8, r);
	}
	float2 surge(float2 cm, float now, float4 b)
	{
		float age = now - b.z; if (age < 0 || age > 2.5 || b.w <= 0) return 0;
		float2 d = cm - b.xy; float r = length(d) + 1e-3, w = r - front(age, b.w); float ahead = w > 0 ? exp(-w * 0.02) : exp(w * 0.10);
		return d / r * sin(w * 0.09) * ahead * exp(-age * 1.5) * b.w * 1.8;
	}
} N;
"""
SEEN = "float3 W = WSDemote(GetWorldPosition(Parameters)); float away = length(GetTranslatedWorldPosition(Parameters) - ResolvedView.TranslatedWorldCameraOrigin);\n"
UP = dict(tangent_space_normal=False)
done = {}

def steps(m): return {'S%d' % i: (m.shared('Step%d' % i), '') for i in range(8)}
GONE = ' + '.join('N.gone(W.xy, Now, S%d)' % i for i in range(8))
STEPS = ' + '.join('N.step(W.xy, Now, S%d)' % i for i in range(8))

# --- wet roof: he runs on this one ----------------------------------------------------
m = Mat('M_WetRoof', **UP); uv = m.uv(0, 0.33); uv2 = m.uv(0, 0.21)
a, b = m.tex('concrete_floor_worn_001_Diffuse', uv), m.tex('bitumen_Diffuse', uv2)
n, nb = m.tex('concrete_floor_worn_001_nor_dx', uv, 'Normal'), m.tex('bitumen_nor_dx', uv2, 'Normal')
r = m.tex('concrete_floor_worn_001_Rough', uv, 'Masks')
c = m.code(F3, NOISE + SEEN + """
	float2 cm = W.xy; float patch = smoothstep(0.45, 0.6, N.cloud(cm / 900 + 40));
	float low = N.cloud(cm / 420) + 0.10 * N.cloud(cm / 60); float pool = smoothstep(0.44, 0.52, low) * (1 - saturate(%s)), damp = smoothstep(0.26, 0.46, low); float blown = N.dry(cm, Now, Blast); pool *= 1 - blown; damp *= 1 - 0.45 * blown;
	float near = saturate(1 - away / 4500);
	float2 slope = (N.rings(cm, Now, 34) + 0.7 * N.rings(cm + 500, Now, 21)) * near * 0.30;
	float2 feet = %s + N.surge(cm, Now, Blast);
	float2 grain = lerp(NA.xy, NB.xy, patch) * saturate(1 - away / 9000);
	float2 film = (float2(N.noise(cm / 9 + Now * 2.2), N.noise(cm / 9 - Now * 1.9 + 50)) - 0.5) * 0.10 * near;
	float2 tilt = lerp(grain * 0.75 + film + slope * 0.35 + feet * 0.25, slope + film * 0.4 + feet, pool);
	Normal = normalize(float3(tilt, 1));
	Rough = lerp(lerp(0.42, 0.20, damp) + (RA - 0.5) * 0.15, 0.025, pool) + 0.09 * blown;
	Spec = lerp(0.5, 0.35, pool);
	float3 dry = lerp(A * 0.75, B * 0.85, patch) * (0.8 + 0.4 * N.cloud(cm / 260 + 9));
	return dry * lerp(lerp(0.55, 0.36, damp), 0.22, pool);
""" % (GONE, STEPS), [('Normal', F3), ('Rough', F1), ('Spec', F1)], A=(a, 'RGB'), B=(b, 'RGB'), NA=(n, 'RGB'), NB=(nb, 'RGB'), RA=(r, 'R'), Now=m.shared('Now'), Blast=(m.shared('Blast'), ''), **steps(m))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'NORMAL', 'Normal'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(c, 'SPECULAR', 'Spec'); done['roof'] = m.done()

# --- concrete walls, rain running down them ---------------------------------------------
m = Mat('M_Wall'); uv = m.uv(0, 0.25); a, n, r = m.tex('concrete_wall_008_Diffuse', uv), m.tex('concrete_wall_008_nor_dx', uv, 'Normal'), m.tex('concrete_wall_008_Rough', uv, 'Masks')
c = m.code(F3, NOISE + SEEN + """
	float seed = Id.y; float3 tint = seed < 0.35 ? float3(0.74, 0.72, 0.67) : seed < 0.6 ? float3(0.60, 0.62, 0.63) : seed < 0.8 ? float3(0.62, 0.54, 0.45) : float3(0.42, 0.43, 0.45);
	float along = (abs(W.x) + abs(W.y)) / 100, z = W.z / 100;
	float run = N.noise(float2(along * 2.3, z * 0.12)) * 0.6 + N.noise(float2(along * 7.0, z * 0.3)) * 0.4;
	float dirt = lerp(0.62, 1.0, smoothstep(0.25, 0.75, run)) * lerp(0.75, 1.05, N.cloud(float2(along, z) / 9));
	float trickle = smoothstep(0.62, 0.80, N.noise(float2(along * 11, z * 0.9 + Now * 1.7))) * saturate(1 - away / 6000);
	Rough = clamp(0.40 + (R - 0.5) * 0.35 - trickle * 0.28 - (1 - dirt) * 0.25, 0.08, 0.75);
	return lerp(tint, tint * A * 2.6, 0.75) * dirt * 0.62;
""", [('Rough', F1)], A=(a, 'RGB'), R=(r, 'R'), Id=m.uv(1), Now=m.shared('Now'))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(n, 'NORMAL', 'RGB'); done['wall'] = m.done()

# --- windows with a room behind each one -----------------------------------------------------
m = Mat('M_Glass'); view = m.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT); m.link(m.node('CameraVectorWS'), view)
c = m.code(F3, NOISE + SEEN + """
	float2 cell = floor(Uv), f = frac(Uv); float seed = floor(Id.y * 997 + 0.5);      // whole numbers, or tiny rounding makes a window flicker
	float h = N.hash(cell + seed), office = N.hash(float2(floor(cell.x / 6), cell.y) + seed * 3), whole = N.hash(float2(cell.y, seed));
	float lit = step(0.70, office) * step(0.18, h) + step(0.955, h) + step(0.93, whole) * step(0.1, h); lit = saturate(lit);
	float3 warm = float3(1.0, 0.62, 0.30), white = float3(1.0, 0.86, 0.66), cool = float3(0.70, 0.88, 1.0);
	float pick = N.hash(float2(floor(cell.x / 6) + 5, cell.y + 3) + seed); float3 lamp = pick < 0.35 ? warm : pick < 0.75 ? white : cool;
	// Follow the line of sight into a box room one window wide.
	float3 d = normalize(float3(-V.x, -V.y, -max(V.z, 0.04))); float depth = 1.6; float3 p = float3(f, 0);
	float3 inv = 1 / select(abs(d) < 1e-4, 1e-4, d); float3 t3 = float3((d.x > 0 ? 1 - p.x : -p.x) * inv.x, (d.y > 0 ? 1 - p.y : -p.y) * inv.y, depth / max(-d.z, 1e-3));
	float t = min(t3.x, min(t3.y, t3.z)); float3 hit = p + d * t; float back = saturate(-hit.z / depth);
	bool wall = t3.z <= min(t3.x, t3.y), ceiling = !wall && t3.y < t3.x && UpY * d.y > 0;
	float3 room = lamp * lerp(0.75, 0.30, back);
	if (ceiling) room = lamp * (0.6 + 3.2 * step(0.30, frac(hit.x * 1.0)) * step(frac(hit.x), 0.70) * step(0.45, frac(-hit.z * 1.6)));
	else if (wall) { float shelf = N.hash(float2(floor(hit.x * 5), cell.x) + cell.y); float up = UpY > 0 ? hit.y : 1 - hit.y; room *= up < 0.15 + 0.42 * shelf ? 0.25 : 0.9; }
	float blind = N.hash(cell + seed + 9), high = UpY > 0 ? 1 - f.y : f.y;
	if (blind > 0.72 && high < (blind - 0.72) * 3.0) room = lamp * (0.40 + 0.12 * step(0.5, frac(high * 22)));
	float tall = UpY > 0 ? hit.y : 1 - hit.y; if (!ceiling) room *= lerp(0.35, 1.0, smoothstep(0.0, 0.9, tall)) * (0.75 + 0.35 * N.noise(float2(hit.x * 3 + cell.x * 5, hit.z * 3 + tall * 2)));
	room = lerp(room, lamp * 0.45, saturate(away / 60000));
	float bright = 0.35 + 1.0 * N.hash(cell + seed + 21);
	Emit = lit * room * bright * Power + (1 - lit) * lamp * 0.006;
	Rough = 0.045 + 0.05 * N.noise(W.xy / 40 + W.z / 25);
	return float3(0.012, 0.016, 0.020);
""", [('Emit', F3), ('Rough', F1)], Uv=m.uv(0), Id=m.uv(1), V=view, UpY=m.node('Constant', r=-1.0), Power=m.number('Power', 0.85))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'EMISSIVE_COLOR', 'Emit'); m.out(c, 'ROUGHNESS', 'Rough'); done['glass'] = m.done()

# --- metal trim, and small lights ---------------------------------------------------------------
m = Mat('M_Metal'); c = m.code(F3, NOISE + SEEN + "Rough = 0.22 + 0.25 * N.cloud(W.xy / 70 + W.z / 90); return Tint * (0.7 + 0.5 * N.cloud(W.xy / 130 + W.z / 60));", [('Rough', F1)], Tint=(m.vector('Tint', (0.10, 0.11, 0.12, 1)), ''))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.number('Metal', 0.85), 'METALLIC'); done['metal'] = m.done()
m = Mat('M_Glow'); c = m.code(F3, NOISE + """
	if (Id.x > 0.8) return float3(1, 0.04, 0.02) * (0.4 + 14 * smoothstep(0.55, 0.9, sin(Now * 2.6)));
	float s = Id.y; float3 c = s < 0.3 ? float3(0.25, 0.65, 1.0) : s < 0.55 ? float3(1.0, 0.72, 0.40) : s < 0.8 ? float3(0.80, 0.92, 1.0) : float3(1.0, 0.18, 0.12); return c * 5;
""", Id=m.uv(1), Now=m.shared('Now')); m.out(c, 'EMISSIVE_COLOR'); done['glow'] = m.done()
m = Mat('M_Lamp', shading_model=unreal.MaterialShadingModel.MSM_UNLIT); k = m.node('Multiply'); m.link(m.vector('Tint', (1, 0.75, 0.45, 1)), k, 'A'); m.link(m.number('Power', 8), k, 'B'); m.out(k, 'EMISSIVE_COLOR'); done['lamp'] = m.done()

# --- streets: wet asphalt with cars that move ------------------------------------------------------
m = Mat('M_Road', **UP); c = m.code(F3, NOISE + SEEN + """
	float wide = Id.x * 32, lanes = max(1, round(wide / 3.4)); float x = Uv.x * lanes;
	float paint = step(abs(frac(x + 0.5) - 0.5) * 3.4, 0.07) * step(0.5, frac(Uv.y / 6)) * step(0.5, x) * step(x, lanes - 0.5);
	Rough = lerp(0.11, 0.045, smoothstep(0.35, 0.65, N.cloud(W.xy / 700)));      // smooth, well drained asphalt under one even film of water: no puddles
	return lerp(0.028, 0.35, paint).xxx;
""", [('Rough', F1)], Uv=m.uv(0), Id=m.uv(1)); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0, 0, 1, 1)), 'NORMAL'); done['road'] = m.done()

# --- traffic: each copy brings its paint, where its lane is in slowing down, and which way it signals (AChaseTraffic) ---
def auto(name, code, slot='EMISSIVE_COLOR', base=(0.02, 0.02, 0.02), rough=0.08, metal=0.0):
    m = Mat(name, used_with_instanced_static_meshes=True); own = [m.node('PerInstanceCustomData', data_index=i, const_default_value=0.0) for i in range(3)]
    c = m.code(F3, code, Own=own[0], Phase=own[1], Signal=own[2], Now=m.shared('Now')); m.out(c, slot)
    if slot != 'BASE_COLOR': m.out(m.node('Constant3Vector', constant=unreal.LinearColor(*base, 1)), 'BASE_COLOR')
    m.out(m.node('Constant', r=rough), 'ROUGHNESS'); m.out(m.node('Constant', r=metal), 'METALLIC'); done[name] = m.done()
auto('M_CarPaint', """int k = (int)(Own + 0.5); return k == 0 ? float3(0.62, 0.62, 0.60) : k == 1 ? float3(0.36, 0.37, 0.38) : k == 2 ? float3(0.10, 0.105, 0.11) : k == 3 ? float3(0.012, 0.012, 0.014) : k == 4 ? float3(0.015, 0.035, 0.11)
	: k == 5 ? float3(0.20, 0.012, 0.010) : k == 6 ? float3(0.01, 0.09, 0.42) : k == 7 ? float3(0.72, 0.42, 0.01) : k == 8 ? float3(0.16, 0.42, 0.05) : float3(0.42, 0.02, 0.02);""", 'BASE_COLOR', rough=0.12, metal=0.15)
auto('M_CarGlass', 'return 0;', base=(0.008, 0.009, 0.010), rough=0.03); auto('M_CarDark', 'return 0;', rough=0.45); auto('M_CarTrim', 'return 0;', base=(0.5, 0.5, 0.5), rough=0.2, metal=0.9)
auto('M_CarHead', 'return float3(1.0, 0.92, 0.80) * 70;'); auto('M_CarSign', 'return float3(0.35, 1.0, 0.45) * 5;'); auto('M_CarCabin', 'return float3(1.0, 0.86, 0.62) * 0.7;')
auto('M_CarTail', 'float slowing = smoothstep(-0.2, -0.35, cos(0.25 * Now + Phase)); return float3(1.0, 0.03, 0.01) * lerp(9, 48, slowing);      // PaceRate in ChaseTraffic.cpp is the same 0.25')
for side, n in ((1, 'Left'), (2, 'Right')): auto('M_CarSignal' + n, 'return float3(1.0, 0.36, 0.02) * (abs(Signal - %d) < 0.5 ? 55 * step(0.5, frac(Now * 1.4 + Phase)) : 0.15);' % side)
m = Mat('M_Water', **UP); c = m.code(F3, NOISE + SEEN + "float2 q = W.xy / 260; float2 s = float2(N.cloud(q + Now * 0.35) - N.cloud(q + 7 - Now * 0.28), N.cloud(q + 21 + Now * 0.3) - N.cloud(q + 33 - Now * 0.33)); return normalize(float3(s * 0.35, 1));", Now=m.shared('Now'))
m.out(c, 'NORMAL'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.004, 0.010, 0.012, 1)), 'BASE_COLOR'); m.out(m.node('Constant', r=0.06), 'ROUGHNESS'); done['water'] = m.done()
m = Mat('M_Street', **UP); c = m.code(F3, NOISE + SEEN + "Rough = lerp(0.30, 0.06, smoothstep(0.45, 0.6, N.cloud(W.xy / 900))); return lerp(0.02, 0.05, N.cloud(W.xy / 1500)).xxx;", [('Rough', F1)]); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0, 0, 1, 1)), 'NORMAL'); done['street'] = m.done()

# --- storm clouds lit from below by the city --------------------------------------------------------
m = Mat('M_StormSky', shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True); c = m.code(F3, NOISE + """
	float3 d = -normalize(View); float up = saturate(d.z); float2 q = d.xy / (up + 0.16);
	float c = N.cloud(q * 1.1 + Now * 0.006), e = N.cloud(q * 2.9 + c * 1.6 - Now * 0.011); float thick = smoothstep(0.25, 0.78, c * 0.65 + e * 0.35);
	float3 deep = float3(0.006, 0.009, 0.015), glow = float3(0.090, 0.066, 0.052), teal = float3(0.020, 0.032, 0.042);
	float3 sky = lerp(deep, teal, thick) + glow * thick * exp(-up * 3.2) + float3(0.05, 0.042, 0.038) * exp(-up * 9);
	float bolt = smoothstep(0.35, 0.8, N.cloud(q * 1.7 + 3)); return sky + float3(0.55, 0.68, 1.0) * Flash * (0.12 + 0.9 * bolt * thick);
""", View=m.node('CameraVectorWS'), Now=m.shared('Now'), Flash=m.shared('Flash')); m.out(c, 'EMISSIVE_COLOR'); done['sky'] = m.done()

# --- low storm cloud: the towers disappear into it. Followed along each line of sight as a real volume, before translucent things and the lens -------
m = Mat('M_LowCloud', material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)
shape = m.node('TextureObject', texture=unreal.load_asset('/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape64'))      # billows, 64 points a side
scene = m.node('SceneTexture', scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0); depth = m.node('SceneTexture', scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
c = m.code(F3, "#define CLOUD(at) saturate((Texture3DSampleLevel(Shape, ShapeSampler, at, 0).r - 0.80) * 5.9)		// the picture only holds 0.73 to 0.96\n" + """
	float3 dir = -normalize(View), cam = Cam / 100; float reach = Depth.r / 100 / max(dot(dir, ResolvedView.ViewForward), 0.05);		// metres
	float low = Base - 45, top = Base + Deep; if (dir.z < 0.004 && cam.z < low) return Scene.rgb;
	float a = max(0, (low - cam.z) / max(dir.z, 0.004)), b = min(min(reach, (top - cam.z) / max(dir.z, 0.004)), 2600); if (a >= b) return Scene.rgb;
	const int N = 22; float2 px = Parameters.SvPosition.xy + 5.588238 * (ResolvedView.StateFrameIndexMod8); float jitter = frac(52.9829189 * frac(dot(px, float2(0.06711056, 0.00583715))));
	float through = 1; float3 sum = 0; float2 drift = float2(5.2, -3.4) * Now; float span = b - a;
	for (int k = 0; k < N; ++k)
	{
		float s0 = k / float(N), s = (k + jitter) / N; s = s * s; float len = span * (2 * (k + 0.5) / N) / N; float3 q = cam + dir * (a + span * s); q.xy -= drift;		// closer steps near the viewer
		float wide = CLOUD(float3(q.xy / 1100, 0.37)), middle = CLOUD(q / float3(340, 340, 270) + float3(0, 0, Now * 0.0016));
		float high = q.z - (Base + 110 * (0.5 - wide) - 40 * middle);				// a hanging, uneven underside
		float body = smoothstep(-8, 60, high); if (body <= 0) continue;
		float fine = CLOUD(q / 95 + float3(Now * 0.002, 0, 0)), lump = saturate((middle * 0.62 + fine * 0.38 - 0.30) * 2.4);
		float d = Thick * body * (0.18 + 1.5 * lump + 1.2 * smoothstep(50, 150, high));
		float lit = exp(-max(high, 0) / 34), bolt = smoothstep(0.42, 0.72, CLOUD(float3(q.xy / 620, 0.8)));
		float2 tint = float2(CLOUD(float3((q.xy + drift) / 1500, 0.15)), CLOUD(float3((q.xy + drift) / 1300, 0.62)));		// stays over the streets it comes from
		float3 city = lerp(float3(0.190, 0.138, 0.098), float3(0.070, 0.092, 0.118), smoothstep(0.15, 0.85, tint.x)) + float3(0.034, 0.006, 0.026) * smoothstep(0.55, 0.95, tint.y);		// street light on its underside, from warm to teal
		float3 glow = (city * (0.10 + 0.90 * lit) * (0.25 + 1.5 * (1 - lump)) + float3(0.55, 0.68, 1.0) * Flash * (0.12 + 0.9 * bolt)) * Bright;
		float gone = 1 - exp(-d * len); sum += through * gone * glow; through *= 1 - gone; if (through < 0.01) break;
	}
	return Scene.rgb * through + sum;
""", View=m.node('CameraVectorWS'), Cam=m.node('CameraPositionWS'), Scene=(scene, 'Color'), Depth=(depth, 'Color'), Now=m.shared('Now'), Flash=m.shared('Flash'), Shape=shape, Base=m.number('Base', 122), Deep=m.number('Deep', 240), Thick=m.number('Thick', 0.060), Bright=m.number('Bright', 0.75))
m.out(c, 'EMISSIVE_COLOR'); done['cloud'] = m.done()

# --- rain: every drop is placed by the graphics card around the camera ---------------------------------
CLEAR = dict(blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
m = Mat('M_Rain', **CLEAR); box = m.number('Box', 1750)
w = m.code(F3, """
	float3 seat = float3(At.xy, At2.x), fall = Fall.xyz - float3(0, 0, 350 * At2.y);      // the wind changes, so AChaseWeather adds up how far the rain has gone
	float3 p = frac(seat + frac((Gone.xyz - float3(0, 0, 350 * At2.y * Now)) / Box) - Eye / Box) - 0.5; p *= Box;
	float3 rush = fall - EyeSpeed * 0.85; float fast = length(rush); float3 dir = rush / max(fast, 1); float len = clamp(fast * 0.016, 9, 85) * Stretch;
	float3 side = normalize(cross(dir, normalize(p + 0.01))); float away = length(p); float wide = max(Width, away * 0.00055);
	float3 to = p + dir * (0.5 - Corner.y) * len + side * (Corner.x - 0.5) * wide;
	return to - float3((Corner.x - 0.5) * 2, 0, (1 - Corner.y) * 2);
""", Corner=m.uv(0), At=m.uv(1), At2=m.uv(2), Eye=m.shared('Eye'), EyeSpeed=m.shared('EyeSpeed'), Now=m.shared('Now'), Fall=m.shared('RainFall'), Gone=m.shared('RainGone'), Box=box, Stretch=m.number('Stretch', 1), Width=m.number('Width', 0.45))
m.out(w, 'WORLD_POSITION_OFFSET')
c = m.code(F1, "float d = length(GetTranslatedWorldPosition(Parameters) - ResolvedView.TranslatedWorldCameraOrigin); return (1 - abs(Corner.x * 2 - 1)) * smoothstep(0, 0.3, Corner.y) * smoothstep(1, 0.7, Corner.y) * smoothstep(40, 160, d) * smoothstep(Box * 0.5, Box * 0.36, d) * Strength * (1 + 0.7 * Fall.w);", Corner=m.uv(0), Fall=m.shared('RainFall'), Box=box, Strength=m.number('Strength', 0.85)); m.out(c, 'OPACITY')
m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.8, 0.9, 1, 1)), 'BASE_COLOR'); e = m.code(F3, "return float3(0.62, 0.78, 1.0) * 1.2 * Flash;", Flash=m.shared('Flash')); m.out(e, 'EMISSIVE_COLOR'); done['rain'] = m.done()
name = 'MI_RainFar'; mi = unreal.load_asset(DIR + '/' + name) if EAL.does_asset_exist(DIR + '/' + name) else AT.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
MEL.set_material_instance_parent(mi, m.m)
for k, v in dict(Box=5600, Stretch=1.9, Width=1.3, Strength=0.5).items(): MEL.set_material_instance_scalar_parameter_value(mi, k, v)
EAL.save_loaded_asset(mi, False)

m = Mat('M_Splash', **CLEAR)      # the little crowns where drops hit a roof
w = m.code(F3, """
	float t = Now / 0.30 + At2.x, go = floor(t); t -= go; float2 h = frac(sin(float2(dot(At + go * 0.137, float2(127.1, 311.7)), dot(At + go * 0.311, float2(269.5, 183.3)))) * 43758.5453);
	const float Box = 2100; float2 p = (frac(h - Eye.xy / Box) - 0.5) * Box, w = p + Eye.xy, rel = w - Mid.xy;
	float2 local = float2(dot(rel, Size.zw), dot(rel, float2(-Size.w, Size.z))); float ok = step(abs(local.x), Size.x) * step(abs(local.y), Size.y) * step(0, Eye.z - Mid.z);
	float2 to = normalize(p + 0.01), side = float2(-to.y, to.x); float tall = (5 + 15 * At2.y) * sin(3.14159 * saturate(t * 1.1 + 0.08)) * ok, wide = (4 + 14 * t) * (0.6 + 0.8 * At2.y) * ok;
	float3 pos = float3(p + side * (Corner.x - 0.5) * wide, Mid.z - Eye.z + (1 - Corner.y) * tall + 0.4);
	return pos - float3((Corner.x - 0.5) * 2, 0, (1 - Corner.y) * 2);
""", Corner=m.uv(0), At=m.uv(1), At2=m.uv(2), Eye=m.shared('Eye'), Now=m.shared('Now'), Mid=(m.vector('RoofMiddle', (0, 0, 0, 0)), 'RGBA'), Size=(m.vector('RoofSize', (100, 100, 1, 0)), 'RGBA')); m.out(w, 'WORLD_POSITION_OFFSET')
c = m.code(F1, "float x = Corner.x * 2 - 1, y = 1 - Corner.y; float base = exp(-pow(y * 5.0, 2)) * exp(-x * x * 5) * 0.8; float crown = 0; for (int k = 0; k < 5; ++k) { float2 h = frac(sin(float2(k * 12.9 + Seed.y * 91, k * 78.2 + Seed.x * 47)) * 43758.5); float2 at = float2((h.x * 2 - 1) * 0.8, 0.15 + 0.75 * h.y); crown += smoothstep(0.16, 0.0, length((float2(x, y) - at) * float2(1, 0.8))); } crown += base; float d = length(GetTranslatedWorldPosition(Parameters) - ResolvedView.TranslatedWorldCameraOrigin); return saturate(crown) * smoothstep(1, 0.75, abs(x)) * smoothstep(1400, 900, d) * 0.5;", Corner=m.uv(0), Seed=m.uv(2)); m.out(c, 'OPACITY')
m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.85, 0.92, 1, 1)), 'BASE_COLOR'); e = m.code(F3, "return float3(0.62, 0.78, 1.0) * Flash;", Flash=m.shared('Flash')); m.out(e, 'EMISSIVE_COLOR'); done['splash'] = m.done()

m = Mat('M_Spray', used_with_instanced_static_meshes=True, **CLEAR)      # water thrown up by his feet: separate drops with a little mist
fade, seed = m.node('PerInstanceCustomData', data_index=0, const_default_value=1.0), m.node('PerInstanceCustomData', data_index=1, const_default_value=0.0)
drop = m.node('PerInstanceCustomData', data_index=2, const_default_value=0.0)
c = m.code(F1, NOISE + """
	if (Drop > 0.5) { float2 q = Uv * 2 - 1; float body = saturate(1 - q.x * q.x); return smoothstep(1, 0.35, abs(q.y) / max(sqrt(body), 0.05)) * smoothstep(0, 0.4, body) * 0.5; }
	float edge = 1 - length(Uv - 0.5) * 2, sum = 0;
	for (int k = 0; k < 3; ++k) { float2 q = Uv * (7 + 6 * k) + Seed * 53 + k * 9, id = floor(q); float2 h = N.hash2(id); float r = length((frac(q) - 0.5 - (h - 0.5) * 0.5) * float2(1.0, 0.75)); sum += smoothstep(0.24, 0.10, r / (0.5 + h.x)) * step(0.55, h.y); }
	float mist = N.cloud(Uv * 4 + Seed * 31) * smoothstep(0, 0.8, edge) * 0.16; float near = length(GetTranslatedWorldPosition(Parameters) - ResolvedView.TranslatedWorldCameraOrigin); return saturate(mist * 0.75) * Fade * smoothstep(80, 420, near);	// never a white-out in front of the camera
""", Uv=m.uv(0), Fade=fade, Seed=seed, Drop=drop); m.out(c, 'OPACITY'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.85, 0.92, 1, 1)), 'BASE_COLOR')
e = m.code(F3, "return float3(0.62, 0.78, 1.0) * Flash;", Flash=m.shared('Flash')); m.out(e, 'EMISSIVE_COLOR'); done['spray'] = m.done()

m = Mat('M_SimWater', refraction_method=unreal.RefractionMode.RM_INDEX_OF_REFRACTION, shading_model=unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)      # water simulated in Blender: clear, bends what is behind it, moved on between two simulated frames by its own speed
play = m.node('ScalarParameter', parameter_name='Ahead', use_custom_primitive_data=True, primitive_data_index=0); step = m.node('ScalarParameter', parameter_name='Step', use_custom_primitive_data=True, primitive_data_index=1); thin = m.node('ScalarParameter', parameter_name='Thin', use_custom_primitive_data=True, primitive_data_index=2)
place = m.code(F2, 'return float2(Uv.x, 1 - Uv.y);', Uv=m.uv(0))      # metres from the middle
def moved(back):
    v = m.code(F3, 'return float3(A.x, A.y, B.x) * 100 * (Ahead - Step * %d);' % back, A=m.uv(1), B=m.uv(2), Ahead=play, Step=step); t = m.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD); m.link(v, t)
    return m.code(F3, 'return V - N * (Thin * 3 + smoothstep(4.2, 4.8, length(At)) * 14);', V=t, N=m.node('VertexNormalWS'), Thin=thin, At=place)      # the last drops shrink away, and so does the wave where its simulated box ends
was = m.node('PreviousFrameSwitch'); m.link(moved(0), was, 'Current Frame'); m.link(moved(1), was, 'Previous Frame'); m.out(was, 'WORLD_POSITION_OFFSET')
foam = m.code(F1, NOISE + 'float fast = length(float3(A.x, A.y, B.x)); float2 q = At * 30 + B.x * 0.4; float lace = smoothstep(0.56, 0.74, N.cloud(q) + 0.12 * N.noise(q * 9)); return White * smoothstep(2.0, 11.0, fast) * (0.06 + lace);', A=m.uv(1), B=m.uv(2), At=m.uv(0), White=m.number('White', 0.38)); m.out(foam, 'OPACITY')      # only streaks of fast water take in air and turn white; the rest stays clear
m.out(m.number('Smooth', 0.03), 'ROUGHNESS'); m.out(m.number('Shine', 0.5), 'SPECULAR'); m.out(m.number('Bend', 1.33), 'REFRACTION'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.75, 0.80, 0.85, 1)), 'BASE_COLOR')
body = m.node('SingleLayerWaterMaterialOutput'); m.link(m.vector('Milk', (0.00002, 0.00003, 0.00004, 0)), body, 'ScatteringCoefficients'); m.link(m.vector('Tint', (0.00004, 0.00002, 0.00001, 0)), body, 'AbsorptionCoefficients'); done['simulated water'] = m.done()

m = Mat('M_Bolt', two_sided=True); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0, 0, 0, 1)), 'BASE_COLOR')      # the lightning bolt itself
e = m.code(F3, 'return float3(0.70, 0.82, 1.0) * 6000 * Flash * pow(0.25, Uv.x * 2);', Uv=m.uv(0), Flash=m.shared('Flash')); m.out(e, 'EMISSIVE_COLOR'); done['bolt'] = m.done()

def plain(name, colour, metal, low, high, **use):
    m = Mat(name, **use); c = m.code(F1, NOISE + SEEN + "return lerp(%s, %s, N.cloud(Uv * 3));" % (low, high), Uv=m.uv(0)); m.out(c, 'ROUGHNESS'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(*colour, 1)), 'BASE_COLOR'); m.out(m.node('Constant', r=metal), 'METALLIC'); done[name] = m.done()
plain('M_HeliPaint', (0.035, 0.040, 0.046), 0.35, 0.10, 0.28); plain('M_HeliDark', (0.018, 0.018, 0.020), 0.5, 0.25, 0.5); plain('M_HeliGlass', (0.006, 0.008, 0.010), 0.0, 0.02, 0.04)
plain('M_HeroWet', (0.022, 0.022, 0.025), 0.0, 0.16, 0.42, used_with_skeletal_mesh=True); plain('M_GearPaint', (0.36, 0.38, 0.38), 0.0, 0.18, 0.5)
# --- pieces of a real building (facade_kit.py). Four numbers come with every copy: building, lamp power, lamp warmth, its own ----------
KIT = dict(used_with_instanced_static_meshes=True, used_with_nanite=True)
def look(m): return {n: m.node('PerInstanceCustomData', data_index=i, const_default_value=v) for i, (n, v) in enumerate((('House', .3), ('Lamp', 1.0), ('Warm', .5), ('Own', .5)))}
def kit(name, text, metal=0.0, emit=False, **use):
    m = Mat(name, **dict(KIT, **use)); c = m.code(F3, NOISE + SEEN + 'float3 Glow = 0; ' + text.replace('RETURN', 'Emit = Glow; return'), [('Rough', F1), ('Emit', F3)], Uv=m.uv(0), Now=m.shared('Now'), **look(m))
    m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.node('Constant', r=metal), 'METALLIC')
    if emit: m.out(c, 'EMISSIVE_COLOR', 'Emit')
    done[name] = m.done()
# --- what lines a Singapore street. Copies bring the same four numbers as the building pieces; people bring the three numbers of AChaseTraffic ---
SWAY = """float3 at = W; float gust = 0.55 + 0.45 * sin(Now * 0.5 + (at.x + at.y) / 4000) + 1.5 * Fall.w; float t = Now * 2.1 + Own * 40;
	float high = saturate((at.z - 60) / 1100); float3 big = float3(sin(t * 0.6), cos(t * 0.47), 0) * 16 * high * high + float3(normalize(Fall.xy + 0.001), -0.2) * 34 * high * Fall.w;
	return (big + float3(sin(t * 3.1 + at.x / 23), cos(t * 2.7 + at.y / 19), sin(t * 3.7 + (at.x + at.y) / 17)) * %s) * gust;"""
def sway(m, flutter):
    c = m.code(F3, SWAY % flutter, W=m.node('WorldPosition', world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), Now=m.shared('Now'), Fall=m.shared('RainFall'), Own=m.node('PerInstanceCustomData', data_index=3, const_default_value=.5)); m.out(c, 'WORLD_POSITION_OFFSET')
# Scanned leaves and bark that come with Unreal's vegetation editor. They are copied, because its own are virtual textures, which this project does not use.
SCANS = '/ProceduralVegetationEditor/SampleAssets/StarterContent/'
for q in ('DeciduousTree_01/Textures/T_LeafTree_01_Foliage_CA', 'DeciduousTree_01/Textures/T_LeafTree_01_Foliage_NT', 'DeciduousTree_01/Textures/T_LeafTree_01_Bark_C', 'DeciduousTree_01/Textures/T_LeafTree_01_Bark_NAH', 'Plant_01/Textures/T_PVE_Plant_01_C', 'Plant_01/Textures/T_PVE_Plant_01_NT'):
    n = TEX + '/' + q.split('/')[-1]
    if not EAL.does_asset_exist(n):
        x = EAL.duplicate_asset(SCANS + q, n); x.set_editor_property('virtual_texture_streaming', False); x.set_editor_property('max_texture_size', 2048); EAL.save_loaded_asset(x, False)
m = Mat('M_Bark', **KIT); uv0 = m.uv(0); c = m.code(F3, NOISE + SEEN + """
	float run = smoothstep(0.52, 0.78, N.noise(float2((W.x + W.y) / 9, W.z / 90 + Now * 0.9))); float wet = 0.55 + 0.45 * N.cloud(float2((W.x - W.y) / 60, W.z / 80));      // rain runs down the trunk
	Bump = float3(B.xy * 2 - 1, 0) * lerp(1.0, 0.55, run); Bump.z = sqrt(saturate(1 - dot(Bump.xy, Bump.xy))); Rough = lerp(0.50, 0.13, saturate(wet * 0.8 + run * 0.5)); return lerp(dot(A, 0.333).xxx, A, 0.45) * lerp(0.42, 0.20, wet) * lerp(0.35, 1.0, B.z);
""", [('Rough', F1), ('Bump', F3)], A=(m.tex('LeafTree_01_Bark_C', uv0), 'RGB'), B=(m.tex('LeafTree_01_Bark_NAH', uv0, 'Masks'), 'RGB'), Now=m.shared('Now')); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(c, 'NORMAL', 'Bump'); sway(m, '0.0'); done['M_Bark'] = m.done()
def foliage(name, scan, flutter, masked, gloss):
    m = Mat(name, two_sided=True, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, blend_mode=unreal.BlendMode.BLEND_MASKED if masked else unreal.BlendMode.BLEND_OPAQUE, **KIT); uv0 = m.uv(0); s = m.tex(scan + {'LeafTree_01_Foliage': '_CA'}.get(scan, '_C'), uv0)
    c = m.code(F3, NOISE + SEEN + """
	float own = N.noise(W.xy / 45 + W.z / 60); float film = N.noise(W.xy / 5 + W.z / 7 + Now * 0.25); Bump = float3(B.xy * 2 - 1, 0) * lerp(1.0, 0.6, film); Bump.z = sqrt(saturate(1 - dot(Bump.xy, Bump.xy)));
	float grey = dot(A, float3(0.3, 0.6, 0.1)); float3 leaf = lerp(grey.xxx, A, 0.8) * lerp(float3(0.34, 0.62, 0.40), float3(0.62, 0.86, 0.50), own); Through = leaf * float3(0.45, 0.80, 0.25); Rough = lerp(%s, 0.34, film * film); return leaf * 0.8;      // wet leaves are darker and shine
""" % gloss, [('Rough', F1), ('Through', F3), ('Bump', F3)], A=(s, 'RGB'), B=(m.tex(scan + '_NT', uv0, 'Masks'), 'RGB'), Now=m.shared('Now'))
    m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(c, 'SUBSURFACE_COLOR', 'Through'); m.out(c, 'NORMAL', 'Bump'); sway(m, flutter)
    if masked: m.out(s, 'OPACITY_MASK', 'A')
    done[name] = m.done()
foliage('M_Leaf', 'LeafTree_01_Foliage', '1.6', False, '0.12'); foliage('M_BigLeaf', 'PVE_Plant_01', '2.2', True, '0.10')
kit('M_LinkMetal', 'Rough = lerp(0.10, 0.24, N.cloud(Uv * 2)); RETURN float3(0.62, 0.63, 0.62) * (0.9 + 0.1 * N.cloud(Uv));'); kit('M_LinkLight', 'Rough = 0.4; Glow = float3(1.0, 0.86, 0.66) * 14; RETURN 0.8;', emit=True)
kit('M_Paving', """float2 cell = W.xy / float2(60, 30); cell.x += 0.5 * fmod(floor(abs(cell.y)), 2); float2 e = abs(frac(cell) - 0.5) * float2(60, 30); float joint = smoothstep(0.7, 0.2, min(30 - e.x, 15 - e.y));
	float own = N.hash(floor(cell)); Rough = lerp(lerp(0.09, 0.17, own), 0.35, joint); RETURN lerp(float3(0.16, 0.155, 0.15) * (0.75 + 0.5 * own) * (0.9 + 0.2 * N.noise(W.xy / 0.6)), 0.03, joint);""")
m = Mat('M_Umbrella', two_sided=True, used_with_instanced_static_meshes=True, shading_model=unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)      # thin cloth: a lamp above makes it glow from below
c = m.code(F3, NOISE + """
	int k = (int)(Own * 1.7) % 7; float3 c = k < 3 ? float3(0.012, 0.012, 0.014) : k == 3 ? float3(0.02, 0.05, 0.16) : k == 4 ? float3(0.34, 0.03, 0.025) : k == 5 ? float3(0.50, 0.50, 0.47) : float3(0.03, 0.12, 0.10);
	float2 q = Uv * 100; float bead = smoothstep(0.60, 0.80, N.noise(q * 1.9 + Own)); float a = atan2(Uv.y, Uv.x); float run = smoothstep(0.72, 0.9, N.noise(float2(a * 26, length(Uv) * 9 - Now * 1.4)));
	Rough = lerp(0.42, 0.07, saturate(bead + run)); Through = c * 0.8; return c;
""", [('Rough', F1), ('Through', F3)], Uv=m.uv(0), Own=m.node('PerInstanceCustomData', data_index=0, const_default_value=3), Now=m.shared('Now')); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(c, 'SUBSURFACE_COLOR', 'Through'); done['M_Umbrella'] = m.done()
m = Mat('M_KitConcrete', **KIT); uv0 = m.code(unreal.CustomMaterialOutputType.CMOT_FLOAT2, 'return Uv * 0.33 + frac(Own * float2(17.3, 41.7));', Uv=m.uv(0), Own=m.node('PerInstanceCustomData', data_index=3, const_default_value=.5))
a, n, r = m.tex('precast_concrete_wall_Diffuse', uv0), m.tex('concrete_wall_008_nor_dx', uv0, 'Normal'), m.tex('concrete_wall_008_Rough', uv0, 'Masks')
c = m.code(F3, NOISE + SEEN + """
	float3 tint = House < 0.35 ? float3(0.78, 0.76, 0.71) : House < 0.6 ? float3(0.64, 0.66, 0.67) : House < 0.8 ? float3(0.68, 0.60, 0.50) : float3(0.46, 0.47, 0.49);
	float along = (W.x + W.y) / 100 + (W.x - W.y) / 140, z = W.z / 100;
	float soot = N.cloud(float2(along, z) / 4.5) * 0.7 + N.noise(float2(along * 1.6, z * 0.22)) * 0.3; soot = smoothstep(0.25, 0.65, soot);
	float drip = smoothstep(0.62, 0.95, N.noise(float2(along * 8 + 3 * N.noise(float2(along * 2, z)), z * 0.5))) * smoothstep(0.1, 1.2, Uv.y) * step(Uv.y, 1.7);       // stains that start under the sill
	float wet = 0.45 + 0.55 * N.cloud(float2(along * 0.8, z * 0.5) + 7); float run = smoothstep(0.66, 0.82, N.noise(float2(along * 16, z * 0.8 + Now * 1.5))) * saturate(1 - away / 5000);
	float3 face = lerp(0.7, 1.25, dot(A, 0.4)) * tint * lerp(0.72, 1.0, soot) * (1 - 0.28 * drip) * (0.92 + 0.16 * Own);
	Rough = clamp(lerp(0.62, 0.30, wet) + (R - 0.5) * 0.4 - run * 0.2, 0.09, 0.85); return saturate(face * lerp(1.0, 0.78, wet)) * 0.95;
""", [('Rough', F1)], Uv=m.uv(0), A=(a, 'RGB'), R=(r, 'R'), Now=m.shared('Now'), **look(m)); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(n, 'NORMAL', 'RGB'); done['M_KitConcrete'] = m.done()
kit('M_KitFrame', 'Rough = 0.24 + 0.2 * N.noise(W.xy / 9 + W.z / 7); RETURN House < 0.5 ? float3(0.30, 0.31, 0.32) : float3(0.07, 0.065, 0.06);', 0.9)
kit('M_KitRubber', 'Rough = 0.55; RETURN 0.012;')
kit('M_RoomPaint', 'Rough = 0.8; float3 c = Own < 0.7 ? float3(0.80, 0.78, 0.73) : Own < 0.85 ? float3(0.42, 0.52, 0.56) : float3(0.62, 0.50, 0.36); RETURN c * (0.94 + 0.08 * N.cloud(Uv * 2));')
kit('M_RoomCarpet', 'Rough = 0.95; float tile = frac((floor(Uv.x * 2) + floor(Uv.y * 2)) * 0.5) * 0.16; float3 c = Own < 0.5 ? float3(0.10, 0.12, 0.15) : float3(0.17, 0.15, 0.13); RETURN c * (0.85 + tile + 0.35 * N.hash(floor(Uv * 260)));')
kit('M_RoomTiles', 'Rough = 0.9; float2 g = abs(frac(Uv / 0.6) - 0.5); float rail = smoothstep(0.478, 0.488, max(g.x, g.y)); RETURN lerp(0.80 - 0.10 * step(0.72, N.noise(Uv * 60)), 0.45, rail).xxx;')
kit('M_RoomLight', 'Rough = 0.4; float3 c = lerp(float3(0.72, 0.87, 1.0), float3(1.0, 0.70, 0.40), Warm); Glow = c * Lamp * 26.0; RETURN 0.8;', emit=True)
kit('M_RoomWood', 'Rough = 0.45; float g = N.noise(float2(Uv.x * 3, Uv.y * 45)); RETURN lerp(float3(0.36, 0.23, 0.13), float3(0.52, 0.37, 0.23), g) * (Own < 0.4 ? 1.35 : 0.9);')
kit('M_RoomWhite', 'Rough = 0.4; RETURN 0.72;'); kit('M_RoomBlack', 'Rough = 0.35; RETURN 0.025;'); kit('M_RoomLeaf', 'Rough = 0.5; RETURN lerp(float3(0.03, 0.09, 0.02), float3(0.08, 0.17, 0.04), N.noise(Uv * 9));', two_sided=True)
kit('M_RoomColour', 'Rough = 0.55; float h = N.hash(float2(floor(Uv.x * 17), floor(Own * 90))); RETURN h < 0.25 ? float3(0.24, 0.06, 0.05) : h < 0.5 ? float3(0.05, 0.09, 0.17) : h < 0.75 ? float3(0.06, 0.12, 0.09) : float3(0.30, 0.24, 0.15);')
kit('M_RoomScreen', 'Rough = 0.12; float on = step(0.45, N.hash(float2(floor(Own * 77), 3))) * step(0.01, Lamp); float2 q = Uv * float2(30, 34); float text = step(0.45, frac(q.y)) * step(N.hash(floor(q * float2(0.3, 1))), 0.6); Glow = on * lerp(float3(0.55, 0.75, 1.0), float3(0.95, 0.97, 1.0), Warm) * (0.45 + 0.9 * text); RETURN 0.01;', emit=True)
kit('M_RoomCloth', 'Rough = 0.9; RETURN (Own < 0.6 ? float3(0.66, 0.64, 0.58) : float3(0.34, 0.35, 0.37)) * (0.9 + 0.1 * N.noise(Uv * 400));', two_sided=True)

# --- window glass: you see through it, and rays bring back what is really in front of it ------------------------------------------------
m = Mat('M_Pane', blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
c = m.code(F3, NOISE + SEEN + """
	float2 cell = floor(Uv); float2 lean = (N.hash2(cell + floor(Id.y * 997 + 0.5)) - 0.5) * 0.010;                // no two panes hang quite straight, so reflections break up
	float close = saturate(1 - away / 2600); float2 cm = Uv * float2(200, 360); float2 beads = 0;
	if (close > 0) for (int k = 0; k < 2; ++k)
	{
		float2 q = cm / (3.2 + 3.1 * k) + k * 19.3, id = floor(q); float2 h = N.hash2(id + k * 7); float2 d = frac(q) - 0.5 - (h - 0.5) * 0.6; float r = length(d), size = 0.07 + 0.13 * h.x * h.y;
		beads += d / max(r, 0.01) * smoothstep(size, size * 0.4, r) * smoothstep(0, size * 0.6, r) * step(0.45, N.hash(id + 31 + k));
	}
	float2 lane = float2(floor(cm.x / 7), 0); float off = N.hash(lane + 5); float fall = frac(cm.y / 190 + Now * (0.10 + 0.22 * off) + off * 9);  // drops that run down and leave a trail
	float x = (frac(cm.x / 7) - 0.5) * 7 + sin(cm.y * 0.11 + off * 30) * 1.1; float trail = exp(-x * x * 3) * smoothstep(0.0, 0.02, fall) * smoothstep(0.35, 0.02, fall) * step(0.55, off);
	beads.x += x * trail * 1.6; Rough = 0.02 + 0.10 * trail * close; return normalize(float3(lean + beads * 0.30 * close, 1));
""", [('Rough', F1)], Uv=m.uv(0), Id=m.uv(1), Now=m.shared('Now')); m.out(c, 'NORMAL', 'return'); m.out(c, 'ROUGHNESS', 'Rough')
m.out(m.node('Constant', r=0.02), 'OPACITY'); m.out(m.node('Constant', r=0.6), 'SPECULAR'); m.out(m.node('Constant', r=0.01), 'BASE_COLOR')
thin = m.node('ThinTranslucentMaterialOutput'); m.link(m.node('Constant3Vector', constant=unreal.LinearColor(0.62, 0.70, 0.68, 1)), thin); done['M_Pane'] = m.done()
json.dumps(done)
