# Railings and Fences

A free Blender add-on that builds railings and fences along any edge: click from corner to corner, or use curves and mesh edges you already have.

![A white house with glass and bar railings and a picket fence](docs/hero.jpg)

## Install

Blender 4.2 or newer.

1. Download [`railings_fences-1.1.0.zip`](release/railings_fences-1.1.0.zip) (don't unpack it).
2. Drag it into Blender, or use *Edit > Preferences > Get Extensions > ⌄ > Install from Disk*.

## Use

1. Press **N** in the 3D Viewport and open the **Railings** tab.
2. Choose a style and press **Draw with Clicks**.
3. Click from corner to corner. A dot shows where the point will land, and points near a corner of an object snap to it. Hold the button to drag a point to its place. Click the first point again to close the loop. Backspace removes the last point, Enter or right click finishes, Esc cancels.

| Button | What it does |
|---|---|
| Draw with Clicks | A railing along the points you click or drag. |
| Along Selection | A railing along selected curves, or along selected edges in Edit Mode. |
| Straight Piece | 4 m at the 3D cursor. |
| Edit Path | Selects the path to change it. The railing follows when you leave Edit Mode. |
| Make Plain Mesh | Ends the link to the path, to model on by hand. |

![The six styles: bars, cables, glass, picket, ranch and boards](docs/styles.jpg)

Every style can be changed afterwards: height, distance between posts, sizes, handrail, and the largest gap between bars.

![A ranch fence over hills](docs/terrain.jpg)

Choose your terrain under **Stand on** and every post stands on it.

Prefer to build it with Geometry Nodes? [A fence that follows hills with upright posts](https://magfg2020-sudo.github.io/people-silhouettes/fence-on-hills.html): steps and a free .blend file.

## Good to know

- Posts always stand on corners, and evenly in between.
- On slopes and stairs, posts and bars stay upright and the handrail follows.
- To move a railing, move its path.
- Your own materials in the three slots (frame, filling, glass) stay when you change settings.
- No gates and no decorative ironwork.
- The sizes are starting points, not building advice. Check the rules where you build.
- Sizes assume 1 Blender unit is 1 m, the default.

## People for your scene

The orange people are from [Scale People](https://github.com/magfg2020-sudo/scale-people), our other free add-on. For crowds, walking people and more poses there is [Silhouette People](https://verumcog.gumroad.com/l/silhouette-people) ($9).

## Tests

`test/run.sh` builds the package and presses every button in Blender 4.2 and 5.2. `test/click.py` draws a railing with simulated mouse clicks.

License: GPL-3.0-or-later. What you make with it is yours.
