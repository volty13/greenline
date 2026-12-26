# Greenline in Team Fortress 2

[Open the showcase](https://volty13.github.io/greenline/) or open `index.html` directly from a checkout. The gallery runs without a server or a build step. The download buttons and links to GitHub need an internet connection.

## Browsing

- Choose an area, then open a view. Select **Stock TF2** and drag the divider to compare Process with Greenline. **Previous** shows an earlier development pass where one is available.
- Use the arrow keys to browse. When the divider has focus, the arrows adjust the split. Escape closes the viewer.
- **Copy camera** copies only the position and angles. In the [optional practice profile](../Greenline/README.md#optional-windows-launcher), play as Soldier, press F7, then paste into the F10 console. F9 returns to mid. To see the five physical pads and holograms in photo mode, also enter `r_drawothermodels 1` and `r_shadows 1`. The gallery copies only camera coordinates.
- The link button shares a specific view and comparison. For example, [stock and Greenline at Last](https://volty13.github.io/greenline/#view/lastcheck/stock) opens with the divider active.

## Files

All 154 comparisons show the [v2.0.2 release](https://github.com/volty13/greenline/releases/tag/v2.0.2) beside stock Process F12 from the same camera. Both sides are 2560 × 1440 TF2 captures. For 135 of these views you can also select **Previous** to see an earlier development build. Two camera angles appear twice to preserve different earlier versions of the IT gallery and mid resupply room.

The five new views show [RED Last](https://volty13.github.io/greenline/#view/padredlast/stock), [RED second](https://volty13.github.io/greenline/#view/padredsecond/stock), [mid](https://volty13.github.io/greenline/#view/padmid/stock), [BLU second](https://volty13.github.io/greenline/#view/padblusecond/stock) and [BLU Last](https://volty13.github.io/greenline/#view/padblulast/stock) with the dynamic bases visible. When you copy a camera for one of these views, the command restores dynamic models and shadows after F7 hides them. The holograms rotate independently. The [reskinning guide](https://github.com/volty13/greenline/blob/main/RESKINNING.md) explains how the lighting follows each location.

The [walkway](https://volty13.github.io/greenline/#view/glazing/stock), [side gate](https://volty13.github.io/greenline/#view/spiregate/stock), [Bamboo Glass consoles](https://volty13.github.io/greenline/#view/readouts/stock) and [briefing room](https://volty13.github.io/greenline/#view/fitbriefred/stock) also appear in the [project README](https://github.com/volty13/greenline#greenline-2). Those four PNGs in `v2/` come from the same capture session. The [cabinet close-up](v2/cabinet.png) comes from an additional in-game check of all 14 electrical displays on v2.0.1, whose cabinet textures are unchanged in v2.0.2. The [close-up at mid](v2/pad-detail.png) and the [RED](v2/deck-red.png) and [BLU](v2/deck-blu.png) floor checks are from the v2.0.2 point inspection.

`photos.js` lists each camera ID, area, title, position, angles and availability of an earlier build. `shots/` holds the full images and `thumbs/` holds the 768 × 432 previews. No account data or demo files are required.

## Refreshing the Greenline views

Use the [project Python setup](https://github.com/volty13/greenline/blob/main/Greenline/README.md) with the local practice resources and FFmpeg on PATH. Put the released BSP in `Greenline/build/second/packed/`. The [exporter](https://github.com/volty13/greenline/blob/main/Greenline/passages/showcase.py) checks the BSP checksum against the version in the download links. It runs offline TF2 as Soldier, checks each camera against the published coordinates and updates only the current photos, previews and titles. The stock and earlier images are preserved.

Start in the Greenline source directory with Steam open and TF2 closed. Use a fresh session name each time.

```powershell
& $py -B .\passages\showcase.py gallery202 --refresh
& $py -B .\passages\verify_showcase.py
```

The second command checks the static site without launching TF2. For a new release, update the version in the page, the download links and the image and script query strings together.

GitHub Pages serves the contents of this folder from the root of `gh-pages`. The branch contains the static site only. The map is a [release download](https://github.com/volty13/greenline/releases/latest).
