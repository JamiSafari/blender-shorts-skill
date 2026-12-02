# blender-shorts

A Claude skill for making short animated films (10-60 s) in Blender, built entirely from Python and rendered headless.

<p align="center"><img src="examples/clawd-typing.gif" width="300" alt="A small orange 3D Clawd typing on a laptop keyboard, made in Blender from Python"></p>

<p align="center"><em>Made with this skill: an 11-second Clawd gag, built and rendered in Blender entirely from Python. <a href="examples/clawd-typing.mp4">Full-quality video with sound</a>.</em></p>

It's everything learned making real shorts with Claude Code and Blender 5.3 on a Mac: the order of work (story, stills, fast draft, then the final render), render settings that cut final renders in half without losing quality, motion rules (real gravity, one joke with pauses), toy-paint materials, real-foley sound, and a 600-line playbook of Blender 5.x Python gotchas.

## Install

**Claude Code:** copy the `blender-shorts` folder into `~/.claude/skills/`.

```bash
git clone https://github.com/JamiSafari/blender-shorts-skill
cp -R blender-shorts-skill/blender-shorts ~/.claude/skills/
```

**Claude app (claude.ai / desktop):** zip the `blender-shorts` folder, then go to Settings → Capabilities → Skills → Upload.

You need [Blender](https://www.blender.org/download/) (5.x) and ffmpeg (`brew install ffmpeg`).

## Use

Ask Claude something like "make a 15-second Blender short of a robot that's scared of a vacuum" and the skill loads on its own.

## What's inside

- `SKILL.md`: the workflow and rules
- `references/playbook.md`: the deep reference (bpy 5.x gotchas, look development, animation, speed, sound, assets)
- `scripts/`: a full character short built from code, a frame renderer that can resume, and a real-foley sound mixer
