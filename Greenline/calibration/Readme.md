# Greenline visual calibration

These are eye coordinates for the RED last point, in Source units, with zero roll, 16:9 output, and a 4:3-reference field of view of 90 degrees. Use the player's observed eye offset from the feet when positioning a playable class.

| Frame | Eye x | Eye y | Eye z | Pitch | Yaw |
|---|---:|---:|---:|---:|---:|
| Original Process | 2920.11 | 847.29 | 640.91 | 0.864 | 36.016 |
| Greenline illustration | 2917.78 | 842.71 | 648.43 | 1.046 | 36.260 |

The original fit uses 20 measured 3D landmarks from Process F12, then gradient alignment on visible wall, floor and roof edges. The original landmark error is under one pixel RMS at 2560×1440. The illustration has roughly eight pixels of landmark error at 1672×941. Its foreground wall and rear columns differ slightly from the original projection. Standing on the entrance floor at x2920, y847 and z576 puts the player close to both views.

## Skylight and shadows

The roof is an octagon centered at (3424,1280). The outer glazing at z1264 has radii 360 and 150 in each corner, interchanging x and y. The corresponding inner radii are 192 and 80 at z1344. A ray traveling (+0.146, −0.40, −1) puts the west edge of the opening at x3178 on the lower floor, with the northwest corner at y1116. Travel yaw is −69.9 degrees and downward elevation is 66.9 degrees. This is a plausible starting direction inferred from the opening. The illustration combines several incompatible cast directions, so a separate artistic pass helps match the walls, foreground and ramp.

The near-floor sun patch at z480 approximately covers (3170,1133), (3185,866), (3395,885), (3376,1110). The measured near boundary is x = 3178 − 0.058(y−1000). Two narrow shadow strips cross it at x = 3215 − 0.090(y−1000) and x = 3310 − 0.093(y−1000), approximately 10–14 units wide. A narrow feather of one to three world units resembles the illustration.

The ramp rises from z480 at x3200 to z576 at x3392. Its lit portion covers y below 1287. The main dark stripe is centered at y = 1240 − 0.257(x−3200) and is about 24 units wide. The transverse bar covers approximately x3275–3304. Wall shadows trend down and right from this camera.

## Atrium

Projecting the artwork onto the tower's front plane at x3840 gives y1121–1452 and z704–976 for the large glass window. The lower pane extends down to z632. Thin graphite mullions sit near y1183,1242,1316,1389. The bamboo crowns reach z850–922 with the tallest near z950. The white fascia seam above the window is at z1080.

## Comparing captures

Run from the project root using an unobstructed 16:9 capture. The default comparison uses the original screenshot when no filename is provided.

~~~powershell
& '.\Greenline\kit\python-portable\python.exe' -B '.\Greenline\calibration\measure.py' 'capture.png'
~~~

The script reports RGB medians and luma in display space. The target's median luma is 174, the 10th percentile is 126 and the 90th is 232. Just under 3% of the frame exceeds 245. The foreground floor goes from gray-green (172,176,167) in shade to warm (252,235,222) in sun. Lime covers 36% of the frame and shifts from (119,161,2) on the rear wall to (213,237,5) in direct sunlight.
