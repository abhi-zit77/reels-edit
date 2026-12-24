"""Dreamscape landscape maker (runs inside Blender, called by `dream world`).
   blender -b -P world_blender.py -- recipe.json out.png WIDTH SAMPLES
A recipe picks the kind of place (hill | valley), the seed, colours, the object on the hill and the flowers.
Everything is generated here: no downloads, no stock, no AI image."""
import bpy, json, sys, math
import numpy as np
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
R = json.load(open(A[0])); OUT = A[1]; W = int(A[2]); SPP = int(A[3])
rng = np.random.default_rng(R.get("seed", 1))
KIND = R["kind"]


def lin(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in c)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mesh(name, v, f, mat, smooth=True, attr=None):
    """numpy verts (n,3), faces (m,k) all the same size -> object. attr: per-vertex colour."""
    me = bpy.data.meshes.new(name); n, m, k = len(v), len(f), f.shape[1]
    me.vertices.add(n); me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(m * k); me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
    me.polygons.add(m); me.polygons.foreach_set("loop_start", np.arange(0, m * k, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.full(m, smooth))
    if attr is not None:
        a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", np.c_[attr, np.ones(n)].astype(np.float32).ravel())
    me.materials.append(mat); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o


def mat(name, col=None, attr=False, rough=.8, sss=0, sheen=0, trans=0, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    if col: b.inputs["Base Color"].default_value = (*lin(col), 1)
    if attr:
        n = nt.nodes.new("ShaderNodeVertexColor"); n.layer_name = "col"; nt.links.new(n.outputs[0], b.inputs["Base Color"])
        if emit: nt.links.new(n.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit
    b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .15
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (1, .6, .5); b.inputs["Subsurface Scale"].default_value = .4
    if sheen: b.inputs["Sheen Weight"].default_value = sheen
    return m


# ---------- noise ----------
_p = rng.permutation(256); _p = np.r_[_p, _p]; _g = rng.normal(size=(256, 2)); _g /= np.linalg.norm(_g, axis=1)[:, None]
def perlin(x, y):
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int); xf, yf = x - xi, y - yi; xi &= 255; yi &= 255
    u, v = [t * t * t * (t * (t * 6 - 15) + 10) for t in (xf, yf)]
    g = lambda a, b, dx, dy: (_g[_p[_p[(xi + a) & 255] + ((yi + b) & 255)] & 255] * np.stack([dx, dy], -1)).sum(-1)
    return (1 - v) * ((1 - u) * g(0, 0, xf, yf) + u * g(1, 0, xf - 1, yf)) + v * ((1 - u) * g(0, 1, xf, yf - 1) + u * g(1, 1, xf - 1, yf - 1))
def fbm(x, y, o=4): return sum(perlin(x * 2 ** i + 7 * i, y * 2 ** i + 3 * i) / 2 ** i for i in range(o))


# ---------- ground ----------
if KIND == "hill":                                 # one rounded hill, camera low in the flowers
    def H(x, y): return 2.35 * np.exp(-((x * .13) ** 2 + ((y - 13) * .2) ** 2)) + .16 * fbm(x * .5, y * .5) + 1.3 * np.exp(-(((x - 5.2) * .42) ** 2 + ((y - 4.2) * .5) ** 2))
    X0, X1, Y0, Y1 = -16, 16, 1.0, 24
else:                                              # rolling hills one behind the other
    RID = R.get("ridges", [[-7, 5, 13, 5, 2.0], [9, 9, 13, 5.5, 2.3], [-9, 17, 14, 6, 4.2], [10, 24, 13, 6, 5.6], [-3, 33, 12, 6, 6.6], [-17, 42, 15, 7, 8.6], [15, 46, 15, 7, 8.8], [0, 60, 24, 8, 10.2]])   # x, y, half width, half depth, height
    def H(x, y):
        h = 0
        for a, b, c, d, e in RID: h = np.maximum(h, e * np.exp(-((x - a) / c) ** 2 - ((y - b) / d) ** 2)) + .22 * np.minimum(h, e * np.exp(-((x - a) / c) ** 2 - ((y - b) / d) ** 2))
        return h + .5 * perlin(x * .13 + 3, y * .17) + .10 * fbm(x * .4, y * .4, 3)
    X0, X1, Y0, Y1 = -34, 34, 1.5, 74
nx, ny = 420, 420
gx = np.linspace(X0, X1, nx); gy = Y0 + (Y1 - Y0) * np.linspace(0, 1, ny) ** 1.5
xx, yy = np.meshgrid(gx, gy); zz = H(xx, yy)
i = np.arange((nx - 1) * (ny - 1)); r, c = i // (nx - 1), i % (nx - 1); a = r * nx + c
G0, G1 = np.array(lin(R["grass"][0])), np.array(lin(R["grass"][1]))
t = np.clip(.5 + .9 * fbm(xx * .35, yy * .35), 0, 1)[..., None]
mesh("ground", np.c_[xx.ravel(), yy.ravel(), zz.ravel()], np.c_[a, a + 1, a + nx + 1, a + nx], mat("ground", attr=True), attr=(G0 * (1 - t) + G1 * t).reshape(-1, 3) * .8)

# ---------- grass: one mesh of bent blades, longer and sparser with distance ----------
def blades(n, hmin, hmax, wid, power, col=None, xspread=None):
    y = Y0 + (Y1 - Y0) * rng.random(n) ** power
    half = np.minimum((y + 2.5) * .55 + .8, X1) if xspread is None else xspread
    x = (rng.random(n) * 2 - 1) * half; z = H(x, y)
    far = np.clip((y - Y0) / (Y1 - Y0), 0, 1); clump = np.clip(.9 + 1.1 * fbm(x * .8, y * .8, 2), .35, 1.7)
    h = (hmin + (hmax - hmin) * rng.random(n)) * clump; w = wid * (1 + far * (5 if KIND == "valley" else 2.2)) * (.7 + .6 * rng.random(n))
    ang = rng.random(n) * 6.283; lean = (.15 + .55 * rng.random(n)) * h; la = rng.normal(.4, .9, n)
    dx, dy = np.cos(ang) * w, np.sin(ang) * w; lx, ly = np.cos(la) * lean, np.sin(la) * lean
    P = []
    for s, ww in ((0, 1.), (.45, .8), (.8, .45), (1., .06)):
        cx, cy, cz = x + lx * s ** 2, y + ly * s ** 2, z - .03 + h * (s - .12 * s ** 2)
        P += [np.c_[cx - dx * ww, cy - dy * ww, cz], np.c_[cx + dx * ww, cy + dy * ww, cz]]
    V = np.stack(P, 1).reshape(-1, 3); b = np.arange(n)[:, None] * 8
    F = np.concatenate([b + np.array([k, k + 1, k + 3, k + 2]) for k in (0, 2, 4)], 1).reshape(-1, 4)
    tt = np.clip(.5 + .9 * fbm(x * .35, y * .35) + rng.normal(0, .18, n), 0, 1)[:, None]
    base = G0 * (1 - tt) + G1 * tt
    C = np.stack([base * k for k in (.35, .35, .8, .8, 1.15, 1.15, 1.5, 1.5)], 1).reshape(-1, 3)
    return V, F, C
if KIND == "hill": v, f, c = blades(int(R.get("blades", 420000)), .10, .34, .0075, 1.35)
else: v, f, c = blades(int(R.get("blades", 520000)), .07, .20, .010, 1.75)
mesh("grass", v, f, mat("grass", attr=True, rough=.6), attr=np.clip(c, 0, 1))

# ---------- flowers: little five-petal heads on thin stems ----------
def flowers(n, size, y0, y1, half, stem, cols):
    y = y0 + (y1 - y0) * rng.random(n); x = (rng.random(n) * 2 - 1) * (half if half else (y + 2.5) * .5 + .5)
    keep = (.55 + fbm(x * .5 + 9, y * .5, 2)) > rng.random(n) * .9; x, y = x[keep], y[keep]; n = len(x)
    z = H(x, y) + stem * (.6 + .7 * rng.random(n)); s = size * (.6 + .8 * rng.random(n)); pal = np.array([lin(q) for q in cols]); col = pal[rng.integers(0, len(pal), n)]
    tilt = rng.normal(0, .5, n); tb = rng.normal(-.9, .35, n); V, F, C = [], [], []
    k = 21; th = np.linspace(0, 2 * np.pi, 20, endpoint=False); rr = .42 + .58 * np.abs(np.cos(th * 2.5)) ** .6
    for j in range(k):
        if j == 0: p = np.zeros((n, 3))
        else: p = np.c_[np.full(n, np.cos(th[j - 1]) * rr[j - 1]), np.full(n, np.sin(th[j - 1]) * rr[j - 1]), np.full(n, .35 * rr[j - 1])]
        p = p * s[:, None]; q = p.copy(); q[:, 1] = p[:, 1] * np.cos(tb) - p[:, 2] * np.sin(tb); q[:, 2] = p[:, 1] * np.sin(tb) + p[:, 2] * np.cos(tb)
        q2 = q.copy(); q2[:, 0] = q[:, 0] * np.cos(tilt) - q[:, 2] * np.sin(tilt); q2[:, 2] = q[:, 0] * np.sin(tilt) + q[:, 2] * np.cos(tilt)
        V.append(q2 + np.c_[x, y, z]); C.append(col * (.45 if j == 0 else 1.))
    V = np.stack(V, 1).reshape(-1, 3); C = np.stack(C, 1).reshape(-1, 3); b = np.arange(n)[:, None] * k
    F = np.concatenate([b + np.array([0, 1 + j, 1 + (j + 1) % 20]) for j in range(20)], 1).reshape(-1, 3)
    mesh("flowers", V, F, mat("petal", attr=True, rough=.7, emit=.12), attr=C)
FC = R["flowers"]
if KIND == "hill":
    flowers(int(1500 * R.get("bloom", 1)), .045, 5.5, 12.5, None, .30, FC)
    flowers(int(90 * R.get("bloom", 1)), .075, 1.9, 3.2, 1.6, .42, FC)
else:
    flowers(int(2600 * R.get("bloom", 1)), .05, 3, 15, None, .16, FC)

# big soft blobs of colour right in front of the lens, in the bottom corners
for fx, fz, fs in R.get("near", [[-.52, .62, .15], [-.30, .40, .10], [.50, .42, .15], [.34, .28, .09], [-.05, .22, .07]] if KIND == "hill" else []):
    c0 = np.array(R.get("cam", [0, -3.2, 1.55])); n = 9; V, F, C = [], [], []; pal = [lin(q) for q in FC]; cc = np.array(pal[int(rng.integers(0, len(pal)))])
    for j in range(n):
        th = np.linspace(0, 2 * np.pi, 20, endpoint=False); rr = (.42 + .58 * np.abs(np.cos(th * 2.5)) ** .6) * fs * rng.uniform(.35, .6); o0 = c0 + [fx + rng.normal(0, fs * .55), 1.75 + rng.normal(0, .1), fz - 1.05 + rng.normal(0, fs * .5)]
        V.append(np.concatenate([[o0], o0 + np.c_[np.cos(th) * rr, rng.normal(0, .01, 20), np.sin(th) * rr]])); F.append(np.array([[0, 1 + q, 1 + (q + 1) % 20] for q in range(20)]) + 21 * j); C.append(np.tile(cc * rng.uniform(.6, 1.1), (21, 1)))
    mesh("near", np.concatenate(V), np.concatenate(F), mat("near", attr=True, emit=.25), attr=np.concatenate(C))

# ---------- clouds: pictures from clouds.py standing in the scene, so the lens blurs them and hills cover them ----------
for i, q in enumerate(R.get("banks", [])):
    m = bpy.data.materials.new("cloud"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(f"{A[4]}/bank{i}.png")
    em, tr, mx, o = [nt.nodes.new("ShaderNode" + k) for k in ("Emission", "BsdfTransparent", "MixShader", "OutputMaterial")]; em.inputs[1].default_value = q.get("bright", R.get("cloud_bright", .82))
    for x, y in ((im.outputs[0], em.inputs[0]), (im.outputs[1], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]), (em.outputs[0], mx.inputs[2]), (mx.outputs[0], o.inputs[0])): nt.links.new(x, y)
    m.surface_render_method = "BLENDED"; (cx, cy, cz), (L, hh) = q["at"], q["size"][:2]; f = -1 if q.get("flip") else 1
    me = bpy.data.meshes.new("bank"); me.from_pydata([(cx - f * L / 2, cy, cz), (cx + f * L / 2, cy, cz), (cx + f * L / 2, cy, cz + hh), (cx - f * L / 2, cy, cz + hh)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new()
    for k, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[k].uv = c
    me.materials.append(m); ob = bpy.data.objects.new("bank", me); ob.visible_shadow = False; sc.collection.objects.link(ob)

# ---------- the object on the hill ----------
px, py = R.get("prop_at", [0.0, 12.6]); pz = float(H(np.array(px), np.array(py)))
def box(sx, sy, sz, x, y, z, m, rz=0, rx=0, bev=.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); o = bpy.context.object; o.scale = (sx, sy, sz); bpy.ops.object.transform_apply(scale=True); o.location = (x, y, z); o.rotation_euler = (rx, 0, rz); o.data.materials.append(m)
    b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = 3; return o
def cyl(r, d, x, y, z, m, rx=0, ry=0):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=(x, y, z), rotation=(rx, ry, 0), vertices=48); o = bpy.context.object; bpy.ops.object.shade_smooth_by_angle(angle=.7); o.data.materials.append(m); return o
def group(objs, yaw, s):
    e = bpy.data.objects.new("prop", None); sc.collection.objects.link(e)
    for o in objs: o.parent = e
    e.location = (px, py, pz - .05); e.rotation_euler = (0, 0, yaw); e.scale = (s, s, s)
prop, pc = R.get("prop"), R.get("prop_color", "#b8462f")
if prop == "mailbox":
    m, wd, mt = mat("p", pc, rough=.35), mat("wood", "#7a5a3c", rough=.8), mat("metal", "#e9e2d2", rough=.4)
    objs = [box(.13, .13, 1.5, 0, 0, .75, wd), box(.42, .95, .30, 0, 0, 1.62, m, bev=.03), cyl(.21, .95, 0, 0, 1.77, m, rx=math.pi / 2), cyl(.185, .03, 0, -.485, 1.77, mt, rx=math.pi / 2), box(.37, .03, .26, 0, -.485, 1.63, mt), box(.03, .05, .42, .235, .1, 1.98, mt), box(.03, .20, .13, .235, .17, 2.13, mt)]
    group(objs, R.get("yaw", .9), R.get("prop_scale", .85))
elif prop == "door":
    m, fr, mt = mat("p", pc, rough=.45), mat("frame", "#efe6d6", rough=.6), mat("metal", "#d9b56a", rough=.3)
    objs = [box(.14, .2, 2.3, -.58, 0, 1.15, fr), box(.14, .2, 2.3, .58, 0, 1.15, fr), box(1.42, .24, .16, 0, 0, 2.34, fr), box(1.02, .07, 2.22, 0, 0, 1.13, m), box(.34, .09, .8, -.24, 0, 1.65, m), box(.34, .09, .8, .24, 0, 1.65, m), box(.34, .09, .7, -.24, 0, .6, m), box(.34, .09, .7, .24, 0, .6, m)]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.05, location=(.4, -.1, 1.1)); k = bpy.context.object; k.data.materials.append(mt); objs.append(k); group(objs, R.get("yaw", .5), R.get("prop_scale", .9))
elif prop == "desk":                                # a small wooden desk with a lamp
    wd, m, mt = mat("wood", "#9a6b3f", rough=.6), mat("p", pc, rough=.4), mat("lit", "#fff1c4", rough=.5)
    objs = [box(1.7, .8, .08, 0, 0, .95, wd)] + [box(.08, .08, .92, x, y, .46, wd) for x in (-.76, .76) for y in (-.32, .32)] + [box(.5, .7, .22, .5, 0, .8, wd), cyl(.16, .03, -.5, 0, 1.005, m), cyl(.018, .55, -.5, 0, 1.28, m), cyl(.17, .22, -.5, 0, 1.6, m)]
    group(objs, R.get("yaw", .35), R.get("prop_scale", .85))
elif prop == "lamp":                                # a street lamp
    m, mt = mat("p", pc, rough=.4), mat("lit", "#ffe2a0", rough=.5); mt.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1, .75, .4, 1); mt.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.5
    objs = [cyl(.05, 2.4, 0, 0, 1.2, m), cyl(.11, .25, 0, 0, .12, m), cyl(.19, .04, 0, 0, 2.42, m), cyl(.15, .36, 0, 0, 2.62, mt), cyl(.21, .07, 0, 0, 2.84, m), cyl(.05, .14, 0, 0, 2.94, m)]
    group(objs, 0, R.get("prop_scale", .85))

# ---------- sky, sun, camera ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]; tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); rp = nt.nodes.new("ShaderNodeValToRGB")
nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs[2], rp.inputs[0]); nt.links.new(rp.outputs[0], bg.inputs[0]); e = rp.color_ramp.elements
sk = R["sky"]; e[0].position = 0; e[0].color = (*lin(sk[0]), 1); e[1].position = .75; e[1].color = (*lin(sk[2]), 1); q = e.new(.30); q.color = (*lin(sk[1]), 1); bg.inputs[1].default_value = R.get("ambient", 1.0)
s = bpy.data.lights.new("sun", "SUN"); s.energy = R.get("sun", 4.2); s.color = lin(R.get("sun_color", "#ffd9a8")); s.angle = math.radians(3); so = bpy.data.objects.new("sun", s); sc.collection.objects.link(so)
d = Vector(R.get("sun_dir", [.75, .35, -.42])); so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co; cam.sensor_fit = "VERTICAL"
co.location = R.get("cam", [0, -3.2, 1.55] if KIND == "hill" else [0, -7, 5.2]); aim = Vector(R.get("aim", [0, 12, 4.5] if KIND == "hill" else [0, 30, 7.6])); co.rotation_euler = (aim - co.location).to_track_quat("-Z", "Y").to_euler()
cam.lens = R.get("lens", 28); cam.dof.use_dof = True; cam.dof.focus_distance = R.get("focus", 15.5 if KIND == "hill" else 26); cam.dof.aperture_fstop = R.get("fstop", .55 if KIND == "hill" else 1.2); cam.clip_end = 400
sc.render.resolution_x, sc.render.resolution_y = W, round(W * 16 / 9); sc.render.image_settings.file_format = "PNG"; sc.render.filepath = OUT; sc.view_settings.view_transform = "Standard"
if R.get("engine", "eevee") == "eevee":
    try:
        sc.render.engine = "BLENDER_EEVEE"
    except TypeError:
        # Blender 4.2–4.5 exposes the same renderer under its transition name.
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    ev = sc.eevee; ev.taa_render_samples = SPP
    for k, val in (("use_raytracing", True), ("use_shadows", True), ("bokeh_max_size", 200)):
        try: setattr(ev, k, val)
        except Exception as x: print("eevee", k, x)
else:
    sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5
bpy.ops.render.render(write_still=True); print("DONE", OUT)
