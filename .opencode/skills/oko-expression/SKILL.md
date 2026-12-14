---
name: oko-expression
description: Animate Oko mascot expressions like a teacher explaining to students in OLYPHANTS pemantik videos. Use whenever Oko appears in a scene or video — expression choreography (brows, pupils/gaze, head tilt, arm gestures, mouth talk/smile states), continuous on-screen presence, and canonical shape fidelity.
license: MIT
---

# Oko Expression

Oko is the on-screen teacher in every pemantik video: he explains the material to the audience and also plays inside the story. Expressions carry the explanation — the mouth is only one part of the performance.

## Canonical source (never redraw)

- Base artwork: `pemantik/templet/maskot-canonical.svg` (animated canonical) or `pemantik/templet/oko-statis.svg` (static base). Copy it **exactly** — same proportions, palette, and internal shapes. Never redraw, restyle, or resize internal parts.
- You may only wrap it in an outer transform (position / proportional scale) and animate its classes: `.tubuh` (body), `.pupil`, `.kelopak`, `.senyum`, `.bicara`, `.mulut`, plus arm groups you add with ids.
- Standalone `.svg` files: also load the `svg-creator` skill (CSS-independent files). Inline scene SVG inside HTML video: CSS animation is allowed per Kitab 30 §8 — this skill governs Oko's classes, the Kitab governs everything else.

## Presence rule (non-negotiable)

- Oko must stay **visible continuously from the first frame to the last** in every scene. He may move or resize between scenes, but he is never hidden, off-screen, or faded out as a whole. A scene where Oko is absent is a defect, even if the narration still plays.

## Expression map (teacher explaining)

| Moment | Face | Head / body | Arms |
|---|---|---|---|
| Hook / big question | Brows raised, pupils widened toward audience | Slight head tilt, lean in a little | One arm raised, open palm toward audience |
| Explaining a step | One brow raised, calm focus | Small nods; pupils glance at the visual being explained, then back to audience | Pointing hand tracks the referenced object; gesture lands on the key word |
| Enumeration / listing | Attentive, pupils steady | Gentle side-to-side tilt per item | Counting or open-palm gestures, one beat per item |
| Serious / important warning | Brows lowered and angled, steady pupils | Still head, no tilt | Arms down or spread low, grounded |
| Comparison / balance | Neutral-curious, gaze shifts between the two sides | Head tilts alternately | Both arms open, alternating slight raises |
| Reveal / success | Happy arc eyes, big smile | Small bounce, chin up | Both arms up or a short wave |
| Outro / teaser | Smile, warm gaze to audience | Friendly nod | Wave once or twice, decaying |

## Mouth (sync to narration, never frozen)

- While Oko's narration line is actually playing: show `.bicara`/`.mulut` (mouth open, oscillating scaleY ~0.26s or rx/ry morph), hide `.senyum`.
- Between lines / pauses: show `.senyum`, hide `.bicara`. Never leave the talking mouth frozen open through a silence longer than ~0.6s.
- Drive the switches from the real per-line audio durations (ffprobe): segment boundaries must match the wav/mp3 start times used in the final mix timing.

## Motion quality

- Animate transforms only (translate/rotate/scale) with correct `transform-box: fill-box` origins: arm roots at the shoulders, pupils around eye center, head pivot at bottom-center of the body group.
- Stagger the layers like a living teacher: breathing body slow, head follows gaze with a lag, arms lag a touch behind the head (follow-through), brows/eyelids fastest.
- Blink occasionally (~every 4s) via the kelopak, except in the happy-eyes state where the arcs replace open eyes.
- Keep one motion language per video (same easing family as the scene animation), use anticipation before big gestures, and respect `prefers-reduced-motion` (disable idle loops; keep mouth state swaps).

## Verification loop

Before finishing a video: render frames at scene starts and middles (svg_render tool or browser screenshots at 0/1/2/4s inside a talking segment) and confirm — Oko is in every frame; the expression matches the narration context (question vs explanation vs reveal); the mouth is open only while its line plays; hands gesture toward what the line references. Any frame failing these checks is a defect to fix before final render.
