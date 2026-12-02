# blender-shorts

A Claude skill for making short animated films (10-60 s) in Blender, built entirely from Python and rendered headless.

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
