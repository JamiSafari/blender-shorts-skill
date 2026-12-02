# Blender + Claude Code playbook (short social video)

For: 4:5 and 9:16 clips, 10-60 s, built by Claude in Python, rendered by Blender 5.3 headless on an Apple M4 Pro Mac (20-core Metal GPU). You direct; Claude writes every script.

Checked on 2026-12-01 against Blender 5.3.0 (build 2026-11-10). Lines marked **[tested]** were run on a real Mac. Lines marked **[unverified]** come from docs, other people's write-ups or memory and have not been run here.

---

## TL;DR: the 25 rules

1. **Run headless, always the same way:** `Blender -b --factory-startup --python shot.py -- --mode draft`. `--factory-startup` means your own preferences can't change the result. [tested]
2. **One script makes the whole scene from nothing.** Nothing is hand-edited in the UI. If a shot is wrong, fix the script and run it again.
3. **One master clock.** A shot list (JSON or Python dict) in film seconds drives cameras, animation, screen textures and sound cues. Frame = seconds × 24.
4. **Real sizes in metres.** A toy is 5-7 cm, a laptop is 35.6 cm wide, a desk is 74 cm high. Light power, depth of field and physics only behave when sizes are real.
5. **"A plain coloured box is not a wall; a plain plane is not a floor"** (Riley Brown's rule). Every surface gets a bevel, a texture or a bump.
6. **Bevel every edge** by 0.3-0.7 mm for small props (up to ~1 cm for a 12 cm hero block), 3 segments. Sharp CG edges are what make a render look cheap.
7. **Engine names in 5.x are `CYCLES`, `BLENDER_EEVEE` and `BLENDER_WORKBENCH`.** `BLENDER_EEVEE_NEXT` is gone and raises an error. [tested]
8. **The AgX look needs its full name:** `'AgX - Medium High Contrast'`, not `'Medium High Contrast'`. [tested]
9. **`action.fcurves` no longer exists in 5.x.** Reach F-curves through the channelbag (snippet in section 2). [tested]
10. **Set keyframe interpolation explicitly** on `keyframe_points` after you key. The preference `keyframe_new_interpolation_type` did **not** affect `keyframe_insert()` in a headless factory-startup run. [tested]
11. **`transform_apply()` applies location, rotation AND scale by default.** Always pass all three flags. [tested]
12. **Call `bpy.context.view_layer.update()` before reading `matrix_world`** of something you just moved. Without it you read the old value. [tested]
13. **Materials already have a node tree in 5.x.** Don't set `use_nodes` (it is deprecated, removal planned for 6.0). [tested]
14. **Compositor nodes take their settings as input sockets** in 5.x (`glare.inputs["Type"].default_value = 'Bloom'`), and there is no Composite node: the tree ends in a Group Output. [tested]
15. **The first Cycles render on a fresh Blender compiles Metal kernels:** one 2160×2700 frame took 216 s cold and 27.7 s warm. Render one tiny warm-up frame before timing anything. [tested]
16. **Draft in EEVEE at 50 %, on twos, JPEG:** 12 frames at 1080×1350 in 11.6 s total on the M4 Pro. [tested]
17. **Final frames in Cycles: adaptive sampling (threshold 0.02), OpenImageDenoise with albedo + normal passes, persistent data on.**
18. **Render frames to JPEG q96 (or PNG), never straight to MP4.** A crash then costs one frame, not the whole clip, and you can re-render single frames.
19. **Long or 4K jobs go to RunPod**, every Nth frame per pod. Riley's 59 s 4K film cost $5.75 on 10 GPUs; his M4 Pro did 70-90 s per 4K frame.
20. **Don't toggle `hide_render` per frame.** It rebuilt the scene each frame and made renders about 5× slower for Riley. Park unused objects 500 m below the floor instead.
21. **Key every frame from Python** for character motion (hops, squash, blinks). It's predictable, every cut is exact, and it doesn't depend on interpolation.
22. **One motivated key light** (window, lamp or screen) plus a weak cool fill. If a brand colour shifts under AgX, turn the light down; don't change the colour.
23. **Low camera, long lens, shallow focus:** camera 1-8 cm above the surface, 50-85 mm, f/2.8-5.6, focus on the eyes or front face, not the object centre.
24. **Sound is real recordings placed by a cue sheet,** mixed to -14 LUFS. No synth beeps.
25. **Check your own work:** after each script change, render a contact sheet of 6-9 small stills and look at it before rendering the full shot.

---

## 1. How the best people do it

### Riley Brown: "The Edge" (59 s) and "The Fable of Clawd" (2 min 19 s)
Source: his making-of pages (claude.ai/artifact/QGWUAjRrzRzZWGcQzSMLfa and claude.ai/artifact/BkA6dzdGMx796WymCFpRyZ).

**The Edge** came from one plain-English message ("make a room in blender, have a laptop... cutaway shots, close ups of typing... make it REALLY good, use runpod to render"). The pipeline:
- **A, screen:** the laptop UI is a web page with one entry point, `render(t)`, so it draws the same picture for any film time. A headless browser saved 1,345 PNGs at 2560×1656, which became the emission texture on the laptop screen under a glossy coat. The page also reports where things sit in pixels, so cameras can aim at them.
- **B, set:** `build.py` generates everything from code: walls, desk, a MacBook with 77 separate keys, lamp, plant, Clawd. The .blend is 0.6 MB.
- **C, animation:** `anim.py` keys 13 cameras, sun, lamp, every key press and Clawd on **every one of the 1,329 frames**.
- **D, render:** Cycles + OptiX on 10 RunPod pods (2× RTX 5090 at 12 s/frame, 8× RTX 4090 at 15-18 s/frame). 51 min wall clock, $5.75. **The M4 Pro managed 70-90 s per 4K frame.**
- **E, finish:** a Python compose script adds halation, vignette, grain and titles; the sound mix lands at -14 LUFS.
- One file, `typing.json`, holds the time of all 50 typed characters. The web page, the Blender key presses and the click sounds all read it, so a key drops on the same frame its letter appears.

**Clawd** (52 shots, 3,220 frames at 4K, one evening and night, ~$21):
- One shot list is the master clock. Each shot gets its own block of frames about 1,000 apart, so motion blur never smears across a cut.
- The cast is modelled once in a shared file with **pose functions** ("Clawd at this spot, facing this way") and stock moves (hop, run, blink, waddle).
- Seven parallel builder agents froze the Mac. **The rule became: at most 2 builders at a time, tiny test renders only, full-quality frames in the cloud.** About 110 contact sheets were made.
- Sound took three passes. The first, music-led mix was too loud. The final is mostly real effects with a faint music bed, placed by a 217-line cue sheet. One wooden-block recording, pitch-shifted per surface, is every footstep.
- Pitfalls: an Euler angle flipped sign between frames and motion blur turned the shot milky (now a script checks for rotation jumps); bright lamps turned the orange Clawd pink, so the lamps were dimmed; slow pods (50+ s/frame) were swapped out.
- Settings, copied into this playbook: Cycles, samples 64 for sunny exteriors and 112-176 for interiors, adaptive 0.02, OIDN with albedo+normal, max bounces 7 (diffuse 4, glossy 4, transmission 6, transparent 12), indirect clamp 6, caustics off, filter glossy 0.6, motion blur 0.5 shutter, AgX Medium High Contrast, JPEG q96, persistent data on.
- Toy paint: Principled BSDF, roughness 0.48, coat 0.25 (coat roughness 0.3), fine noise bump at scale 900. Eyes: roughness 0.08, coat 1.0.
- Finish: warm halation on highlights above 185/255, S-curve, 20 % vignette, shadow-weighted grain that changes every frame, H.264 CRF 15, yuv420p, BT.709.

### Blender MCP (ahujasid/blender-mcp, now "MCP for Blender")
- An add-on runs a socket server inside a **live, open Blender**; an MCP server connects Claude to it. Install with `uvx mcp-for-blender setup`, then in the viewport press N → MCP tab → Start.
- Tools: `execute_blender_code` (runs any Python), `look` (viewport/camera screenshots so Claude can check its work), `get_scene_info`, Poly Haven / Sketchfab / Poly Pizza search and import, and paid 3D generators (Rodin, Tripo, Hunyuan3D, Meshy).
- Pitfalls: Poly Haven downloads run on Blender's main thread and freeze it (use 1k/2k); big requests time out, so break them up; the socket has no authentication (keep it on localhost); telemetry is on by default (`DISABLE_TELEMETRY=true`).
- **When to use which:** use MCP for interactive look development, when you want to watch the viewport and say "warmer, lower". Use **headless scripts for anything that ships**: they can be repeated, diffed, run in parallel and sent to the cloud. Riley's films are all headless scripts.


### Prompting pattern that works
1. You give the story in one message (who, where, the beat, the feeling).
2. Claude writes a shot list with times, lens, f-stop and move per shot, and shows it before building anything.
3. Build the set and cast as functions; render a 9-still contact sheet; look at it; fix.
4. Animate. Draft in EEVEE on twos, as JPEGs, then make an MP4 with ffmpeg to review.
5. Do the final in Cycles (locally if ≤ 15 s at 1080p, otherwise RunPod), then post and sound.

---

## 2. bpy gotchas in 4.x / 5.x

**Engines and colour** [tested]
```python
scene.render.engine = 'BLENDER_EEVEE'        # NOT 'BLENDER_EEVEE_NEXT' (error in 5.x)
scene.render.engine = 'CYCLES'
vs = scene.view_settings
vs.view_transform = 'AgX'                    # Filmic is the older option; AgX is the default since 4.0
vs.look = 'AgX - Medium High Contrast'       # options: 'AgX - Punchy', '- High Contrast', '- Base Contrast', '- Low Contrast', ...
```
Note: on these colour settings, `bl_rna...enum_items` reads from the class and shows only `NONE`. Read the options from an error message or the docs instead.

**Metal GPU** [tested: device list on this Mac is CPU + "Apple M4 Pro (GPU - 20 cores)"]
```python
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'METAL'          # only 'NONE' and 'METAL' exist on a Mac
prefs.get_devices()
for d in prefs.devices: d.use = (d.type == 'METAL')
scene.cycles.device = 'GPU'
```
`prefs.metalrt` exists (hardware ray tracing on M3+). Try it on a heavy scene and compare times: **[unverified]** whether it helps on M4 Pro.

**transform_apply** [tested: all three default to True]
```python
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
```

**matrix_world is stale until the view layer updates** [tested: reads (0,0,0) before, (5,0,0) after]
```python
obj.location = (5, 0, 0)
bpy.context.view_layer.update()
world_pos = obj.matrix_world.translation
```

**Layered (slotted) Actions: no `action.fcurves`** [tested]
```python
from bpy_extras import anim_utils
obj.keyframe_insert("location", frame=1)
ad = obj.animation_data
cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
for fc in cb.fcurves:                          # fc.data_path, fc.array_index
    for k in fc.keyframe_points:
        k.interpolation = 'LINEAR'             # or 'CONSTANT' for stop-motion, 'BEZIER'
```
`keyframe_insert(data_path, index=-1, frame=None, group="", options=set(), keytype='KEYFRAME')` still works on any ID or bone. **Setting `preferences.edit.keyframe_new_interpolation_type = 'CONSTANT'` had no effect on Python keys in a headless run** (keys still came out BEZIER), so always set interpolation afterwards as above.

**Materials and Principled BSDF names (5.x)** [tested]
`bpy.data.materials.new()` comes with a node tree that already has "Principled BSDF" and "Material Output". Don't touch `use_nodes`. Input names: `Base Color, Metallic, Roughness, IOR, Alpha, Normal, Diffuse Roughness, Subsurface Weight, Subsurface Radius, Subsurface Scale, Specular IOR Level, Specular Tint, Anisotropic, Transmission Weight, Coat Weight, Coat Roughness, Coat IOR, Coat Tint, Coat Normal, Sheen Weight, Sheen Roughness, Sheen Tint, Emission Color, Emission Strength, Thin Film Thickness, Thin Film IOR, Thin Wall`. The old names (`Subsurface`, `Specular`, `Clearcoat`, `Transmission`, `Emission`) are gone since 4.0. Worlds also come with a node tree ("Background").

**Compositor (5.x)** [tested]
- `scene.node_tree` is gone. Build a `CompositorNodeTree` node group, give it an output socket, end in `NodeGroupOutput`, then set `scene.compositing_node_group = ng`. This works in 5.3 but prints a warning that it will be removed in 6.0; the replacement is `scene.compositor_effects.new(name, effect)` **[unverified usage]**.
- `CompositorNodeComposite` and `CompositorNodeMixRGB` don't exist. Use `ShaderNodeMix` (data_type `'RGBA'`) inside the compositor.
- Node options are now sockets: `Glare.inputs["Type"/"Quality"/"Threshold"/"Strength"/"Size"/"Tint"]`, `Lensdist.inputs["Distortion"/"Dispersion"/"Fit"]`, `EllipseMask.inputs["Position"/"Size"]` in 0-1 frame units, `Blur.inputs["Size"]` as a vector in pixels.

**Image output and video** [tested]
```python
im = scene.render.image_settings
im.media_type = 'IMAGE'; im.file_format = 'JPEG'; im.quality = 96
# video straight from Blender (avoid for finals):
im.media_type = 'VIDEO'                     # file_format becomes 'FFMPEG'
scene.render.ffmpeg.format = 'MPEG4'; scene.render.ffmpeg.codec = 'H264'
scene.render.ffmpeg.constant_rate_factor = 'HIGH'
```
Better: frames → ffmpeg (install with `brew install ffmpeg`):
`ffmpeg -framerate 24 -i f_%04d.jpg -c:v libx264 -crf 15 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart out.mp4`
For a draft rendered on twos (only odd frame numbers exist): `ffmpeg -framerate 12 -start_number 1 -pattern_type glob -i 'f_*.jpg' -r 24 ...` keeps the timing correct.

**Image textures**
```python
img = bpy.data.images.load("/abs/path/tex.jpg", check_existing=True)
img.colorspace_settings.name = 'Non-Color'   # for roughness/normal maps; leave sRGB for colour
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img
# image sequence (screen recording as frames):
img.source = 'SEQUENCE'; tex.image_user.frame_duration = 240; tex.image_user.use_auto_refresh = True
```
Always use absolute paths in headless runs (`//` means "next to the .blend", and there may be no .blend). Image-sequence settings: **[unverified in 5.3]**.

**Rigid body** [tested: world add, passive floor, active cube, bake via override; the cube came to rest]
```python
bpy.ops.rigidbody.world_add()
rbw = scene.rigidbody_world
rbw.substeps_per_frame = 20        # default 10; raise for small/fast objects
rbw.solver_iterations = 20         # default 10; raise for stacks
rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, 120
# per object: select it, then
bpy.ops.rigidbody.object_add(type='ACTIVE')           # or 'PASSIVE' for floors
o.rigid_body.collision_shape = 'BOX'                   # default CONVEX_HULL; MESH only for passive
o.rigid_body.use_margin = True; o.rigid_body.collision_margin = 0.001  # default 0.04 m is huge at toy scale
o.rigid_body.friction, o.rigid_body.restitution = 0.6, 0.2
# keyframed start (thrown by hand, then physics takes over):
o.rigid_body.kinematic = True; o.keyframe_insert('rigid_body.kinematic', frame=10)
o.rigid_body.kinematic = False; o.keyframe_insert('rigid_body.kinematic', frame=11)
with bpy.context.temp_override(scene=scene, point_cache=rbw.point_cache):
    bpy.ops.ptcache.bake(bake=True)                    # or bpy.ops.ptcache.bake_all(bake=True)
```
- Bullet is happiest with objects from ~10 cm to a few metres. For toy-sized props either raise substeps to 20-60 or **build at 10× scale and slow time** (`rbw.time_scale`) **[unverified trade-offs]**.
- Apply scale before adding a rigid body (`transform_apply(location=False, rotation=False, scale=True)`), or collision shapes come out wrong.
- After baking, `scene.frame_set(f)` reads positions from the cache. For cloud renders, either ship the baked cache with the .blend or convert it to keyframes (`bpy.ops.rigidbody.bake_to_keyframes`) so every pod gets the same result.

**Other traps**
- `bpy.ops` that need a selection: set `bpy.context.view_layer.objects.active = obj` and `obj.select_set(True)` first. Better: use `bpy.data` (objects.new, meshes.new, bmesh), which ignores selection.
- `shade_smooth_by_angle()` replaces the old Auto Smooth (removed in 4.1).
- An OpenGL/viewport render (`bpy.ops.render.opengl`) **fails in background mode** ("no opengl context"). [tested] For quick previews use the Workbench engine with `bpy.ops.render.render(animation=True)`.
- Keep Euler rotations continuous: after computing a rotation, compare it with the previous frame and add or subtract 2π so values never jump. A jump smears motion blur.

---

## 3. Look development: premium handmade, clay, toy, editorial

**Clay (plasticine)**
- Principled: roughness 0.55-0.7, Subsurface Weight 0.1-0.2, Subsurface Radius (1, 0.45, 0.25), Subsurface Scale 0.01-0.03 m for hand-sized objects.
- Fingerprint/handmade surface: a Noise texture (scale 150-300 in Object coordinates, detail 8) → Bump (strength 0.05-0.1, distance 0.5 mm). Add a second Voronoi (scale 40, `Distance to Edge`) at low strength for thumb dents.
- Shape: a Displace modifier with a low-frequency noise texture (strength 2-4 mm) so nothing is perfectly flat. Subdivision level 2 for soft edges.

**Painted toy / vinyl** (Riley's numbers): roughness 0.48, Coat Weight 0.25, Coat Roughness 0.3, noise bump at scale 900, eyes roughness 0.08 with Coat 1.0. Bevel 0.3-0.7 mm, 3 segments.

**Paper and card**
- Base colour off-white (0.85, 0.82, 0.76), roughness 0.9, Sheen Weight 0.2.
- Fibre bump: Noise scale 600 + a Wave texture stretched along one axis for grain.
- For backlit paper, Transmission Weight 0.05-0.1 or `Thin Wall` on, so light glows through.
- Thickness 0.3-1 mm (Solidify modifier) and a 0.2 mm bevel. Real card has an edge.

**Lighting recipes**
- **Window key:** a rectangular area light 1.2×1.6 m (or a sun at 1.2-1.4° angle through a real window gap), warm (1, 0.86, 0.7), 45° side and above. Add a weak cool fill (0.75, 0.85, 1.0) at 15-25 % of the key's power from the other side.
- **Size = softness:** for a tabletop hero, a 0.5-1 m area light at 0.8-1.2 m gives soft-but-shaped shadows. Small (0.1-0.3 m) rims add edge sparkle.
- **Power at toy scale is low:** 20 W key / 4 W fill / 8 W rim at ~1.3 m was right for a 12 cm block with AgX at exposure 0. My first try at 120 W blew out to white. [tested]
- **Gobo:** put a plane with a leaf or window-blind alpha texture between the light and the set. Or, in Cycles, use a Light node tree with an Image texture on the light's emission strength **[unverified in 5.3]**.
- Put the hero in front of something darker or cooler; a background a third of a stop down reads as depth.

**Camera**
- Toy and macro: 50-85 mm on a 36 mm sensor, camera 1-8 cm above the table, f/2.8-4 on the hero, f/8-11 for wides.
- Focus with an Empty (`cam.data.dof.focus_object = empty`) placed on the eyes or the nearest face, not the object's centre. Animate the Empty to pull focus. With the focus point at the cube's centre, the front face came out soft at f/2.8. [tested]
- `dof.aperture_blades = 7` gives polygon bokeh; `aperture_ratio = 1.3` gives an anamorphic look.
- Moves: eased dolly-ins (5-15 % closer over a shot), slow orbits (≤ 30° per 5 s), no shake.

**Colour and post**
- AgX + `'AgX - Medium High Contrast'`, exposure 0, sRGB display. Use `'AgX - Punchy'` for loud social thumbnails.
- In the compositor: Glare 'Bloom', threshold 0.9, strength 0.2-0.3, warm tint (halation); Lens Distortion 0.01 with dispersion 0.01 and Fit on; vignette from Ellipse Mask → Blur → Multiply at 0.3. [tested in the starter script]
- Grain is better in ffmpeg after rendering, so it changes every frame and doesn't get denoised away: `-vf "noise=alls=6:allf=t"`.

**Stop-motion "on twos"**
- Animate at 24 fps, then either render only every 2nd frame (`scene.frame_step = 2`) and hold each one for two frames in ffmpeg, or set every key to `CONSTANT` and key every 2nd frame.
- Add 0.2-0.5 mm per-frame random jitter to location and 0.3° to rotation of hero props (a seeded random, so a re-render gives the same result). That "boil" reads as handmade.
- Leave camera moves smooth on ones. Only the puppets step.

---

## 4. Animation craft in code

**Key every frame** for characters. Write motion as `f(t)` functions and loop frames. It's deterministic, cuts are exact, and you never fight Bezier handles.

**Squash and stretch with volume preserved** [tested in starter]
```python
sx = sy = 1 / math.sqrt(sz)      # x*y*z stays 1
obj.scale = (sx, sy, sz)
```
Put the origin at the feet (`origin_set(type='ORIGIN_CURSOR')` with the cursor at the floor contact point) so a squash plants the object on the floor instead of shrinking it towards its centre.

**Hop** = anticipation squash (first 15 %, scale z 0.75) → stretch on take-off (1.15) → parabola arc `z = h·4t(1−t)` → land squash (0.8) → settle.

**Damped spring for overshoot and settle**
```python
def spring(t, freq=3.0, damping=6.0):
    """0→1 with overshoot; t in seconds since the move started."""
    return 1 - math.exp(-damping * t) * math.cos(2 * math.pi * freq * t)
# value = a + (b - a) * spring((frame - f0) / 24)
```
freq 2-4 and damping 5-8 feel toy-like; damping 12+ gives no visible overshoot.

**Easing:** `ease = t*t*(3-2*t)` (smoothstep) for camera moves; `1-(1-t)**3` (ease-out cubic) for things arriving.

**Arcs:** move along a curve, not a straight line. For a hop forward, x is linear and z is a parabola. For a head turn, add a small dip in z halfway (`-0.05 * sin(pi*t)`).

**Secondary motion:** antennas, ears and paper corners follow the body with a 2-4 frame delay plus a spring: `child_rot(f) = k * body_vel(f - 3)`.

**Eyes and blinks:** blink = scale eye z 1 → 0.1 → 1 over 4-6 frames (close in 2, open in 3). Blink every 2-5 s at random, and always before a head turn. Eyes lead the head by 2-3 frames.

**Blocky walk or waddle:** body roll ±4° at step frequency, body bob of 2 % of height at twice that frequency, feet lifted on alternate half-cycles. For a hop-walk, chain hops of 10-14 frames at 24 fps.

**F-curve modifiers vs keys:** use modifiers only for endless background motion (Noise on a floating prop, Cycles for loops): `fc.modifiers.new('NOISE')` with strength and scale [tested]. Never put a modifier on hero timing you have to match to sound.

**Physics**
- Rigid body: falling blocks, toppling stacks, "drop the product into frame". Bake, then check.
- Cloth for paper: Cloth modifier with a "Paper" setup (quality 10+, mass 0.05 kg, high bending stiffness ~5-20, collision distance 1 mm) **[unverified values]**. Bake with the point cache like rigid body.
- Geometry Nodes simulation zones (`GeometryNodeSimulationInput/Output` exist in 5.3) for confetti, coins and particles. Bake them before a cloud render.

---

## 5. Speed

**Measured on this Mac (M4 Pro, Blender 5.3)** [tested]
| Job | Result |
|---|---|
| EEVEE draft, 1080×1350, 32 TAA samples, 12 frames on twos | 11.6 s total including startup (~1 s/frame) |
| Cycles still, 1080×1350, 64 samples + OIDN, warm kernels | 3.9 s |
| Cycles final, 2160×2700, 256 adaptive + OIDN + motion blur, **first run** | 216 s (mostly Metal kernel compile) |
| Same frame, kernels warm (simple scene) | 27.7 s at 2160×2700 (4:5); 53.7 s at 2160×3840 (9:16) |
| Riley's room scene, 4K, ~192 samples | 70-90 s/frame on M4 Pro |

**Draft vs final**
- **Draft:** EEVEE, `resolution_percentage = 50`, `taa_render_samples = 16-32`, `frame_step = 2`, JPEG q85, no motion blur, no compositor.
- **Preview faster still:** Workbench engine with `render(animation=True)` gives solid-colour playblasts in seconds. OpenGL viewport render does not work headless.
- **Final local:** Cycles, `samples = 128-256`, `use_adaptive_sampling = True`, `adaptive_threshold = 0.02` (0.05 for quick reviews), OIDN with `RGB_ALBEDO_NORMAL`, `use_persistent_data = True` (keeps the BVH and textures between frames), bounces 7/4/4, `sample_clamp_indirect = 6`, caustics off.
- **Speed levers in order:** resolution (50 % is 4× faster) > samples/threshold > bounces > motion blur > DOF. Light-path cuts matter most in glass-heavy scenes.
- Tiles: Cycles X renders progressively; leave tiling at default (2048) unless memory runs out.
- **Use the right size:** 4:5 = 1080×1350 for posting, or 2160×2700 for a 4K master. 9:16 = 1080×1920 or 2160×3840. A 30 s clip at 24 fps is 720 frames; on twos, 360.

**Budget maths:** a 20 s clip = 480 frames. At ~60-90 s per 4K frame locally that's 8-12 hours; at 1080p roughly a quarter of that. So: **≤ 15 s at 1080p → render locally overnight; anything 4K or longer → RunPod.**

**RunPod:** RTX 4090 Community Cloud about $0.34/hr (Secure ~$0.69-0.89/hr), RTX 5090 a little more. Riley's way: each pod installs Blender, unpacks a 10 MB bundle plus the screen frames, renders every Nth frame, and self-destructs after 80-100 minutes. The Mac pulls finished frames every few minutes. Always render a 10-frame test first. (Check the cost before you start any paid render.)

**SheepIt** (sheepit-renderfarm.com): free, community-run; you earn points by rendering for others. Fine for non-urgent jobs; queues can be slow and the scene is shared with strangers' machines, so nothing confidential. **[unverified current limits]**

**Don't freeze the Mac:** at most 2 Blender processes at once; 1 if one is a Cycles final.

---

## 6. Sound

**Cue-sheet method**
1. Write `cues.json`: `[{ "t": 2.375, "file": "sfx/wood_block_01.wav", "gain_db": -6, "pitch": 1.1 }, ...]`, generated from the same timings that drive animation (landings, key presses, pops).
2. A Python script builds one ffmpeg command: each cue is `adelay=<ms>|<ms>`, `volume=<dB>dB`, `asetrate`/`atempo` for pitch, then `amix=inputs=N:normalize=0`.
3. Add the room tone or ambience bed (-30 to -24 dB) and an optional faint music bed. Riley's lesson: effects lead, music sits under them.

**Mix to -14 LUFS** (two-pass loudnorm)
```bash
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null -   # read measured_* values
ffmpeg -i mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=..:measured_TP=..:measured_LRA=..:measured_thresh=..:offset=..:linear=true -ar 48000 mix_14.wav
ffmpeg -i video.mp4 -i mix_14.wav -c:v copy -c:a aac -b:a 320k -shortest final.mp4
```
`linear=true` applies one static gain, so the dynamics survive (Riley did the same).

**Free SFX sources** (check each file's licence page before use)
- **Mixkit:** free licence covers commercial social and ads, no attribution. Some items are marked restricted, so check per item.
- **Pixabay sound effects:** Pixabay Content License, free for commercial use, no attribution; you can't resell the sounds on their own. Pixabay *music* sometimes triggers Content ID claims. **[unverified: current wording]**
- **Freesound:** licensed per sound. Filter to **CC0**; CC-BY needs a credit; skip CC-BY-NC for brand or affiliate content.
- **Sonniss GDC bundles** (free each year, the 2026 bundle is 7.47 GB): royalty-free, commercial, no attribution. Since 2024 the licence bans AI training, and you can't redistribute the raw files.
- Foley you record yourself on the Osmo or a phone (clicks, taps, paper) beats any library for "handmade".
- **Avoid synth beeps** made from sine waves in Python. They sound cheap. Every sound should be a real recording, pitch-shifted ±2-4 semitones for variety.

---

## 7. Assets, text and SVG

**Sources and licences**
- **Poly Haven** (polyhaven.com): HDRIs, textures and models, all **CC0**. Use 1k-2k textures for social; 4k only for macro hero surfaces. Box-project scans in Object space with blend 0.25 (Riley).
- **BlenderKit:** the free tier needs an account (it needs an account); free assets are under its royalty-free licence. **[unverified current terms]**
- **Sketchfab:** per-model licence. CC0 or CC-BY are fine (CC-BY needs a credit in the caption); skip NC/ND for commercial posts.
- **Poly Pizza:** low-poly; about 69 % is CC-BY, so filter to CC0.

**3D text**
```python
cu = bpy.data.curves.new("Title", "FONT")
cu.body = "ship it"
cu.font = bpy.data.fonts.load("/path/to/YourFont.otf")  # your brand font
cu.size = 0.05; cu.extrude = 0.006; cu.bevel_depth = 0.0008; cu.bevel_resolution = 3
cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
txt = bpy.data.objects.new("Title", cu); scene.collection.objects.link(txt)
```
Without a font load, the default is "Bfont Regular" [tested]. For per-letter animation, convert to mesh and separate by loose parts, or make one text object per letter.

**SVG to 3D (pixel mascot)** [tested: import works; scale is tiny]
```python
before = set(bpy.data.objects)
bpy.ops.import_curve.svg(filepath="/abs/mascot.svg")
parts = [o for o in bpy.data.objects if o not in before]   # don't trust the selection
for o in parts:
    o.scale = (357, 357, 357)          # a 10 px SVG square imported as 2.8 mm; scale it to your target size
    o.data.extrude = 0.00002           # [unverified] curve units, before object scale: tune by eye
    o.data.bevel_depth = 0.000005      # [unverified]
```
- Each SVG shape becomes its own curve object, with its fill colour as an `SVGMat` material. Replace those materials with your toy-paint material but keep the colours.
- For a crisp pixel mascot, it's often cleaner to **rebuild it from the pixel grid**: read the PNG/SVG grid and place one bevelled cube per pixel (`add_box`), then join. That gives real bevels and clean topology. Riley's Clawd was "measured from the logo on a grid, then built as painted blocks".

**Screen replacement (phone/laptop with a screen recording)**
- Export the recording as PNG/JPEG frames with ffmpeg (`ffmpeg -i rec.mov -vf fps=24 scr_%04d.png`). Load it as an image sequence on an Emission shader (strength 1.5-2.5) mixed with a glossy coat, so the screen glows and reflects the room.
- UV the screen plane 0-1 and match the aspect (iPhone 1179×2556, MacBook 16" 3456×2234 / lit area 345.6×223.4 mm).
- For UI that has to match animation exactly, do it Riley's way: a web page with `render(t)`, captured by a headless browser.

---

## 8. Repeatable formats for creators (AI / marketing)

1. **Clay desk explainer (the series format):** one desk set, built once and reused. A clay mascot reacts while the laptop screen plays your real screen recording. 20-40 s, 4:5. New episode = new recording + new cue sheet.
2. **Toy data charts:** bars as bevelled painted blocks that hop up to their values with spring overshoot. Numbers as 3D text. A focus pull to the winning bar. Reads instantly with the sound off.
3. **Product mockup reveal:** a phone or laptop drops onto the sweep (rigid body or keyed with a spring settle) and the screen lights up with the product. Good for product and affiliate posts.
4. **Mascot shorts:** the pixel mascot rebuilt as blocks, pose functions plus a hop/blink library, one gag per 10-15 s. The library makes each new short mostly script reuse.
5. **3D typography hooks:** your hook line as chunky extruded letters that topple or stack in (rigid body), lit like a product shot. A 3-5 s opener in front of a talking-head video.
6. **"Before/after" paper stack:** paper cards (cloth or keyed) fan out to show steps, each card with a real screenshot texture. Works for "N steps" posts.
7. **Stop-motion on twos:** any of the above rendered on twos with jitter. Halves render time and reads handmade.
8. **Night-shift time-lapse (Riley's Edge format):** a locked camera, the sun sets, the lamp clicks on, the screen works. "What my agent did overnight." Only one shot needs Cycles quality.

Keep all of these in one consistent visual style. Composite captions and graphics afterwards in your normal edit pipeline; don't bake text in Blender unless it's a 3D element.

---

## Starter script template

Tested end to end on 2026-12-01 (Blender 5.3.0, M4 Pro): the draft made 12 EEVEE JPEGs in 11.6 s, and a still mode frame was correctly exposed with a working vignette. It builds a studio sweep, a clay hero block with a squash-and-stretch hop, a warm key + cool fill + rim, an 85 mm camera with DOF on a focus Empty, AgX Medium High Contrast, Metal GPU, draft/final/still modes, frame_step 2 for drafts, JPEG output and the compositor (bloom halation, lens distortion, vignette).

Run it:
```bash
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup --python starter.py -- --mode draft --aspect 4x5  --out /abs/renders/shot01_draft/
$B -b --factory-startup --python starter.py -- --mode still --frame 24    --out /abs/renders/shot01_still/
$B -b --factory-startup --python starter.py -- --mode final --aspect 9x16 --out /abs/renders/shot01_final/ --save /abs/shot01.blend
```

```python
"""
starter.py  -  studio scene scaffold for Blender 5.3 headless on Apple Silicon.
Run:
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup \
      --python starter.py -- --mode draft --aspect 4x5 --out /path/renders/shot01/
Modes:  draft = EEVEE, 50% res, JPEG q85, every 2nd frame
        final = Cycles Metal, 100% res, adaptive + OIDN, JPEG q96
"""
import bpy, sys, math, argparse, os, time
from mathutils import Vector

# ---------- args (everything after "--") ----------
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--mode", default="draft", choices=["draft", "final", "still"])
ap.add_argument("--aspect", default="4x5", choices=["4x5", "9x16"])
ap.add_argument("--out", default="//renders/")
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=96)          # 4 s at 24 fps
ap.add_argument("--step", type=int, default=2)          # render on twos
ap.add_argument("--frame", type=int, default=1)         # for --mode still
ap.add_argument("--save", default="")                   # optional .blend path
args = ap.parse_args(argv)

# ---------- clean slate ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
FPS = 24

# ---------- helpers ----------
def mat_principled(name, color, rough=0.5, coat=0.0, sss=0.0, bump_scale=0.0, bump_strength=0.0):
    m = bpy.data.materials.new(name)          # 5.x: node tree exists already, no use_nodes needed
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = 0.3
    p.inputs["Subsurface Weight"].default_value = sss
    p.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
    p.inputs["Subsurface Scale"].default_value = 0.02     # metres; small for toy-sized objects
    if bump_strength > 0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = bump_scale
        nz.inputs["Detail"].default_value = 8.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump_strength
        bp.inputs["Distance"].default_value = 0.0005
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], p.inputs["Normal"])
    return m

def add_box(name, size, loc, mat=None, bevel=0.004):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    # apply ONLY scale so bevel width is in real metres (location/rotation untouched)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, 'ANGLE'
    bpy.ops.object.shade_smooth_by_angle()             # 4.1+: replaces auto smooth
    if mat:
        o.data.materials.append(mat)
    return o

def area_light(name, loc, target, power, size, color=(1, 1, 1), shape='RECTANGLE', size_y=None):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy, d.color, d.shape = power, color, shape
    d.size = size
    if shape in ('RECTANGLE', 'ELLIPSE'):
        d.size_y = size_y or size
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = loc
    aim(o, target)
    return o

def aim(obj, target):
    direction = Vector(target) - Vector(obj.location)
    obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# ---------- set: sweep (cyclorama) + table ----------
cream = mat_principled("Cream", (0.80, 0.70, 0.58), rough=0.85)
clay  = mat_principled("Clay", (0.78, 0.33, 0.20), rough=0.55, sss=0.15,
                       bump_scale=180.0, bump_strength=0.08)

# photo-studio sweep: floor -> quarter-circle cove -> back wall, built with bmesh
import bmesh
sweep = bpy.data.objects.new("Sweep", bpy.data.meshes.new("Sweep"))
scene.collection.objects.link(sweep)
bm = bmesh.new()
W, D, H, R = 4.0, 3.0, 2.5, 0.6          # width, floor depth, wall height, cove radius (m)
profile = [(-D, 0.0)]
for i in range(13):
    a = math.radians(90 * i / 12)
    profile.append((R * math.sin(a), R - R * math.cos(a)))
profile.append((R, H))
verts_l, verts_r = [], []
for (y, z) in profile:
    verts_l.append(bm.verts.new((-W / 2, y, z)))
    verts_r.append(bm.verts.new((W / 2, y, z)))
for i in range(len(profile) - 1):
    bm.faces.new((verts_l[i], verts_r[i], verts_r[i + 1], verts_l[i + 1]))
bm.to_mesh(sweep.data)
bm.free()
sweep.data.materials.append(cream)
sweep.location = (0, 0.4, 0)
for poly in sweep.data.polygons:
    poly.use_smooth = True

hero = add_box("Hero", (0.12, 0.12, 0.12), (0, 0, 0.06), clay, bevel=0.012)

# ---------- lights: one motivated warm key + cool fill + rim ----------
key  = area_light("Key",  (-0.9, -0.7, 1.0), (0, 0, 0.06), power=20, size=0.8,
                  color=(1.0, 0.86, 0.70))
fill = area_light("Fill", (1.2, -0.9, 0.5),  (0, 0, 0.06), power=4,   size=1.5,
                  color=(0.75, 0.85, 1.0))
rim  = area_light("Rim",  (0.6, 0.9, 0.7),   (0, 0, 0.08), power=8,   size=0.3,
                  color=(1.0, 0.95, 0.9))

# world: dim neutral so shadows aren't pure black
world = bpy.data.worlds.new("World")
scene.world = world
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.05, 0.05, 0.06, 1)
bg.inputs["Strength"].default_value = 0.15

# ---------- camera: macro-ish, low, shallow DOF ----------
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 85
cam_data.sensor_width = 36
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 2.8
cam_data.dof.aperture_blades = 7
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (0.0, -1.1, 0.14)            # low angle, just above table height
aim(cam, (0, 0, 0.07))
focus = bpy.data.objects.new("Focus", None)
scene.collection.objects.link(focus)
focus.location = (0, -0.06, 0.07)        # front face, not object centre
cam_data.dof.focus_object = focus           # animate the Empty for focus pulls
scene.camera = cam

# ---------- simple test animation: hop with squash/stretch ----------
def key_hop(obj, f0, height=0.12, dur=12):
    base_z = obj.location.z
    for f in range(f0, f0 + dur + 1):
        t = (f - f0) / dur
        z = base_z + height * 4 * t * (1 - t)              # parabola arc
        sy = 1.0
        if t < 0.15:    sy = 1 - 0.25 * math.sin(t / 0.15 * math.pi)   # anticipation squash
        elif t < 0.5:   sy = 1 + 0.15 * math.sin((t - 0.15) / 0.35 * math.pi)  # stretch
        elif t > 0.9:   sy = 1 - 0.2 * math.sin((t - 0.9) / 0.1 * math.pi)     # land squash
        sx = 1 / math.sqrt(sy)                               # volume preservation
        obj.location.z = z
        obj.scale = (sx, sx, sy)
        obj.keyframe_insert("location", frame=f, index=2)
        obj.keyframe_insert("scale", frame=f)

# pivot at the feet: put origin on bottom face so squash plants on the floor
bpy.context.view_layer.objects.active = hero
scene.cursor.location = (0, 0, 0)
bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
hero.location.z = 0.0
key_hop(hero, 12, height=0.12, dur=14)

# ---------- render settings ----------
r = scene.render
if args.aspect == "4x5":
    r.resolution_x, r.resolution_y = 2160, 2700
else:
    r.resolution_x, r.resolution_y = 2160, 3840
r.fps = FPS
scene.frame_start, scene.frame_end = args.start, args.end
scene.frame_step = args.step if args.mode == "draft" else 1

vs = scene.view_settings
scene.display_settings.display_device = 'sRGB'
vs.view_transform = 'AgX'
vs.look = 'AgX - Medium High Contrast'
vs.exposure = 0.0

def setup_metal():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type == 'METAL')          # GPU only; CPU+GPU is usually slower on M-series
    scene.cycles.device = 'GPU'

if args.mode == "draft":
    r.engine = 'BLENDER_EEVEE'               # 4.2+ name; BLENDER_EEVEE_NEXT no longer exists in 5.x
    r.resolution_percentage = 50
    scene.eevee.taa_render_samples = 32
    scene.eevee.use_raytracing = True
    img = r.image_settings
    img.file_format = 'JPEG'
    img.quality = 85
else:
    r.engine = 'CYCLES'
    setup_metal()
    r.resolution_percentage = 100
    c = scene.cycles
    c.samples = 256
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 7, 4, 4
    c.transmission_bounces, c.transparent_max_bounces = 6, 12
    c.sample_clamp_indirect = 6.0
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 0.6
    r.use_persistent_data = True
    img = r.image_settings
    img.file_format = 'JPEG'
    img.quality = 96
r.use_motion_blur = args.mode != "draft"
r.motion_blur_shutter = 0.5
r.film_transparent = False

# ---------- compositor: glare (halation), lens distortion, vignette ----------
def build_compositor():
    ng = bpy.data.node_groups.new("Post", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    N, L = ng.nodes, ng.links
    rl   = N.new("CompositorNodeRLayers")
    gl   = N.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = 'Bloom'
    gl.inputs["Threshold"].default_value = 0.9
    gl.inputs["Strength"].default_value = 0.25
    gl.inputs["Size"].default_value = 0.5
    gl.inputs["Tint"].default_value = (1.0, 0.75, 0.55, 1.0)   # warm halation
    ld   = N.new("CompositorNodeLensdist")
    ld.inputs["Distortion"].default_value = 0.01
    ld.inputs["Dispersion"].default_value = 0.01
    ld.inputs["Fit"].default_value = True
    em   = N.new("CompositorNodeEllipseMask")
    em.inputs["Size"].default_value = (0.9, 0.9)
    bl   = N.new("CompositorNodeBlur")
    bl.inputs["Size"].default_value = (300, 300)
    mix  = N.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
    mix.inputs["Factor"].default_value = 0.35            # vignette strength
    out  = N.new("NodeGroupOutput")
    L.new(rl.outputs["Image"], gl.inputs["Image"])
    L.new(gl.outputs["Image"], ld.inputs["Image"])
    L.new(ld.outputs["Image"], mix.inputs[6])            # A (RGBA)
    L.new(em.outputs["Mask"], bl.inputs["Image"])
    L.new(bl.outputs["Image"], mix.inputs[7])            # B (RGBA)
    L.new(mix.outputs[2], out.inputs[0])                 # Result (RGBA)
    scene.compositing_node_group = ng   # works in 5.3; deprecated, slated for removal in 6.0
    r.use_compositing = True

if args.mode != "draft":
    build_compositor()

# ---------- output + go ----------
out = args.out if args.out.endswith("/") else args.out + "/"
r.filepath = out + "f_####"
if args.save:
    bpy.ops.wm.save_as_mainfile(filepath=args.save)

t0 = time.time()
if args.mode == "still":
    r.engine = 'CYCLES'; setup_metal(); scene.cycles.samples = 64
    r.resolution_percentage = 50
    scene.frame_set(args.frame)
    r.filepath = out + f"still_{args.frame:04d}.jpg"
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
print(f"RENDER DONE in {time.time() - t0:.1f}s")
```

Next steps for this template: swap the hero block for the cast file (pose functions), drive frames from a shot-list JSON, and add a `--frames 1,24,48,...` contact-sheet mode that tiles stills with ffmpeg `tile=3x3`.
