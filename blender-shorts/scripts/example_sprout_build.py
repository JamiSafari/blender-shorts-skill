# "Sprout" -- a tiny seedling in a terracotta pot waits out a storm on a windowsill,
# then hops its pot into the first sunbeam and blooms.
# Builds the whole scene procedurally (models, materials, rig, animation, lights, cameras)
# Usage: blender -b -P build.py -- <out.blend>
import bpy, bmesh, math, sys
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/tmp/sprout.blend"

FPS = 24
FEND = 480

# ---------------------------------------------------------------- utils
def ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)

def pchip(keys):
    """monotone cubic interpolation through (frame, value) keys -> f(frame)"""
    keys = sorted(keys)
    xs = [k[0] for k in keys]; ys = [k[1] for k in keys]
    n = len(xs)
    if n == 1:
        return lambda f: ys[0]
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0] = 0.0; m[-1] = 0.0  # ease at ends
    def f(x):
        if x <= xs[0]: return ys[0]
        if x >= xs[-1]: return ys[-1]
        i = 0
        while xs[i + 1] < x: i += 1
        t = (x - xs[i]) / h[i]
        t2, t3 = t * t, t * t * t
        return ((2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
                + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * m[i + 1])
    return f

def link_obj(o, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o)
    return o

def mesh_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return link_obj(bpy.data.objects.new(name, me))

def add_subsurf(o, lv=2, rlv=3):
    m = o.modifiers.new("Subd", 'SUBSURF'); m.levels = lv; m.render_levels = rlv
    return m

def box(name, x0, x1, y0, y1, z0, z1, bevel=0.002, seg=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = x0 if v.co.x < 0 else x1
        v.co.y = y0 if v.co.y < 0 else y1
        v.co.z = z0 if v.co.z < 0 else z1
    o = mesh_obj(name, bm)
    for p in o.data.polygons: p.use_smooth = False
    if bevel > 0:
        b = o.modifiers.new("Bevel", 'BEVEL'); b.width = bevel; b.segments = seg
        b.harden_normals = False
        o.modifiers.new("WN", 'WEIGHTED_NORMAL')
        for p in o.data.polygons: p.use_smooth = True
    return o

# ---------------------------------------------------------------- reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS
scn.frame_start = 1; scn.frame_end = FEND
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'BEZIER'

# ---------------------------------------------------------------- material helpers
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out

def N(nt, typ, **kw):
    n = nt.nodes.new(typ)
    for k, v in kw.items():
        if k in n.inputs: n.inputs[k].default_value = v
        else: setattr(n, k, v)
    return n

def L(nt, a, b):
    nt.links.new(a, b)

def principled(nt, **kw):
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    for k, v in kw.items(): p.inputs[k].default_value = v
    return p

def ramp(nt, stops, src=None, interp='LINEAR'):
    r = nt.nodes.new('ShaderNodeValToRGB')
    r.color_ramp.interpolation = interp
    els = r.color_ramp.elements
    while len(els) > 2: els.remove(els[-1])
    for i, (pos, col) in enumerate(stops):
        e = els[i] if i < 2 else els.new(pos)
        e.position = pos
        e.color = col if len(col) == 4 else (*col, 1)
    if src is not None: L(nt, src, r.inputs['Fac'])
    return r

def math_node(nt, op, a=None, b=None, va=0.0, vb=0.0, clamp=False):
    m = nt.nodes.new('ShaderNodeMath'); m.operation = op; m.use_clamp = clamp
    if a is not None: L(nt, a, m.inputs[0])
    else: m.inputs[0].default_value = va
    if b is not None: L(nt, b, m.inputs[1])
    else: m.inputs[1].default_value = vb
    return m

def mixc(nt, fac, a, b, blend='MIX'):
    m = nt.nodes.new('ShaderNodeMix'); m.data_type = 'RGBA'; m.blend_type = blend
    if isinstance(fac, float): m.inputs['Factor'].default_value = fac
    else: L(nt, fac, m.inputs['Factor'])
    for sock, v in ((m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(v, tuple): sock.default_value = v if len(v) == 4 else (*v, 1)
        else: L(nt, v, sock)
    return m

def noise(nt, vec, scale, detail=6.0, rough=0.55, dim='3D'):
    n = nt.nodes.new('ShaderNodeTexNoise'); n.noise_dimensions = dim
    n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if vec is not None: L(nt, vec, n.inputs['Vector'])
    return n

def bump(nt, h, strength, dist=0.001, normal=None):
    b = nt.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    L(nt, h, b.inputs['Height'])
    if normal is not None: L(nt, normal, b.inputs['Normal'])
    return b

# ---------------------------------------------------------------- MATERIALS
def mat_wood():
    m, nt, out = new_mat("Wood_Sill")
    tc = N(nt, 'ShaderNodeTexCoord')
    mp = N(nt, 'ShaderNodeMapping'); L(nt, tc.outputs['Object'], mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (1.0, 9.0, 9.0)   # grain runs along X
    warp = noise(nt, tc.outputs['Object'], 6.0, 4, 0.5)
    mixv = N(nt, 'ShaderNodeMix'); mixv.data_type = 'VECTOR'; mixv.inputs['Factor'].default_value = 0.08
    L(nt, mp.outputs['Vector'], mixv.inputs[4]); L(nt, warp.outputs['Color'], mixv.inputs[5])
    wave = N(nt, 'ShaderNodeTexWave'); wave.wave_type = 'RINGS'; wave.rings_direction = 'X'
    wave.inputs['Scale'].default_value = 7.0; wave.inputs['Distortion'].default_value = 6.0
    wave.inputs['Detail'].default_value = 3.0; wave.inputs['Detail Roughness'].default_value = 0.6
    L(nt, mixv.outputs[1], wave.inputs['Vector'])
    fine = N(nt, 'ShaderNodeMapping'); L(nt, tc.outputs['Object'], fine.inputs['Vector'])
    fine.inputs['Scale'].default_value = (4.0, 300.0, 300.0)
    fn = noise(nt, fine.outputs['Vector'], 4.0, 8, 0.6)
    g = math_node(nt, 'MULTIPLY_ADD', wave.outputs['Fac'], fn.outputs['Fac'], vb=0.0)
    g.inputs[2].default_value = 0.0
    g2 = math_node(nt, 'ADD', wave.outputs['Fac'], None, vb=0.0)
    mixg = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', wave.outputs['Fac'], None, vb=0.7).outputs[0],
                     math_node(nt, 'MULTIPLY', fn.outputs['Fac'], None, vb=0.4).outputs[0])
    col = ramp(nt, [(0.25, (0.20, 0.095, 0.045)), (0.75, (0.42, 0.24, 0.12))], mixg.outputs[0])
    big = noise(nt, tc.outputs['Object'], 3.0, 3, 0.5)
    col2 = mixc(nt, 0.25, col.outputs['Color'], big.outputs['Color'], 'OVERLAY')
    rough = ramp(nt, [(0.3, (0.38, 0.38, 0.38)), (0.8, (0.55, 0.55, 0.55))], mixg.outputs[0])
    # tiny scratches
    sc_map = N(nt, 'ShaderNodeMapping'); L(nt, tc.outputs['Object'], sc_map.inputs['Vector'])
    sc_map.inputs['Scale'].default_value = (12.0, 160.0, 160.0)
    sc_map.inputs['Rotation'].default_value = (0, 0, 0.3)
    sc = noise(nt, sc_map.outputs['Vector'], 3.0, 2, 0.5)
    scr = ramp(nt, [(0.70, (0, 0, 0)), (0.74, (1, 1, 1))], sc.outputs['Fac'])
    h = math_node(nt, 'ADD', mixg.outputs[0], math_node(nt, 'MULTIPLY', scr.outputs['Color'], None, vb=-0.3).outputs[0])
    b = bump(nt, h.outputs[0], 0.12, 0.0005)
    p = principled(nt, **{'Coat Weight': 0.35, 'Coat Roughness': 0.25})
    L(nt, col2.outputs[2], p.inputs['Base Color']); L(nt, rough.outputs['Color'], p.inputs['Roughness'])
    L(nt, b.outputs['Normal'], p.inputs['Normal'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_paint(name, base, var=0.04, rough=0.55, scale=40):
    m, nt, out = new_mat(name)
    tc = N(nt, 'ShaderNodeTexCoord')
    n1 = noise(nt, tc.outputs['Object'], scale, 8, 0.6)
    n2 = noise(nt, tc.outputs['Object'], scale * 12, 4, 0.5)
    c = ramp(nt, [(0.3, tuple(max(0, x - var) for x in base)), (0.7, tuple(min(1, x + var * 0.5) for x in base))], n1.outputs['Fac'])
    h = math_node(nt, 'ADD', n1.outputs['Fac'], math_node(nt, 'MULTIPLY', n2.outputs['Fac'], None, vb=0.5).outputs[0])
    b = bump(nt, h.outputs[0], 0.08, 0.0004)
    r = ramp(nt, [(0.3, (rough - 0.08,) * 3), (0.7, (rough + 0.08,) * 3)], n2.outputs['Fac'])
    p = principled(nt)
    L(nt, c.outputs['Color'], p.inputs['Base Color']); L(nt, b.outputs['Normal'], p.inputs['Normal'])
    L(nt, r.outputs['Color'], p.inputs['Roughness'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_terracotta():
    m, nt, out = new_mat("Terracotta")
    tc = N(nt, 'ShaderNodeTexCoord')
    n1 = noise(nt, tc.outputs['Object'], 60, 8, 0.6)
    n2 = noise(nt, tc.outputs['Object'], 900, 4, 0.5)
    vor = N(nt, 'ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 700
    L(nt, tc.outputs['Object'], vor.inputs['Vector'])
    speck = ramp(nt, [(0.0, (1, 1, 1)), (0.12, (0, 0, 0))], vor.outputs['Distance'])
    base = ramp(nt, [(0.3, (0.43, 0.15, 0.075)), (0.7, (0.56, 0.23, 0.12))], n1.outputs['Fac'])
    # mineral bloom (whitish efflorescence) near the bottom + dirt line
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc.outputs['Object'], sep.inputs['Vector'])
    bot = ramp(nt, [(0.0, (1, 1, 1)), (0.35, (0, 0, 0))], math_node(nt, 'MULTIPLY', sep.outputs['Z'], None, vb=10.0).outputs[0])
    bloomn = noise(nt, tc.outputs['Object'], 120, 6, 0.6)
    bloomm = math_node(nt, 'MULTIPLY', bot.outputs['Color'], ramp(nt, [(0.45, (0, 0, 0)), (0.65, (1, 1, 1))], bloomn.outputs['Fac']).outputs['Color'])
    c1 = mixc(nt, bloomm.outputs[0], base.outputs['Color'], (0.62, 0.48, 0.40))
    c2 = mixc(nt, math_node(nt, 'MULTIPLY', speck.outputs['Color'], None, vb=0.6).outputs[0], c1.outputs[2], (0.22, 0.08, 0.04))
    h = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', n2.outputs['Fac'], None, vb=1.0).outputs[0],
                  math_node(nt, 'MULTIPLY', speck.outputs['Color'], None, vb=-0.6).outputs[0])
    b = bump(nt, h.outputs[0], 0.25, 0.0003)
    r = ramp(nt, [(0.2, (0.72,) * 3), (0.8, (0.9,) * 3)], n1.outputs['Fac'])
    p = principled(nt, **{'Subsurface Weight': 0.08, 'Subsurface Scale': 0.002,
                          'Subsurface Radius': (1.0, 0.4, 0.2)})
    L(nt, c2.outputs[2], p.inputs['Base Color']); L(nt, r.outputs['Color'], p.inputs['Roughness'])
    L(nt, b.outputs['Normal'], p.inputs['Normal'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_soil():
    m, nt, out = new_mat("Soil")
    tc = N(nt, 'ShaderNodeTexCoord')
    vor = N(nt, 'ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 900
    L(nt, tc.outputs['Object'], vor.inputs['Vector'])
    n1 = noise(nt, tc.outputs['Object'], 300, 8, 0.7)
    c = ramp(nt, [(0.2, (0.035, 0.022, 0.014)), (0.8, (0.11, 0.07, 0.045))], n1.outputs['Fac'])
    grit = ramp(nt, [(0.0, (1, 1, 1)), (0.25, (0, 0, 0))], vor.outputs['Distance'])
    c2 = mixc(nt, math_node(nt, 'MULTIPLY', grit.outputs['Color'], None, vb=0.35).outputs[0], c.outputs['Color'], (0.30, 0.25, 0.2))
    h = math_node(nt, 'ADD', vor.outputs['Distance'], n1.outputs['Fac'])
    b = bump(nt, h.outputs[0], 0.6, 0.0006)
    p = principled(nt, Roughness=0.9)
    L(nt, c2.outputs[2], p.inputs['Base Color']); L(nt, b.outputs['Normal'], p.inputs['Normal'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_skin(name, bbox):
    """Sprout skin: green SSS, lighter belly, faint freckles, rosy cheeks (Generated coords)"""
    (xmin, xmax), (ymin, ymax), (zmin, zmax) = bbox
    m, nt, out = new_mat(name)
    tc = N(nt, 'ShaderNodeTexCoord')
    # convert generated (0..1) back to object-space metres
    mp = N(nt, 'ShaderNodeMapping'); mp.vector_type = 'POINT'
    mp.inputs['Scale'].default_value = (xmax - xmin, ymax - ymin, zmax - zmin)
    L(nt, tc.outputs['Generated'], mp.inputs['Vector'])
    mp2 = N(nt, 'ShaderNodeMapping'); mp2.vector_type = 'TEXTURE'
    mp2.inputs['Location'].default_value = (-xmin, -ymin, -zmin)
    # (TEXTURE type subtracts loc) -> we want p = g*size + min
    mp2.vector_type = 'POINT'; mp2.inputs['Location'].default_value = (xmin, ymin, zmin)
    L(nt, mp.outputs['Vector'], mp2.inputs['Vector'])
    P = mp2.outputs['Vector']
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, P, sep.inputs['Vector'])
    # belly: front (-y) lower part lighter
    belly = ramp(nt, [(0.0, (1, 1, 1)), (1.0, (0, 0, 0))],
                 math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', sep.outputs['Y'], None, vb=40.0).outputs[0], None, vb=0.6).outputs[0])
    top = ramp(nt, [(0.0, (0, 0, 0)), (1.0, (1, 1, 1))],
               math_node(nt, 'MULTIPLY', sep.outputs['Z'], None, vb=30.0).outputs[0])
    n1 = noise(nt, P, 90, 6, 0.55)
    base = ramp(nt, [(0.35, (0.20, 0.42, 0.07)), (0.65, (0.27, 0.52, 0.10))], n1.outputs['Fac'])
    c1 = mixc(nt, math_node(nt, 'MULTIPLY', belly.outputs['Color'], None, vb=0.55).outputs[0], base.outputs['Color'], (0.55, 0.72, 0.22))
    c1b = mixc(nt, math_node(nt, 'MULTIPLY', top.outputs['Color'], None, vb=0.35).outputs[0], c1.outputs[2], (0.13, 0.30, 0.05))
    # freckles
    vor = N(nt, 'ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 260; vor.inputs['Randomness'].default_value = 1.0
    L(nt, P, vor.inputs['Vector'])
    fr = ramp(nt, [(0.0, (1, 1, 1)), (0.09, (0, 0, 0))], vor.outputs['Distance'])
    frmask = ramp(nt, [(0.45, (0, 0, 0)), (0.6, (1, 1, 1))], noise(nt, P, 40, 2, 0.5).outputs['Fac'])
    frm = math_node(nt, 'MULTIPLY', fr.outputs['Color'], frmask.outputs['Color'])
    c2 = mixc(nt, math_node(nt, 'MULTIPLY', frm.outputs[0], None, vb=0.45).outputs[0], c1b.outputs[2], (0.12, 0.26, 0.05))
    # cheeks
    def cheek(cx):
        v = N(nt, 'ShaderNodeVectorMath'); v.operation = 'DISTANCE'
        L(nt, P, v.inputs[0]); v.inputs[1].default_value = (cx, -0.026, 0.111)
        return ramp(nt, [(0.0, (1, 1, 1)), (1.0, (0, 0, 0))],
                    math_node(nt, 'MULTIPLY', v.outputs['Value'], None, vb=1 / 0.0085).outputs[0])
    ch = math_node(nt, 'ADD', cheek(0.020).outputs['Color'], cheek(-0.020).outputs['Color'])
    chm = math_node(nt, 'MULTIPLY', ch.outputs[0], None, vb=0.55)
    c3 = mixc(nt, chm.outputs[0], c2.outputs[2], (0.85, 0.36, 0.28))
    # pores / micro bump
    n2 = noise(nt, P, 1400, 3, 0.5)
    hb = math_node(nt, 'ADD', n2.outputs['Fac'], math_node(nt, 'MULTIPLY', fr.outputs['Color'], None, vb=0.3).outputs[0])
    b = bump(nt, hb.outputs[0], 0.06, 0.00015)
    p = principled(nt, **{'Roughness': 0.42, 'Subsurface Weight': 0.55, 'Subsurface Scale': 0.006,
                          'Subsurface Radius': (0.6, 1.0, 0.35), 'Sheen Weight': 0.25, 'Sheen Roughness': 0.4,
                          'Sheen Tint': (0.85, 1.0, 0.7, 1), 'Coat Weight': 0.08, 'Coat Roughness': 0.3})
    L(nt, c3.outputs[2], p.inputs['Base Color']); L(nt, b.outputs['Normal'], p.inputs['Normal'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_simple_skin(name, col, sss=0.4, rough=0.45):
    m, nt, out = new_mat(name)
    tc = N(nt, 'ShaderNodeTexCoord')
    n1 = noise(nt, tc.outputs['Object'], 700, 4, 0.5)
    b = bump(nt, n1.outputs['Fac'], 0.05, 0.0001)
    p = principled(nt, **{'Base Color': (*col, 1), 'Roughness': rough, 'Subsurface Weight': sss,
                          'Subsurface Scale': 0.003, 'Subsurface Radius': (0.6, 1.0, 0.35), 'Sheen Weight': 0.2})
    L(nt, b.outputs['Normal'], p.inputs['Normal'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_eye():
    """iris looks down local -Y of the eye object"""
    m, nt, out = new_mat("Eye")
    tc = N(nt, 'ShaderNodeTexCoord')
    nrm = N(nt, 'ShaderNodeVectorMath'); nrm.operation = 'NORMALIZE'; L(nt, tc.outputs['Object'], nrm.inputs[0])
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, nrm.outputs['Vector'], sep.inputs['Vector'])
    fwd = math_node(nt, 'MULTIPLY', sep.outputs['Y'], None, vb=-1.0)       # 1 at iris centre
    ang = math_node(nt, 'ARCCOSINE', fwd.outputs[0])                      # angle from axis (rad)
    # radial streaks for the iris
    at = math_node(nt, 'ARCTAN2', sep.outputs['Z'], sep.outputs['X'])
    cmb = N(nt, 'ShaderNodeCombineXYZ'); L(nt, at.outputs[0], cmb.inputs['X'])
    L(nt, math_node(nt, 'MULTIPLY', ang.outputs[0], None, vb=8.0).outputs[0], cmb.inputs['Y'])
    stn = N(nt, 'ShaderNodeTexNoise'); stn.inputs['Scale'].default_value = 1.0
    mpi = N(nt, 'ShaderNodeMapping'); mpi.inputs['Scale'].default_value = (9.0, 0.6, 1.0)
    L(nt, cmb.outputs['Vector'], mpi.inputs['Vector']); L(nt, mpi.outputs['Vector'], stn.inputs['Vector'])
    stn.inputs['Detail'].default_value = 6
    irisc = ramp(nt, [(0.0, (0.06, 0.03, 0.012)), (0.5, (0.30, 0.15, 0.04)), (1.0, (0.55, 0.36, 0.10))], None)
    # iris colour by radius + streaks
    rad = math_node(nt, 'DIVIDE', ang.outputs[0], None, vb=0.62)  # 0..1 over iris
    rr = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', rad.outputs[0], None, vb=-0.8).outputs[0],
                   math_node(nt, 'MULTIPLY', stn.outputs['Fac'], None, vb=0.6).outputs[0])
    rr2 = math_node(nt, 'ADD', rr.outputs[0], None, vb=0.55)
    L(nt, rr2.outputs[0], irisc.inputs['Fac'])
    limbal = ramp(nt, [(0.80, (0, 0, 0)), (1.0, (1, 1, 1))], rad.outputs[0])
    iris = mixc(nt, limbal.outputs['Color'], irisc.outputs['Color'], (0.03, 0.015, 0.008))
    pupil = ramp(nt, [(0.36, (1, 1, 1)), (0.42, (0, 0, 0))], rad.outputs[0])
    iris2 = mixc(nt, pupil.outputs['Color'], iris.outputs[2], (0.004, 0.003, 0.003))
    sclera_mask = ramp(nt, [(0.97, (0, 0, 0)), (1.05, (1, 1, 1))], rad.outputs[0])
    vein = noise(nt, tc.outputs['Object'], 900, 6, 0.6)
    sclera = ramp(nt, [(0.4, (0.80, 0.78, 0.74)), (0.7, (0.88, 0.86, 0.82))], vein.outputs['Fac'])
    # slight shadowed sclera rim towards the back
    col = mixc(nt, sclera_mask.outputs['Color'], iris2.outputs[2], sclera.outputs['Color'])
    p = principled(nt, **{'Roughness': 0.35, 'Coat Weight': 1.0, 'Coat Roughness': 0.02, 'Coat IOR': 1.376,
                          'Subsurface Weight': 0.15, 'Subsurface Scale': 0.001})
    L(nt, col.outputs[2], p.inputs['Base Color'])
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

def mat_leaf():
    m, nt, out = new_mat("Leaf")
    tc = N(nt, 'ShaderNodeTexCoord')
    uv = tc.outputs['UV']
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, uv, sep.inputs['Vector'])
    v_abs = math_node(nt, 'ABSOLUTE', math_node(nt, 'SUBTRACT', sep.outputs['Y'], None, vb=0.5).outputs[0])
    mid = ramp(nt, [(0.0, (1, 1, 1)), (0.05, (0, 0, 0))], v_abs.outputs[0])
    # side veins: wave along (u + |v|)
    cmb = N(nt, 'ShaderNodeCombineXYZ')
    L(nt, math_node(nt, 'ADD', sep.outputs['X'], math_node(nt, 'MULTIPLY', v_abs.outputs[0], None, vb=-0.9).outputs[0]).outputs[0], cmb.inputs['X'])
    wv = N(nt, 'ShaderNodeTexWave'); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
    wv.inputs['Scale'].default_value = 5.0; wv.inputs['Distortion'].default_value = 0.6
    L(nt, cmb.outputs['Vector'], wv.inputs['Vector'])
    vein = ramp(nt, [(0.0, (1, 1, 1)), (0.12, (0, 0, 0))], wv.outputs['Fac'])
    veins = math_node(nt, 'MAXIMUM', mid.outputs['Color'], math_node(nt, 'MULTIPLY', vein.outputs['Color'], None, vb=0.6).outputs[0])
    n1 = noise(nt, uv, 12, 5, 0.6)
    base = ramp(nt, [(0.3, (0.13, 0.38, 0.05)), (0.75, (0.22, 0.50, 0.08))], n1.outputs['Fac'])
    tip = ramp(nt, [(0.6, (0, 0, 0)), (1.0, (1, 1, 1))], sep.outputs['X'])
    c1 = mixc(nt, math_node(nt, 'MULTIPLY', tip.outputs['Color'], None, vb=0.4).outputs[0], base.outputs['Color'], (0.40, 0.55, 0.10))
    c2 = mixc(nt, math_node(nt, 'MULTIPLY', veins.outputs[0], None, vb=0.5).outputs[0], c1.outputs[2], (0.55, 0.75, 0.30))
    b = bump(nt, math_node(nt, 'MULTIPLY', veins.outputs[0], None, vb=-1.0).outputs[0], 0.3, 0.0003)
    p = principled(nt, **{'Roughness': 0.38, 'Subsurface Weight': 0.3, 'Subsurface Scale': 0.002,
                          'Transmission Weight': 0.0, 'Sheen Weight': 0.15, 'Coat Weight': 0.2, 'Coat Roughness': 0.25})
    L(nt, c2.outputs[2], p.inputs['Base Color']); L(nt, b.outputs['Normal'], p.inputs['Normal'])
    # backlit translucency mixed in
    tr = N(nt, 'ShaderNodeBsdfTranslucent'); L(nt, c2.outputs[2], tr.inputs['Color'])
    mx = N(nt, 'ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.25
    L(nt, p.outputs[0], mx.inputs[1]); L(nt, tr.outputs[0], mx.inputs[2])
    L(nt, mx.outputs[0], out.inputs['Surface'])
    return m

def mat_petal():
    m, nt, out = new_mat("Petal")
    tc = N(nt, 'ShaderNodeTexCoord')
    sep = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc.outputs['Object'], sep.inputs['Vector'])
    g = ramp(nt, [(0.0, (1.0, 0.85, 0.45)), (1.0, (1.0, 0.42, 0.45))],
             math_node(nt, 'MULTIPLY', sep.outputs['X'], None, vb=170.0).outputs[0])
    n1 = noise(nt, tc.outputs['Object'], 900, 4, 0.5)
    b = bump(nt, n1.outputs['Fac'], 0.1, 0.0001)
    p = principled(nt, **{'Roughness': 0.4, 'Subsurface Weight': 0.6, 'Subsurface Scale': 0.002, 'Sheen Weight': 0.5})
    L(nt, g.outputs['Color'], p.inputs['Base Color']); L(nt, b.outputs['Normal'], p.inputs['Normal'])
    tr = N(nt, 'ShaderNodeBsdfTranslucent'); L(nt, g.outputs['Color'], tr.inputs['Color'])
    mx = N(nt, 'ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.3
    L(nt, p.outputs[0], mx.inputs[1]); L(nt, tr.outputs[0], mx.inputs[2])
    L(nt, mx.outputs[0], out.inputs['Surface'])
    return m

def mat_glass():
    m, nt, out = new_mat("WindowGlass")
    tc = N(nt, 'ShaderNodeTexCoord')
    vor = N(nt, 'ShaderNodeTexVoronoi'); vor.feature = 'SMOOTH_F1'; vor.inputs['Scale'].default_value = 90
    L(nt, tc.outputs['Object'], vor.inputs['Vector'])
    drop = ramp(nt, [(0.0, (1, 1, 1)), (0.35, (0, 0, 0))], vor.outputs['Distance'], 'EASE')
    msk = ramp(nt, [(0.58, (0, 0, 0)), (0.66, (1, 1, 1))], noise(nt, tc.outputs['Object'], 25, 3, 0.5).outputs['Fac'])
    h = math_node(nt, 'MULTIPLY', drop.outputs['Color'], msk.outputs['Color'])
    b = bump(nt, h.outputs[0], 0.35, 0.002)
    gl = N(nt, 'ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.03
    L(nt, b.outputs['Normal'], gl.inputs['Normal'])
    tr = N(nt, 'ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.92, 0.95, 0.95, 1)
    fr = N(nt, 'ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5
    L(nt, b.outputs['Normal'], fr.inputs['Normal'])
    fm = math_node(nt, 'MULTIPLY', fr.outputs[0], None, vb=0.6, clamp=True)
    mx = N(nt, 'ShaderNodeMixShader'); L(nt, fm.outputs[0], mx.inputs['Fac'])
    L(nt, tr.outputs[0], mx.inputs[1]); L(nt, gl.outputs[0], mx.inputs[2])
    L(nt, mx.outputs[0], out.inputs['Surface'])
    return m

def mat_curtain():
    m, nt, out = new_mat("Curtain")
    tc = N(nt, 'ShaderNodeTexCoord')
    mp = N(nt, 'ShaderNodeMapping'); L(nt, tc.outputs['Object'], mp.inputs['Vector'])
    w1 = N(nt, 'ShaderNodeTexWave'); w1.wave_type = 'BANDS'; w1.bands_direction = 'X'; w1.inputs['Scale'].default_value = 900
    w2 = N(nt, 'ShaderNodeTexWave'); w2.wave_type = 'BANDS'; w2.bands_direction = 'Z'; w2.inputs['Scale'].default_value = 900
    L(nt, tc.outputs['Object'], w1.inputs['Vector']); L(nt, tc.outputs['Object'], w2.inputs['Vector'])
    weave = math_node(nt, 'MULTIPLY', w1.outputs['Fac'], w2.outputs['Fac'])
    n1 = noise(nt, tc.outputs['Object'], 30, 6, 0.6)
    c = ramp(nt, [(0.3, (0.78, 0.70, 0.58)), (0.7, (0.86, 0.79, 0.67))], n1.outputs['Fac'])
    b = bump(nt, weave.outputs[0], 0.15, 0.0002)
    p = principled(nt, **{'Roughness': 0.8, 'Sheen Weight': 0.6, 'Sheen Roughness': 0.5})
    L(nt, c.outputs['Color'], p.inputs['Base Color']); L(nt, b.outputs['Normal'], p.inputs['Normal'])
    tr = N(nt, 'ShaderNodeBsdfTranslucent'); L(nt, c.outputs['Color'], tr.inputs['Color'])
    mx = N(nt, 'ShaderNodeMixShader'); mx.inputs['Fac'].default_value = 0.45
    L(nt, p.outputs[0], mx.inputs[1]); L(nt, tr.outputs[0], mx.inputs[2])
    L(nt, mx.outputs[0], out.inputs['Surface'])
    return m

def mat_dark(name, col, rough=0.3):
    m, nt, out = new_mat(name)
    p = principled(nt, **{'Base Color': (*col, 1), 'Roughness': rough, 'Coat Weight': 0.3})
    L(nt, p.outputs[0], out.inputs['Surface'])
    return m

# ---------------------------------------------------------------- SET: sill, wall, window, curtain, sky
SILL_Y0, SILL_Y1 = -0.17, 0.16
WALL_Y = 0.14
WX = 0.36; WZ = 0.62
wood = mat_wood()
sill = box("Sill", -0.62, 0.62, SILL_Y0, SILL_Y1, -0.04, 0.0, bevel=0.006, seg=5)
sill.data.materials.append(wood)
plaster = mat_paint("WallPlaster", (0.50, 0.46, 0.40), 0.05, 0.75, 25)
for nm, a in (("WallL", (-3, -WX, WALL_Y, WALL_Y + 0.05, -1.5, 3)),
              ("WallR", (WX, 3, WALL_Y, WALL_Y + 0.05, -1.5, 3)),
              ("WallT", (-WX, WX, WALL_Y, WALL_Y + 0.05, WZ, 3)),
              ("WallB", (-WX, WX, WALL_Y + 0.02, WALL_Y + 0.05, -1.5, -0.04))):
    o = box(nm, *a, bevel=0.0); o.data.materials.append(plaster)
under = box("SillApron", -0.62, 0.62, WALL_Y - 0.002, WALL_Y, -1.5, -0.04, bevel=0.0)
under.data.materials.append(plaster)
ceil = box("Ceiling", -3, 3, -4, WALL_Y, 1.4, 1.45, bevel=0.0); ceil.data.materials.append(plaster)
frame_mat = mat_paint("FramePaint", (0.72, 0.70, 0.64), 0.06, 0.4, 60)
FY0, FY1 = WALL_Y, WALL_Y + 0.05
parts = [("FrameL", -WX, -WX + 0.035, 0.0, WZ), ("FrameR", WX - 0.035, WX, 0.0, WZ),
         ("FrameT", -WX, WX, WZ - 0.035, WZ), ("FrameB", -WX, WX, 0.0, 0.032),
         ("MullV", -0.011, 0.011, 0.032, WZ - 0.035), ("MullH", -WX + 0.035, WX - 0.035, 0.30, 0.322)]
for nm, x0, x1, z0, z1 in parts:
    o = box(nm, x0, x1, FY0, FY1, z0, z1, bevel=0.003, seg=3); o.data.materials.append(frame_mat)
glassm = mat_glass()
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
glass = mesh_obj("Glass", bm)
glass.scale = (2 * WX, WZ, 1); glass.rotation_euler = (math.pi / 2, 0, 0)
glass.location = (0, WALL_Y + 0.03, WZ / 2)
glass.data.materials.append(glassm)
glass.visible_shadow = True

# curtain (left side), cloth folds
bm = bmesh.new()
nx, nz = 90, 60
cx0, cx1, cz0, cz1 = -0.40, -0.075, 0.012, 0.75
verts = []
for j in range(nz + 1):
    row = []
    for i in range(nx + 1):
        u = i / nx; v = j / nz
        x = cx0 + (cx1 - cx0) * u
        z = cz0 + (cz1 - cz0) * v
        amp = 0.010 + 0.004 * v
        y = WALL_Y - 0.03 - amp * (0.5 + 0.5 * math.sin(u * 2 * math.pi * 6.5 + 0.7 * math.sin(v * 3)))
        y += 0.004 * math.sin(u * 2 * math.pi * 17 + v * 2)
        x += 0.008 * (1 - v) * math.sin(u * math.pi)  # slight gather at the bottom
        row.append(bm.verts.new((x, y, z)))
    verts.append(row)
for j in range(nz):
    for i in range(nx):
        bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
curtain = mesh_obj("Curtain", bm)
sol = curtain.modifiers.new("Sol", 'SOLIDIFY'); sol.thickness = 0.0012
add_subsurf(curtain, 1, 2)
curtain.data.materials.append(mat_curtain())
rod = bpy.data.objects.new("Rod", bpy.data.meshes.new("Rod"))
bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=0.006, radius2=0.006, depth=0.9)
bm.to_mesh(rod.data); bm.free(); link_obj(rod)
for p in rod.data.polygons: p.use_smooth = True
rod.rotation_euler = (0, math.pi / 2, 0); rod.location = (0, WALL_Y - 0.03, 0.76)
rod.data.materials.append(mat_dark("Brass", (0.55, 0.40, 0.18), 0.25))
rod.data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1.0

# sky / outside: emissive backdrop with clouds + rain streaks, animated
sky_m, nt, out = new_mat("Sky")
tc = N(nt, 'ShaderNodeTexCoord')
cl_map = N(nt, 'ShaderNodeMapping'); L(nt, tc.outputs['Generated'], cl_map.inputs['Vector'])
cl_map.inputs['Scale'].default_value = (3.0, 1.0, 2.0)
cl = noise(nt, cl_map.outputs['Vector'], 2.5, 8, 0.6, '4D')
cl.name = "CloudNoise"
clouds = ramp(nt, [(0.35, (0.4, 0.4, 0.4)), (0.75, (1.0, 1.0, 1.0))], cl.outputs['Fac'])
sepg = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc.outputs['Generated'], sepg.inputs['Vector'])
storm = ramp(nt, [(0.0, (0.05, 0.07, 0.10)), (1.0, (0.16, 0.22, 0.32))], sepg.outputs['Z'])
sunny = ramp(nt, [(0.0, (1.0, 0.70, 0.40)), (0.55, (0.95, 0.80, 0.62)), (1.0, (0.55, 0.70, 0.90))], sepg.outputs['Z'])
skymix = N(nt, 'ShaderNodeMix'); skymix.data_type = 'RGBA'; skymix.name = "SkyMix"
L(nt, storm.outputs['Color'], skymix.inputs[6]); L(nt, sunny.outputs['Color'], skymix.inputs[7])
withcl = mixc(nt, 1.0, skymix.outputs[2], clouds.outputs['Color'], 'MULTIPLY')
rain_map = N(nt, 'ShaderNodeMapping'); rain_map.name = "RainMap"
L(nt, tc.outputs['Generated'], rain_map.inputs['Vector'])
rain_map.inputs['Scale'].default_value = (260.0, 1.0, 5.0)
rain_map.inputs['Rotation'].default_value = (0, 0.12, 0)
rn = noise(nt, rain_map.outputs['Vector'], 1.0, 1, 0.5)
rs = ramp(nt, [(0.66, (0, 0, 0)), (0.75, (1, 1, 1))], rn.outputs['Fac'])
rain_amt = N(nt, 'ShaderNodeValue'); rain_amt.name = "RainAmt"; rain_amt.outputs[0].default_value = 1.0
rr = math_node(nt, 'MULTIPLY', rs.outputs['Color'], rain_amt.outputs[0])
withr = mixc(nt, math_node(nt, 'MULTIPLY', rr.outputs[0], None, vb=0.7).outputs[0], withcl.outputs[2], (0.75, 0.82, 0.95))
em = N(nt, 'ShaderNodeEmission'); em.name = "SkyEm"
L(nt, withr.outputs[2], em.inputs['Color'])
L(nt, em.outputs[0], out.inputs['Surface'])
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
sky = mesh_obj("SkyCard", bm)
sky.scale = (8, 5, 1); sky.rotation_euler = (math.pi / 2, 0, 0); sky.location = (0, 2.5, 1.0)
sky.data.materials.append(sky_m)
sky.visible_shadow = False
# soft distant tree silhouette layer between sky and window (gives depth through the glass)
tree_m, nt, out = new_mat("TreeSil")
tc = N(nt, 'ShaderNodeTexCoord')
tn = noise(nt, tc.outputs['Object'], 6, 8, 0.65)
sept = N(nt, 'ShaderNodeSeparateXYZ'); L(nt, tc.outputs['Object'], sept.inputs['Vector'])
hgt = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', sept.outputs['Y'], None, vb=4.0).outputs[0], math_node(nt, 'MULTIPLY', tn.outputs['Fac'], None, vb=0.9).outputs[0])
alpha = ramp(nt, [(0.30, (1, 1, 1)), (0.36, (0, 0, 0))], hgt.outputs[0])
treecol = N(nt, 'ShaderNodeBsdfDiffuse'); treecol.inputs['Color'].default_value = (0.02, 0.03, 0.03, 1)
trp = N(nt, 'ShaderNodeBsdfTransparent')
mx = N(nt, 'ShaderNodeMixShader'); L(nt, alpha.outputs['Color'], mx.inputs['Fac'])
L(nt, trp.outputs[0], mx.inputs[1]); L(nt, treecol.outputs[0], mx.inputs[2])
L(nt, mx.outputs[0], out.inputs['Surface'])
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
trees = mesh_obj("TreeLine", bm)
trees.scale = (6, 2, 1); trees.rotation_euler = (math.pi / 2, 0, 0); trees.location = (0, 1.6, 0.0)
trees.data.materials.append(tree_m); trees.visible_shadow = False

# ---------------------------------------------------------------- POT (lathe)
POT_X0 = -0.15
prof = [(0.0, 0.0), (0.020, 0.0), (0.0335, 0.0), (0.0358, 0.0007), (0.0366, 0.0025), (0.0372, 0.006),
        (0.0400, 0.025), (0.0430, 0.045), (0.0458, 0.063), (0.0464, 0.0655), (0.0500, 0.0662),
        (0.0512, 0.0675), (0.0516, 0.072), (0.0516, 0.081), (0.0511, 0.0832), (0.0497, 0.0842),
        (0.0465, 0.0843), (0.0452, 0.0835), (0.0446, 0.081), (0.0436, 0.072), (0.0428, 0.066)]
SEG = 96
bm = bmesh.new()
rings = []
for (r, z) in prof:
    if r == 0.0:
        rings.append([bm.verts.new((0, 0, z))]); continue
    rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / SEG), r * math.sin(2 * math.pi * k / SEG), z)) for k in range(SEG)])
for a, b in zip(rings[:-1], rings[1:]):
    if len(a) == 1:
        for k in range(SEG): bm.faces.new((a[0], b[k], b[(k + 1) % SEG]))
    else:
        for k in range(SEG): bm.faces.new((a[k], a[(k + 1) % SEG], b[(k + 1) % SEG], b[k]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
pot = mesh_obj("Pot", bm)
add_subsurf(pot, 1, 2)
# tiny hand-made irregularity
tex = bpy.data.textures.new("PotWarp", 'CLOUDS'); tex.noise_scale = 0.03
dm = pot.modifiers.new("Warp", 'DISPLACE'); dm.texture = tex; dm.strength = 0.0006; dm.texture_coords = 'OBJECT'
pot.data.materials.append(mat_terracotta())
pot.location = (POT_X0, 0.0, 0.0)

SOIL_Z = 0.074
bm = bmesh.new()
bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=0.0442)
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
soil = mesh_obj("Soil", bm)
soil.data.polygons.foreach_set("use_smooth", [True] * len(soil.data.polygons))
# remesh-free fine displacement: subdivide via modifier then displace
sd = soil.modifiers.new("Sub", 'SUBSURF'); sd.subdivision_type = 'SIMPLE'; sd.levels = 4; sd.render_levels = 5
st = bpy.data.textures.new("SoilClumps", 'VORONOI'); st.noise_scale = 0.004
dm = soil.modifiers.new("Disp", 'DISPLACE'); dm.texture = st; dm.strength = 0.0018; dm.texture_coords = 'OBJECT'; dm.mid_level = 0.6
st2 = bpy.data.textures.new("SoilLumps", 'CLOUDS'); st2.noise_scale = 0.012
dm2 = soil.modifiers.new("Disp2", 'DISPLACE'); dm2.texture = st2; dm2.strength = 0.002; dm2.texture_coords = 'OBJECT'
soil.data.materials.append(mat_soil())
soil.parent = pot; soil.location = (0, 0, SOIL_Z)

# ---------------------------------------------------------------- CHARACTER
BODY_C = 0.104
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
for v in bm.verts:
    x, y, z = v.co
    w = 1 + 0.10 * (-z) - 0.04 * z * z
    v.co = Vector((x * 0.0335 * w, y * 0.0305 * w, z * 0.044 + BODY_C))
body = mesh_obj("SproutBody", bm)
add_subsurf(body, 1, 2)
xs = [v.co.x for v in body.data.vertices]; ys = [v.co.y for v in body.data.vertices]; zs = [v.co.z for v in body.data.vertices]
bbox = ((min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs)))
body.data.materials.append(mat_skin("SproutSkin", bbox))

def surf_y(x, z):
    """front surface y of the undeformed body at (x,z)"""
    zs_ = (z - BODY_C) / 0.044
    w = 1 + 0.10 * (-zs_) - 0.04 * zs_ * zs_
    rad = math.sqrt(max(0, 1 - zs_ * zs_))
    rx = 0.0335 * w * rad; ry = 0.0305 * w * rad
    return -ry * math.sqrt(max(0, 1 - (x / rx) ** 2))

# armature (3-bone spine)
arm_d = bpy.data.armatures.new("SproutRig")
arm = link_obj(bpy.data.objects.new("SproutRig", arm_d))
arm.parent = pot
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
BJ = [0.070, 0.086, 0.100, 0.150]
prev = None
for nm, z0, z1 in (("low", BJ[0], BJ[1]), ("mid", BJ[1], BJ[2]), ("head", BJ[2], BJ[3])):
    eb = arm_d.edit_bones.new(nm); eb.head = (0, 0, z0); eb.tail = (0, 0, z1); eb.roll = 0
    if prev: eb.parent = prev; eb.use_connect = True
    prev = eb
bpy.ops.object.mode_set(mode='OBJECT')
body.parent = arm
am = body.modifiers.new("Arm", 'ARMATURE'); am.object = arm
body.modifiers.move(1, 0)  # armature before subsurf
vg = {n: body.vertex_groups.new(name=n) for n in ("low", "mid", "head")}
for v in body.data.vertices:
    z = v.co.z
    wh = ss(0.091, 0.105, z)
    wl = 1 - ss(0.076, 0.090, z)
    wm = max(0.0, 1 - wh - wl)
    for n, w in (("low", wl), ("mid", wm), ("head", wh)):
        if w > 1e-4: vg[n].add([v.index], w, 'REPLACE')

bpy.context.view_layer.update()

def _bone_parent(o, bone="head"):
    mw = o.matrix_world.copy()
    o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = bone
    bpy.context.view_layer.update()
    o.matrix_world = mw
headspace = link_obj(bpy.data.objects.new("HeadSpace", None))
headspace.location = (POT_X0, 0, 0)
bpy.context.view_layer.update()
_bone_parent(headspace, "head")
bpy.context.view_layer.update()
def bone_parent(o, bone="head"):
    # world-aligned local frame that rides on the head bone
    o.parent = headspace
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = o.location - Vector((POT_X0, 0, 0))

# eyes
EYE_R = 0.0102; EYE_Z = 0.1225; EYE_X = 0.0122
eye_m = mat_eye()
eyes = []; lids = []
skin_simple = mat_simple_skin("LidSkin", (0.24, 0.48, 0.09), 0.4, 0.42)
for side in (1, -1):
    x = side * EYE_X
    yS = surf_y(x, EYE_Z)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=EYE_R)
    # rotate the UV-sphere poles to the sides so no pole faces the camera
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'))
    e = mesh_obj("Eye_%s" % ("L" if side > 0 else "R"), bm)
    add_subsurf(e, 1, 1)
    e.data.materials.append(eye_m)
    e.location = (POT_X0 + x, yS + EYE_R * 0.40, EYE_Z)
    e.rotation_euler = (0, 0, -side * 0.10)
    eyes.append(e)
    # eyelid shell (upper hemisphere)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=EYE_R * 1.10)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-6], context='VERTS')
    lid = mesh_obj("Lid_%s" % ("L" if side > 0 else "R"), bm)
    s = lid.modifiers.new("Sol", 'SOLIDIFY'); s.thickness = 0.0009; s.offset = 1.0
    add_subsurf(lid, 1, 2)
    lid.data.materials.append(skin_simple)
    lid.location = e.location.copy(); lid.rotation_euler = (math.radians(-60), 0, -side * 0.10)
    lids.append(lid)
for o in eyes + lids:
    o.location.x  # noqa
    bone_parent(o, "head")

# brows
brow_m = mat_simple_skin("Brow", (0.07, 0.17, 0.03), 0.2, 0.5)
brows = []
for side in (1, -1):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.0056, v.co.y * 0.0016, v.co.z * 0.0014))
    br = mesh_obj("Brow_%s" % ("L" if side > 0 else "R"), bm)
    add_subsurf(br, 1, 1)
    br.data.materials.append(brow_m)
    bz = 0.1392; bx = side * 0.0130
    br.location = (POT_X0 + bx, surf_y(bx, bz) - 0.0006, bz)
    br.rotation_euler = (0, 0, -side * 0.35)
    brows.append(br)
    bone_parent(br, "head")

# mouth (tube with smile / frown / open shape keys)
mouth_m = mat_dark("MouthDark", (0.08, 0.025, 0.02), 0.4)
MZ = 0.1075
def mouth_points(k, n=24, half=0.0045):
    pts = []
    for i in range(n + 1):
        x = -half + 2 * half * i / n
        z = MZ + k * (x * x - half * half / 3)
        pts.append(Vector((x, surf_y(x, z) - 0.0002, z)))
    return pts
def tube_from(pts, r=0.00062, seg=12):
    bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        a = Vector((0, -1, 0)).cross(t).normalized(); b2 = t.cross(a).normalized()
        taper = 0.55 + 0.45 * math.sin(math.pi * i / (len(pts) - 1))
        rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * k / seg) + b2 * math.sin(2 * math.pi * k / seg)) * r * taper) for k in range(seg)])
    for ra, rb in zip(rings[:-1], rings[1:]):
        for k in range(seg): bm.faces.new((ra[k], ra[(k + 1) % seg], rb[(k + 1) % seg], rb[k]))
    c0 = bm.verts.new(pts[0] - (pts[1] - pts[0]).normalized() * r * 0.3)
    c1 = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * r * 0.3)
    for k in range(seg):
        bm.faces.new((rings[0][(k + 1) % seg], rings[0][k], c0))
        bm.faces.new((rings[-1][k], rings[-1][(k + 1) % seg], c1))
    return bm
mouth = mesh_obj("Mouth", tube_from(mouth_points(0.0)))
mouth.data.materials.append(mouth_m)
add_subsurf(mouth, 1, 2)
mouth.shape_key_add(name="Basis")
for nm, k in (("smile", 70.0), ("frown", -55.0)):
    tmp = tube_from(mouth_points(k)); me = bpy.data.meshes.new("tmp"); tmp.to_mesh(me); tmp.free()
    sk = mouth.shape_key_add(name=nm)
    for i, v in enumerate(me.vertices): sk.data[i].co = v.co
    bpy.data.meshes.remove(me)
mouth.location.x = POT_X0
bone_parent(mouth, "head")

# stem + leaves + flower
leaf_m = mat_leaf()
STEM_TOP = 0.1585
bm = tube_from([Vector((0.0006 * math.sin(i / 8 * 2), 0.0, 0.140 + (STEM_TOP - 0.140) * i / 8)) for i in range(9)], r=0.0021, seg=16)
stem = mesh_obj("Stem", bm); add_subsurf(stem, 1, 2)
stem.data.materials.append(skin_simple)
stem.location.x = POT_X0
bone_parent(stem, "head")
leafroot = link_obj(bpy.data.objects.new("LeafRoot", None))
leafroot.location = (POT_X0, 0, STEM_TOP - 0.001)
bone_parent(leafroot, "head")
leafroot.rotation_mode = 'XYZ'

def make_leaf(name, L_=0.036, W_=0.0125):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    nu, nv = 28, 10
    grid = []
    for i in range(nu + 1):
        u = i / nu; row = []
        w = W_ * (math.sin(math.pi * min(1, u * 1.04)) ** 0.75) * (1 - 0.25 * u) + 0.0006 * (1 - u)
        for j in range(nv + 1):
            v = -1 + 2 * j / nv
            x = u * L_
            y = v * w
            z = 0.25 * abs(v) ** 2 * w + 0.004 * math.sin(math.pi * u) - 0.010 * u * u
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for i in range(nu):
        for j in range(nv):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            for lp in f.loops:
                # find index
                pass
    bm.verts.ensure_lookup_table()
    idx = {}
    for i in range(nu + 1):
        for j in range(nv + 1): idx[grid[i][j]] = (i / nu, j / nv)
    for f in bm.faces:
        for lp in f.loops: lp[uvl].uv = idx[lp.vert]
    o = mesh_obj(name, bm)
    s = o.modifiers.new("Sol", 'SOLIDIFY'); s.thickness = 0.0005; s.offset = 0
    add_subsurf(o, 1, 2)
    o.data.materials.append(leaf_m)
    return o
leaves = []
for side in (1, -1):
    lf = make_leaf("Leaf_%s" % ("R" if side > 0 else "L"))
    lf.parent = leafroot
    lf.location = (0, 0, 0); lf.rotation_mode = 'XYZ'
    lf.rotation_euler = (0, math.radians(-35), 0 if side > 0 else math.pi)
    leaves.append(lf)

# flower: centre + 6 petals, pivot at stem top
flower = link_obj(bpy.data.objects.new("Flower", None))
flower.parent = leafroot; flower.location = (0, 0, 0.0005)
FLOWER_S = 2.3
petal_m = mat_petal()
cent_m = mat_simple_skin("FlowerCentre", (0.95, 0.62, 0.10), 0.3, 0.6)
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=0.0032)
for v in bm.verts: v.co.z *= 0.7
fc = mesh_obj("FlowerCentre", bm); add_subsurf(fc, 1, 1); fc.data.materials.append(cent_m)
fc.parent = flower; fc.location = (0, 0, 0.0042)
petals = []
for k in range(6):
    piv = link_obj(bpy.data.objects.new("PetalPivot%d" % k, None))
    piv.parent = flower; piv.location = (0, 0, 0.003); piv.rotation_mode = 'XYZ'
    piv.rotation_euler = (0, 0, 2 * math.pi * k / 6 + 0.3)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        px = (x + 1) * 0.5 * 0.0085
        w = 0.0042 * math.sin(math.pi * min(1, (x + 1) * 0.5 * 1.02 + 0.02)) ** 0.6
        v.co = Vector((px, y * w, z * 0.0007 + 60 * px * px * 0.3 + 25 * (y * w) ** 2))
    pt = mesh_obj("Petal%d" % k, bm); add_subsurf(pt, 1, 1); pt.data.materials.append(petal_m)
    tilt = link_obj(bpy.data.objects.new("PetalTilt%d" % k, None)); tilt.parent = piv; tilt.rotation_mode = 'XYZ'
    pt.parent = tilt
    petals.append(tilt)
# bud stalk from stem top to flower base, hidden when flower scale 0
flower.scale = (0, 0, 0)

# focus target in front of the eyes
focus = link_obj(bpy.data.objects.new("FocusTarget", None))
focus.location = (POT_X0, -0.027, EYE_Z)
bone_parent(focus, "head")

# ---------------------------------------------------------------- LIGHTS
def area(name, loc, rot, size, col, energy, shape='RECTANGLE', sy=None):
    ld = bpy.data.lights.new(name, 'AREA'); ld.shape = shape; ld.size = size
    if sy: ld.size_y = sy
    ld.color = col; ld.energy = energy
    o = link_obj(bpy.data.objects.new(name, ld)); o.location = loc; o.rotation_euler = rot
    o.visible_camera = False; o.visible_glossy = True
    return o
# window skylight (cool, storm key from behind)
win = area("WindowSky", (0, 0.45, 0.45), (math.radians(-110), 0, 0), 0.7, (0.55, 0.70, 1.0), 6.0, 'RECTANGLE', 0.6)
light_l = area("Lightning", (0.3, 0.9, 1.4), (math.radians(-135), 0, math.radians(12)), 0.5, (0.80, 0.86, 1.0), 0.0)
fill = area("RoomFill", (-0.5, -0.9, 0.45), (math.radians(65), 0, math.radians(-30)), 0.9, (0.6, 0.7, 1.0), 2.0)
key = area("FrontKey", (0.45, -0.55, 0.40), (math.radians(60), 0, math.radians(40)), 0.35, (0.7, 0.8, 1.0), 1.0)
sun_d = bpy.data.lights.new("Sun", 'SUN'); sun_d.angle = math.radians(1.6); sun_d.color = (1.0, 0.72, 0.42); sun_d.energy = 0.0
sun = link_obj(bpy.data.objects.new("Sun", sun_d))
SUN_DIR = Vector((0.22, -1.0, -0.78)).normalized()
sun.rotation_euler = SUN_DIR.to_track_quat('-Z', 'Y').to_euler()

# world
world = bpy.data.worlds.new("World"); scn.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.012, 0.014, 0.02, 1); bg.inputs['Strength'].default_value = 1.0

# volume (room haze)
vol = box("RoomHaze", -1.0, 1.0, -1.6, WALL_Y - 0.001, -0.04, 1.39, bevel=0.0)
vm, nt, out = new_mat("Haze")
pv = nt.nodes.new('ShaderNodeVolumePrincipled'); pv.name = "HazeVol"
pv.inputs['Density'].default_value = 0.15; pv.inputs['Anisotropy'].default_value = 0.6
pv.inputs['Color'].default_value = (1, 1, 1, 1)
L(nt, pv.outputs[0], out.inputs['Volume'])
vol.data.materials.append(vm)
vol.visible_shadow = False

# ---------------------------------------------------------------- ANIMATION
def key_val(owner, path, f, idx=-1):
    owner.keyframe_insert(data_path=path, frame=f, index=idx)

# master tracks (frame -> value)
lean_f = pchip([(1, 0.10), (120, 0.10), (127, 0.10), (130, -0.06), (140, 0.12), (175, 0.08), (210, 0.06),
                (226, 0.0), (250, 0.06), (265, 0.05), (272, -0.14), (290, 0.74), (300, 0.78), (306, 0.75),
                (314, -0.10), (321, 0.06), (326, 0.04), (334, -0.22), (338, 0.18), (344, 0.05), (352, 0.20),
                (356, 0.02), (360, -0.18), (363, 0.18), (368, 0.04), (372, 0.22), (378, -0.05), (384, 0.02),
                (392, 0.0), (412, -0.30), (440, -0.28), (448, -0.20), (466, -0.24), (480, -0.24)])
lean_s = pchip([(1, 0.0), (127, 0.0), (130, 0.05), (140, -0.02), (175, 0.0), (300, 0.0), (306, 0.0),
                (445, 0.0), (449, 0.13), (453, -0.13), (457, 0.11), (461, -0.08), (465, 0.03), (470, 0.0)])
stretch = pchip([(1, 0.92), (126, 0.92), (129, 0.76), (134, 0.86), (150, 0.90), (180, 0.93), (214, 0.95),
                 (220, 1.04), (230, 1.0), (265, 1.0), (272, 0.90), (288, 1.27), (300, 1.30), (305, 1.27),
                 (313, 0.86), (320, 0.93), (326, 0.95), (334, 0.80), (338, 1.16), (344, 1.02), (350, 1.04),
                 (353, 0.82), (357, 0.95), (360, 0.80), (363, 1.17), (368, 1.02), (371, 1.03), (374, 0.80),
                 (379, 1.07), (384, 0.98), (388, 1.0), (405, 1.05), (418, 1.02), (440, 1.03), (480, 1.02)])
yaw = pchip([(1, 0.12), (180, 0.10), (222, 0.10), (228, 0.02), (250, 0.75), (262, 0.70), (330, 0.70),
             (384, 0.70), (392, 0.62), (420, 0.30), (480, 0.28)])
lid = pchip([(1, 0.32), (55, 0.32), (59, 0.5), (66, 0.30), (90, 0.32), (93, 1.0), (96, 0.32), (126, 0.32),
             (129, 1.0), (145, 1.0), (152, 0.55), (165, 0.40), (200, 0.35), (212, 0.35), (214, 1.0), (217, 0.05),
             (222, -0.05), (250, 0.05), (272, 0.12), (290, 0.22), (305, 0.22), (313, 0.6), (320, 0.55),
             (324, 1.0), (327, 0.30), (334, 0.40), (372, 0.40), (380, 0.12), (390, 0.05), (395, 0.05),
             (398, 1.0), (401, 0.12), (408, 0.40), (420, 0.74), (480, 0.74)])
brow_worry = pchip([(1, 1.0), (126, 1.0), (130, 1.3), (160, 1.0), (205, 0.8), (216, 0.0), (222, -0.2),
                    (260, 0.0), (300, 0.4), (316, 1.0), (322, 0.6), (327, -0.9), (372, -0.8), (382, 0.0),
                    (400, 0.2), (420, 0.35), (480, 0.35)])
brow_up = pchip([(1, 0.0), (210, 0.0), (220, 1.0), (240, 0.6), (265, 0.3), (300, 0.5), (316, -0.3),
                 (327, -0.6), (372, -0.6), (382, 0.6), (395, 0.4), (420, 0.3), (480, 0.3)])
smile = pchip([(1, -0.5), (126, -0.5), (130, -0.9), (170, -0.6), (205, -0.4), (225, 0.0), (250, 0.2),
               (290, -0.3), (305, -0.3), (314, -0.8), (324, -0.5), (327, -0.2), (372, -0.2), (382, 0.2),
               (395, 0.3), (418, 1.0), (480, 1.0)])
look_yaw = pchip([(1, 0.0), (40, 0.0), (52, -0.25), (70, -0.30), (90, 0.0), (126, 0.0), (150, 0.1),
                  (170, 0.35), (200, 0.4), (216, 0.6), (230, 0.55), (250, 0.15), (300, 0.12), (314, 0.0),
                  (320, -0.1), (327, 0.12), (380, 0.12), (392, -0.10), (480, -0.10)])
look_pitch = pchip([(1, 0.10), (40, 0.10), (55, 0.35), (75, 0.30), (95, 0.05), (126, 0.05), (165, 0.25),
                    (200, 0.25), (220, 0.15), (250, 0.0), (300, 0.05), (314, -0.25), (324, -0.30), (327, 0.0),
                    (380, 0.0), (392, -0.35), (402, -0.30), (412, 0.20), (480, 0.2)])
leaf_droop = pchip([(1, 0.85), (126, 0.85), (132, 1.0), (180, 0.85), (210, 0.7), (222, 0.0), (250, -0.05),
                    (272, 0.0), (292, -0.35), (305, -0.35), (316, 0.75), (326, 0.5), (330, 0.1), (380, 0.0),
                    (392, 0.0), (420, -0.45), (480, -0.45)])
shiver = pchip([(1, 1.0), (150, 1.0), (175, 0.6), (205, 0.25), (222, 0.0), (480, 0.0)])

# hops (pot root motion)
HOPS = [(338, 352, POT_X0, -0.035, 0.032), (363, 374, -0.035, 0.085, 0.030)]
def pot_xyz(f):
    x = POT_X0; z = 0.0; tilt = 0.0
    if f >= HOPS[0][0]: x = HOPS[0][3]
    if f >= HOPS[1][0]: x = HOPS[1][3]
    for (t0, t1, x0, x1, h) in HOPS:
        if t0 <= f <= t1:
            s = (f - t0) / (t1 - t0)
            x = x0 + (x1 - x0) * s
            z = 4 * h * s * (1 - s)
            tilt = math.radians(7) * math.sin(math.pi * s) * (1 - 0.6 * s)
    return x, z, tilt
def pot_zacc(f):
    e = 0.25
    return (pot_xyz(f + e)[1] - 2 * pot_xyz(f)[1] + pot_xyz(f - e)[1]) / (e * e)

# spring for leaf follow-through driven by body motion
def spring_series(drive, k=0.10, c=0.22):
    out = {}; x = 0.0; v = 0.0
    for fi in range(1, FEND + 1):
        for sub in range(8):
            ff = fi - 1 + sub / 8.0
            a = -k * x - c * v + drive(ff)
            v += a / 8.0 * 8.0 / 8.0
            x += v / 8.0
        out[fi] = x
    return out
def body_acc(f, fn):
    e = 0.5
    return (fn(f + e) - 2 * fn(f) + fn(f - e)) / (e * e)
leaf_fx = spring_series(lambda f: -2.2 * body_acc(f, lean_f), k=0.12, c=0.25)
leaf_fy = spring_series(lambda f: -2.0 * body_acc(f, lean_s), k=0.12, c=0.25)
leaf_fz = spring_series(lambda f: -0.012 * pot_zacc(f) * 60 - 1.5 * body_acc(f, stretch), k=0.12, c=0.28)

# lightning flashes (energy multiplier)
def lightning(f):
    v = 0.0
    for (t, a) in ((58, 0.35), (61, 0.55), (64, 0.25), (126.5, 1.0), (128.5, 0.6), (131, 0.9), (134, 0.3)):
        v += a * math.exp(-((f - t) / 0.9) ** 2)
    return v
sunamt = pchip([(1, 0.0), (190, 0.0), (205, 0.15), (232, 0.85), (260, 1.0), (480, 1.0)])
skyamt = pchip([(1, 0.0), (180, 0.0), (240, 1.0), (480, 1.0)])
rainamt = pchip([(1, 1.0), (175, 1.0), (215, 0.0), (480, 0.0)])

pb = arm.pose.bones
for b in pb: b.rotation_mode = 'XYZ'
arm.rotation_mode = 'XYZ'
sky_nodes = sky_m.node_tree.nodes
for f in range(1, FEND + 1):
    # --- pot
    x, z, tilt = pot_xyz(f)
    pot.location = (x, 0.0, z); pot.rotation_euler = (0, tilt, 0)
    key_val(pot, "location", f); key_val(pot, "rotation_euler", f)
    # --- body
    shv = shiver(f) * (0.020 * math.sin(f * 2 * math.pi * 8.5 / FPS) + 0.008 * math.sin(f * 2 * math.pi * 13.1 / FPS + 1))
    breathe = 0.012 * math.sin(f * 2 * math.pi / (FPS * 2.6))
    sF = stretch(f) + breathe
    tremble = 0.0
    if 292 <= f <= 307: tremble = 0.010 * math.sin(f * 2.4) * math.sin(math.pi * (f - 292) / 15)
    lf = lean_f(f); ls = lean_s(f)
    for nm, frac in (("low", 0.30), ("mid", 0.40), ("head", 0.30)):
        b = pb[nm]
        yw = yaw(f)
        wx = ss(258, 266, f) * (1 - ss(382, 390, f))   # reach/hop: lean along world +x (toward the light)
        lx = (lf * frac + tremble) * ((1 - wx) + wx * math.sin(yw))
        lz = -(lf * frac + tremble) * wx * math.cos(yw)
        b.rotation_euler = (lx, 0.0, lz + (ls + shv) * frac)
        sq = sF ** (1 / 3)   # spread stretch across 3 bones (compound through chain)
        b.scale = (1 / math.sqrt(sq), sq, 1 / math.sqrt(sq))
        key_val(b, "rotation_euler", f); key_val(b, "scale", f)
    # head-only counter tilt so the face reads (looks up toward sun in finale)
    arm.rotation_euler = (0, 0, yaw(f)); key_val(arm, "rotation_euler", f)
    # --- eyes / lids / brows / mouth
    for i, (e, lid_o) in enumerate(zip(eyes, lids)):
        side = 1 if i == 0 else -1
        e.rotation_euler = (-look_pitch(f), 0.0, -side * 0.10 + look_yaw(f))
        key_val(e, "rotation_euler", f)
        c = lid(f)
        lid_o.rotation_euler = (math.radians(-95 + 170 * c) - 0.4 * look_pitch(f) * (1 - c), 0.0, -side * 0.10 + 0.4 * look_yaw(f))
        key_val(lid_o, "rotation_euler", f)
    for i, br in enumerate(brows):
        side = 1 if i == 0 else -1
        w = brow_worry(f); u = brow_up(f)
        br.rotation_euler = (0, 0, -side * 0.35 * w * 1.0 + -side * 0.0)
        key_val(br, "rotation_euler", f)
        br.delta_location = (0, -0.0004 * max(0, u), 0.0016 * u + 0.0006 * max(0, w))
        key_val(br, "delta_location", f)
    sm = smile(f)
    kb = mouth.data.shape_keys.key_blocks
    kb["smile"].value = max(0.0, sm); kb["frown"].value = max(0.0, -sm)
    kb["smile"].keyframe_insert("value", frame=f); kb["frown"].keyframe_insert("value", frame=f)
    # --- leaves
    d = leaf_droop(f)
    for i, lfo in enumerate(leaves):
        side = 1 if i == 0 else -1
        el = math.radians(35) - d * math.radians(65)
        flop = leaf_fz[f] * side * 0.0
        lfo.rotation_euler = (side * leaf_fy[f] * 0.0, -el + leaf_fz[f] * 0.8, 0 if side > 0 else math.pi)
        key_val(lfo, "rotation_euler", f)
    leafroot.rotation_euler = (max(-0.6, min(0.6, leaf_fx[f])), max(-0.6, min(0.6, leaf_fy[f])) * -1, 0)
    key_val(leafroot, "rotation_euler", f)
    # --- flower bloom
    g = pchip([(1, 0.0), (404, 0.0), (416, 1.12), (422, 0.96), (428, 1.0), (480, 1.0)])(f)
    flower.scale = (max(g * FLOWER_S, 0.0001),) * 3; key_val(flower, "scale", f)
    op = pchip([(1, 0.0), (414, 0.0), (436, 1.08), (444, 0.98), (452, 1.0), (480, 1.0)])(f)
    for k, t in enumerate(petals):
        t.rotation_euler = (0, math.radians(-80 + 72 * op + 3 * math.sin(k * 1.7)), 0)
        key_val(t, "rotation_euler", f)
    # --- lights / sky
    lt = lightning(f)
    light_l.data.energy = 900.0 * lt; light_l.data.keyframe_insert("energy", frame=f)
    sa = sunamt(f)
    sun.data.energy = 12.0 * sa; sun.data.keyframe_insert("energy", frame=f)
    win.data.energy = 7.0 * (1 - 0.6 * sa) + 60 * lt
    win.data.color = tuple(a * (1 - sa) + b * sa for a, b in zip((0.55, 0.70, 1.0), (1.0, 0.82, 0.62)))
    win.data.keyframe_insert("energy", frame=f); win.data.keyframe_insert("color", frame=f)
    fill.data.energy = 1.4 + 1.6 * sa
    fill.data.color = tuple(a * (1 - sa) + b * sa for a, b in zip((0.55, 0.66, 1.0), (1.0, 0.80, 0.62)))
    fill.data.keyframe_insert("energy", frame=f); fill.data.keyframe_insert("color", frame=f)
    key.data.energy = 0.9 + 2.2 * sa
    key.data.color = tuple(a * (1 - sa) + b * sa for a, b in zip((0.65, 0.78, 1.0), (1.0, 0.78, 0.55)))
    key.data.keyframe_insert("energy", frame=f); key.data.keyframe_insert("color", frame=f)
    sk = skyamt(f)
    smx = sky_nodes["SkyMix"].inputs['Factor']; smx.default_value = sk; smx.keyframe_insert("default_value", frame=f)
    se = sky_nodes["SkyEm"].inputs['Strength']; se.default_value = 1.2 + 2.6 * sk + 25 * lt; se.keyframe_insert("default_value", frame=f)
    ra = sky_nodes["RainAmt"].outputs[0]; ra.default_value = rainamt(f); ra.keyframe_insert("default_value", frame=f)
    rl = sky_nodes["RainMap"].inputs['Location']; rl.default_value = (0.0, 0.0, 0.55 * f); rl.keyframe_insert("default_value", frame=f)
    cw = sky_nodes["CloudNoise"].inputs['W']; cw.default_value = f * 0.004; cw.keyframe_insert("default_value", frame=f)
    hz = vm.node_tree.nodes["HazeVol"].inputs['Density']; hz.default_value = 0.09 + 0.06 * sa; hz.keyframe_insert("default_value", frame=f)

# ---------------------------------------------------------------- CAMERAS (5 shots, cut with markers)
def cam(name, lens, fstop):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36
    cd.dof.use_dof = True; cd.dof.focus_object = focus; cd.dof.aperture_fstop = fstop
    cd.dof.aperture_blades = 7; cd.dof.aperture_rotation = 0.3
    cd.clip_start = 0.01; cd.clip_end = 50
    return link_obj(bpy.data.objects.new(name, cd))
def aim(o, loc, tgt, roll=0.0):
    o.location = loc
    d = Vector(tgt) - Vector(loc)
    q = d.to_track_quat('-Z', 'Y')
    o.rotation_euler = q.to_euler()
    o.rotation_euler.rotate_axis('Z', roll) if roll else None

def pot_center(f):
    x, z, _ = pot_xyz(f)
    return Vector((x, 0.0, z + 0.11))
SHOTS = [
    # name, start, end, lens, fstop, loc_fn(t), tgt_fn(t)
    ("Cam1_Wide", 1, 96, 30, 4.0,
     lambda f, t: Vector((-0.10 + 0.03 * t, -0.80 + 0.12 * t, 0.26 - 0.03 * t)),
     lambda f, t: Vector((-0.05, 0.05, 0.17 - 0.02 * t))),
    ("Cam2_Close", 97, 184, 70, 7.0,
     lambda f, t: Vector((POT_X0 + 0.05 - 0.015 * t, -0.40 + 0.05 * t, 0.118)),
     lambda f, t: Vector((POT_X0 - 0.004, 0.0, 0.118))),
    ("Cam3_Reveal", 185, 262, 32, 5.6,
     lambda f, t: Vector((-0.38 + 0.04 * t, -0.30 + 0.03 * t, 0.075 + 0.02 * t)),
     lambda f, t: Vector((0.02 - 0.03 * t, 0.05, 0.16 - 0.02 * t))),
    ("Cam4_Hop", 263, 384, 40, 5.6,
     lambda f, t: Vector((-0.04 + 0.06 * ss(0.55, 1.0, t), -0.50, 0.12)),
     lambda f, t: Vector((-0.04 + 0.08 * ss(0.55, 1.0, t), 0.0, 0.10))),
    ("Cam5_Bloom", 385, 480, 80, 7.0,
     lambda f, t: Vector((0.085 + 0.09 - 0.025 * t, -0.46 + 0.06 * t, 0.125 + 0.008 * t)),
     lambda f, t: Vector((0.085 - 0.004, 0.0, 0.142 + 0.004 * t))),
]
cams = []
for (nm, s, e, lens, fs, lf_, tf_) in SHOTS:
    c = cam(nm, lens, fs); cams.append(c)
    c.rotation_mode = 'XYZ'
    for f in range(max(1, s - 2), min(FEND, e + 2) + 1):
        t = ss(0, 1, (f - s) / max(1, (e - s)))
        t = (f - s) / max(1, (e - s)); t = max(0, min(1, t))
        t = t * t * (3 - 2 * t) * 0.6 + t * 0.4
        aim(c, lf_(f, t), tf_(f, t))
        key_val(c, "location", f); key_val(c, "rotation_euler", f)
    mk = scn.timeline_markers.new(nm, frame=s); mk.camera = c
scn.camera = cams[0]

# ---------------------------------------------------------------- RENDER SETTINGS
scn.render.engine = 'CYCLES'
cy = scn.cycles
cy.device = 'GPU'
cy.samples = 40
cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02
cy.use_denoising = True
try:
    cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 3; cy.transmission_bounces = 8
cy.volume_bounces = 1; cy.transparent_max_bounces = 16
cy.sample_clamp_indirect = 4.0; cy.sample_clamp_direct = 0.0
cy.blur_glossy = 1.0
cy.volume_step_rate = 4.0; cy.volume_max_steps = 256
cy.caustics_reflective = False; cy.caustics_refractive = False
scn.render.use_motion_blur = True; scn.render.motion_blur_shutter = 0.5
scn.render.resolution_x = 1920; scn.render.resolution_y = 1080; scn.render.resolution_percentage = 100
scn.render.film_transparent = False
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_depth = '16'
scn.view_settings.view_transform = 'AgX'
try:
    scn.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
scn.view_settings.exposure = 0.0
scn.render.use_persistent_data = True

# GPU setup
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices: d.use = True
except Exception as ex:
    print("GPU setup issue", ex)

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT)
