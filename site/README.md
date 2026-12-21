# Greenline in Team Fortress 2

[Open the showcase](https://volty13.github.io/greenline/) or open `index.html` directly from a checkout. The gallery runs without a server or a build step. The download buttons and links to GitHub need an internet connection.

## Browsing

- Choose an area, then open a view. Select **Stock TF2** and drag the divider to compare Process with Greenline. **Previous** shows an earlier development pass where one is available.
- Use the arrow keys to browse. When the divider has focus, the arrows adjust the split. Escape closes the viewer.
- **Copy camera** copies only the position and angles. In the [optional practice profile](../Greenline/README.md#optional-windows-launcher), play as Soldier, press F7, then paste into the F10 console. F9 returns to mid.
- The link button shares a specific view and comparison. For example, [stock and Greenline at Last](https://volty13.github.io/greenline/#view/lastcheck/stock) opens with the divider active.

## Files

The download buttons point to v2.0.0. The four images in [v2/](v2/) show the new walkway, stair, IT and briefing room lighting in TF2 before the last pipe shadow adjustment. The [project README](https://github.com/volty13/greenline#greenline-2) displays them together.

All 149 camera positions pair the playable v1.3.0 map with stock Process F12 at 2560 × 1440. For 135 of those views you can also compare an earlier development build. The gallery preserves the full 16∶9 frame.

`photos.js` lists the camera ID, area, title, position, angles and availability of an earlier build. The viewer reads it as a local script so the gallery works offline. `shots/` holds the full images and `thumbs/` holds the 768 × 432 previews. No account data or demo files are required.

The [exporter](../Greenline/passages/showcase.py) checks the camera positions and encodes the screenshots with FFmpeg. To verify a public checkout, run `passages/verify_showcase.py` with the project Python from the Greenline source directory.

Regenerating the gallery requires the original private QA sessions for the [indoor routes](../Greenline/passages/README.md) and [second](../Greenline/second/README.md). Capture [the extra mid and Last angles](../Greenline/qa/showcase.txt) as Soldier on each map at 2560 × 1440. Use the same review name with the suffix `x` for Greenline. Supply the stock session name separately.

```powershell
& $py -B .\passages\showcase.py spire08 --stock showstock08
& $py -B .\passages\verify_showcase.py
```

GitHub Pages serves the contents of this folder from the root of `gh-pages`. The branch contains the static site only. The map is a [release download](https://github.com/volty13/greenline/releases/latest).
