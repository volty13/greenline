# Greenline in Team Fortress 2

[Open the showcase](https://volty13.github.io/greenline/) or open `index.html` directly from a checkout. The gallery runs without a server or a build step. The download buttons and links to GitHub need an internet connection.

## Browsing

- Choose an area, then open a view. Select **Stock TF2** and drag the divider to compare Process with Greenline. **Previous** shows an earlier development pass where one is available.
- Use the arrow keys to browse. When the divider has focus, the arrows adjust the split. Escape closes the viewer.
- **Copy camera** copies only the position and angles. In the [optional practice profile](../Greenline/README.md#optional-windows-launcher), play as Soldier, press F7, then paste into the F10 console. F9 returns to mid.
- The link button shares a specific view and comparison. For example, [stock and Greenline at Last](https://volty13.github.io/greenline/#view/lastcheck/stock) opens with the divider active.

## Files

All 80 camera positions use in-game screenshots. Each has a Greenline image, a stock reference and a thumbnail. There are also 66 earlier-build references. The 2560 × 1440 Greenline captures come from the Last, courtyard and interiors builds. Six stock references are 1600 × 900. All other stock and earlier-build references are 2560 × 1440. Each comparison preserves the full 16∶9 frame.

`photos.js` lists the camera ID, area, title, position, angles and availability of an earlier build. The viewer reads it as a local script so the gallery works offline. `shots/` holds the full images and `thumbs/` holds the 768 × 432 previews. No account data or demo files are required.

The [exporter](../Greenline/passages/showcase.py) checks the camera positions and encodes the screenshots with FFmpeg. Regenerating the gallery requires the original private QA sessions. To check a public checkout, run `passages/verify_showcase.py` with the project Python from the Greenline source directory.

GitHub Pages serves the contents of this folder from the root of `gh-pages`. The branch contains the static site only. The map is a [release download](https://github.com/volty13/greenline/releases/latest).
