# Greenline · Process F12

[**Download cp_process_f12.bsp**](https://github.com/volty13/greenline/releases/latest/download/cp_process_f12.bsp) · [View all 10 concepts](https://volty13.github.io/greenline/) · [Release notes](https://github.com/volty13/greenline/releases/latest) · [Build guide](Greenline/README.md)

Greenline reworks both last points of Team Fortress 2’s **cp_process_f12** for local play and demo filming. Sunlight falls through the atrium onto white ramps, lime glass and bamboo beds beneath the grates. In [v1.0.0](https://github.com/volty13/greenline/releases/tag/v1.0.0), mid, second and the connecting routes retain the original map art.

| Original AI concept | In-game capture · TF2 |
| :---: | :---: |
| [<img src="outputs/Process%20concepts/02-Greenline-Last.png" width="800" alt="AI concept of Process last with a skylit atrium, lime glass and bamboo">](outputs/Process%20concepts/02-Greenline-Last.png) | [<img src="outputs/Greenline/views/concept.png" width="800" alt="The same approach to RED last in the playable Greenline map">](outputs/Greenline/views/concept.png) |

Greenline began with an [AI study of mid](outputs/Process%20concepts/02-Greenline-Mid.png). The last-point concept above guided the glass tower, white pipework and the angle of the skylight shadows.

## Process mid · Work in progress

This in-game TF2 capture matches the camera angle of the [original mid concept](outputs/Process%20concepts/02-Greenline-Mid.png). Bamboo grows behind the curved glass of the observatories, with limestone, grass and trees around the courtyard. This preview comes from a development build. The v1.0.0 download covers both last points.

[![Process mid in TF2 with a glazed bamboo observatory, white containers, green lawns and a city above the clouds](outputs/Greenline/views/mid-preview.png)](outputs/Greenline/views/mid-preview.png)

## Play the map

1. Download the BSP from Releases. Keep the filename `cp_process_f12.bsp` for demo playback.
2. Place the file in the `tf/maps/` directory of your **separate local TF2 profile**. Keep the original Process map in your normal game installation.
3. Start that profile and enter `map cp_process_f12` in the console, or load a Process F12 demo.

The map includes its custom materials, lighting and models. The launcher, LightHUD and mastercomfig are optional. The stock TF2 game content is still required. Use the original map for online matches.

## In-game views

| Capture point | BLU approach |
| --- | --- |
| ![Capture point and greenhouse](outputs/Greenline/views/front.png) | ![Approaching BLU last](outputs/Greenline/views/mirror.png) |
| **Bamboo beneath the grates** | **Side ramp and pipework** |
| ![Bamboo beds](outputs/Greenline/views/under.png) | ![Side ramp](outputs/Greenline/views/right.png) |

After cloning or extracting the source, open [Compare.html](outputs/Greenline/Compare.html) locally. Drag the divider to compare the entrance with the original map or the concept art. **Latest fixes** has six matched before-and-after views. The [concept gallery](https://volty13.github.io/greenline/) also works offline via [Process F12.html](outputs/Process%20F12.html).

## Source

| Directory | Contents |
| --- | --- |
| [Greenline](Greenline/) | BSP assembly, surface selection, baked lighting and asset generators |
| [Launcher](Greenline/launcher/) | Windows x64 launcher written in Rust for practice and demo playback |
| [Profile](Greenline/config/) | Isolated game setup, mastercomfig Ultra and the pinned LightHUD integration |
| [Verification](Greenline/validation/) | Geometry, collision, lighting, texture alignment and screenshot checks |
| [Cameras](Greenline/qa/) | Capture routes and reference frames |

The build uses a local copy of the original **Process F12 revision 106**. See the [build guide](Greenline/README.md) for the expected checksum and setup. Private game settings, recordings, local runtimes and generated builds stay outside version control.

## Credits

Greenline is a visual modification of the original Process F12 map. Credit for the map and original assets remains with their creators. Team Fortress 2 is by Valve. See [profile credits](Greenline/config/tf/NOTICE/Greenline.md) for mastercomfig and LightHUD.

## Nightbloom archive

Before Greenline, we built **Nightbloom**, a nighttime reskin of Process F12. Giant glowing mushrooms grew around mid, and a lantern-lit tea shop overlooked last.

[![Nightbloom mid with cyan and violet mushrooms beneath a purple planet](archive/nightbloom/mid.png)](archive/nightbloom/mid.png)

| Last | The tea shop |
| :---: | :---: |
| [![Glowing vines above the final capture point and the tea shop balcony](archive/nightbloom/last.png)](archive/nightbloom/last.png) | [![Blue curtains, a red lantern and a hanging sign on the tea shop balcony](archive/nightbloom/tea-shop.png)](archive/nightbloom/tea-shop.png) |
| **Scout’s view of last** | **Nightbloom in development** |
| [![A BLU Scout approaching RED last with the TF2 HUD visible](archive/nightbloom/gameplay.png)](archive/nightbloom/gameplay.png) | [![Nine views showing the original map and successive Nightbloom experiments](archive/nightbloom/montage.jpg)](archive/nightbloom/montage.jpg) |
