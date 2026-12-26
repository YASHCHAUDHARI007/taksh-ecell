"""TAKSH: one person, a colossal gate, and beyond it a city that grows like a chart towards the sun.

blender -b --factory-startup -P hall.py -- --out DIR [--frames 1-120] [--size 1600x900] [--samples 96]
Frames 1..120 are the scroll flight. --view NAME renders one of the still cameras instead.
"""
import argparse, math, os, random, sys
import bpy
from mathutils import Matrix, Vector, noise

ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--frames', default='1')
ap.add_argument('--size', default='1600x900')
ap.add_argument('--samples', type=int, default=96)
ap.add_argument('--view', default='')
args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
W, H = map(int, args.size.split('x'))
PORTRAIT = H > W
LAST = 120
HERE = os.path.dirname(os.path.abspath(__file__))
random.seed(4)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
pi, tau = math.pi, math.tau

# ---------------------------------------------------------------- materials
class Nodes:
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.t = self.mat.node_tree
        self.t.nodes.clear()
        self.out = self.add('OutputMaterial')
    def add(self, kind, **kw):
        n = self.t.nodes.new('ShaderNode' + kind)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def link(self, a, b): self.t.links.new(a, b)
    def set(self, node, **kw):
        for k, v in kw.items():
            s = node.inputs[k.replace('_', ' ')]
            if hasattr(v, 'is_output'): self.link(v, s)
            else: s.default_value = v
        return node
    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.add('Math', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if hasattr(v, 'is_output'): self.link(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n.outputs[0]
    def noise(self, vec, scale, detail=6, rough=0.55):
        n = self.set(self.add('TexNoise'), Scale=scale, Detail=detail, Roughness=rough)
        self.link(vec, n.inputs['Vector'])
        return n.outputs[0]
    def ramp(self, fac, stops):
        n = self.add('ValToRGB')
        self.link(fac, n.inputs[0])
        els = n.color_ramp.elements
        while len(els) < len(stops): els.new(0.5)
        for e, (p, c) in zip(els, stops): e.position, e.color = p, (*c, 1)
        return n.outputs[0]

MARIGOLD, GOLD, ICE = (1.0, 0.43, 0.09), (0.93, 0.50, 0.28), (0.55, 0.72, 1.0)

def stone(name, evolves=False, tint=1.0, paint=None):
    """Sandstone, or painted plaster if `paint` is given. With `evolves`, it becomes navy metal further down the hall."""
    n = Nodes(name)
    geo = n.add('NewGeometry')
    pos = geo.outputs['Position']
    big, mid, fine = n.noise(pos, 0.55, 5), n.noise(pos, 3.2, 8, 0.62), n.noise(pos, 38, 4, 0.7)
    sep = n.add('SeparateXYZ'); n.link(pos, sep.inputs[0])
    comb = n.add('CombineXYZ')
    n.link(n.math('MULTIPLY', sep.outputs['X'], 0.12), comb.inputs[0])
    n.link(n.math('MULTIPLY', sep.outputs['Y'], 0.12), comb.inputs[1])
    n.link(n.math('MULTIPLY', sep.outputs['Z'], 2.6), comb.inputs[2])
    strata = n.noise(comb.outputs[0], 1.3, 5, 0.6)
    tone = n.math('ADD', n.math('MULTIPLY', big, 0.4), n.math('ADD', n.math('MULTIPLY', mid, 0.3), n.math('MULTIPLY', strata, 0.3)))
    col = n.ramp(tone, [(0.30, (0.085*tint, 0.045*tint, 0.032*tint)), (0.44, (0.25*tint, 0.125*tint, 0.075*tint)),
                        (0.56, (0.44*tint, 0.25*tint, 0.15*tint)), (0.72, (0.62*tint, 0.42*tint, 0.27*tint))])
    if paint: col = n.ramp(tone, [(0.30, tuple(c*0.62 for c in paint)), (0.48, paint), (0.72, tuple(min(1, c*1.12+0.02) for c in paint))])
    ao = n.set(n.add('AmbientOcclusion', samples=6), Distance=0.35)
    grime = n.set(n.add('Mix', data_type='RGBA', blend_type='MULTIPLY'), Factor=0.6 if paint else 0.85)
    n.link(col, grime.inputs[6])
    n.link(n.ramp(ao.outputs['AO'], [(0.25, (0.16, 0.11, 0.10)), (0.85, (1, 1, 1))]), grime.inputs[7])
    height = n.math('ADD', n.math('MULTIPLY', mid, 0.7), n.math('ADD', n.math('MULTIPLY', fine, 0.16), n.math('MULTIPLY', strata, 0.45)))
    bump = n.set(n.add('Bump'), Strength=0.2 if paint else 0.55, Distance=0.06); n.link(height, bump.inputs['Height'])
    # Damp, darker and shinier near the waterline.
    wet = n.math('SUBTRACT', 1.0, n.math('MULTIPLY', n.math('SUBTRACT', sep.outputs['Z'], n.math('MULTIPLY', mid, 0.5)), 1.6), clamp=True)
    damp = n.set(n.add('Mix', data_type='RGBA', blend_type='MULTIPLY'))
    n.link(n.math('MULTIPLY', wet, 0.65), damp.inputs[0]); n.link(grime.outputs[2], damp.inputs[6]); damp.inputs[7].default_value = (0.3, 0.3, 0.32, 1)
    rock = n.add('BsdfPrincipled')
    n.link(damp.outputs[2], rock.inputs['Base Color'])
    n.link(n.math('SUBTRACT', 0.5 if paint else 0.86, n.math('MULTIPLY', wet, 0.35)), rock.inputs['Roughness'])
    n.link(bump.outputs[0], rock.inputs['Normal'])
    if not evolves:
        n.link(rock.outputs[0], n.out.inputs[0]); return n.mat
    # How far this point has evolved: 0 stone, 1 metal.
    prog = n.math('DIVIDE', n.math('SUBTRACT', sep.outputs['Y'], 11.0), 15.0)
    evo = n.math('ADD', prog, n.math('MULTIPLY', n.math('SUBTRACT', n.noise(pos, 0.7, 1, 0.4), 0.5), 1.7))
    metal = n.set(n.add('BsdfPrincipled'), Metallic=1.0)
    n.link(n.ramp(n.noise(pos, 0.6, 2), [(0.36, (0.03, 0.05, 0.26)), (0.5, (0.08, 0.14, 0.48)), (0.64, (0.26, 0.34, 0.70))]), metal.inputs['Base Color'])
    n.link(n.math('ADD', 0.15, n.math('MULTIPLY', mid, 0.22)), metal.inputs['Roughness'])
    mb = n.set(n.add('Bump'), Strength=0.08, Distance=0.03); n.link(mid, mb.inputs['Height']); n.link(mb.outputs[0], metal.inputs['Normal'])
    turn = n.math('MULTIPLY', n.math('SUBTRACT', evo, 0.47), 9.0, clamp=True)
    body = n.add('MixShader'); n.link(turn, body.inputs[0]); n.link(rock.outputs[0], body.inputs[1]); n.link(metal.outputs[0], body.inputs[2])
    glow = n.set(n.add('Emission'), Color=(1.0, 0.30, 0.05, 1), Strength=5.0)
    # The front where stone gives way to metal burns too.
    front = n.math('LESS_THAN', n.math('ABSOLUTE', n.math('SUBTRACT', evo, 0.49)), 0.010)
    final = n.add('MixShader'); n.link(front, final.inputs[0]); n.link(body.outputs[0], final.inputs[1]); n.link(glow.outputs[0], final.inputs[2])
    n.link(final.outputs[0], n.out.inputs[0])
    return n.mat

def metal(name, color, rough=0.18):
    n = Nodes(name)
    pos = n.add('NewGeometry').outputs['Position']
    b = n.set(n.add('BsdfPrincipled'), Metallic=1.0, Base_Color=(*color, 1))
    n.link(n.math('ADD', rough, n.math('MULTIPLY', n.math('SUBTRACT', n.noise(pos, 2.5, 3, 0.5), 0.4), 0.22)), b.inputs['Roughness'])
    n.link(b.outputs[0], n.out.inputs[0]); return n.mat

def glow(name, color, strength):
    n = Nodes(name)
    n.link(n.set(n.add('Emission'), Color=(*color, 1), Strength=strength).outputs[0], n.out.inputs[0]); return n.mat

def water():
    n = Nodes('water')
    pos = n.add('NewGeometry').outputs['Position']
    b = n.set(n.add('BsdfPrincipled'), Base_Color=(0.006, 0.014, 0.05, 1), Roughness=0.025, IOR=1.33)
    a = n.set(n.add('TexNoise', noise_dimensions='4D'), Scale=1.1, Detail=3); n.link(pos, a.inputs['Vector'])
    c = n.set(n.add('TexNoise', noise_dimensions='4D'), Scale=7, Detail=2); n.link(pos, c.inputs['Vector'])
    for tex, speed in ((a, 0.8), (c, 1.6)):
        w = tex.inputs['W']; w.default_value = 0; w.keyframe_insert('default_value', frame=1)
        w.default_value = speed; w.keyframe_insert('default_value', frame=LAST)
    bump = n.set(n.add('Bump'), Strength=0.16, Distance=0.05)
    n.link(n.math('ADD', a.outputs[0], n.math('MULTIPLY', c.outputs[0], 0.12)), bump.inputs['Height']); n.link(bump.outputs[0], b.inputs['Normal'])
    n.link(b.outputs[0], n.out.inputs[0]); return n.mat

WALL, LIGHT, SKY, PEACH, IVORY, NAVY = (stone(k, paint=v) for k, v in dict(wall=(.74,.60,.46), light=(.84,.74,.62), sky=(.17,.27,.60), peach=(.80,.33,.15), ivory=(.88,.79,.68), navy=(.010,.018,.13)).items())
CRIMSON = stone('crimson', paint=(.30,.022,.028))
STONE, CLIFF = WALL, stone('cliff', False, paint=(.52,.38,.28))
GOLDM, DARK = metal('gold', GOLD, 0.24), metal('dark', (0.03, 0.05, 0.22), 0.14)
CLAY = stone('clay', False, 0.9)
FLAME, LAMP, COLD = glow('flame', (1.0, 0.36, 0.06), 2.6 if args.view.startswith('prop-') else 26), glow('lamp', MARIGOLD, 14), glow('cold', ICE, 3.2)
HOT = glow('hot', (1.0, 0.42, 0.18), 4)

# ---------------------------------------------------------------- mesh helpers
def mesh(name, verts, faces, mat, smooth=False, bevel=0.0):
    m = bpy.data.meshes.new(name); m.from_pydata(verts, [], faces); m.validate(); m.materials.append(mat)
    if smooth: m.shade_smooth()
    o = bpy.data.objects.new(name, m); scene.collection.objects.link(o)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 2; b.limit_method = 'ANGLE'
    return o

def copy(o, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    c = o.copy(); c.location, c.rotation_euler = loc, rot
    c.scale = scale if hasattr(scale, '__len__') else (scale,) * 3
    scene.collection.objects.link(c); return c

def hide(o): o.location.z = -500; return o   # parked far below as an instance source

def box(name, x, y, z, w, d, h, mat, bevel=0.025):
    v = [(x + sx*w/2, y + sy*d/2, z + sz*h/2) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    return mesh(name, v, [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)], mat, bevel=bevel)

def lathe(name, prof, mat, seg=48, flute=None, caps=True):
    """prof: [(z, r, sides, flute_depth)]; sides 4/8 give square and octagonal sections."""
    verts, faces = [], []
    for z, r, sides, fl in prof:
        for i in range(seg):
            a = i / seg * tau
            k = 1.0
            if sides:
                step = tau / sides; off = (a + step/2) % step - step/2
                k = 1 / math.cos(off)
            if fl: k *= 1 - fl * (1 - abs(math.cos(a * (flute or 12))))
            verts.append((math.cos(a)*r*k, math.sin(a)*r*k, z))
    for j in range(len(prof) - 1):
        for i in range(seg):
            a, b = j*seg + i, j*seg + (i+1) % seg
            faces.append((a, b, b+seg, a+seg))
    if caps: faces += [tuple(range(seg))[::-1], tuple(range((len(prof)-1)*seg, len(prof)*seg))]
    o = mesh(name, verts, faces, mat)
    o.data.shade_smooth()
    es = o.modifiers.new('es', 'EDGE_SPLIT'); es.split_angle = math.radians(32)
    return o

def bands(o, *steps):
    """Paints horizontal bands: (top z, material), lowest first."""
    me = o.data; me.materials.clear()
    for _, m in steps: me.materials.append(m)
    for f in me.polygons: f.material_index = next((i for i, (z, _) in enumerate(steps) if f.center.z < z), len(steps)-1)
    return o

def sweep(name, path, w, d, mat, bevel=0.0, closed=False):
    """Rectangular section swept along a path in the XZ plane; w is across the path, d along Y."""
    verts, faces, n = [], [], len(path)
    for i, (x, z) in enumerate(path):
        a, b = path[(i-1) % n if closed else max(i-1, 0)], path[(i+1) % n if closed else min(i+1, n-1)]
        t = Vector((b[0]-a[0], b[1]-a[1])).normalized(); nx, nz = -t.y, t.x
        for s, y in ((-1, 0), (1, 0), (1, d), (-1, d)): verts.append((x + nx*w/2*s, y, z + nz*w/2*s))
    for i in range(n if closed else n-1):
        j = (i+1) % n
        for k in range(4): faces.append((i*4+k, i*4+(k+1)%4, j*4+(k+1)%4, j*4+k))
    if not closed: faces += [(3,2,1,0), tuple((n-1)*4+k for k in range(4))]
    return mesh(name, verts, faces, mat, bevel=bevel)

def horseshoe(r, zc, foot, peak=0.0, n=72):
    """Chaitya arch: legs pull in at the foot, crown rises to a soft point."""
    pts = [(-r*0.86, foot)]
    for i in range(n+1):
        a = math.radians(212) - math.radians(244) * i / n
        x, z = math.cos(a)*r, math.sin(a)*r
        z += peak * max(0, 1 - abs(x)/(r*0.42))**2
        pts.append((x, zc + z))
    return pts + [(r*0.86, foot)]

# ---------------------------------------------------------------- pillars
def pillar():
    p = [(-0.6,.62,4,0),(0.12,.62,4,0),(0.14,.55,4,0),(0.3,.55,4,0),(0.32,.48,4,0),(0.46,.48,4,0)]
    p += [(0.48 + 0.62*t, 0.30 + 0.20*math.sin(pi*(0.12+0.8*t)), 0, 0.10) for t in [i/12 for i in range(13)]]
    p += [(1.13,.37,0,0),(1.2,.37,0,0),(1.22,.31,8,0),(2.1,.30,8,0),(2.12,.335,8,0),(2.2,.335,8,0),(2.22,.295,8,0),
          (3.1,.285,8,0),(3.12,.33,0,0),(3.17,.345,0,0),(3.22,.33,0,0)]
    p += [(3.24 + 0.55*t, 0.27 + 0.21*math.sin(pi*(0.1+0.75*t)), 0, 0.14) for t in [i/12 for i in range(13)]]
    p += [(3.82,.36,0,0),(3.86,.36,0,0),(3.88,.43,4,0),(3.98,.43,4,0),(4.0,.5,4,0),(4.1,.5,4,0),(4.12,.57,4,0),(4.24,.57,4,0),(4.26,.46,4,0),(4.7,.46,4,0)]
    p = [(z, r * (1.35 if s == 4 else 1), s, f) for z, r, s, f in p]
    o = bands(lathe('pillar', p, STONE, 96, 12), (.47, IVORY), (1.12, SKY), (1.21, PEACH), (2.11, LIGHT), (2.21, PEACH), (3.11, LIGHT), (3.23, PEACH), (3.81, SKY), (3.99, PEACH), (9, IVORY))
    return hide(o)

BAY, BAYS, PX = 2.3, 16, 3.55
PIL = pillar()
RING = hide(lathe('ring', [(0,.352,8,0),(0.035,.352,8,0)], COLD, 48))
for i in range(BAYS):
    y = 2.2 + i*BAY
    for s in (-1, 1):
        # Lathe squares have their corners on the axes, so turn them to sit flat.
        d = max(0, i-7)   # how far this one has drifted
        if d > 0: continue
        lift = d*(.45 + .35*random.random()); lean = (random.uniform(-.07, .07)*d, random.uniform(-.07, .07)*d, pi/4)
        copy(PIL, (s*(PX + .55*d), y + .5*d, lift), lean)
END, BEAM = 2.2 + (BAYS-1)*BAY, 2.2 + 7.5*BAY

# Beam, frieze and aisle walls
for s in (-1, 1):
    box('beam', s*PX, BEAM/2, 4.92, 1.0, BEAM, 0.44, IVORY)
    box('beam2', s*(PX-0.1), BEAM/2, 5.24, 0.95, BEAM, 0.18, NAVY)
dent = hide(box('dent', 0, 0, 0, 0.16, 0.2, 0.2, PEACH, 0.015))
niche = hide(sweep('niche', horseshoe(0.30, 0.34, 0.0, 0.12, 28), 0.075, 0.10, LIGHT))
for s in (-1, 1):
    for k in range(int((BEAM-1)/0.34)): copy(dent, (s*(PX-0.56), 1 + k*0.34, 5.08))
    for k in range(int((BEAM-1)/0.77)): copy(niche, (s*(PX-0.5), 1.4 + k*0.77, 5.36), (0, 0, s*pi/2), 0.85)

# Vault, ribs and purlins
VZ, VR = 5.5, 3.45
def arc(r, a0=-0.18, n=48): return [(-math.cos(a0+(pi-2*a0)*i/n)*r, VZ + math.sin(a0+(pi-2*a0)*i/n)*r) for i in range(n+1)]
ribs = [hide(sweep('rib', arc(VR), 0.36, 0.17, m, 0.02)) for m in (IVORY, LIGHT, IVORY, PEACH, IVORY, SKY)]
for k in range(0, int((END-4)/0.766), 2):
    y = 1.0 + k*0.766
    if y < BEAM: copy(ribs[k % 6], (0, y, 0))
# ---------------------------------------------------------------- facade
FR, FZ = 3.15, 5.0
def facade():
    outer = [(-11, -1), (-11, 15.5), (11, 15.5), (11, -1)]
    cu = bpy.data.curves.new('facade', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = 0.6; cu.bevel_depth = 0.03
    path = horseshoe(FR, FZ, -1, 0.9)
    for pts in (outer, path[::-1]):
        sp = cu.splines.new('POLY'); sp.points.add(len(pts)-1); sp.use_cyclic_u = True
        for q, (x, z) in zip(sp.points, pts): q.co = (x, z, 0, 1)
    o = bpy.data.objects.new('facade', cu); scene.collection.objects.link(o); cu.materials.append(STONE)
    o.rotation_euler = (pi/2, 0, 0); o.location = (0, 0.3, 0)
facade()
for i, (w, d) in enumerate([(0.26, 0.5), (0.2, 0.75), (0.3, 1.0), (0.16, 1.2), (0.34, 0.85)]):
    o = sweep('archivolt', horseshoe(FR + 0.16 + i*0.27, FZ, -1, 0.9 + i*0.16), w, d, (PEACH, NAVY, IVORY, CRIMSON, IVORY)[i], 0.02); o.location.y = -0.3 - d
trim = sweep('trim', horseshoe(FR + 0.30, FZ, -1, 0.98), 0.05, 0.05, GOLDM); trim.location.y = -1.1
bead = hide(mesh('bead', *(lambda: ([(math.cos(a)*math.sin(b)*0.065, math.sin(a)*math.sin(b)*0.065, math.cos(b)*0.065) for b in [pi*(j+0.5)/8 for j in range(8)] for a in [tau*i/12 for i in range(12)]],
        [(j*12+i, j*12+(i+1)%12, (j+1)*12+(i+1)%12, (j+1)*12+i) for j in range(7) for i in range(12)]))(), GOLDM, True))
def along(path, step):
    acc, out = 0, []
    for (x0, z0), (x1, z1) in zip(path, path[1:]):
        L = math.hypot(x1-x0, z1-z0); s = (-acc) % step if out else 0
        while s < L: out.append((x0+(x1-x0)*s/L, z0+(z1-z0)*s/L, math.atan2(z1-z0, x1-x0))); s += step
        acc += L
    return out
for x, z, _ in along(horseshoe(FR + 0.86, FZ, -1, 1.35), 0.2): copy(bead, (x, -1.52, z))
def petal_mesh(mat, nu=10, nv=14):
    v = []
    for j in range(nv+1):
        t = j/nv; w = 0.19*math.sin(pi*(0.13+0.87*t)**0.85)**0.8 if j < nv else 0.002
        for i in range(nu+1):
            u = i/nu*2-1
            v.append((u*w, -0.10*math.sin(pi*t*0.9) + 0.07*u*u - 0.02*math.exp(-(u*5)**2)*math.sin(pi*t) - 0.10*t**3, 0.46*t))
    f = [(j*(nu+1)+i, j*(nu+1)+i+1, (j+1)*(nu+1)+i+1, (j+1)*(nu+1)+i) for j in range(nv) for i in range(nu)]
    o = mesh('petal', v, f, mat, True); m = o.modifiers.new('s', 'SOLIDIFY'); m.thickness = 0.014
    return hide(o)
petal = petal_mesh(PEACH)
for x, z, a in along(horseshoe(FR + 1.42, FZ, -1, 1.75), 0.3): copy(petal, (x, -1.0, z), (0, -a, 0))
# Fan of timber-like ribs inside the crown of the arch
for i in range(13):
    a = pi*(i+0.5)/13; r0, r1 = 1.75, 3.3
    o = box('fan', (r0+r1)/2, 0, 0, r1-r0, 0.12, 0.07, IVORY, 0.01); o.location = (0, 0.1, FZ+0.35); o.rotation_euler = (0, -a, 0)
sweep('fanring', [(math.cos(pi*i/40)*1.75, FZ+0.35+math.sin(pi*i/40)*1.75) for i in range(41)][::-1], 0.12, 0.2, PEACH, 0.01)
sweep('fanring2', [(math.cos(pi*i/40)*2.5, FZ+0.35+math.sin(pi*i/40)*2.5) for i in range(41)][::-1], 0.07, 0.16, LIGHT, 0.01)

# Tiers of small arches and railings across the facade
mini = hide(sweep('mini', horseshoe(0.62, 0.95, 0.0, 0.26, 36), 0.17, 0.34, IVORY, 0.012))
mini2 = hide(sweep('mini2', horseshoe(0.46, 0.95, 0.0, 0.2, 36), 0.07, 0.2, PEACH))
back = SKY
nl = hide(mesh('nl', [(-.34,0,.5),(.34,0,.5),(.34,0,1.2),(0,0,1.55),(-.34,0,1.2)], [(0,1,2,3,4)], back))
post = hide(box('post', 0, 0, 0, 0.13, 0.16, 0.62, IVORY, 0.012))
def clear(x, z): return math.hypot(x, max(z-FZ, 0)) > FR + 1.95
for z in (1.2, 4.0, 6.8, 9.6, 12.4):
    for s in (-1, 1):
        x0 = 5.15 if z < 6.5 else (4.7 if z < 8 else (2.6 if z < 10 else 0.0))
        w = 11 - x0
        for q, (dz, hh, dd) in enumerate([(-0.12, 0.16, 0.42), (-0.36, 0.12, 0.3), (-1.02, 0.12, 0.3)]):
            box('band', s*(x0+w/2), -0.3-dd/2, z+dz, w, dd, hh, (IVORY, NAVY, PEACH)[q])
        k = 0
        while x0 + 0.15 + k*0.27 < 11: copy(post, (s*(x0+0.15+k*0.27), -0.42, z-0.69)); k += 1
        k = 0
        while x0 + 0.85 + k*1.5 < 10.9:
            x = s*(x0+0.85+k*1.5); k += 1
            if not clear(x, z+0.8): continue
            copy(mini, (x, -0.66, z)); copy(mini2, (x, -0.5, z)); copy(nl, (x, -0.315, z))

for s in (-1, 1):
    for x0, x1, top in ((11, 23, 10.0), (23, 35, 5.9)):
        box('wing', s*(x0+x1)/2, .8, top/2-.5, x1-x0, 1.2, top+1, STONE, .03); box('cornice', s*(x0+x1)/2, .55, top+.05, x1-x0+.2, 1.7, .3, IVORY, .03)
        for z in (1.2, 4.0, 6.8):
            if z + 2.2 > top: continue
            for dz, hh, dd, m in ((-.12, .16, .42, IVORY), (-.36, .12, .3, NAVY), (-1.02, .12, .3, PEACH)): box('band', s*(x0+x1)/2, .2-dd/2, z+dz, x1-x0, dd, hh, m)
            for k in range(int((x1-x0)/.27)): copy(post, (s*(x0+.15+k*.27), .08, z-.69))
            for k in range(8): x = s*(x0+.75+k*1.5); copy(mini, (x, -.16, z)); copy(mini2, (x, 0, z)); copy(nl, (x, .185, z))

# ---------------------------------------------------------------- forecourt: ghats, standards, water
WATER = mesh('water', [(-400,-80,0),(400,-80,0),(400,420,0),(-400,420,0)], [(0,1,2,3)], water())
for s in (-1, 1):
    for k in range(9):
        box('ghat', s*(7.1+k*0.62+4), -33, -0.32+k*0.27, 8, 60, 0.27, (IVORY, WALL, SKY)[k % 3], 0.02)

def standard(x, y):
    p = [(-0.5,1.05,4,0),(0.35,1.05,4,0),(0.37,.86,4,0),(0.7,.86,4,0)]
    p += [(0.72+0.8*t, 0.42+0.24*math.sin(pi*(0.1+0.8*t)), 0, 0.12) for t in [i/12 for i in range(13)]]
    p += [(1.55,.4,0,0),(1.6,.38,0,0.09),(6.0,.31,0,0.09),(6.02,.39,0,0),(6.12,.41,0,0),(6.2,.39,0,0)]
    p += [(6.22+0.75*t, 0.33+0.26*math.sin(pi*(0.1+0.75*t)), 0, 0.14) for t in [i/12 for i in range(13)]]
    p += [(7.0,.45,0,0),(7.05,.6,0,0),(7.2,.6,0,0),(7.24,.5,0,0),(7.3,.2,0,0),(7.42,.2,0,0)]
    o = bands(lathe('standard', p, STONE, 128, 12), (.71, IVORY), (1.54, LIGHT), (1.61, PEACH), (6.01, LIGHT), (6.21, PEACH), (6.98, SKY), (9, IVORY)); o.location = (x, y, 0); o.rotation_euler.z = pi/4
    wheel(x, y, 8.45, 1.02)

def torus(name, R, r, mat, seg=96, sec=12):
    v = [((R+math.cos(b)*r)*math.cos(a), math.sin(b)*r, (R+math.cos(b)*r)*math.sin(a)) for a in [tau*i/seg for i in range(seg)] for b in [tau*j/sec for j in range(sec)]]
    f = [(i*sec+j, i*sec+(j+1)%sec, ((i+1)%seg)*sec+(j+1)%sec, ((i+1)%seg)*sec+j) for i in range(seg) for j in range(sec)]
    return mesh(name, v, f, mat, True)

def wheel(x, y, z, R):
    parts = [torus('rim', R, 0.09, GOLDM), torus('rim2', R*0.80, 0.03, GOLDM), torus('hub', R*0.2, 0.06, GOLDM)]
    for o in parts: o.location = (x, y, z)
    for i in range(24):
        a = tau*i/24
        o = box('spoke', R*0.52, 0, 0, R*0.72, 0.05, 0.045, GOLDM, 0.01); o.location = (x, y, z); o.rotation_euler = (0, -a, 0)
        copy(bead, (x+math.cos(a)*R*1.1, y, z+math.sin(a)*R*1.1), scale=1.1)
for s in (-1, 1): standard(s*5.75, -5.2)

# ---------------------------------------------------------------- lamps
bowl = hide(lathe('bowl', [(0,.05,0,0),(0.015,.1,0,0),(0.06,.155,0,0),(0.09,.17,0,0),(0.092,.155,0,0),(0.06,.13,0,0),(0.045,.02,0,0)], CLAY, 28))
flame = hide(lathe('flame', [(0.15*t, 0.028*math.sin(pi*t**0.62)**0.9 + 0.001, 0, 0) for t in [i/16 for i in range(17)]], FLAME, 20))
def diya(x, y, z=0.0, k=1.0):
    copy(bowl, (x, y, z), (0, 0, random.random()*6), k); copy(flame, (x+0.05*k, y, z+0.06*k), scale=k*1.15)
for i in range(90):
    s = random.choice((-1, 1)); y = -34 + random.random()*32
    diya(s*(3.0 + random.random()**1.2*3.6), y, -0.01, 1.0 + random.random()*0.5)
for s in (-1, 1):
    for k in range(9):
        for j in range(24):
            if random.random() < 0.5: diya(s*(7.36+k*0.62), -3.6 - j*1.25 - random.random()*0.4, -0.185+k*0.27, 1.05)
for i in range(130):
    y = 21 + random.random()*46; diya(random.choice((-1, 1))*(1.7 + random.random()**1.3*(4+y*.28)), y, -.01, 1.2 + random.random()*.9)
if args.view == 'lamps':
    for x, y, k in ((0.72, -18.35, 1.25), (1.55, -18.1, 1.1), (1.28, -17.2, 1.2), (0.2, -17.4, 1.1), (2.2, -16.9, 1.2)): diya(x, y, -0.01, k)
for i in range(BAYS):
    y = 2.2 + i*BAY
    for s in (-1, 1):
        if i > 8: continue
        if i < 8:
            for dx, dy in ((-.45,-.5),(.45,-.5),(-.62,.1)): diya(s*(PX+dx*1.05), y+dy*1.05, -0.01, 1.1)
        L = bpy.data.lights.new('aisle', 'POINT'); warm = max(0, 1 - i/11)
        L.color = tuple(a*warm + b*(1-warm) for a, b in zip((1, .58, .28), (.45, .62, 1) if (i + (s > 0)) % 2 else (1, .52, .28))); L.energy = 90; L.shadow_soft_size = 0.18
        o = bpy.data.objects.new('aisle', L); o.location = (s*5.1, y+BAY/2, 2.5); scene.collection.objects.link(o)

# ---------------------------------------------------------------- the sphere at the end of the hall
SY, SZ, SR = 230.0, 43.0, 46.0   # the sun: far away and enormous
gold_petal = petal_mesh(GOLDM)
def attach(o, par): o.parent = par; return o
def ball(name, r, mat, seg=96):
    v = [(math.cos(a)*math.sin(b)*r, math.sin(a)*math.sin(b)*r, math.cos(b)*r) for b in [pi*(j+0.5)/(seg//2) for j in range(seg//2)] for a in [tau*i/seg for i in range(seg)]]
    f = [(j*seg+i, (j+1)*seg+i, (j+1)*seg+(i+1)%seg, j*seg+(i+1)%seg) for j in range(seg//2-1) for i in range(seg)]
    return mesh(name, v, f + [tuple(range(seg)), tuple(range((seg//2-1)*seg, seg//2*seg))[::-1]], mat, True)
def spin(o, axis, turns, start=0.0):
    o.rotation_euler[axis] = start; o.keyframe_insert('rotation_euler', frame=1, index=axis)
    o.rotation_euler[axis] = start + tau*turns; o.keyframe_insert('rotation_euler', frame=LAST, index=axis)
RISE = bpy.data.objects.new('rise', None); scene.collection.objects.link(RISE)
for f, k, z in ((1, .5, -5), (40, .56, -3), (120, 1, 9)):
    RISE.location.z = z; RISE.scale = (k, 1, k)
    for q in ('location', 'scale'): RISE.keyframe_insert(q, frame=f)
def sun():
    n = Nodes('sun'); q = n.add('TexCoord').outputs['Object']; sp = n.add('SeparateXYZ'); n.link(q, sp.inputs[0])
    m = n.add('Mapping'); m.inputs['Scale'].default_value = (.022, .022, .05); n.link(q, m.inputs[0])
    t = n.math('ADD', n.math('MULTIPLY', sp.outputs['Z'], .5/SR), n.math('ADD', .5, n.math('MULTIPLY', n.math('SUBTRACT', n.noise(m.outputs[0], 1.4, 7, .6), .5), .35)))
    e = n.add('Emission'); n.link(n.ramp(t, [(.05, (.78, .10, .04)), (.40, (1, .34, .12)), (.72, (1, .62, .34)), (.95, (1, .84, .62))]), e.inputs[0]); e.inputs[1].default_value = 1.0
    n.link(e.outputs[0], n.out.inputs[0]); o = lathe('sun', [(0, SR, 0, 0), (.5, SR, 0, 0)], n.mat, 256); o.rotation_euler.x = pi/2; o.location = (0, SY+4, SZ)
    o.visible_diffuse = False; attach(o, RISE)
def tower(name, body, lit):
    n = Nodes(name); q = n.add('NewGeometry'); tc = n.add('TexCoord').outputs['Object']; sp = n.add('SeparateXYZ'); n.link(tc, sp.inputs[0])
    u = n.math('ADD', sp.outputs['X'], sp.outputs['Y']); cell = lambda v, k: n.math('FRACT', n.math('MULTIPLY', v, k)); idx = lambda v, k: n.math('FLOOR', n.math('MULTIPLY', v, k))
    c = n.add('CombineXYZ'); n.link(idx(u, .95), c.inputs[0]); n.link(idx(sp.outputs['Z'], .62), c.inputs[1])
    info = n.add('ObjectInfo'); n.link(n.math('MULTIPLY', info.outputs['Random'], 90), c.inputs[2])
    w = n.add('TexWhiteNoise'); n.link(c.outputs[0], w.inputs[0])
    window = n.math('MULTIPLY', n.math('GREATER_THAN', cell(u, .95), .42), n.math('GREATER_THAN', cell(sp.outputs['Z'], .62), .40))
    nz = n.add('SeparateXYZ'); n.link(q.outputs['Normal'], nz.inputs[0]); wall = n.math('LESS_THAN', n.math('ABSOLUTE', nz.outputs['Z']), .5)
    on = n.math('MULTIPLY', n.math('MULTIPLY', window, wall), n.math('GREATER_THAN', w.outputs[0], 1 - lit))
    b = n.set(n.add('BsdfPrincipled'), Base_Color=(*body, 1), Roughness=.5, Metallic=.15)
    e = n.set(n.add('Emission'), Color=(1, .52, .24, 1), Strength=2.4); mix = n.add('MixShader')
    n.link(on, mix.inputs[0]); n.link(b.outputs[0], mix.inputs[1]); n.link(e.outputs[0], mix.inputs[2]); pz = n.add('SeparateXYZ'); n.link(q.outputs['Position'], pz.inputs[0])
    air = n.math('MULTIPLY', n.math('MULTIPLY', n.math('SUBTRACT', pz.outputs['Y'], 60), 1/230, clamp=True), n.math('ADD', .30, n.math('MULTIPLY', .75, n.math('EXPONENT', n.math('MULTIPLY', pz.outputs['Z'], -1/20)))), clamp=True)
    fog = n.set(n.add('Emission'), Color=(.56, .27, .20, 1), Strength=.9); m2 = n.add('MixShader')
    n.link(air, m2.inputs[0]); n.link(mix.outputs[0], m2.inputs[1]); n.link(fog.outputs[0], m2.inputs[2]); n.link(m2.outputs[0], n.out.inputs[0]); return n.mat
def city():
    mats = [tower('tower', c, l) for c, l in (((.60, .46, .34), .20), ((.045, .075, .32), .34), ((.018, .034, .19), .42), ((.13, .20, .50), .26))]
    dome = hide(turned([(0, .50), (.06, .53), (.12, .47)] + [(.12+.62*math.sin(a), .47*math.cos(a)**.8*(1+.10*math.sin(2*a))) for a in [pi/2*i/14 for i in range(1, 14)]] + [(.76, .05), (.80, .08), (.84, .03), (1.05, .01)], PEACH, 40))
    rnd = random.Random(11); y = 72.0
    while y < 215:
        t = (y-72)/143; step = 4.6 + 7*t; x = 13 + 20*t; far = 62 + 95*t
        while x < far:
            for side in (-1, 1):
                u = (x-13)/(far-13); w = step*rnd.uniform(.50, .78); h = (4 + 46*t**1.15)*(.42 + 1.0*u**.8)*rnd.uniform(.6, 1.25)
                m = mats[rnd.choice((0, 0, 1, 3) if t < .35 else (0, 1, 1, 2, 2, 3))]
                px, py = side*(x + rnd.uniform(0, .5)*step), y + rnd.uniform(-.3, .3)*step
                e = empty((px, py, 0))
                for k, z0, z1 in ((1, 0, .62), (.80, .62, .84), (.58, .84, 1.0)):
                    attach(box('t', 0, 0, h*(z0+z1)/2, w*k, w*k, h*(z1-z0), m, .04), e); attach(box('l', 0, 0, h*z1, w*k*1.07, w*k*1.07, .22+.006*h, LIGHT if m is mats[0] else SKY, .02), e)
                if rnd.random() < .5: attach(copy(dome, (0, 0, h), scale=w*.56), e)
                else: attach(box('mast', 0, 0, h+w*.35, .10, .10, w*.7, PEACH), e)
                # Each tower rises out of the water as the flight goes on, near ones first.
                f0 = 38 + 34*t + rnd.random()*12
                for f, z in ((1, -h*1.35), (f0, -h*1.35), (f0+30, 0)): e.location.z = z; e.keyframe_insert('location', index=2, frame=f)
            x += step*1.1
        y += step*1.05
def person(x, y, z, k=1.0, turn=0.0):
    dark, cloth = paint('hair', (.02, .012, .01), .6, 0), paint('kurta', rng.choice(((.80, .72, .60), (.02, .035, .22), (.42, .03, .035))), .8, 0)
    e = empty((x, y, z), (0, 0, turn), k)
    for s in (-1, 1): a = turned([(0, .045), (.05, .05), (.45, .06), (.8, .075)], dark, 16); a.location = (s*.075, .03*s, 0); attach(a, e)
    a = turned([(.55, .175), (.8, .165), (1.1, .15), (1.32, .19), (1.42, .15), (1.48, .06), (1.54, .05)], cloth, 24); a.scale = (1, .66, 1); attach(a, e)
    for s in (-1, 1): a = turned([(0, .05), (.3, .048), (.58, .035)], cloth, 12); a.location = (s*.19, 0, 1.38); a.rotation_euler = (0, pi - s*.12, 0); attach(a, e)
    a = ball('head', .105, dark, 24); a.location = (0, 0, 1.64); a.scale = (1, 1.05, 1.2); attach(a, e)
def area(loc, target, size, energy, color):
    L = bpy.data.lights.new('area', 'AREA'); L.size = size; L.energy = energy; L.color = color
    o = bpy.data.objects.new('area', L); o.location = loc; o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False; scene.collection.objects.link(o); return o
area((0, 4, 7.6), (0, 0, 3), 2.5, 500, (1, .56, .25)).visible_glossy = False         # warm spill out of the doorway
area((-30, -22, 17), (4, -1, 7), 6, 9500, (1, .78, .56))      # last sun raking the facade
area((38, -44, 20), (0, -1, 7), 16, 9000, (.50, .64, 1))      # cool fill
L = bpy.data.lights.new('star', 'SUN'); L.energy = 2.2; L.color = (1, .86, .72); L.angle = .02; o = bpy.data.objects.new('star', L); o.rotation_euler = (math.radians(62), 0, math.radians(-48)); scene.collection.objects.link(o)      # lights the far planets
for s in (-1, 1): area((s*4.4, -4.6, 0.5), (s*6.5, -0.5, 9), 1.0, 300, (1, .52, .2))

# ---------------------------------------------------------------- lacquer, rocket and the Taksh mark
def paint(name, color, rough=0.28, coat=1.0):
    n = Nodes(name)
    n.link(n.set(n.add('BsdfPrincipled'), Base_Color=(*color, 1), Roughness=rough, Coat_Weight=coat, Coat_Roughness=0.06).outputs[0], n.out.inputs[0]); return n.mat
LACQUER, COPPER = paint('navy lacquer', (.006, .010, .085), 0.45, 0.25), paint('peach', (.86, .36, .17), 0.3)
def empty(loc=(0, 0, 0), rot=(0, 0, 0), k=1.0):
    e = bpy.data.objects.new('empty', None); e.location, e.rotation_euler, e.scale = loc, rot, (k,)*3; scene.collection.objects.link(e); return e
def turned(prof, mat, seg=128, **kw): return lathe('t', [(z, max(rad, .002), 0, 0) for z, rad in prof], mat, seg, **kw)
def two_tone(o, face=0):
    """Navy faces and peach sides, as in the Taksh logo. Takes a curve object facing -Y after rotation."""
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.materials.clear(); me.materials.append(LACQUER); me.materials.append(COPPER)
    for f in me.polygons: f.material_index = face if abs(f.normal.z) > 0.9 else 1-face
    n = bpy.data.objects.new(o.name, me); n.rotation_euler = o.rotation_euler; scene.collection.objects.link(n); bpy.data.objects.remove(o); return n
# The mark, traced from the team's artwork: half of it, in units where the whole is 309 wide. The other half is mirrored.
MARK = [[(28,76),(43,62),(175,62),(175,90),(147,116),(28,116)],
        [(28,135),(144,135),(175,166),(175,338),(131,338),(131,196),(106,173),(82,196),(82,254),(28,228)]]
def rounded(pts, rad=6, k=5):
    out = []
    for i, p in enumerate(pts):
        p, a, b = Vector(p), Vector(pts[i-1]), Vector(pts[(i+1) % len(pts)])
        a, b = p + (a-p).normalized()*rad, p + (b-p).normalized()*rad
        out += [a*(1-t)**2 + p*2*t*(1-t) + b*t*t for t in [j/k for j in range(k+1)]]
    return out
def mark(width, depth):
    cu = bpy.data.curves.new('mark', 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; cu.extrude = depth/2; cu.bevel_depth = width*.006; cu.bevel_resolution = 2
    k = width/309
    for half in MARK:
        for side in (1, -1):
            pts = rounded(half); sp = cu.splines.new('POLY'); sp.points.add(len(pts)-1); sp.use_cyclic_u = True
            for q, v in zip(sp.points, pts): q.co = ((v.x-182.5)*k*side, (200-v.y)*k, 0, 1)
    o = bpy.data.objects.new('mark', cu); o.rotation_euler = (pi/2, 0, 0); scene.collection.objects.link(o)
    return two_tone(o)
rng = random.Random(3)
if not args.view.startswith('prop-'):
    sun(); city()
    for x, y, k in ((-.35, 57.2, 1), (.45, 57.5, .96)): person(x, y, .42, k)          # two founders at the end of the jetty
    for z, w in ((.06, 3.4), (.24, 2.8), (.36, 2.2)): box('jetty', 0, 57.6, z, w, w*.9, .12, IVORY, .02)
    for x, y, z in ((-7.6, -17.2, .085), (-8.3, -16.4, .355), (7.55, -13.4, .085), (8.9, -9.2, .625), (9.4, -8.8, .895), (-1.9, -2.4, .0)):
        if z: person(x, y, z, 1.0, rng.uniform(-.5, .5))
    m = mark(46, 3); m.location = (0, SY, SZ+2); m.parent = RISE

# ---------------------------------------------------------------- title in the water
def title():
    cu = bpy.data.curves.new('title', 'FONT'); cu.body = 'TAKSH'; cu.font = bpy.data.fonts.load(os.path.join(HERE, 'title.ttf'))
    cu.align_x = 'CENTER'; cu.size = 3.5; cu.extrude = 0.30; cu.bevel_depth = 0.03; cu.bevel_resolution = 3; cu.space_character = 1.0
    o = bpy.data.objects.new('title', cu); o.rotation_euler = (pi/2, 0, 0); scene.collection.objects.link(o)
    o = two_tone(o); bpy.context.view_layer.update()
    k = (18.5 if PORTRAIT else 20.5) / o.dimensions.x
    o.scale = (k,)*3; o.location = (0, -.2, 17.0)
    d = copy(o, o.location + Vector((.16, .7, -.16)), o.rotation_euler, o.scale); d.data = o.data.copy(); d.data.materials[0] = COPPER   # the logo's peach shadow
    d.data.materials[1] = COPPER
    o.data.materials[0] = paint('cream lacquer', (.95, .84, .70), .35); o.data.materials[1] = COPPER
    area((-8, -26, 24), (0, 0, 19), 8, 4200, (1, .90, .78))
if args.view in ('', 'title'): title()

# ---------------------------------------------------------------- air, sky, camera
world = bpy.data.worlds.new('space'); scene.world = world; world.use_nodes = True
wt = world.node_tree; wt.nodes.clear(); W_ = lambda k, **kw: (lambda n: [setattr(n, a, b) for a, b in kw.items()] and n or n)(wt.nodes.new('ShaderNode' + k))
def cloud(scale, detail, distort, stops, seed):
    m = W_('Mapping'); m.inputs['Location'].default_value = (seed, seed*.7, 0); m.inputs['Rotation'].default_value = (0, .6, .3); m.inputs['Scale'].default_value = (1, 1, 2.0); wt.links.new(tc.outputs['Generated'], m.inputs[0])
    t = W_('TexNoise'); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = detail; t.inputs['Roughness'].default_value = .62; t.inputs['Distortion'].default_value = distort; wt.links.new(m.outputs[0], t.inputs['Vector'])
    c = W_('ValToRGB'); wt.links.new(t.outputs[0], c.inputs[0])
    while len(c.color_ramp.elements) < len(stops): c.color_ramp.elements.new(.5)
    for e, (p, col) in zip(c.color_ramp.elements, stops): e.position, e.color = p, (*col, 1)
    return c.outputs[0]
def stars(scale, size, strength):
    v = W_('TexVoronoi'); v.inputs['Scale'].default_value = scale; wt.links.new(tc.outputs['Generated'], v.inputs['Vector'])
    c = W_('ValToRGB'); wt.links.new(v.outputs[0], c.inputs[0]); a, b = c.color_ramp.elements; a.color, b.color, b.position = (strength, strength*.93, strength*.85, 1), (0, 0, 0, 1), size
    return c.outputs[0]
tc = W_('TexCoord')
def horizon():   # afterglow, strongest around the sun
    p = W_('SeparateXYZ'); wt.links.new(tc.outputs['Generated'], p.inputs[0]); c = W_('ValToRGB'); wt.links.new(p.outputs['Z'], c.inputs[0]); e = c.color_ramp.elements
    stops = [(0, (.95, .40, .20)), (.05, (.62, .25, .20)), (.13, (.20, .13, .26)), (.27, (.035, .05, .18)), (.5, (0, 0, 0))]
    while len(e) < len(stops): e.new(.5)
    for q, (a, col) in zip(e, stops): q.position, q.color = a, (*col, 1)
    a = W_('Math', operation='MULTIPLY_ADD'); wt.links.new(p.outputs['Y'], a.inputs[0]); a.inputs[1].default_value = a.inputs[2].default_value = .5
    b = W_('Math', operation='POWER'); wt.links.new(a.outputs[0], b.inputs[0]); b.inputs[1].default_value = 2.5
    m = W_('Mix', data_type='RGBA', blend_type='MULTIPLY'); m.inputs[0].default_value = 1; wt.links.new(c.outputs[0], m.inputs[6]); wt.links.new(b.outputs[0], m.inputs[7]); return m.outputs[2]
layers = [cloud(1.1, 6, .5, [(.40, (.002, .004, .020)), (.54, (.008, .018, .095)), (.66, (.035, .070, .30)), (.80, (.16, .24, .60))], 3.1),
          horizon(),
          stars(70, .045, 6.0), stars(170, .075, 2.4), stars(330, .11, .9)]
total = layers[0]
for l in layers[1:]:
    m = W_('Mix', data_type='RGBA', blend_type='ADD'); m.inputs[0].default_value = 1; wt.links.new(total, m.inputs[6]); wt.links.new(l, m.inputs[7]); total = m.outputs[2]
bg, wo = W_('Background'), W_('OutputWorld'); wt.links.new(total, bg.inputs[0]); wt.links.new(bg.outputs[0], wo.inputs[0]); bg.inputs[1].default_value = .9

cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); scene.collection.objects.link(co); scene.camera = co
cam.clip_end = 900; cam.sensor_fit = 'HORIZONTAL' if not PORTRAIT else 'VERTICAL'; cam.sensor_width = cam.sensor_height = 36
VIEWS = {  # name: eye, target, lens, fstop, focus distance (0 = no blur)
    'pillars': ((2.2, 5.0, 1.0), (-3.6, 13.5, 3.4), 26, 0, 0),
    'turning': ((-1.6, 8.0, 1.5), (2.4, 40.0, 7.0), 24, 0, 0),
    'sphere': ((-3.0, 49, 1.3), (1.5, 90, 11), 24, 0, 0),
    'lamps': ((1.2, -20.0, 0.42), (0.75, -4, 2.3), 34, 1.0, 1.75),
    'arch': ((-7.5, -15.5, 1.3), (0.6, -1, 5.4), 26, 0, 0),
}
if args.view.startswith('prop-'): pass
elif args.view:
    scene.frame_set(LAST)
    eye, tgt, lens, stop, foc = VIEWS[args.view]
    co.location = eye; co.rotation_euler = (Vector(tgt)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); cam.lens = lens
    if foc: cam.dof.use_dof = True; cam.dof.aperture_fstop = stop; cam.dof.focus_distance = foc
else:
    #        frame   y      z    look-z  lens(landscape, portrait)
    PATH = [(1, -36.0, 3.0, 6.5, 24, 25), (26, -16.0, 3.4, 5.2, 24, 25), (42, -2.0, 2.6, 4.0, 22, 24),
            (60, 9.0, 2.0, 3.8, 21, 23), (84, 25.0, 2.1, 5.2, 22, 23), (120, 38.0, 2.2, 6.2, 23, 23)]
    def key(o, path, f, idx=-1): o.keyframe_insert(path, frame=f, index=idx)
    for f, y, z, lz, l0, l1 in PATH:
        if PORTRAIT and f == 1: y += 1.5
        co.location = (0, y, z); key(co, 'location', f)
        co.rotation_euler = (pi/2 + math.atan2(lz - z, 16), 0, 0); key(co, 'rotation_euler', f)
        cam.lens = l1 if PORTRAIT else l0; key(cam, 'lens', f)
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'BEZIER'

# ---------------------------------------------------------------- one object per event, for the events page
def prop(kind):
    for o in list(scene.objects):
        if o.location.z > -400 and o is not co: bpy.data.objects.remove(o)
    peach, sky, navy, crimson, ivory, ink = (paint('p', c, 0.25) for c in ((.86, .32, .13), (.24, .37, .80), (.010, .020, .15), (.40, .022, .030), (.90, .82, .72), (.008, .010, .04)))
    eye, tgt, lens = (0, -7, 2.4), (0, 0, 0.9), 78
    def coin(loc, rot=(0, 0, 0), k=1.0):
        e = empty(loc, rot, k); attach(turned([(0, .3), (.055, .3), (.06, .27), (.045, .26), (.045, 0)], GOLDM), e)
        for i in range(8): attach(copy(gold_petal, (math.cos(tau*i/8)*.05, math.sin(tau*i/8)*.05, .055), (pi/2-.12, 0, tau*i/8+pi/2), .4), e)
        return e
    if kind == 'forge':       # VentureForge: the mark, still hot, on the anvil
        box('stump', 0, 0, -.42, 1.5, 1.2, .5, crimson, .06); box('band', 0, 0, -.42, 1.56, 1.26, .12, GOLDM, .02)
        box('foot', 0, 0, -.05, 1.35, .95, .26, navy, .08); box('waist', 0, 0, .24, .72, .55, .42, navy, .08); box('top', .02, 0, .60, 1.55, .72, .34, navy, .06)
        h = turned([(0, .27), (.22, .24), (.46, .15), (.62, .07), (.66, .02)], navy); h.scale = (1, 1.1, 1); h.rotation_euler = (0, -pi/2, 0); h.location = (-.70, 0, .58)
        box('face', .02, 0, .785, 1.52, .69, .04, GOLDM, .015)
        hot = Nodes('hot2'); hb = hot.set(hot.add('BsdfPrincipled'), Base_Color=(1, .22, .04, 1), Roughness=.4, Emission_Color=(1, .20, .03, 1), Emission_Strength=1.1); hot.link(hb.outputs[0], hot.out.inputs[0])
        m = mark(.92, .16); m.data.materials[0] = m.data.materials[1] = hot.mat; m.rotation_euler = (pi/2 - .10, 0, 0); m.location = (.05, .02, 1.22)
        e = empty((1.02, -.52, .30), (.16, .62, .5)); attach(turned([(-.75, .055), (.5, .065), (.62, .06)], peach), e); attach(box('hh', 0, 0, .62, .62, .26, .26, ivory, .05), e); attach(box('hb', 0, 0, .62, .12, .28, .28, GOLDM, .02), e)
        eye, tgt, lens = (-1.6, -7, 2.7), (.05, 0, .42), 72
    if kind == 'megaphone':   # BrandStorm
        e = empty((-.25, 0, .85), (0, pi/2 - .3, -.55))
        attach(turned([(0, .2), (.35, .22), (.8, .34), (1.15, .56), (1.38, .86)], crimson, caps=False), e)
        attach(turned([(1.37, .85), (1.13, .54), (.78, .32), (.4, .18), (.39, 0)], sky, caps=False), e)
        t = torus('rim', .86, .05, GOLDM); t.rotation_euler.x = pi/2; t.location.z = 1.38; attach(t, e)
        attach(turned([(.36, 0), (.6, .1), (.74, .02)], peach), e)
        attach(bands(turned([(-.5, .1), (-.48, .27), (-.2, .3), (0, .3), (.02, .2)], navy), (-.2, peach), (9, navy)), e)
        h = box('grip', .5, 0, -.12, .62, .2, .24, ink, .07); attach(h, e)
        tgt, lens = (.22, 0, .98), 84
    if kind == 'chess':       # Boardroom
        for i in range(4):
            for j in range(4): box('sq', -.9+i*.6, -.9+j*.6, -.06, .6, .6, .12, ivory if (i+j) % 2 else navy, .012)
        box('board', 0, 0, -.14, 2.56, 2.56, .12, GOLDM, .03)
        foot = [(0, .27), (.07, .28), (.12, .24), (.16, .25), (.2, .19), (.3, .13)]
        def piece(x, y, prof, mat, k=1.0): o = turned(foot + prof, mat); o.location = (x, y, 0); o.scale = (k,)*3; return o
        head = lambda z, rad: [(z + rad*(1-math.cos(pi*t)), rad*math.sin(pi*t)) for t in [i/20 for i in range(1, 21)]]
        piece(-.3, .3, [(.9, .10), (1.0, .2), (1.04, .2), (1.08, .12), (1.36, .22), (1.4, .2), (1.44, .05)], peach, 1.25)
        for w, h, z in ((.07, .28, 1.92), (.22, .07, 1.95)): box('cross', -.3, .3, z, w, .07, h, GOLDM, .012)
        for x, y, m in ((.9, -.3, crimson), (-.9, -.9, sky), (.3, -.9, crimson)): piece(x, y, [(.5, .09), (.56, .17), (.6, .1)] + head(.6, .17), m)
        rook = piece(.9, .9, [(.7, .13), (.78, .21), (1.0, .22), (1.0, .15), (.9, .001)], navy, 1.15)
        for i in range(6): box('cren', .9+math.cos(tau*i/6)*.21, .9+math.sin(tau*i/6)*.21, 1.2, .1, .1, .12, navy, .015)
        t = torus('collar', .15, .03, GOLDM); t.rotation_euler.x = pi/2; t.location = (-.3, .3, 1.2)
        eye, tgt, lens = (2.6, -6.4, 3.4), (0, 0, .62), 70
    if kind == 'candles':     # Dalaal Street
        lo = .1
        for i, (h, up) in enumerate([(.45, 1), (.35, 0), (.65, 1), (.5, 1), (.38, 0), (.95, 1)]):
            x = -1.2 + i*.48; z = [.1, .28, .3, .75, .95, 1.0][i]
            box('c', x, 0, z+h/2, .32, .32, h, sky if up else crimson, .04)
            for s0, s1 in ((z-.16, z), (z+h, z+h+.2)): o = turned([(s0, .035), (s1, .035)], GOLDM); o.location.x = x
        box('floor', 0, 0, -.12, 3.1, 1.1, .16, navy, .05)
        for i in range(5): coin((-.75, -.72 , -.04+i*.06), (0, 0, i), .8)
        for i in range(3): coin((-.2, -.8, -.04+i*.06), (0, 0, i*2), .8)
        coin((.62, -.62, .2), (1.25, 0, .3), .85)
        eye, tgt, lens = (-1.6, -7, 2.5), (0, 0, .95), 72
    if kind == 'gem':         # Investors Arena
        for i, m in enumerate((navy, peach, ivory, crimson)):
            R = 1.45 - i*.24; turned([(i*.13 - .1, R), (i*.13 + .02, R), (i*.13 + .03, R - .02), (i*.13 + .03, 0)], m, 160)
        glass = Nodes('gem'); b = glass.set(glass.add('BsdfPrincipled'), Base_Color=(.45, .60, 1, 1), Metallic=.55, Roughness=.04, Coat_Weight=1.0); glass.link(b.outputs[0], glass.out.inputs[0])
        g = lathe('gem', [(0, .002, 0, 0), (.62, .72, 0, 0), (.70, .72, 0, 0), (.98, .42, 0, 0)], glass.mat, 10); g.data.shade_flat(); g.location = (0, 0, .55); g.rotation_euler = (.12, .16, .3)
        for i in range(7): a = tau*i/7 + .2; coin((math.cos(a)*1.12, math.sin(a)*1.12, .2), (0, 0, a), .55)
        eye, tgt, lens = (0, -7, 3.0), (0, 0, .62), 72
    if kind == 'rings':       # Startup Dealroom
        for loc, rot, mat, stud in (((-.5, 0, .9), (pi/2, 0, .3), peach, GOLDM), ((.5, .02, .9), (pi/2-.45, .6, -.3), navy, GOLDM)):
            e = empty(loc, rot, 1.05)
            attach(lathe('band', [(z, q, 0, 0) for z, q in ((-.13,.62),(-.16,.67),(-.16,.79),(-.13,.84),(.13,.84),(.16,.79),(.16,.67),(.13,.62),(-.13,.62))], mat, 160, caps=False), e)
            for i in range(24): attach(copy(bead, (math.cos(tau*i/24)*.845, math.sin(tau*i/24)*.845, 0), scale=.8), e)
    if kind == 'mic':         # Celebrity Founder Session
        e = empty((-.45, 0, .1), (0, .5, 0))
        attach(bands(turned([(0, .13), (.04, .17), (1.15, .25), (1.2, .28), (1.34, .28), (1.38, .25), (1.42, .3)], crimson), (.1, GOLDM), (1.16, crimson), (9, GOLDM)), e)
        box_ = box('switch', 0, -.215, .75, .1, .05, .22, sky, .02); attach(box_, e)
        core = ball('core', .40, ink); core.location.z = 1.72; attach(core, e)
        grid = ball('grid', .425, GOLDM, 44); m = grid.modifiers.new('w', 'WIREFRAME'); m.thickness = .022; grid.location.z = 1.72; attach(grid, e)
        t = torus('ring', .43, .045, peach); t.rotation_euler.x = pi/2; t.location.z = 1.72; attach(t, e)
        tgt, lens = (.05, 0, .98), 74
    if kind == 'turntable':   # Concert and DJ night
        box('deck', 0, 0, .1, 2.7, 2.0, .3, navy, .06); box('trim', 0, 0, -.08, 2.74, 2.04, .08, GOLDM, .03)
        for x in (-1.1, 1.1):
            for y in (-.75, .75): o = turned([(-.25, .14), (-.1, .17)], ink); o.location = (x, y, 0)
        o = turned([(.25, .9), (.32, .9), (.33, .88), (.33, 0)], GOLDM, 160); o.location = (-.35, 0, 0)
        o = turned([(.335, .84)] + [(.36 + .006*(i % 2), .83 - i*.0125) for i in range(42)] + [(.362, .30)], ink, 160); o.location = (-.35, 0, 0)
        o = turned([(.36, .3), (.375, .3), (.375, 0)], peach); o.location = (-.35, 0, 0)
        for i in range(8): copy(gold_petal, (-.35+math.cos(tau*i/8)*.05, math.sin(tau*i/8)*.05, .38), (pi/2-.08, 0, tau*i/8+pi/2), .42)
        o = turned([(.25, .2), (.38, .2), (.4, .12), (.62, .1), (.64, 0)], sky); o.location = (.98, .6, 0)
        arm = [((.98, .6, .6), (.86, -.2, .56)), ((.86, -.2, .56), (.32, -.42, .44))]
        for a, b in arm:
            a, b = Vector(a), Vector(b); o = turned([(0, .035), ((b-a).length, .035)], GOLDM); o.location = a; o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = (b-a).to_track_quat('Z', 'Y')
        o = box('head', 0, 0, 0, .24, .13, .09, crimson, .02); o.location = (.28, -.44, .43); o.rotation_euler.z = .38
        box('slot', 1.08, -.5, .255, .05, .62, .012, ink, .003); box('fader', 1.08, -.38, .3, .2, .1, .09, peach, .02)
        for x, m in ((-1.18, crimson), (-.98, sky)): o = turned([(.25, .075), (.33, .07), (.335, 0)], m); o.location = (x, -.86, 0)
        eye, tgt, lens = (1.2, -5.6, 4.6), (0, 0, .15), 66
    co.location = eye; co.rotation_euler = (Vector(tgt)-Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); cam.lens = lens; cam.sensor_fit = 'HORIZONTAL'
    area((-3.5, -3.5, 5), tgt, 2.5, 330, (1, .95, .88)); area((4, -2, 2.5), tgt, 2, 150, (.75, .85, 1)); area((0, 4, 4.5), tgt, 3, 300, (1, .85, .8)); area((0, -6, .3), tgt, 3, 45, (1, 1, 1))
    bg.inputs[0].links and wt.links.remove(bg.inputs[0].links[0]); bg.inputs[0].default_value = (.9, .8, .95, 1); bg.inputs[1].default_value = .35
    scene.render.film_transparent = True
if args.view.startswith('prop-'): prop(args.view[5:])

# ---------------------------------------------------------------- render
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'METAL'):
    try: prefs.compute_device_type = kind
    except TypeError: continue
    prefs.get_devices()
    for d in prefs.devices: d.use = d.type == kind
    break
c = scene.cycles
c.device = 'GPU'; c.samples = args.samples; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02
c.use_denoising = True
try: c.denoiser = 'OPTIX'
except TypeError: pass
c.max_bounces = 7; c.diffuse_bounces = 3; c.glossy_bounces = 4; c.volume_bounces = 0; c.sample_clamp_indirect = 6; c.caustics_reflective = False
r = scene.render
r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
r.use_persistent_data = True; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA' if args.view.startswith('prop-') else 'RGB'; r.use_motion_blur = False
scene.view_settings.view_transform = 'Khronos PBR Neutral'; scene.view_settings.exposure = 0.0
os.makedirs(args.out, exist_ok=True)
if args.view:
    r.filepath = os.path.join(args.out, args.view + '.png'); bpy.ops.render.render(write_still=True)
else:
    span, _, step = args.frames.partition(':'); a, _, b = span.partition('-')
    for f in range(int(a), int(b or a)+1, int(step or 1)):
        scene.frame_set(f); r.filepath = os.path.join(args.out, f'{f:04d}.png'); bpy.ops.render.render(write_still=True)
