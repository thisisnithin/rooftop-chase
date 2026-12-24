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
VECTORS, SCALARS = ['RainFall', 'RainGone', 'Eye', 'EyeSpeed'] + ['Step%d' % i for i in range(8)] + ['Blast', 'Slide0', 'Slide1', 'SlideNow0', 'SlideNow1'], ['Now', 'Flash']
if len(shared.get_editor_property('vector_parameters')) != len(VECTORS):
    v, s = [], []
    for n in VECTORS:
        q = unreal.CollectionVectorParameter(); q.set_editor_property('parameter_name', n); q.set_editor_property('default_value', unreal.LinearColor(0, 0, -100 if n[:4] == 'Step' or n == 'Blast' else 0, 0)); v.append(q)
    for n in SCALARS:
        q = unreal.CollectionScalarParameter(); q.set_editor_property('parameter_name', n); s.append(q)
    shared.set_editor_property('vector_parameters', v); shared.set_editor_property('scalar_parameters', s); EAL.save_loaded_asset(shared, False)

ONLY = globals().get('ONLY')                       # names, to make only these again
class Mat:
    def __init__(self, name, **props):
        path = DIR + '/' + name; self.path = path; self.off = bool(ONLY) and name not in ONLY and EAL.does_asset_exist(path)
        if self.off: self.m = unreal.load_asset(path); return
        self.m = unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
        MEL.delete_all_material_expressions(self.m); self.y = 0
        for k, v in props.items(): self.m.set_editor_property(k, v)
    def node(self, cls, **props):
        if self.off: return None
        self.y += 90; e = MEL.create_material_expression(self.m, getattr(unreal, 'MaterialExpression' + cls), -900, self.y)
        for k, v in props.items(): e.set_editor_property(k, v)
        return e
    def link(self, a, b, pin='', out=''):
        if self.off: return
        if not MEL.connect_material_expressions(a, out, b, pin): raise RuntimeError('%s: no join %s' % (self.path, pin))
    def uv(self, i=0, scale=1.0): return self.node('TextureCoordinate', coordinate_index=i, u_tiling=scale, v_tiling=scale)
    def tex(self, name, uv, kind='Color'):
        e = self.node('TextureSample', texture=unreal.load_asset(TEX + '/T_' + name), sampler_type=getattr(unreal.MaterialSamplerType, 'SAMPLERTYPE_' + kind.upper())); self.link(uv, e, 'UVs'); return e
    def shared(self, name): return self.node('CollectionParameter', collection=shared, parameter_name=name)
    def number(self, name, v): return self.node('ScalarParameter', parameter_name=name, default_value=v)
    def vector(self, name, v): return self.node('VectorParameter', parameter_name=name, default_value=unreal.LinearColor(*v))
    def code(self, kind, text, extra=(), **inputs):
        if self.off: return None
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
        if self.off: return
        if not MEL.connect_material_property(src, pin, getattr(P, 'MP_' + prop)): raise RuntimeError('%s: %s' % (self.path, prop))
    def done(self):
        if self.off: return 'kept'
        MEL.recompile_material(self.m); return EAL.save_asset(self.path, False)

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
	// A shoe sliding from s.xy to s.zw: the streak it leaves bare, and the water it shoves ahead and out to both sides. T is (time now, how hard).
float streak(float2 cm, float now, float4 s, float4 t, out float2 push)
{
	push = 0; float age = now - t.x; if (t.y <= 0 || age > 2.2) return 0;
	float2 ab = s.zw - s.xy; float len = length(ab); if (len < 1) return 0; float2 way = ab / len;
	float u = saturate(dot(cm - s.xy, way) / len), old = age + (1 - u) * 0.38; float2 off = cm - s.xy - ab * u; float d = length(off) + 1e-3;
	float wide = (12 + 7 * t.y) * (0.75 + 0.5 * noise(cm / 6)), out_ = wide + 5 + old * 46;					// the ridges at its sides run outwards
	float2 q = cm - s.zw; float r = length(q) + 1e-3, bow = 13 + 9 * t.y + age * 60, f = dot(q / r, way);
	push = off / d * sin(clamp((d - out_) * 0.42, -3.14, 3.14)) * exp(-old * 3.2) * t.y * 0.9 + q / r * sin(clamp((r - bow) * 0.33, -3.14, 3.14)) * smoothstep(-0.25, 0.6, f) * exp(-age * 4.5) * t.y * 1.7;
	return exp(-pow(d / wide, 4)) * saturate(1.25 - old * 0.75) * saturate(t.y * 2);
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

def feet(m): return dict(Now=m.shared('Now'), Blast=(m.shared('Blast'), ''), **{n: (m.shared(n), '') for n in ('Slide0', 'Slide1', 'SlideNow0', 'SlideNow1')}, **steps(m))
WET = "float2 cm = W.xy, pa, pb; float bare = saturate(N.streak(cm, Now, Slide0, SlideNow0, pa) + N.streak(cm, Now, Slide1, SlideNow1, pb)), moved = saturate(max(bare, " + GONE + ")), blown = N.dry(cm, Now, Blast); float2 wave = pa + pb + " + STEPS + " + N.surge(cm, Now, Blast); float near = saturate(1 - away / 4500); float2 drops = (N.rings(cm, Now, 34) + 0.7 * N.rings(cm + 500, Now, 21)) * near;\n"
COVER = "#define COVER(at) Cover.Load(int3(int2(floor((at) / 100)) & 127, 0)).r		// how high the topmost surface is there, cm (AChaseWeather::UpdateCover)\n"
def cover(m): return m.node('TextureObjectParameter', parameter_name='Cover', texture=unreal.load_asset('/Engine/EngineResources/Black'))

# --- wet roof: he runs on this one ----------------------------------------------------
m = Mat('M_WetRoof', **UP); uv = m.uv(0, 0.33); uv2 = m.uv(0, 0.21)
a, b = m.tex('concrete_floor_worn_001_Diffuse', uv), m.tex('bitumen_Diffuse', uv2)
n, nb = m.tex('concrete_floor_worn_001_nor_dx', uv, 'Normal'), m.tex('bitumen_nor_dx', uv2, 'Normal')
r = m.tex('concrete_floor_worn_001_Rough', uv, 'Masks')
c = m.code(F3, NOISE + SEEN + WET + """
	float patch = smoothstep(0.45, 0.6, N.cloud(cm / 900 + 40));
	float low = N.cloud(cm / 420) + 0.10 * N.cloud(cm / 60); float pool = smoothstep(0.44, 0.52, low) * (1 - moved), damp = smoothstep(0.26, 0.46, low);  pool *= 1 - blown; damp *= 1 - 0.45 * blown;
	float2 slope = drops * 0.30, feet = wave;
	float2 grain = lerp(NA.xy, NB.xy, patch) * saturate(1 - away / 9000);
	float2 film = (float2(N.noise(cm / 9 + Now * 2.2), N.noise(cm / 9 - Now * 1.9 + 50)) - 0.5) * 0.10 * near;
	float2 tilt = lerp(grain * 0.75 + film + slope * 0.35 + feet * 0.25, slope + film * 0.4 + feet, pool);
	Normal = normalize(float3(tilt, 1));
	Rough = lerp(lerp(0.42, 0.20, damp) + (RA - 0.5) * 0.15, 0.025, pool) + 0.09 * blown;
	Spec = lerp(0.5, 0.35, pool);
	float3 dry = lerp(A * 0.75, B * 0.85, patch) * (0.8 + 0.4 * N.cloud(cm / 260 + 9));
	return dry * lerp(lerp(0.55, 0.36, damp), 0.22, pool);
""", [('Normal', F3), ('Rough', F1), ('Spec', F1)], A=(a, 'RGB'), B=(b, 'RGB'), NA=(n, 'RGB'), NB=(nb, 'RGB'), RA=(r, 'R'), **feet(m))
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
	if (Face.z < -0.5) { Rough = 0.72 + (R - 0.5) * 0.3; dirt = lerp(0.8, 1.0, N.cloud(W.xy / 400)); }      // rain never reaches a ceiling
	return lerp(tint, tint * A * 2.6, 0.75) * dirt * 0.62;
""", [('Rough', F1)], A=(a, 'RGB'), R=(r, 'R'), Id=m.uv(1), Now=m.shared('Now'), Face=m.node('VertexNormalWS'))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(n, 'NORMAL', 'RGB'); done['wall'] = m.done()

# --- windows with a room behind each one -----------------------------------------------------
m = Mat('M_Glass'); view = m.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT); m.link(m.node('CameraVectorWS'), view)
c = m.code(F3, NOISE + SEEN + """
	float2 cell = floor(Uv), f = frac(Uv); float seed = floor(Id.y * 997 + 0.5);      // whole numbers, or tiny rounding makes a window flicker
		int kind = (int)(Id.x * 64 + 0.5), spans[5] = { 2, 1, 3, 3, 2 }; bool home = kind >= 8;      // the same questions as in ChaseCity.cpp, so the real rooms that come nearer have the same lights on
	float2 at = float2(floor(cell.x / spans[kind % 8]), cell.y); float own = N.hash(at + seed), group = N.hash(float2(floor(at.x / 3), at.y) + seed * 3);
	float lit = home ? step(0.55, own) : saturate(step(0.52, group) * step(0.14, own) + step(0.94, own) + step(0.94, N.hash(float2(at.y, seed))));
	float3 lamp = lerp(float3(0.72, 0.87, 1.0), float3(1.0, 0.70, 0.40), saturate((home ? 0.85 : N.hash(float2(seed, 7))) + (N.hash(at + seed + 3) - 0.5) * 0.3));
	// Follow the line of sight into a box room one window wide.
	float3 d = normalize(float3(-V.x, -V.y, -max(V.z, 0.04))); float depth = 1.6; float3 p = float3(f, 0);
	float3 inv = 1 / select(abs(d) < 1e-4, 1e-4, d); float3 t3 = float3((d.x > 0 ? 1 - p.x : -p.x) * inv.x, (d.y > 0 ? 1 - p.y : -p.y) * inv.y, depth / max(-d.z, 1e-3));
	float t = min(t3.x, min(t3.y, t3.z)); float3 hit = p + d * t; float back = saturate(-hit.z / depth);
	bool wall = t3.z <= min(t3.x, t3.y), ceiling = !wall && t3.y < t3.x && UpY * d.y > 0;
	float3 room = lamp * lerp(0.75, 0.30, back);
	if (ceiling) room = lamp * (0.6 + 3.2 * step(0.30, frac(hit.x * 1.0)) * step(frac(hit.x), 0.70) * step(0.45, frac(-hit.z * 1.6)));
	else if (wall) { float shelf = N.hash(float2(floor(hit.x * 5), cell.x) + cell.y); float up = UpY > 0 ? hit.y : 1 - hit.y; room *= up < 0.15 + 0.42 * shelf ? 0.25 : 0.9; }
	float blind = N.hash(cell + seed + 9), high = UpY > 0 ? 1 - f.y : f.y;
	if (blind > 0.66 && high < 0.1 + (blind - 0.66) * 2.5) room = lamp * (0.40 + 0.12 * step(0.5, frac(high * 22)));
	float tall = UpY > 0 ? hit.y : 1 - hit.y; if (!ceiling) room *= lerp(0.35, 1.0, smoothstep(0.0, 0.9, tall)) * (0.75 + 0.35 * N.noise(float2(hit.x * 3 + cell.x * 5, hit.z * 3 + tall * 2)));
	room = lerp(room, lamp * 0.45, saturate(away / 60000));
	float dim = N.hash(at + seed + 21), bright = 0.16 + 0.95 * dim * dim;
	Emit = lit * room * bright * Power + (1 - lit) * lamp * 0.006;
	Rough = 0.045 + 0.05 * N.noise(W.xy / 40 + W.z / 25);
	return float3(0.012, 0.016, 0.020);
""", [('Emit', F3), ('Rough', F1)], Uv=m.uv(0), Id=m.uv(1), V=view, UpY=m.node('Constant', r=-1.0), Power=m.number('Power', 0.50))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'EMISSIVE_COLOR', 'Emit'); m.out(c, 'ROUGHNESS', 'Rough'); done['glass'] = m.done()

# --- metal trim, and small lights ---------------------------------------------------------------
m = Mat('M_Metal'); c = m.code(F3, NOISE + SEEN + "Rough = 0.22 + 0.25 * N.cloud(W.xy / 70 + W.z / 90); return Tint * (0.7 + 0.5 * N.cloud(W.xy / 130 + W.z / 60));", [('Rough', F1)], Tint=(m.vector('Tint', (0.10, 0.11, 0.12, 1)), ''))
m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.number('Metal', 0.85), 'METALLIC'); done['metal'] = m.done()
for k in range(4):                                    # rooftop signs: our own artwork on a screen of small lamps
    t = unreal.AssetImportTask(); t.filename, t.destination_path, t.destination_name, t.automated, t.replace_existing, t.save = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()) + 'ArtSource/Signs/sign%d.png' % k, DIR, 'T_Sign%d' % k, True, True, True
    if not EAL.does_asset_exist(DIR + '/T_Sign%d' % k): unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    m = Mat('M_Sign%d' % k); at = m.node('LocalPosition', local_origin=unreal.LocalPositionOrigin.INSTANCE); art = m.node('TextureObject', texture=unreal.load_asset(DIR + '/T_Sign%d' % k))
    c = m.code(F3, NOISE + SEEN + '''float2 uv = float2(At.x / 870 + 0.5, 0.5 - (At.z - 360) / 230); float2 lamp = uv * float2(870, 230) / 1.6, cell = (floor(lamp) + 0.5) * 1.6 / float2(870, 230);		// one lamp every 16 mm
	float near = saturate(1 - away / 900); float3 far = Texture2DSample(Art, ArtSampler, uv).rgb, one = Texture2DSampleLevel(Art, ArtSampler, cell, 0).rgb * 2.6 * smoothstep(0.42, 0.26, length(frac(lamp) - 0.5));
	Glow = lerp(far, one, near) * 2.4; return 0.012;''', [('Glow', F3)], At=at, Art=art); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'EMISSIVE_COLOR', 'Glow'); m.out(m.node('Constant', r=0.22), 'ROUGHNESS'); done['sign%d' % k] = m.done()
m = Mat('M_Glow'); c = m.code(F3, NOISE + """
	if (Id.x > 0.8) return float3(1, 0.04, 0.02) * (0.4 + 14 * smoothstep(0.55, 0.9, sin(Now * 2.6)));
	float s = Id.y; float3 c = s < 0.3 ? float3(0.25, 0.65, 1.0) : s < 0.55 ? float3(1.0, 0.72, 0.40) : s < 0.8 ? float3(0.80, 0.92, 1.0) : float3(1.0, 0.18, 0.12); return c * 5;
""", Id=m.uv(1), Now=m.shared('Now')); m.out(c, 'EMISSIVE_COLOR'); done['glow'] = m.done()
m = Mat('M_Lamp', shading_model=unreal.MaterialShadingModel.MSM_UNLIT); k = m.node('Multiply'); m.link(m.vector('Tint', (1, 0.75, 0.45, 1)), k, 'A'); m.link(m.number('Power', 8), k, 'B'); m.out(k, 'EMISSIVE_COLOR'); done['lamp'] = m.done()

# --- the ground of the city (ground_model.py). UV0 is metres ------------------------------------------------------
TARMAC = """float film = saturate(0.42 + 1.1 * N.cloud(cm / 620) - 0.25) * (1 - 0.92 * moved) * (1 - 0.75 * blown);		// rain stands a hair deep in the grain, and the tops of the stones just reach through it
	float2 cell = cm / float2(1130, 870); cell.x += 0.37 * floor(cell.y); float2 id = floor(cell), f = frac(cell); float mend = step(0.90, N.hash(id + 3)); float2 lo = 0.12 + 0.2 * N.hash2(id), hi = 0.55 + 0.35 * N.hash2(id + 9);		// neat square repairs with a sealed seam
	float2 in_ = min(f - lo, hi - f) * float2(1130, 870); float edge = min(in_.x, in_.y); mend *= step(0, edge + 3); float seam = mend * smoothstep(3.5, 1.5, abs(edge));
	float2 grain = (NA.xy * 0.75 + NB.xy * 0.45) * saturate(1 - away / 6000); float2 tilt = grain * lerp(0.85, 0.05, film) + drops * 0.16 * film + wave * 0.8;
	Normal = normalize(float3(tilt, 1)); Rough = lerp(0.30, lerp(0.050, 0.022, saturate(away / 9000)), film); Spec = lerp(0.5, 0.42, film);
	float3 stone = A * lerp(0.42, 0.24, film) * lerp(1, 0.72, mend) * lerp(0.85, 1.12, N.cloud(cm / 340 + 11)); stone = lerp(stone, 0.006, seam);
"""
def ground(name, text):
    m = Mat(name, **UP); uv, uv2 = m.uv(0, 0.42), m.uv(0, 0.19)
    c = m.code(F3, NOISE + SEEN + WET + TARMAC + text, [('Normal', F3), ('Rough', F1), ('Spec', F1)], A=(m.tex('asphalt_02_Diffuse', uv), 'RGB'), NA=(m.tex('asphalt_02_nor_dx', uv, 'Normal'), 'RGB'), NB=(m.tex('asphalt_02_nor_dx', uv2, 'Normal'), 'RGB'), **feet(m))
    m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'NORMAL', 'Normal'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(c, 'SPECULAR', 'Spec'); done[name] = m.done()
ground('M_Asphalt', 'return stone;')
for n, c in (('White', '0.62, 0.62, 0.59'), ('Yellow', '0.62, 0.36, 0.020')): ground('M_Paint' + n, 'float worn = smoothstep(0.60, 0.80, N.cloud(cm / 26) * 0.55 + dot(A, 1.1) * 0.6); Rough = lerp(0.075, Rough, 0.4 + 0.6 * worn); return lerp(float3(%s) * (0.86 + 0.14 * N.noise(cm / 1.3)), stone, worn * 0.75);' % c)
SLABS = """float2 cell = cm / Slab; cell.x += Shift * fmod(floor(abs(cell.y)), 2); float2 e = abs(frac(cell) - 0.5) * Slab, half_ = Slab * 0.5; float joint = smoothstep(0.75, 0.25, min(half_.x - e.x, half_.y - e.y)) * saturate(1 - away / 9000), own = N.hash(floor(cell));
	float film = saturate(0.35 + 1.2 * N.cloud(cm / 430) - 0.25) * (1 - 0.9 * moved) * (1 - 0.7 * blown); float2 rock = float2(N.hash2(floor(cell)) - 0.5) * 0.010, fine = (float2(N.noise(cm / 0.7), N.noise(cm / 0.7 + 50)) - 0.5) * 0.16 * saturate(1 - away / 1500);
	Normal = normalize(float3(rock + fine * (1 - 0.85 * film) + drops * 0.17 * film + wave * 0.8, 1)); Rough = lerp(lerp(0.26, 0.055, film), 0.40, joint * 0.7);
"""
def slabs(name, size, shift, colour):
    m = Mat(name, **UP); c = m.code(F3, NOISE + SEEN + WET + 'const float2 Slab = float2(%s); const float Shift = %s;' % (size, shift) + SLABS + 'float speck = 0.80 + 0.4 * N.noise(cm / 0.55) * saturate(1 - away / 1200) + 0.2 * saturate(away / 1200); return lerp(%s * speck * lerp(1.0, 0.62, film), 0.02, joint);' % colour, [('Normal', F3), ('Rough', F1)], **feet(m))
    m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'NORMAL', 'Normal'); m.out(c, 'ROUGHNESS', 'Rough'); done[name] = m.done()
slabs('M_Footway', '60, 30', '0.5', 'float3(0.20, 0.195, 0.185) * (0.78 + 0.44 * own)')
slabs('M_Plaza', '90, 90', '0.0', 'lerp(float3(0.25, 0.24, 0.225), float3(0.13, 0.125, 0.12), step(0.5, frac(floor(cell.x / 6) * 0.5 + floor(cell.y / 6) * 0.5)) * 0.55) * (0.86 + 0.28 * own)')
m = Mat('M_Grass', **UP); c = m.code(F3, NOISE + SEEN + """
	float2 cm = W.xy; float close = saturate(1 - away / 2500); float2 turned = float2(cm.x * 0.8 + cm.y * 0.6, cm.y * 0.8 - cm.x * 0.6); float blade = N.noise(float2(cm.x / 0.45, cm.y / 3.2)) * 0.5 + N.noise(float2(turned.x / 2.8, turned.y / 0.5)) * 0.5; float tuft = N.cloud(cm / 24), wide = N.cloud(cm / 700);
	float2 lean = float2(blade - 0.5, N.noise(cm / 1.1 + 40) - 0.5) * lerp(0.35, 1.5, close) + (float2(N.noise(cm / 14), N.noise(cm / 14 + 9)) - 0.5) * 0.5; Normal = normalize(float3(lean, 1)); Rough = lerp(0.55, 0.24, blade * blade * close + 0.3 * tuft);
	return lerp(float3(0.012, 0.030, 0.008), float3(0.050, 0.095, 0.022), saturate(blade * 0.7 + tuft * 0.5 - 0.1)) * (0.65 + 0.6 * wide);
""", [('Normal', F3), ('Rough', F1)]); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'NORMAL', 'Normal'); m.out(c, 'ROUGHNESS', 'Rough'); done['M_Grass'] = m.done()
m = Mat('M_Kerb'); c = m.code(F3, NOISE + SEEN + "float along = (W.x + W.y) / 100; float wet = N.cloud(W.xy / 60 + W.z / 15), stain = N.noise(float2(along * 3, W.z / 6)); Rough = lerp(0.34, 0.10, wet); return float3(0.33, 0.325, 0.31) * lerp(0.55, 0.9, stain) * lerp(1, 0.7, wet) * (0.9 + 0.2 * N.noise(W.xy / 0.8 + W.z));", [('Rough', F1)]); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); done['M_Kerb'] = m.done()
m = Mat('M_Quay'); c = m.code(F3, NOISE + SEEN + """
	float along = abs(dot(W.xy, float2(0.77, 0.64))) + 0.0; float2 q = float2(along / 120, W.z / 45); q.x += 0.5 * fmod(floor(abs(q.y) + 100), 2); float2 e = abs(frac(q) - 0.5) * float2(120, 45); float joint = smoothstep(1.6, 0.6, min(60 - e.x, 22.5 - e.y)) * saturate(1 - away / 6000), own = N.hash(floor(q));
	float tide = smoothstep(-60, -150, W.z + 25 * N.noise(W.xy / 90)), run = N.noise(float2(along / 17, W.z / 130)); Rough = lerp(0.42, 0.12, saturate(run * 0.7 + tide)); return lerp(float3(0.23, 0.22, 0.20) * (0.7 + 0.5 * own) * lerp(0.6, 1, run), float3(0.018, 0.024, 0.012), tide * 0.85) * lerp(1, 0.25, joint);
""", [('Rough', F1)]); m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); done['M_Quay'] = m.done()

# --- traffic: each copy brings its paint, where its lane is in slowing down, and which way it signals (AChaseTraffic) ---
BEADS = """float2 beads = 0; float close = saturate(1 - away / 800); if (close > 0) for (int k = 0; k < 2; ++k)			// rain standing on the paint in drops
	{ float2 q = Uv * (k ? 190 : 85) + k * 7.3, id = floor(q); float2 h = N.hash2(id), d = frac(q) - 0.5 - (h - 0.5) * 0.5; float r = 0.10 + 0.20 * h.x, l = length(d); beads += d / r * smoothstep(r, r * 0.55, l) * step(0.35, h.y) * (k ? 0.45 : 0.75) * close; }
"""
# A dipped headlight seen from outside. Cut-off and candela are GetDipped in ChaseTraffic.cpp. The glow follows the root of the candela, because a screen cannot show the full range.
DIPPED = """0; float up = degrees(asin(clamp(Facing.z, -1, 1))), kerb = -degrees(atan2(Facing.y, Facing.x)), aside = (kerb - 1) / 5, far_ = kerb / 22, stray = kerb / 25, drop = -0.57 + 0.268 * clamp(kerb, 0, 5.86) - up;
	float cd = 16000 * (exp(-aside * aside) + 0.16 * exp(-far_ * far_)) * smoothstep(-0.1, 0.3, drop) / (1 + pow(max(drop, 0) / 3, 1.5)) + 330 * exp(-max(-drop, 0) / 4) * exp(-stray * stray) + 40;
	Glow = float3(1.0, 0.94, 0.86) * 60 * sqrt(cd / 18400) * smoothstep(-0.1, 0.3, Facing.x);
#if defined(LUMEN_CARD_CAPTURE)
	Glow = float3(1.0, 0.94, 0.86) * 26;		// what the wet road mirrors is the bright, lower part of the beam
#endif
	"""
def towards(m):
    """The way to the camera, seen from the car: X ahead of it, Y to its right."""
    t = m.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE); m.link(m.node('CameraVectorWS'), t); return t
def auto(name, colour, rough=0.08, metal=0.0, glow='0', wet=0.6, **use):
    """One material of a vehicle. Every copy knows its paint, how hard it brakes, which way it turns and how far it has rolled."""
    turning, facing = use.pop('turning', False), use.pop('facing', False); m = Mat(name, used_with_instanced_static_meshes=True, **({'tangent_space_normal': False} if turning else {}), **use); own = [m.node('PerInstanceCustomData', data_index=i, const_default_value=0.0) for i in range(4)]
    c = m.code(F3, NOISE + SEEN + BEADS + 'Glow = %s; Normal = normalize(float3(beads * %s, 1)); %s' % (glow, wet, colour if 'return' in colour else 'return float3(%s);' % colour), [('Glow', F3), ('Normal', F3)], Uv=m.uv(0), Own=own[0], Braking=own[1], Signal=own[2], Now=m.shared('Now'), **({'Facing': towards(m)} if facing else {}))
    m.out(c, 'BASE_COLOR', 'return'); m.out(m.node('Constant', r=rough), 'ROUGHNESS'); m.out(m.node('Constant', r=metal), 'METALLIC')
    if glow != '0': m.out(c, 'EMISSIVE_COLOR', 'Glow')
    if use.get('shading_model') == unreal.MaterialShadingModel.MSM_CLEAR_COAT: m.out(m.node('Constant', r=1), 'CUSTOM_DATA0'); m.out(m.node('Constant', r=0.03), 'CUSTOM_DATA1')
    if turning:                                       # UV holds the axle in metres; the wheel is turned by the way driven
        S = unreal.MaterialVectorCoordTransformSource; D = unreal.MaterialVectorCoordTransform; at = m.node('LocalPosition', local_origin=unreal.LocalPositionOrigin.INSTANCE)
        spin = 'float2 axle = float2(Uv.x, 1 - Uv.y) * 100; float s, c; sincos(Rolled / max(axle.y, 1), s, c); '
        w = m.code(F3, spin + 'float2 p = At.xz - axle; return float3(p.x * c + p.y * s - p.x, 0, -p.x * s + p.y * c - p.y);', Uv=m.uv(0), At=at, Rolled=own[3]); t = m.node('TransformVector' if False else 'Transform', transform_source_type=S.TRANSFORMSOURCE_INSTANCE, transform_type=D.TRANSFORM_WORLD); m.link(w, t); m.out(t, 'WORLD_POSITION_OFFSET')
        a = m.node('Transform', transform_source_type=S.TRANSFORMSOURCE_WORLD, transform_type=D.TRANSFORM_INSTANCE); m.link(m.node('VertexNormalWS'), a); n = m.code(F3, spin + 'return float3(V.x * c + V.z * s, V.y, -V.x * s + V.z * c);', Uv=m.uv(0), V=a, Rolled=own[3]); b = m.node('Transform', transform_source_type=S.TRANSFORMSOURCE_INSTANCE, transform_type=D.TRANSFORM_WORLD); m.link(n, b); m.out(b, 'NORMAL')
    else: m.out(c, 'NORMAL', 'Normal')
    done[name] = m.done()
COAT = dict(shading_model=unreal.MaterialShadingModel.MSM_CLEAR_COAT)
auto('M_CarPaint', """int k = (int)(Own + 0.5); return k == 0 ? float3(0.62, 0.62, 0.60) : k == 1 ? float3(0.36, 0.37, 0.38) : k == 2 ? float3(0.10, 0.105, 0.11) : k == 3 ? float3(0.012, 0.012, 0.014) : k == 4 ? float3(0.015, 0.035, 0.11)
	: k == 5 ? float3(0.20, 0.012, 0.010) : k == 6 ? float3(0.01, 0.09, 0.42) : k == 7 ? float3(0.72, 0.42, 0.01) : k == 8 ? float3(0.10, 0.36, 0.06) : float3(0.42, 0.02, 0.02);""", 0.30, 0.25, **COAT)
for n, c, r, k in (('Gloss', '0.008, 0.008, 0.009', .05, 0), ('Dark', '0.016, 0.016, 0.017', .42, 0), ('Seal', '0.005, 0.005, 0.005', .55, 0), ('Chrome', '0.72, 0.73, 0.74', .07, 1), ('Bucket', '0.05, 0.05, 0.055', .16, .8), ('Plate', '0.010, 0.010, 0.011', .30, 0), ('Ink', '0.75, 0.75, 0.73', .35, 0), ('Disc', '0.34, 0.34, 0.35', .30, 1),
                   ('Cabin', '0.040, 0.041, 0.044', .75, 0), ('Seat', '0.055, 0.052, 0.050', .60, 0), ('Skin', '0.33, 0.20, 0.13', .50, 0), ('Pole', '0.75, 0.40, 0.015', .25, .2), ('Floor', '0.10, 0.105, 0.115', .45, 0)): auto('M_Car' + n, c, r, k, wet=0.0 if n in ('Cabin', 'Seat', 'Skin', 'Pole', 'Floor', 'Bucket', 'Disc') else 0.6)
auto('M_CarTyre', '0.014, 0.014, 0.015', .38, turning=True); auto('M_CarRim', '0.50, 0.51, 0.53', .18, 1, turning=True)
for n, c, g in (('Head', '0.5, 0.5, 0.5', DIPPED), ('Day', '0.5, 0.5, 0.5', 'float3(0.92, 0.96, 1.0) * 1.6'), ('Tail', '0.10, 0.002, 0.001', 'float3(1.0, 0.03, 0.01) * lerp(8, 55, Braking)'), ('Red', '0.16, 0.003, 0.002', 'float3(1.0, 0.02, 0.005) * lerp(0.15, 1.2, Braking)'), ('Dash', '0.01, 0.01, 0.01', 'float3(0.25, 0.60, 1.0) * 0.5'),
                ('Sign', '0.2, 0.3, 0.2', 'float3(0.35, 1.0, 0.45) * 5'), ('Led', '0.02, 0.01, 0.0', 'float3(1.0, 0.42, 0.03) * 9'), ('Tube', '0.6, 0.6, 0.6', 'float3(1.0, 0.94, 0.84) * 14')): auto('M_Car' + n, c, 0.12, glow=g, wet=0.0, facing=n == 'Head')
for side, n in ((1, 'Left'), (2, 'Right')): auto('M_CarSignal' + n, '0.35, 0.10, 0.004', 0.12, glow='float3(1.0, 0.36, 0.02) * (abs(Signal - %d) < 0.5 ? 55 * step(0.5, frac(Now * 1.4 + Own * 0.31)) : 0.05)' % side, wet=0.0)
for n, c in (('Glass', (0.40, 0.45, 0.43)), ('Lens', (0.92, 0.93, 0.93))):
    m = Mat('M_Car' + n, used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    b = m.code(F3, NOISE + SEEN + BEADS + 'return normalize(float3(beads * 0.8, 1));', Uv=m.uv(0)); m.out(b, 'NORMAL'); m.out(m.node('Constant', r=0.03), 'OPACITY'); m.out(m.node('Constant', r=0.5), 'SPECULAR'); m.out(m.node('Constant', r=0.01), 'BASE_COLOR'); m.out(m.node('Constant', r=0.02), 'ROUGHNESS')
    t = m.node('ThinTranslucentMaterialOutput'); m.link(m.node('Constant3Vector', constant=unreal.LinearColor(*c, 1)), t); done['M_Car' + n] = m.done()
m = Mat('M_Water', **UP); c = m.code(F3, NOISE + SEEN + "float2 cm = W.xy, q = cm / 240, k = cm / 55; float2 s = float2(N.cloud(q + Now * 0.35) - N.cloud(q + 7 - Now * 0.28), N.cloud(q + 21 + Now * 0.3) - N.cloud(q + 33 - Now * 0.33)) * 0.34 + float2(N.noise(k + Now * 0.9) - 0.5, N.noise(k + 40 - Now * 0.8) - 0.5) * 0.10 * saturate(1 - away / 15000); s += (N.rings(cm, Now, 40) + N.rings(cm + 500, Now, 24)) * 0.20 * saturate(1 - away / 5000); Rough = lerp(0.03, 0.16, saturate(away / 60000)); return normalize(float3(s, 1));", [('Rough', F1)], Now=m.shared('Now'))
m.out(c, 'NORMAL', 'return'); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.004, 0.012, 0.012, 1)), 'BASE_COLOR'); m.out(c, 'ROUGHNESS', 'Rough'); done['water'] = m.done()
m = Mat('M_Street', **UP); m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.01, 0.012, 0.012, 1)), 'BASE_COLOR'); m.out(m.node('Constant', r=0.3), 'ROUGHNESS'); done['street'] = m.done()
m = Mat('M_Nothing', blend_mode=unreal.BlendMode.BLEND_MASKED); m.out(m.node('Constant', r=0), 'OPACITY_MASK'); done['nothing'] = m.done()

# --- storm clouds lit from below by the city --------------------------------------------------------
m = Mat('M_StormSky', shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True, is_sky=True); c = m.code(F3, NOISE + """
	float3 d = -normalize(View); float up = saturate(d.z); float2 q = d.xy / (up + 0.16);
	float c = N.cloud(q * 1.1 + Now * 0.006), e = N.cloud(q * 2.9 + c * 1.6 - Now * 0.011); float thick = smoothstep(0.25, 0.78, c * 0.65 + e * 0.35);
	float3 deep = float3(0.006, 0.009, 0.015), glow = float3(0.090, 0.066, 0.052), teal = float3(0.020, 0.032, 0.042);
	float3 sky = lerp(deep, teal, thick) + glow * thick * exp(-up * 3.2) + float3(0.05, 0.042, 0.038) * exp(-up * 9);
	float bolt = smoothstep(0.35, 0.8, N.cloud(q * 1.7 + 3)); return sky + float3(0.55, 0.68, 1.0) * Flash * (0.12 + 0.9 * bolt * thick) * smoothstep(0.0, 0.2, up);		// the flash sinks into the rain haze before the horizon
""", View=m.node('CameraVectorWS'), Now=m.shared('Now'), Flash=m.shared('Flash')); m.out(c, 'EMISSIVE_COLOR'); done['sky'] = m.done()

# --- low storm cloud: the towers disappear into it. Followed along each line of sight as a real volume, before translucent things and the lens -------
m = Mat('M_LowCloud', material_domain=unreal.MaterialDomain.MD_POST_PROCESS, blendable_location=unreal.BlendableLocation.BL_SCENE_COLOR_BEFORE_DOF)
shape = m.node('TextureObject', texture=unreal.load_asset('/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape64'))      # billows, 64 points a side
scene = m.node('SceneTexture', scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0); depth = m.node('SceneTexture', scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
c = m.code(F3, "#define CLOUD(at) saturate((Texture3DSampleLevel(Shape, ShapeSampler, at, 0).r - 0.80) * 5.9)		// the picture only holds 0.73 to 0.96\n" + """
	float3 dir = -normalize(View), cam = Cam / 100; float reach = Depth.r / 100 / max(dot(dir, ResolvedView.ViewForward), 0.05);		// metres
	float3 seen = Scene.rgb; if (reach < 30000) seen = lerp(seen, float3(0.029, 0.031, 0.038) + float3(0.10, 0.12, 0.17) * Flash, (1 - exp(-pow(max(reach - 400, 0) / 1300, 1.3))) * smoothstep(0.03, -0.002, dir.z));		// land and sea far off drown in the rain, so the horizon has no edge
	float low = Base - 45, top = Base + Deep; if (dir.z < 0.004 && cam.z < low) return seen;
	float a = max(0, (low - cam.z) / max(dir.z, 0.004)), b = min(min(reach, (top - cam.z) / max(dir.z, 0.004)), 2600); if (a >= b) return seen;
	const int N = 22; uint3 grid = uint3(uint2(Parameters.SvPosition.xy), ResolvedView.StateFrameIndex) & uint3(View.BlueNoiseModuloMasks); float jitter = View.BlueNoiseScalarTexture.Load(int3(grid.x, grid.z * View.BlueNoiseDimensions.y + grid.y, 0)).x;		// blue noise: the usual gradient noise shows as crossed stripes
	float through = 1; float3 sum = 0; float2 drift = float2(5.2, -3.4) * Now; float span = b - a;
	for (int k = 0; k < N; ++k)
	{
		float s0 = k / float(N), s = (k + jitter) / N; s = s * s; float len = span * (2 * (k + 0.5) / N) / N; float3 q = cam + dir * (a + span * s); q.xy -= drift;		// closer steps near the viewer
		float wide = CLOUD(float3(q.xy / 1100, 0.37)), middle = lerp(CLOUD(q / float3(340, 340, 270) + float3(0, 0, Now * 0.0016)), 0.45, smoothstep(60, 240, len));		// billows smaller than a step would only turn into streaks
		float away = smoothstep(420, 1900, a + span * s);				// far off it thins into the sky behind, so it has no edge
		float high = q.z - (Base + 110 * (0.5 - wide) - 40 * middle);				// a hanging, uneven underside
		float body = smoothstep(-8, 60, high); if (body <= 0) continue;
		float fine = lerp(CLOUD(q / 95 + float3(Now * 0.002, 0, 0)), 0.45, smoothstep(30, 110, len)), lump = saturate((middle * 0.62 + fine * 0.38 - 0.30) * 2.4);
		float d = Thick * body * (0.18 + 1.5 * lump + 1.2 * smoothstep(50, 150, high)) * (1 - away) * (1 - away);
		float lit = exp(-max(high, 0) / 34), bolt = smoothstep(0.42, 0.72, CLOUD(float3(q.xy / 620, 0.8)));
		float2 tint = float2(CLOUD(float3((q.xy + drift) / 1500, 0.15)), CLOUD(float3((q.xy + drift) / 1300, 0.62)));		// stays over the streets it comes from
		float3 city = lerp(float3(0.190, 0.138, 0.098), float3(0.070, 0.092, 0.118), smoothstep(0.15, 0.85, tint.x)) + float3(0.034, 0.006, 0.026) * smoothstep(0.55, 0.95, tint.y);		// street light on its underside, from warm to teal
		float3 glow = (city * (0.10 + 0.90 * lit) * (0.25 + 1.5 * (1 - lump)) + float3(0.55, 0.68, 1.0) * Flash * (0.12 + 0.9 * bolt)) * Bright;
		glow = lerp(glow, float3(0.030, 0.033, 0.040) + float3(0.10, 0.12, 0.17) * Flash, smoothstep(180, 1000, a + span * s));		// far cloud drowns in the rain in front of it
		float gone = 1 - exp(-d * len); sum += through * gone * glow; through *= 1 - gone; if (through < 0.01) break;
	}
	return seen * through + sum;
""", View=m.node('CameraVectorWS'), Cam=m.node('CameraPositionWS'), Scene=(scene, 'Color'), Depth=(depth, 'Color'), Now=m.shared('Now'), Flash=m.shared('Flash'), Shape=shape, Base=m.number('Base', 122), Deep=m.number('Deep', 240), Thick=m.number('Thick', 0.060), Bright=m.number('Bright', 0.75))
m.out(c, 'EMISSIVE_COLOR'); done['cloud'] = m.done()

# --- rain: every drop is placed by the graphics card around the camera ---------------------------------
CLEAR = dict(blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, two_sided=True, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
m = Mat('M_Rain', **CLEAR); box = m.number('Box', 1750)
w = m.code(F3, COVER + """
	float3 seat = float3(At.xy, At2.x), fall = Fall.xyz - float3(0, 0, 350 * At2.y);      // the wind changes, so AChaseWeather adds up how far the rain has gone
	float3 p = frac(seat + frac((Gone.xyz - float3(0, 0, 350 * At2.y * Now)) / Box) - Eye / Box) - 0.5; p *= Box;
	float3 rush = fall - EyeSpeed * 0.85; float fast = length(rush); float3 dir = rush / max(fast, 1); float len = clamp(fast * 0.016, 9, 85) * Stretch;
	float3 side = normalize(cross(dir, normalize(p + 0.01))); float away = length(p); float wide = max(Width, away * 0.00055);
	float dry = step(COVER(Eye.xy + p.xy), Eye.z + p.z); len *= dry; wide *= dry;		// none under a roof, a deck or a covered walk
	float3 to = p + dir * (0.5 - Corner.y) * len + side * (Corner.x - 0.5) * wide;
	return to - Seat;
""", Seat=m.node('PreSkinnedPosition'), Corner=m.uv(0), At=m.uv(1), At2=m.uv(2), Eye=m.shared('Eye'), EyeSpeed=m.shared('EyeSpeed'), Now=m.shared('Now'), Fall=m.shared('RainFall'), Gone=m.shared('RainGone'), Cover=cover(m), Box=box, Stretch=m.number('Stretch', 1), Width=m.number('Width', 0.45))
m.out(w, 'WORLD_POSITION_OFFSET')
c = m.code(F1, "float d = length(GetTranslatedWorldPosition(Parameters) - ResolvedView.TranslatedWorldCameraOrigin); return (1 - abs(Corner.x * 2 - 1)) * smoothstep(0, 0.3, Corner.y) * smoothstep(1, 0.7, Corner.y) * smoothstep(40, 160, d) * smoothstep(Box * 0.5, Box * 0.36, d) * Strength * (1 + 0.7 * Fall.w);", Corner=m.uv(0), Fall=m.shared('RainFall'), Box=box, Strength=m.number('Strength', 0.85)); m.out(c, 'OPACITY')
m.out(m.node('Constant3Vector', constant=unreal.LinearColor(0.8, 0.9, 1, 1)), 'BASE_COLOR'); e = m.code(F3, "return float3(0.62, 0.78, 1.0) * 1.2 * Flash;", Flash=m.shared('Flash')); m.out(e, 'EMISSIVE_COLOR'); done['rain'] = m.done()
name = 'MI_RainFar'; mi = unreal.load_asset(DIR + '/' + name) if EAL.does_asset_exist(DIR + '/' + name) else AT.create_asset(name, DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
MEL.set_material_instance_parent(mi, m.m)
for k, v in dict(Box=5600, Stretch=1.9, Width=1.3, Strength=0.5).items(): MEL.set_material_instance_scalar_parameter_value(mi, k, v)
EAL.save_loaded_asset(mi, False)

m = Mat('M_Splash', **CLEAR)      # where a raindrop hits whatever lies uppermost, seven droplets fly up and fall back as gravity says. Each is drawn as far as it moves while a camera's shutter is open (1/60 s)
w = m.code(F3, COVER + """
	const float Life = 0.34, Box = 2100; float t = Now / Life + At2.x, go = floor(t); t = (t - go) * Life; float2 h = frac(sin(float2(dot(At + go * 0.137, float2(127.1, 311.7)), dot(At + go * 0.311, float2(269.5, 183.3)))) * 43758.5453);
	float2 p = (frac(h - Eye.xy / Box) - 0.5) * Box, w = p + Eye.xy; float top = COVER(w), ok = step(0, Eye.z - top) * step(Eye.z - top, 2500);
	float3 q = frac(sin(At2.y * float3(127.1, 311.7, 74.7) + go * float3(0.13, 0.31, 0.71)) * 43758.5453); float turn = q.x * 6.2832, up = lerp(0.75, 1.40, q.y), push = lerp(60, 165, q.z * q.z) * (0.75 + 0.5 * h.x);		// cm/s
	float3 v = float3(float2(cos(turn), sin(turn)) * cos(up), sin(up)) * push; float a = max(t - 0.0167, 0); float3 now = v * t - float3(0, 0, 490 * t * t), was = v * a - float3(0, 0, 490 * a * a); ok *= step(0, now.z);
	float3 here = float3(p, top - Eye.z + 0.3) + lerp(was, now, Corner.y), way = normalize(now - was + float3(0, 0, 0.001)); float away = length(here); float wide = max(lerp(0.10, 0.26, q.y), away * 0.0005);
	float3 pos = here + (normalize(cross(way, here)) * (Corner.x - 0.5) + way * (Corner.y - 0.5)) * wide * ok; pos = lerp(float3(p, top - Eye.z - 50), pos, ok);
	return pos - Seat;
""", Seat=m.node('PreSkinnedPosition'), Corner=m.uv(0), At=m.uv(1), At2=m.uv(2), Eye=m.shared('Eye'), Now=m.shared('Now'), Cover=cover(m)); m.out(w, 'WORLD_POSITION_OFFSET')
c = m.code(F1, """float x = Corner.x * 2 - 1, y = Corner.y * 2 - 1; float d = length(GetTranslatedWorldPosition(Parameters) - ResolvedView.TranslatedWorldCameraOrigin); float hang = (Behind / max(Here, 1) - 1) * abs(GetTranslatedWorldPosition(Parameters).z - ResolvedView.TranslatedWorldCameraOrigin.z);
	return saturate(1 - x * x) * saturate((1 - y * y) * 2) * smoothstep(60, 35, hang) * smoothstep(1050, 700, d) * smoothstep(20, 80, d) * 0.65;		// nothing splashes in the air past an edge""", Corner=m.uv(0), Behind=m.node('SceneDepth'), Here=m.node('PixelDepth')); m.out(c, 'OPACITY')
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
for n, c, r, k, w in (('Petrol', '0.011, 0.056, 0.078', .205, 0, .6), ('Pearl', '0.73, 0.77, 0.73', .24, 0, .6), ('Flame', '0.94, 0.088, 0.018', .22, 0, .6), ('Honey', '0.99, 0.51, 0.062', .26, 0, .6), ('Rubber', '0.008, 0.011, 0.015', .48, 0, .5), ('Carbon', '0.018, 0.026, 0.034', .418, 0, .5), ('Blade', '0.022, 0.031, 0.041', .52, 0, .4), ('Alloy', '0.45, 0.51, 0.55', .285, 1, .5),
                      ('Steel', '0.195, 0.231, 0.27', .34, 1, .5), ('Nickel', '0.69, 0.73, 0.76', .17, 1, .4), ('Grip', '0.029, 0.032, 0.033', .71, 0, .3), ('Seat', '0.092, 0.124, 0.139', .56, 0, 0), ('Webbing', '0.26, 0.218, 0.15', .68, 0, 0), ('Hot', '0.38, 0.223, 0.133', .39, 1, .2), ('BlueHeat', '0.139, 0.143, 0.225', .34, 1, .2)): auto('M_Copter' + n, c, r, k, wet=w, **(COAT if n in ('Petrol', 'Pearl', 'Flame') else {}))
for n, c, g in (('Red', '0.16, 0.003, 0.002', 'float3(1.0, 0.012, 0.003) * 9'), ('Ice', '0.2, 0.3, 0.35', 'float3(0.57, 0.85, 1.0) * 5'), ('Jade', '0.005, 0.2, 0.11', 'float3(0.012, 0.92, 0.51) * 8')): auto('M_Copter' + n, c, 0.17, glow=g, wet=0.0)
plain('M_HeliPaint', (0.035, 0.040, 0.046), 0.35, 0.10, 0.28); plain('M_HeliDark', (0.018, 0.018, 0.020), 0.5, 0.25, 0.5); plain('M_HeliGlass', (0.006, 0.008, 0.010), 0.0, 0.02, 0.04)
plain('M_HeroWet', (0.022, 0.022, 0.025), 0.0, 0.16, 0.42, used_with_skeletal_mesh=True); plain('M_GearPaint', (0.36, 0.38, 0.38), 0.0, 0.18, 0.5)
# --- pieces of a real building (facade_kit.py). Four numbers come with every copy: building, lamp power, lamp warmth, its own ----------
KIT = dict(used_with_instanced_static_meshes=True, used_with_nanite=True)
def look(m): return {n: m.node('PerInstanceCustomData', data_index=i, const_default_value=v) for i, (n, v) in enumerate((('House', .3), ('Lamp', 1.0), ('Warm', .5), ('Own', .5)))}
# The light inside a room, worked out from its six ceiling panels: what each panel sends to this point, plus what the walls hand on. The far windows (M_Glass) show the same amounts, so nothing changes when the real rooms take over.
ROOM_LIGHT = """
	float3 at = float3(At.x, abs(At.y), At.z) / 100, up = normalize(Up); up.y *= At.y < 0 ? -1 : 1; float sent = 0;		// metres from the room's front corner
	for (int k = 0; k < 6; ++k) { float3 to = float3(k % 2 ? 3.6 : 1.2, k < 2 ? 1.1 : k < 4 ? 2.9 : 4.6, 3.0) - at; float far2 = dot(to, to) + 0.12; to /= sqrt(far2); sent += 0.36 * saturate(dot(up, to)) * saturate(to.z) / far2; }
	float hidden = lerp(0.35, 1.0, smoothstep(0.0, 0.95, at.z)) * lerp(0.75, 1.0, smoothstep(0.0, 0.5, min(at.x, 4.8 - at.x)));		// desks and corners keep light away
	float3 tint = lerp(float3(0.72, 0.87, 1.0), float3(1.0, 0.70, 0.40), Warm); float3 inside = 26.0 * Lamp * tint * (sent + 0.085) * hidden / 3.14159; inside *= lerp(1, float3(0.62, 0.70, 0.68), smoothstep(11000, 20000, away));		// far off, the pane is left out and its tint goes on here
"""
def kit(name, text, metal=0.0, emit=False, **use):
    room = name.startswith('M_Room') and name != 'M_RoomLight'; m = Mat(name, **dict(KIT, **use)); more = {}
    if room:
        turn = m.node('Transform', transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD, transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_INSTANCE); m.link(m.node('VertexNormalWS'), turn)
        more = dict(At=m.node('LocalPosition', local_origin=unreal.LocalPositionOrigin.INSTANCE), Up=turn)
    ends = 'float3 skin = %s; Emit = Glow + skin * inside; return skin * (Lamp > 0.01 ? 0.25 : 1.0);' if room else 'Emit = Glow; return %s;'
    a, b = text.split('RETURN'); c = m.code(F3, NOISE + SEEN + (ROOM_LIGHT if room else '') + 'float3 Glow = 0; ' + a + ends % b.strip().rstrip(';'), [('Rough', F1), ('Emit', F3)], Uv=m.uv(0), Now=m.shared('Now'), **look(m), **more)
    m.out(c, 'BASE_COLOR', 'return'); m.out(c, 'ROUGHNESS', 'Rough'); m.out(m.node('Constant', r=metal), 'METALLIC')
    if emit or room: m.out(c, 'EMISSIVE_COLOR', 'Emit')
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

# --- traffic lights: every copy knows its own timing (cycle, start, green), and the cars obey the same sums in ChaseTraffic.cpp ----------------
for n, k, c in (('Red', 0, '1.0, 0.035, 0.01'), ('Amber', 1, '1.0, 0.42, 0.01'), ('Green', 2, '0.02, 1.0, 0.42')):
    kit('M_Signal' + n, 'float time = fmod(Now - Lamp + House, max(House, 1)); int on = time < Warm ? 2 : time < Warm + 3 ? 1 : 0; float2 q = Uv * 100 / 1.7, f = frac(q) - 0.5; float led = lerp(smoothstep(0.42, 0.15, length(f)), 0.42, saturate(away / 1500)); Rough = 0.15; Glow = float3(%s) * (on == %d ? 55 * led : 0); RETURN 0.02;' % (c, k), emit=True)

# --- window glass: you see through it, and rays bring back what is really in front of it ------------------------------------------------
m = Mat('M_Pane', translucency_pass=unreal.MaterialTranslucencyPass.MTP_BEFORE_DOF, used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, shading_model=unreal.MaterialShadingModel.MSM_THIN_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
c = m.code(F3, NOISE + SEEN + """
	Uv = float2(Uv.x * Lamp, (1 - Uv.y) * Warm); float2 cell = floor(Uv); float2 lean = (N.hash2(cell + floor(Own * 997 + 0.5)) - 0.5) * 0.010;                // no two panes hang quite straight, so reflections break up
	float close = saturate(1 - away / 2600); float2 cm = Uv * float2(200, 360); float2 beads = 0;
	if (close > 0) for (int k = 0; k < 2; ++k)
	{
		float2 q = cm / (3.2 + 3.1 * k) + k * 19.3, id = floor(q); float2 h = N.hash2(id + k * 7); float2 d = frac(q) - 0.5 - (h - 0.5) * 0.6; float r = length(d), size = 0.07 + 0.13 * h.x * h.y;
		beads += d / max(r, 0.01) * smoothstep(size, size * 0.4, r) * smoothstep(0, size * 0.6, r) * step(0.45, N.hash(id + 31 + k));
	}
	float2 lane = float2(floor(cm.x / 7), 0); float off = N.hash(lane + 5); float fall = frac(cm.y / 190 + Now * (0.10 + 0.22 * off) + off * 9);  // drops that run down and leave a trail
	float x = (frac(cm.x / 7) - 0.5) * 7 + sin(cm.y * 0.11 + off * 30) * 1.1; float trail = exp(-x * x * 3) * smoothstep(0.0, 0.02, fall) * smoothstep(0.35, 0.02, fall) * step(0.55, off);
	beads.x += x * trail * 1.6; float gone = smoothstep(11000, 20000, away); Spec = 0.6 * (1 - gone); Solid = 0.02 * (1 - gone); Pass = lerp(float3(0.62, 0.70, 0.68), 1, gone); Rough = 0.02 + 0.10 * trail * close; return normalize(float3(lean + beads * 0.30 * close, 1));
""", [('Rough', F1), ('Spec', F1), ('Solid', F1), ('Pass', F3)], Uv=m.uv(0), Now=m.shared('Now'), **{k: v for k, v in look(m).items() if k != 'House'}); m.out(c, 'NORMAL', 'return'); m.out(c, 'ROUGHNESS', 'Rough')
m.out(c, 'OPACITY', 'Solid'); m.out(c, 'SPECULAR', 'Spec'); m.out(m.node('Constant', r=0.01), 'BASE_COLOR')
thin = m.node('ThinTranslucentMaterialOutput'); m.link(c, thin, '', 'Pass'); done['M_Pane'] = m.done()
json.dumps(done)
