# Last camera and color measurements

The two reference frames are [stock Process](../../outputs/Greenline/views/stock.png) and [Greenline](../../outputs/Greenline/views/wideview.png) in Team Fortress 2. Compare them at 2560 × 1440 with a horizontal field of view of 90° at 4∶3. Coordinates here describe the eye. Console commands take the player’s feet.

| Frame | Eye x | Eye y | Eye z | Pitch | Yaw |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock, fitted to visible edges | 2920.16 | 847.31 | 640.99 | 0.871 | 36.019 |
| Greenline, recorded in TF2 | 2920.00 | 848.00 | 644.03 | 0.956 | 35.997 |

The two captures are close enough for a visual comparison. Small differences in eye height and the new trim can shift edges. Use the paired captures on the public site for exact alignment.

## Reproduce the measurements

Run these commands from the Greenline source directory after setup. The first fits the stock camera to the visible wall, floor and roof edges. The second reports display-space luma and RGB medians for both frames. Pass one or more additional uncropped images to compare a new build with Greenline.

```powershell
$python = (Resolve-Path .\kit\python-portable\python.exe).Path
& $python -B .\calibration\camera.py
& $python -B .\calibration\measure.py
& $python -B .\meshwork\measure.py .\qa\polished\wideview.png
```

The Greenline frame has median luma 173. The 10th and 90th percentiles are 132 and 232. Highlights above 245 cover 3.5% of the frame and the lime mask covers 31.1%. The shaded rear wall measures RGB (121, 164, 7). The sunlit section measures (213, 220, 14). The measured grille pitch is 4.214 Source units.
