# Greenline · Process F12

[**Download the BSP**](https://github.com/volty13/greenline/releases/download/v2.0.2/cp_process_f12.bsp) · [In-game showcase](https://volty13.github.io/greenline/) · [Release notes](https://github.com/volty13/greenline/releases/tag/v2.0.2) · [Reskinning guide](RESKINNING.md) · [Build guide](Greenline/README.md) · [Launcher](Greenline/launcher/README.md)

Greenline is a playable reskin of **cp_process_f12** for Team Fortress 2. Explore it locally or play back a Process F12 demo with the original routes, collision and camera movement.

[![Greenline mid in TF2, with a white observatory, lime glass and numbered freight containers](site/shots/mid.webp)](https://volty13.github.io/greenline/#view/mid)

## Greenline 2

**v2.0.2 gives all five control points a white enamel finish and one lime ring.** A small inset light changes with the owning team. The original holograms still float above the pads. Both second-point floors keep their capture outlines and lose the leaf logos.

| [BLU second](https://volty13.github.io/greenline/#view/padblusecond/stock) | [RED Last](https://volty13.github.io/greenline/#view/padredlast/stock) |
| --- | --- |
| [![White control point with a blue center, lime ring and BLU hologram](site/shots/padblusecond.webp)](https://volty13.github.io/greenline/#view/padblusecond/stock) | [![Control point below the skylight at RED Last](site/shots/padredlast.webp)](https://volty13.github.io/greenline/#view/padredlast/stock) |

See how [the shadow falls across mid](site/v2/pad-detail.png), or compare [mid](https://volty13.github.io/greenline/#view/padmid/stock), [RED second](https://volty13.github.io/greenline/#view/padredsecond/stock) and [BLU Last](https://volty13.github.io/greenline/#view/padblulast/stock) with stock Process. The floor beneath the pad is visible in the [RED](site/v2/deck-red.png) and [BLU](site/v2/deck-blu.png) inspection shots.

**Building your own theme?** The [reskinning field guide](RESKINNING.md) follows one room from the first camera angle to a packed BSP. It includes a Chinatown design exercise, a map of the source files and fixes for the seams, shadows and prop issues we found in TF2.

## Materials and light

The Bamboo Glass displays carry the wall stripe onto frosted glass in IT. Each console shows a different crop, and the four screens in the [observation room](https://volty13.github.io/greenline/#view/fitwatchred) share one curved band. The [spawn chart](https://volty13.github.io/greenline/#view/fitbriefred) keeps its world map. All 14 electrical boxes show a small load graph beside the leaves, including the pair in the [pump room](https://volty13.github.io/greenline/#view/pump).

| Mid walkway | Side gate at second |
| --- | --- |
| [![Bamboo behind green glazing along the sunlit walkway at mid](site/v2/walkway.png)](site/v2/walkway.png) | [![Outdoor steps and white roof trim in the shade at second](site/v2/second.png)](site/v2/second.png) |
| **IT consoles** | **Spawn briefing room** |
| [![Frosted bamboo display above two consoles in IT](site/v2/it.png)](site/v2/it.png) | [![Bamboo Glass consoles and a lime world chart in spawn](site/v2/briefing.png)](site/v2/briefing.png) |
| **Electrical panel** | **Observation room** |
| [![Frosted glass and a small load graph on the cabinet](site/v2/cabinet.png)](site/v2/cabinet.png) | [![Four observation desks sharing a single curved band](site/shots/fitwatchred.webp)](site/shots/fitwatchred.webp) |

Open any image at full resolution or [compare the IT consoles with stock TF2](https://volty13.github.io/greenline/#view/readouts/stock).

## All five points

At second, the asphalt splits around the rocks, follows the ramps up to the capture deck and runs beneath the catwalks. On the way to Last, look through the lobby window for the maple court.

| [Second from the landing](https://volty13.github.io/greenline/#view/spireupper/stock) | [Choke to second](https://volty13.github.io/greenline/#view/spirechoke/stock) |
| --- | --- |
| [![Second from the landing, looking across the capture deck and yard](site/thumbs/spireupper.webp)](https://volty13.github.io/greenline/#view/spireupper/stock) | [![The road splits around the 02 marker on the approach from choke](site/thumbs/spirechoke.webp)](https://volty13.github.io/greenline/#view/spirechoke/stock) |
| **[IT gardens](https://volty13.github.io/greenline/#view/glasshouse)** | **[Maple court](https://volty13.github.io/greenline/#view/courtred)** |
| [![Glazed planting bays above the IT ramp](site/thumbs/glasshouse.webp)](https://volty13.github.io/greenline/#view/glasshouse) | [![Sunlit maple and low rocks framed by the lobby window](site/thumbs/courtred.webp)](https://volty13.github.io/greenline/#view/courtred) |
| **[Plant bench in spawn](https://volty13.github.io/greenline/#view/labnear)** | **[Last atrium](https://volty13.github.io/greenline/#view/lastcheck)** |
| [![A plant bench lit by the window in spawn](site/thumbs/labnear.webp)](https://volty13.github.io/greenline/#view/labnear) | [![The capture point beneath the skylight at Last](site/thumbs/lastcheck.webp)](https://volty13.github.io/greenline/#view/lastcheck) |

[Open the showcase](https://volty13.github.io/greenline/) to compare Greenline v2.0.2 with stock Process F12 in 154 matched views. Each pair was captured in TF2 at 2560 × 1440. You can browse by area, copy a camera position or open [site/index.html](site/index.html) offline after downloading the source.

## Play or film

1. Download [`cp_process_f12.bsp`](https://github.com/volty13/greenline/releases/download/v2.0.2/cp_process_f12.bsp). Keep the original filename for demo playback.
2. Place the file in `tf/maps/` inside a **separate local TF2 profile**. Keep the original map in your normal game installation for online matches.
3. Start that profile and enter `map cp_process_f12` in the console, or load a Process F12 recording.

Custom models, materials and baked lighting are packed into the BSP. You need Team Fortress 2 installed. The [Windows launcher and private profile](Greenline/README.md#optional-windows-launcher) are optional and include controls for practice and demo playback.

## Downloads

| Release | Highlights | BSP size |
| --- | --- | ---: |
| [v2.0.2](https://github.com/volty13/greenline/releases/tag/v2.0.2) | White and lime control points, clear second decks and local shadows | 270.1 MB |
| [v2.0.1](https://github.com/volty13/greenline/releases/tag/v2.0.1) | Bamboo Glass consoles, electrical panels and spawn charts | 269.1 MB |
| [v2.0.0](https://github.com/volty13/greenline/releases/tag/v2.0.0) | Local lighting, continuous roof trim and Frutiger Aero displays | 269.3 MB |
| [v1.3.0](https://github.com/volty13/greenline/releases/tag/v1.3.0) | All five points, connecting routes and spawns | 242.1 MB |
| [v1.2.0](https://github.com/volty13/greenline/releases/tag/v1.2.0) | Mid, Last, corridors and spawns | 166.5 MB |
| [v1.1.0](https://github.com/volty13/greenline/releases/tag/v1.1.0) | Mid and both last points | 118.6 MB |
| [v1.0.0](https://github.com/volty13/greenline/releases/tag/v1.0.0) | Both last points | 77.1 MB |

Each release stands alone. The asset name stays the same across versions. See the release notes for the file checksum.

## Source and credits

The [build guide](Greenline/README.md) covers BSP assembly, camera checks and the optional launcher. The source includes the [courtyard](Greenline/mid/README.md), [second points](Greenline/second/README.md), [corridors and spawns](Greenline/passages/README.md), [Last validation tools](Greenline/validation/) and [showcase](site/).

Greenline modifies the original Process F12 map. Credit for the map and original assets remains with their creators. Team Fortress 2 is by Valve. See [profile credits](Greenline/config/tf/NOTICE/Greenline.md) for mastercomfig and LightHUD.
