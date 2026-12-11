# Research: MR Pokémon card battle demo on Quest 3 (Unity)

Checked 2026-12-11. All sources are primary (Meta, Unity, official repos, The Pokémon Company), except where a line is marked **unverified**. Meta doc pages show a "last updated" date, which is given where it matters.

## TL;DR

- **Camera access works and can ship.** The Passthrough Camera API (PCA) gives Unity apps the RGB frames from Quest 3's two front cameras through MRUK's `PassthroughCameraAccess` component: 60 Hz, 20–40 ms latency, up to 1280x1280 (Horizon OS v83+) or 1728x1728 (v209+). It needs Horizon OS v74+ and the `horizonos.permission.HEADSET_CAMERA` permission. Since SDK v76 it is allowed in Store apps after review, and sideloading works too.
- **The card classifier can run on the headset or on a laptop.** Unity Sentis (package `com.unity.ai.inference`, version 2.6.1) imports ONNX and LiteRT models, and Meta ships an official PCA + Sentis sample (YOLOv9t, quantized to about 2.3 MB). Sentis gets no NPU on Quest. It runs on GPU/CPU, partly on the main thread, so the model has to be small. No Quest 3 inference timings are published. Running the 22M-parameter DINOv2-S on the headset is therefore **unverified**.
- **No AR Foundation image tracking on Quest.** Unity OpenXR: Meta 2.7.0 does not include image tracking. MRUK's only marker trackable is the **QR code**: Quest 3, MRUK/Core SDK v83+, QR versions up to 10, codes "relatively large" and close to the headset, poses updated "at a lower frequency". A QR code on a card sleeve is the lowest-effort reliable fallback, and it also gives the card's pose on the table.
- **Tables are first-class in MRUK.** The `SceneLabels.TABLE` anchor has volume bounds, and `FindSpawnPositions` can filter on TABLE. Scene data comes from the user's Space Setup, which MRUK can prompt at launch.
- **Battle logic:**
  - **Pokémon Showdown** is MIT-licensed TypeScript and runs on Node only. Other languages talk to it through stdin/stdout, one subprocess per battle. So from a Quest it needs a companion PC service.
  - **C# engines are weak.** Kermalis' PokemonBattleEngine (MIT) covers Gen 5 only and targets net7.0, which Unity cannot load as-is.
  - **The data sources are usable.** PokéAPI is BSD-3, with Italian names, moves and type matchups. TCGdex (MIT) gives each me03 card's HP, attacks, damage and weakness in Italian, which is enough for a simple card-faithful battle in C#.
- **Meta's MR guidelines, in short:**
  - Put content about 1 m away, slightly below eye level, aligned to the table and grounded with shadows.
  - Lock content to the world, not the head.
  - Place UI either for touch at 42–46 cm or for ray at 0.8 m or more, never in the 0.5–0.8 m band.
  - Make hit targets at least 48dp (about 22 mm) and give audio and visual feedback, since hands have no haptics.
  - Let users play seated, and show scene coverage at startup.
- **IP: not legal advice.**
  - Pokémon names and characters are Nintendo trademarks and copyrights.
  - pokemon.com allows only "personal, noncommercial home use" and forbids derivative works of its content. TPC's stated policy is to "decline use of our trademarks and copyrights".
  - No official source of licensed 3D Pokémon models was found.
  - Original or CC0 creatures (for example Quaternius' CC0 "Cute Animated Monsters", 21 animated models) avoid the problem. Ask the university how it treats fan IP in exam demos.

---

## 1. Detecting and identifying the physical card on Quest 3

### 1a. Passthrough Camera API (PCA)

**What it gives**
- Unity access is through MRUK's `PassthroughCameraAccess` component, built on Android Camera2. Both front RGB cameras (left and right) are available, with timestamps and intrinsics/extrinsics. [Meta PCA overview, updated 2026-11-10](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/), [samples README](https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples)
- Performance on Quest 3/3S: 60 Hz, 20–40 ms capture latency, about 1–2% GPU per streamed camera, about 45 MB of memory, YUV420 internally. [PCA overview](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/)
- Resolutions by OS version [Getting started, updated 2026-11-10](https://developers.meta.com/horizon/documentation/unity/unity-pca-documentation):
  - up to v81: 320x240 to 1280x960;
  - v83 and later: adds 1280x1280 and others;
  - v209 and later: 1728x1728 (Quest 3/3S).
- Don't hardcode the size. Query `GetSupportedResolutions()` and read `CurrentResolution`. [Getting started](https://developers.meta.com/horizon/documentation/unity/unity-pca-documentation)
- `CameraToWorld` is an official sample that turns 2D image coordinates into 3D world rays, which helps place the creature where the card lies. [samples README](https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples)

**Requirements and permissions**
- Horizon OS v74 or later and Quest 3/3S, with passthrough enabled. [PCA overview](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/)
- Permission: `horizonos.permission.HEADSET_CAMERA` (passthrough cameras only) or `android.permission.CAMERA`. [PCA overview](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/)
- Unity 6000.0.66f2 or later. [Getting started](https://developers.meta.com/horizon/documentation/unity/unity-pca-documentation)
- On Unity 6, "Update AndroidManifest.xml" can remove the permission, so re-add it by hand. [Getting started](https://developers.meta.com/horizon/documentation/unity/unity-pca-documentation)

**Store and sideloading**
- Core SDK v76 promoted PCA "from Public Experimental to Public… apps will be able to be published with this API after a review process" (page updated Apr 29, 2025). [Meta XR Core SDK 76.0 notes](https://developers.meta.com/vr/downloads/package/meta-xr-core-sdk/76.0/)
- Sideloading through Meta Horizon Developer Hub is mentioned in the overview, in its note on parental controls. [PCA overview](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/)

**Limits**
- The camera image covers less than the user's view. [PCA overview](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/)
- PCA does not work in the XR Simulator. Test on a headset or over Link v2.1+. [samples README](https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples)
- Camera images count as "Device User Data" under Meta's Developer Data Use Policy. [PCA overview](https://developers.meta.com/horizon/documentation/unity/unity-pca-overview/)
- The samples are under the Oculus SDK License, not an OSI license. [LICENSE.txt](https://github.com/oculus-samples/Unity-PassthroughCameraApiSamples/blob/main/LICENSE.txt)

**Effort: medium.** Getting the frames is easy. The work is finding the card in the frame, cropping it and classifying it.

### 1b. On-device inference: Unity Sentis (`com.unity.ai.inference`)

- The latest version is 2.6.1 (2026-04-02). The package was named Inference Engine in 2.2 and went back to Sentis in 2.4.0; the package id did not change. [changelog](https://docs.unity3d.com/Packages/com.unity.ai.inference@2.6/changelog/CHANGELOG.html)
- It imports ONNX (opset 7–25), LiteRT and PyTorch exported programs, and runs on CPU or GPU on "all Unity runtime platforms". [Sentis 2.6 manual](https://docs.unity3d.com/Packages/com.unity.ai.inference@2.6/manual/index.html)
- Meta's PCA + Sentis guidance [updated 2026-11-10](https://developers.meta.com/horizon/documentation/unity/unity-pca-sentis):
  - The sample uses YOLOv9t, quantized to Uint8 (about 2.3 MB, 80 classes).
  - Use the GPUCompute backend and spread inference over several frames ("layers per frame").
  - Read outputs asynchronously and use the smallest model that does the job.
  - "Inference runs on the main thread"; there is no NPU on Quest.
  - No timings are published.
- **For this repo (unverified):**
  - The existing B1/B2 model (DINOv2-S, 22M parameters) could export to ONNX, but its frame rate on Quest is unmeasured.
  - A recognize-once flow avoids a per-frame cost: the user taps "scan" and the app classifies one crop.
  - Another option is to stream the crop to a laptop running the existing Python `predict.py`. This is also unverified, and it sends Device User Data off the device.

**Effort: medium to high on device** (ONNX export, preprocessing to match training, card localization). **Low to medium** with the laptop option.

### 1c. MRUK: tables and trackables

- **Tables**
  - MRUK anchors carry `SceneLabels`, which include `TABLE`. Tables have `VolumeBounds`. [MRUKAnchor reference v77](https://developers.meta.com/horizon/reference/mruk/v77/class_meta_x_r_m_r_utility_kit_m_r_u_k_anchor/)
  - `FindSpawnPositions` spawns prefabs on surfaces filtered by label, for example "only on TABLE". [FindSpawnPositions v74](https://developers.meta.com/vr/reference/mruk/v74/class_meta_x_r_m_r_utility_kit_find_spawn_positions/)
- **Scene data**
  - Scene data comes from on-device Space Setup.
  - With "Load Scene on Startup", MRUK prompts Space Setup when no scene exists. `OVRScene.RequestSpaceSetup()` triggers it from code.
  - Space Setup cannot run over Link. [Manage scene data, updated 2026-11-10](https://developers.meta.com/horizon/documentation/unity/unity-mr-utility-kit-manage-scene-data/)
- **Placement without a scan:** the Environment Raycasting API places content using depth. [MRUK overview](https://developers.meta.com/horizon/documentation/unity/unity-mr-utility-kit-overview)
- **Trackables:** keyboards and QR codes are the only ones. No other image or marker types exist. [Trackables, updated 2026-11-10](https://developers.meta.com/horizon/documentation/unity/unity-mr-utility-kit-trackables)
- **QR code detection** [updated 2026-10-07](https://developers.meta.com/horizon/documentation/unity/unity-mr-utility-kit-qrcode-detection):
  - Requires Quest 3/3S and Core SDK + MRUK v83 or later, with the Spatial Data permission, Scene Support = Required and Anchors enabled.
  - Reads the payload (`MarkerPayloadString`).
  - Supports QR versions up to 10. Micro QR and logos are not supported.
  - Codes should be "relatively large" and close to the headset, in good light.
  - Poses update at a low frequency, so it is "not suitable for tracking moving objects in real time".
  - It costs system resources, so turn it off when not needed.
  - With PC Link, detection may work only on the app's first run.

### 1d. AR Foundation image tracking via Unity OpenXR: Meta

- Not available. The implemented features in Unity OpenXR: Meta **2.7.0** are Session, Camera, Colocation discovery, Planes, Bounding boxes, Anchors, Ray casts, Meshing and Occlusion. Image tracking is not among them. [2.7 manual](https://docs.unity3d.com/Packages/com.unity.xr.meta-openxr@2.7/manual/index.html)
- The changelog up to 2.6.1 (2026-08-20) never mentions image tracking. It did add CPU camera image access (2.4.0) and per-eye or stereo CPU images (2.6.0). [changelog](https://docs.unity3d.com/Packages/com.unity.xr.meta-openxr@2.6/changelog/CHANGELOG.html)
- So the AR Foundation route can supply camera frames, but card identification would still need your own classifier.

### 1e. Simple alternative: markers on the sleeve

- **QR on the sleeve with MRUK** (section 1c) needs no ML. It gives identity (the payload carries the card id) and the table pose. Limits: low pose rate, large codes, Quest 3 with v83+. **Effort: low.**
- **Hybrid:** QR for pose and the "card present" trigger, plus the classifier for identity. The classifier then becomes a demo feature with a safe fallback.
- **ArUco/AprilTag** would need a third-party OpenCV plugin. Not researched (unverified).

---

## 2. Turn-based battle logic for Unity C#

| Option | License | Language and runtime | Fit |
|---|---|---|---|
| [Pokémon Showdown](https://github.com/smogon/pokemon-showdown) | MIT ([LICENSE](https://github.com/smogon/pokemon-showdown/blob/master/LICENSE)) | TypeScript, Node.js only ([sim README](https://github.com/smogon/pokemon-showdown/blob/master/sim/README.md)) | Complete and current. Usable from C# only through a subprocess or a service. |
| [Kermalis/PokemonBattleEngine](https://github.com/Kermalis/PokemonBattleEngine) | MIT | C#, targets `net7.0` ([csproj](https://github.com/Kermalis/PokemonBattleEngine/blob/master/PokemonBattleEngine/PokemonBattleEngine.csproj)) | Gen 5 (B2W2) only. Last push 2023-06. |
| Own minimal engine using TCGdex card data | TCGdex MIT ([repo](https://github.com/tcgdex/cards-database)) | C# | Fits the scanned card best. Small scope. |

- **Showdown**
  - The battle API is a stream: you write `>p1 move 1` and read protocol lines back.
  - "The stream can also be accessed from other programming languages using standard IO", with `./pokemon-showdown simulate-battle`. It needs "a separate subprocess for each battle". [SIMULATOR.md](https://github.com/smogon/pokemon-showdown/blob/master/sim/SIMULATOR.md)
  - `./pokemon-showdown start [PORT]` runs a full Showdown server. [COMMANDLINE.md](https://github.com/smogon/pokemon-showdown/blob/master/COMMANDLINE.md)
  - On Quest, the realistic setup is a small Node service on a laptop, reached over LAN through a pluggable opponent/engine interface. Running Node inside a Unity Android build: no official route found (unverified).
- **Kermalis:** Unity 6 supports the .NET Standard 2.1 and .NET Framework 4.8 API levels, and lists ".NET Core (any version)" plug-ins as "Not Supported". The engine would need retargeting or vendoring as source, and that it compiles under Unity is unverified. [Unity 6 .NET profile support](https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/overview-of-dot-net-in-unity/dotnet-profile-support)
- **Data sources**
  - **PokéAPI:** code and data are BSD-3 ([pokeapi](https://github.com/PokeAPI/pokeapi), [api-data](https://github.com/PokeAPI/api-data)). Its fair use policy asks clients to "locally cache resources". [docs source](https://github.com/PokeAPI/pokeapi.co/blob/master/src/content/docs/v2/index.mdx), [rendered docs](https://pokeapi.co/docs/v2)
    - It has Italian names (verified: move `tackle` returns `it` = "Azione"), move power and type, and type damage relations. [API: move/tackle](https://pokeapi.co/api/v2/move/tackle/), [API: type/fire](https://pokeapi.co/api/v2/type/fire/)
    - Its sprites repo is CC0, but it states "All image contents within are Copyright The Pokémon Company". [sprites LICENCE](https://github.com/PokeAPI/sprites/blob/master/LICENCE.txt)
  - **TCGdex:** `GET /v2/it/cards/me03-001` returns `hp`, `types`, `dexId`, `attacks` (cost, name, damage, effect, in Italian), `weaknesses` and `retreat`. The set has 124 cards. TCGdex states it is "not produced, endorsed, supported or affiliated with Nintendo or The Pokémon Company". [TCGdex README](https://github.com/tcgdex/cards-database), [API: set me03](https://api.tcgdex.net/v2/it/sets/me03), [API: card](https://api.tcgdex.net/v2/it/cards/me03-001)

---

## 3. Prior art (brief)

- **The Eye of Judgment** (Sony, PS3, 2007) is the closest precedent.
  - Physical cards carry CyberCode markers. The PlayStation Eye reads them, and the creatures appear in 3D on screen.
  - Play happens on a 9-field mat, with turns, mana and an AI opponent at 5 difficulty levels.
  - [Sony press release](https://sony.mediaroom.com/2007-10-23-PLAYSTATION-3-Brings-Collectable-Trading-Card-Games-to-Life-in-THE-EYE-OF-JUDGMENT)
  - Lesson: they printed a machine-readable code on the card rather than recognizing the artwork.
- **Invizimals** (Sony, PSP, 2010) used a camera plus a printed "trap card" marker, and creatures appeared on the card. [Sony press release](https://sony.mediaroom.com/2010-10-12-Invizimals-Delivers-Real-World-Interactive-Monster-Hunting-Via-PSP-PlayStation-Portable-System-and-New-Camera-for-the-PSP-System)
- **Pokémon GO AR+** (official, phone) places a Pokémon fixed in the real world, and it reacts to how close and how fast you approach. [Niantic help](https://niantic.helpshift.com/hc/faq/28-catching-pokemon-in-ar-mode)
- No official Pokémon app that scans a physical card to spawn a 3D Pokémon was found (unverified absence). No Quest card-to-creature project was found among Meta's samples.

---

## 4. Meta MR design guidelines (actionable)

**Placement** [MR key considerations, updated 2025-10-07](https://developers.meta.com/horizon/design/mr-design-guideline/), [Scene understanding, updated 2025-10-08](https://developers.meta.com/horizon/design/mr-design-scene/)
- Place content about 1 m away, "slightly below the user's line of sight". Align objects to the table and keep them grounded.
- Pin objects with a drop shadow or halo. Give visual or audio cues when something lands on a table.
- Occlude with scene volumes or the Depth API, otherwise objects look like they float.
- Avoid content that appears suddenly too close or too big; fade large objects in.
- Design alternative placements for rooms without a suitable surface.
- Minimize visualizing physical surfaces, unless users need confidence that the scan worked.

**World-locked vs head-locked:** avoid HUDs locked to the head, which tire the eyes. Lock content to the world, or let it follow loosely with smoothing, and billboard labels. [MR key considerations](https://developers.meta.com/horizon/design/mr-design-guideline/)

**UI panels and readability** [Hands UI best practices, updated 2026-09-24](https://developers.meta.com/horizon/design/hands-ui-best-practices/)
- Touch UI sits at 42–46 cm. Ray UI sits between 0.8 and 3 m. Avoid the 0.5–0.8 m band.
- Hit targets are at least 48dp, about 22 mm at touch distance (about 2.5–3° of view). Keep 12 mm between targets.
- Put frequent controls in the lower half of the panel. Don't anchor menus to a moving wrist.
- Keep roll locked and let users reposition panels.
- Typography: sans-serif, 14px minimum, 18px or more for comfort, avoid pure white and pure black. [Typography](https://developers.meta.com/vr/design/styles_typography/) (fetched via search summary only, so this is partly unverified)

**Hands vs controllers** [Hands best practices, updated 2026-09-14](https://developers.meta.com/horizon/design/hands-best-practices/)
- Hands suit direct manipulation and pointing. Controllers suit many simultaneous inputs.
- Support both and design hands-first. Teach one core interaction, such as pinch to select.
- Give visual and audio confirmation for every action.
- Avoid long raised-arm use and timed reflex events, and use forgiving gesture recognition.

**Scene scan onboarding** [Scene best practices, updated 2026-10-07](https://developers.meta.com/horizon/documentation/native/scene-best-practices/), [Health & safety: scene, updated 2025-10-08](https://developers.meta.com/horizon/design/mr-health-scene/)
- Show the scene mesh at startup and say what coverage you need.
- Check that the user is inside the loaded room, and prompt a new capture if not.
- Make interactive hitboxes on tables generous, because the surface can drift a few cm.
- Manual capture lets users add "couch, table, and desk", and it is "required for proper occlusions" with individual objects.
- Scene capture "is not a safety feature".
- Ask users to clear the play area, and avoid content they must reach for right next to furniture.

**Comfort and onboarding** [MR key considerations](https://developers.meta.com/horizon/design/mr-design-guideline/)
- Shorten the "time to fun" and give an untimed place to practice gestures.
- Support seated play (expect about half of users to sit) and don't make users bend down.
- No teleport in passthrough; use fades.

---

## 5. IP constraints (not legal advice)

- **Ownership:** "Pokémon, Pokémon character names… are trademarks of Nintendo", © Nintendo/Creatures Inc./GAME FREAK inc. [pokemon.com legal information](https://www.pokemon.com/us/legal/information)
- **pokemon.com Terms of Use** (last update June 15, 2023): [Terms of Use](https://www.pokemon.com/us/terms-of-use)
  - Content is licensed for "personal, noncommercial home use only".
  - Users may not "Modify, or create derivative works based on, the content", and may not use it for commercial purposes.
  - On permission requests (Section 3): "our policy is to decline use of our trademarks and copyrights".
- **Fan art:** the legal page covers fan art only as a license *to* Pokémon. It grants creators no right to use Pokémon IP "beyond a personal, noncommercial home use". No published fan-content or fan-game policy was found. [pokemon.com legal information](https://www.pokemon.com/us/legal/information)
- **3D Pokémon models:** no official or licensed source was found. Fan-made or game-ripped models (Sketchfab, sprite packs) do not carry TPC's rights; the PokéAPI sprites repo itself says "Copyright The Pokémon Company". [sprites LICENCE](https://github.com/PokeAPI/sprites/blob/master/LICENCE.txt) Whether an EU or Italian teaching exception covers an exam demo is not verified (EUR-Lex could not be fetched); ask the university.
- **Lower-risk alternatives:**
  - Original or CC0 creatures. Quaternius "Cute Animated Monsters" is CC0, "free to use in personal and commercial projects": 21 animated monsters in FBX, glTF, OBJ and Blend. [Quaternius pack](https://quaternius.com/packs/cutemonsters.html)
  - Map each card's Pokédex id to a stand-in creature, keeping the Pokémon name and type only as text.
  - Keep the demo private: no public repo or store release with Pokémon assets.
