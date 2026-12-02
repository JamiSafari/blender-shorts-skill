# blender -b sprout.blend -P render.py -- <outdir> <frames: "1,50,100" or "1-480"> <samples> <pct> [eevee]
import bpy, sys, os, time
a = sys.argv[sys.argv.index("--") + 1:]
outdir, fr, samples, pct = a[0], a[1], int(a[2]), int(a[3])
eevee = len(a) > 4 and a[4] == "eevee"
step = int(a[5]) if len(a) > 5 else 1
scn = bpy.context.scene
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'METAL'; prefs.get_devices()
for d in prefs.devices: d.use = (d.type == 'METAL')
scn.cycles.device = 'GPU'
scn.cycles.samples = samples
scn.render.resolution_percentage = pct
if eevee:
    for eng in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            scn.render.engine = eng; break
        except Exception: pass
frames = []
for part in fr.split(","):
    if "-" in part:
        s, e = part.split("-"); frames += list(range(int(s), int(e) + 1, step))
    else:
        frames.append(int(part))
os.makedirs(outdir, exist_ok=True)
t0 = time.time()
for f in frames:
    p = os.path.join(outdir, "f%04d.png" % f)
    if os.path.exists(p): continue
    scn.frame_set(f)
    scn.render.filepath = p
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print("FRAME %d %.1fs" % (f, time.time() - t), flush=True)
print("TOTAL %.1fs" % (time.time() - t0))
