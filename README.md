# Greenline · Process F12

[**Download cp_process_f12.bsp**](https://github.com/volty13/greenline/releases/latest/download/cp_process_f12.bsp) · [Release notes](https://github.com/volty13/greenline/releases/latest) · [Build guide](Greenline/README.md)

Greenline reworks both last points of Team Fortress 2’s **cp_process_f12** for local play and demo filming. Sunlight falls through the atrium onto white ramps, lime glass and bamboo beds beneath the grates. In [v1.0.0](https://github.com/volty13/greenline/releases/tag/v1.0.0), mid, second and the connecting routes retain the original map art.

[![The approach to RED Last in Greenline](outputs/Greenline/views/wideview.png)](outputs/Greenline/views/wideview.png)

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

Open [Compare.html](outputs/Greenline/Compare.html) locally to compare stock Process with Greenline. The **Latest fixes** tab shows six before-and-after views.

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
