---
name: blender-shorts
description: Make short animated films (10-60 s) in Blender entirely from Python with Claude: a character gag, a Pixar-style mini short, a mascot animation or a product reveal. Use when asked for a Blender video, a 3D or Pixar-style short, a mascot animation, a 3D render, or to run a viral "Claude + Blender" prompt.
---

# Blender shorts with Claude

A workflow for short films (10-60 s) built 100% from Python and rendered headless by Blender. It was learned by making real shorts on an Apple M4 Pro Mac with Blender 5.3. The deep reference, with every bpy gotcha, look-dev and render setting, is `references/playbook.md`. Read its TL;DR before writing code, and the section you need while you work.

## The order (never skip a step)

1. **Story first, in words.** One gag, or one tiny arc, in 1-3 sentences. Get a yes before building anything.
2. **Build the scene from one Python script.** Nothing is hand-edited in the UI. Use real sizes in metres, bevel every edge, put texture or bump on every surface, and use real assets (Poly Haven) for desks, walls and floors.
3. **Key poses as stills.** Render 3-9 stills as a contact sheet, look at it yourself, fix it, then show it.
4. **Fast draft video, always.** EEVEE, 50% resolution, on twos, JPEG frames, with real sound placed. It takes about 30 s to 4 min. People often change their minds after seeing motion, so never start with the slow render.
5. **Final only after an OK.** Use Cycles on the GPU. Say how long it will take up front.
6. **Finish:** frames go through ffmpeg (H.264 CRF 15, yuv420p, bt709), with light grain and vignette added in ffmpeg. Export a full-quality file plus a small one for phones.

## Fast final settings that looked the same (~7 s/frame at 1080p on an M4 Pro)
```python
S.render.use_persistent_data = True
S.cycles.samples = 40; S.cycles.adaptive_threshold = 0.05
S.cycles.max_bounces = 4; S.cycles.diffuse_bounces = 2
S.cycles.glossy_bounces = 2; S.cycles.transmission_bounces = 2
S.cycles.denoiser = 'OPENIMAGEDENOISE'; S.cycles.denoising_prefilter = 'ACCURATE'
```
- A 135-frame shot took 15.5 min with these settings. The first attempt with heavier settings ran at 16 s/frame.
- A 480-frame Pixar-style short took about 11.7 s/frame, 1 h 46 min in total. For anything over ~20 s at 1080p, give a time estimate or use cloud GPUs (playbook section 5).
- The first Cycles frame after launching Blender compiles the Metal kernels (minutes). Render one tiny warm-up frame before timing anything.
- `scripts/render_frames.py` renders any frame list or range, skips frames already done, and logs the time per frame: `blender -b scene.blend -P render_frames.py -- <outdir> 1-480 40 100`.

## Motion rules
- **One joke with pauses beats many beats.** Too many beats with no holds reads as "basic". Use holds, a look at the camera, anticipation, a reaction, then a small topper.
- **Real gravity.** Hops follow parabolas (an effective g of about 2.6 m/s² feels right at toy scale), with a 4-frame crouch and a hard squash on landing. Never floaty sine-wave hops.
- **Key every frame from Python** for characters, and set interpolation explicitly (playbook section 2).
- Blinks and small eye moves sell "alive". Wide stunned eyes make a good reaction.
- Eyelids that close fully can look like goggles, so keep the lid shapes soft. An object that hops with nothing pushing it reads as odd. Faint light shafts look washed out, so commit to the light or drop it.

## Look
- Toy-paint character: Principled BSDF with roughness about 0.48, coat 0.25 and a fine noise bump. Glossy eyes (roughness 0.08, coat 1.0). Under AgX, dim the lights if a saturated colour shifts. Don't change the colour.
- Screens: an emission texture of the real UI (strength about 1.0) under a glossy coat.
- One motivated key light plus a weak cool fill. Low camera, long lens (50-85 mm), shallow focus on the eyes.
- AgX with the look `'AgX - Medium High Contrast'` (use the full name).
- What tends to look cheap: HTML/CSS or Three.js fake 3D, painterly filters, glitchy pixel effects, fake keyboards, blank paper cards.

## Sound
- **Real recordings only**, quiet, and only where something is touched (keys, taps, paper). Synth beeps sound cheap.
- For a deep, tactile feel, pitch hits down 3-5 semitones and low-pass them. Pixabay and Mixkit have free real foley.
- Cut each hit at its onset, then place it from a cue sheet in film seconds (`scripts/mix_cues.py`). Add a score only if the story needs one. Mix to about -14 LUFS.

## Files
- `scripts/example_sprout_build.py`: a full character short built entirely from code (a seedling in a pot, a storm, a sunbeam, a bloom).
- `scripts/render_frames.py`: a frame renderer that can resume.
- `scripts/mix_cues.py`: real-foley hit extraction and cue-sheet mixing.
- Never run two heavy renders at once on a laptop. One at a time, plus small test renders.

## Posting a Blender video
- Be honest in the caption: say what was built from code, what was downloaded, and how long the render took. "Not Pixar yet" style honesty does better than overclaiming.
- If it copies a viral prompt, quote the **main** viral post (not the reply that holds the prompt), and credit the prompt's author.

## Keep it growing
After every Blender job, add what worked or didn't to this file, and add technical findings to `references/playbook.md`.
