# Greenline · Process F12

[**Download the BSP**](https://github.com/volty13/greenline/releases/download/v1.2.0/cp_process_f12.bsp) · [In-game showcase](https://volty13.github.io/greenline/) · [Release notes](https://github.com/volty13/greenline/releases/tag/v1.2.0) · [Build guide](Greenline/README.md) · [Launcher](Greenline/launcher/README.md)

Greenline is a playable reskin of **cp_process_f12** for Team Fortress 2. Explore it locally or play back a Process F12 demo with the original routes, collision and camera movement.

[![Greenline mid in TF2, with a white observatory, lime glass and numbered freight containers](site/shots/mid.webp)](https://volty13.github.io/greenline/#view/mid)

## Inside Process

Follow the bamboo windows through IT, take the sunlit stairs through sewer or cross the lobby to Last. Both teams have updated main and forward spawns. The outdoor yards at second and the exterior catwalks still use the original Process finishes.

| [IT gardens](https://volty13.github.io/greenline/#view/glasshouse) | [Stairs through sewer](https://volty13.github.io/greenline/#view/stairgarden) |
| --- | --- |
| [![Glazed planting bays above the IT ramp](site/thumbs/glasshouse.webp)](https://volty13.github.io/greenline/#view/glasshouse) | [![Sunlit stairwell beside a long bamboo window](site/thumbs/stairgarden.webp)](https://volty13.github.io/greenline/#view/stairgarden) |
| **[Pool garden in spawn](https://volty13.github.io/greenline/#view/spawnwinred)** | **[Last atrium](https://volty13.github.io/greenline/#view/lastcheck)** |
| [![A pine and reflecting pool outside the spawn window](site/thumbs/spawnwinred.webp)](https://volty13.github.io/greenline/#view/spawnwinred) | [![The capture point beneath the skylight at Last](site/thumbs/lastcheck.webp)](https://volty13.github.io/greenline/#view/lastcheck) |

[Open the showcase](https://volty13.github.io/greenline/) to drag between stock TF2 and Greenline, browse by area or copy a camera position. All the images were captured in TF2. The same gallery runs offline from [site/index.html](site/index.html) after downloading the source.

## Play or film

1. Download [`cp_process_f12.bsp`](https://github.com/volty13/greenline/releases/download/v1.2.0/cp_process_f12.bsp). Keep the original filename for demo playback.
2. Place the file in `tf/maps/` inside a **separate local TF2 profile**. Keep the original map in your normal game installation for online matches.
3. Start that profile and enter `map cp_process_f12` in the console, or load a Process F12 recording.

Custom models, materials and baked lighting are packed into the BSP. You need Team Fortress 2 installed. The [Windows launcher and private profile](Greenline/README.md#optional-windows-launcher) are optional and include controls for practice and demo playback.

## Downloads

| Release | Areas included | BSP size |
| --- | --- | ---: |
| [v1.2.0](https://github.com/volty13/greenline/releases/tag/v1.2.0) | Mid, Last, corridors and spawns | 166.5 MB |
| [v1.1.0](https://github.com/volty13/greenline/releases/tag/v1.1.0) | Mid and both last points | 118.6 MB |
| [v1.0.0](https://github.com/volty13/greenline/releases/tag/v1.0.0) | Both last points | 77.1 MB |

Each release stands alone. The asset name stays the same across versions. See the release notes for the file checksum.

## Source and credits

The [build guide](Greenline/README.md) covers BSP assembly, camera checks and the optional launcher. The source includes the [courtyard](Greenline/mid/README.md), [corridors and spawns](Greenline/passages/README.md), [Last validation tools](Greenline/validation/) and [showcase](site/).

Greenline modifies the original Process F12 map. Credit for the map and original assets remains with their creators. Team Fortress 2 is by Valve. See [profile credits](Greenline/config/tf/NOTICE/Greenline.md) for mastercomfig and LightHUD.
