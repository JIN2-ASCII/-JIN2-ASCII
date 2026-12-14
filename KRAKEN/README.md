# KRAKEN

Tentacles from the Deep · ASCII Code Art · JIN2, 2026

![KRAKEN](images/preview.gif)

## Artist's Note

Black tentacles crawl up out of the dark.
They sway in slow waves and roll their tips into curls, with two rows of suckers along the underside.
Small bubbles drift up behind them, and in the end every tentacle coils up and slips back into the deep.

| rise | curl | coil |
|---|---|---|
| ![](images/01_rise.png) | ![](images/02_curl.png) | ![](images/03_coil.png) |

## Technology

Python · NumPy · pygame-ce

## Creative Process

1. Path: every tentacle follows its own curve set by a few points, and slides along it so it grows out of the screen edge and pulls back later.
2. Motion: slow waves run along its length, and the tip rolls into a curl that opens and closes.
3. Form: each tentacle is a tube that thins toward the tip, lit from the upper left and darker toward both edges.
4. Skin: soft blotches and two staggered rows of suckers, each with a bright rim and a dark cup.
5. Letters: every cell picks a letter by its brightness, and the outline uses slashes and bars that follow the edge.

## Technical Concepts

Catmull-Rom spline paths · nearest-point tube shading · surface normals and diffuse light
Brightness to letter mapping · edge letters · multiprocessing frame queue

## Source Code

The full Python source is free and included in this folder.

```
pip install -r requirements.txt
python kraken.py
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
