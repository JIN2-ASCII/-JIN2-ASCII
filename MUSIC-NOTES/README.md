# MUSIC NOTES

A Staff in the Dark · ASCII Code Art · JIN2, 2026

![MUSIC NOTES](images/preview.gif)

## Artist's Note

A five-line staff unrolls out of the dark and comes toward you like a road.
Notes ride it, each at its own speed, bouncing to the beat.
They grow out of the far end, catch the light and fly past the screen.

| unroll | ride | fly by |
|---|---|---|
| ![](images/01_unroll.png) | ![](images/02_ride.png) | ![](images/03_fly_by.png) |

## Technology

Python · NumPy · Pillow · pygame-ce

## Creative Process

1. Road: the staff is a curve in 3D that bends, rises and tilts, with five lines side by side across it.
2. Lines: each staff line is laid on the letter grid one letter thick, so the five lines never merge.
3. Notes: heads, stems, flags and beams built from points that keep the way their surface faces.
4. Light: notes have thickness, a bright front, a darker side and a small shine on the head.
5. Motion: every note rides at its own speed, hops to the beat, squashes on landing and flies past.

## Technical Concepts

Perspective projection · moving road frame with roll · surface normals and specular light
Extruded point layers · depth sorting · brightness to letter mapping · seamless loop

## Source Code

The full Python source is free and included in this folder.

```
pip install -r requirements.txt
python music_notes.py
```

Space pause, R restart, S screenshot, Esc quit.
Rules for using this code:
I share this code for you. Study it, change it, and use what you learn to make your own ASCII art.
- Don't repost this code, or a big part of it, as your own.
- Don't post my artwork (videos or images) as your own.
- Don't sell it, or use it commercially without my permission.
- Don't use it to train AI models.

A credit to @jin_22ee is always appreciated. If you see my code or artwork posted as someone else's, please report it and let me know on Instagram [@jin_22ee](https://instagram.com/jin_22ee).

Full terms: [LICENSE.txt](LICENSE.txt)

---

Artist: JIN2 · Instagram [@jin_22ee](https://instagram.com/jin_22ee)
© 2026 JIN2. All rights reserved. Images and video in this repository may not be reused without permission.
