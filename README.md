# 🌙 ASCII Scenes

Animated night landscapes drawn entirely with **text characters**, rendered in real time with Python, NumPy and Pygame.

## Midnight Beach
A full moon over the sea. Its reflection glitters along a path that widens as the waves come toward you, and the tide washes gently in and out over the sand.

![Midnight Beach](midnight_beach.gif)

## Daisy Field
A moonlit field of daisies swaying in the wind under drifting clouds, with fireflies blinking and the field slowly moving toward you.

![Daisy Field](daisy_field.gif)

## How it works
| Step | Idea |
|---|---|
| Scene in color | Every character cell gets an RGB color from math: sky gradients, value noise and fBm for clouds, grass and wind, and perspective depth `z = h / (y − horizon)` for the ground and sea. |
| Color → character | Brightness picks a character from a ramp such as ` .:-=+*#%@`. Each region gets its own ramp (the sea uses horizontal strokes `- ~ =`). |
| Fast rendering | Each glyph is pre-rendered as a mask. The whole frame is built in one NumPy operation, `glyph_mask[idx] × color`, then blitted with `pygame.surfarray`. No per-character drawing. |
| Waves | A sum of moving sines plus noise. The slope toward the viewer lights up crests and drives the moon glitter. |
| Moon | A smooth anti-aliased disc drawn at pixel resolution on top of the ASCII, with a soft halo. |

## Run it
```bash
pip install -r requirements.txt
python midnight_beach.py
python daisy_field.py
```

| Key | Action |
|---|---|
| `Space` | Pause / resume |
| `S` | Save a screenshot |
| `R` | New field layout (daisy field) |
| `Esc` | Quit |

Every setting (colors, moon position, wave height, tide, wind, number of daisies...) is at the top of each file.

## Tech
Python · NumPy · Pygame · procedural noise · perspective projection

---
Made by **Shahad Alharbi**
