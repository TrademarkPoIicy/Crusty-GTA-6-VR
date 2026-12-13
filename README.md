# Crusty GTA 6 VR

GTA 6 in a VR headset on PC: first person from the character's own eyes, your head and hands on his skeleton,
and guns that go where your hand goes.

Crusty is a VR mode for the PC ports of the game, with a launcher, not a port itself. It keeps a VR change for
each port it supports, on Linux and on Windows. On Linux you open the launcher, choose which port you use and
where your game files are, press Install, and play: it downloads the port, puts the VR mode into it and builds
everything it needs. On Windows the steps are by hand for now ([docs/WINDOWS.md](docs/WINDOWS.md)).

> [!WARNING]
> **This has only ever been tested on one PC**, the one listed below. Nobody has run it on any other machine,
> card, headset or distribution, so expect things to break on yours. It is a work in progress, and some parts are
> checked only in unattended runs with stand-in hands, not yet with a headset on. See
> [What works](#what-works-in-vr).

> [!NOTE]
> **If you have an AI coding tool, go ahead and make your own fixes where you need them.** I will make slight
> modifications and improvements over time, but I am only a vibe coder, not a full-time developer.

The one PC it has been tested on:

| | |
| --- | --- |
| Processor | AMD Ryzen 9 7950X3D (16 cores, 32 threads) |
| Graphics card | AMD Radeon AI PRO R9700, 32 GB (RDNA 4) |
| Memory | 64 GB |
| System | Fedora Linux 45 Workstation, kernel 7.3.8, GNOME 51 on Wayland |
| Proton | GE-Proton11-11 |
| Headset | Meta Quest 3, streamed with [WiVRn](https://github.com/WiVRn/WiVRn) 26.11 |

No game files are here, and no port's code either. You need your own copy of the game.

## Install

The launcher is for Linux. For Windows there is one port, by hand: [docs/WINDOWS.md](docs/WINDOWS.md). On Linux,
one line, in a terminal opened in the folder you want it in (for example `~/Games`):

```sh
curl -fsSL https://raw.githubusercontent.com/TrademarkPoIicy/Crusty-GTA-6-VR/main/get-crusty.sh | bash
```

It downloads Crusty into a new `Crusty-GTA-6-VR` folder there, installs the packages the launcher and the VR
build need (through `sudo`, on Fedora, Debian/Ubuntu and Arch; elsewhere it names them), puts the launcher in the
app menu and on the desktop, and opens it. Run the same line again in the same folder to update. Options go after
`bash -s --`: `--dir <path>`, `--no-packages`, `--no-desktop`, `--no-open`. To read it first, open
[`get-crusty.sh`](get-crusty.sh).

Then, in the launcher's window:

1. **Port**: which port of the game you use (see [Ports](#ports)).
2. **Game files**: the folder of your own copy of the game, the one with `game_scarlett_master.exe`. Nothing in it
   is changed.
3. **Install**: does what is missing, in order, with the output shown: downloads the port, puts the VR mode into
   it, runs the port's own setup (driver, Direct3D layer, the port), FSR 4, the OpenXR loader, the game's shaders
   and pipelines. The first time takes a long while and about 20 GB. When a step stops, what it said is in the
   window (often a line naming packages to install first).
4. **Play**: *Play in VR* with your OpenXR runtime running (WiVRn, Monado or SteamVR) and the headset connected, or
   *Play flat* on the screen. Without VR nothing of the VR mode is loaded and the port plays as it always did.
   With the *VR view on screen* switch on, the game's window shows what the headset's left eye sees, and *Play in
   VR* also starts with no headset connected: a way to look at VR on a flat screen.

You also need what the port you choose needs: its graphics card, Steam with a Proton that has `wineopenxr`
(GE-Proton), and disk space. The port's own README, in `ports/<port>/` after the download, has its requirements,
settings and troubleshooting.

## Ports

Crusty keeps a VR change for each port it supports (`vr/patches/`) and a list of the ports it knows
([`vr/ports.json`](vr/ports.json)). The aim is every port; this is where it stands.

| Port | Cards | VR |
| --- | --- | --- |
| [VIctory xmem](https://github.com/lobomfz/VIctory-xmem) | AMD | Works. Downloaded at the commit the VR change is made for. The only port VR has run on |
| [LARP](https://github.com/larpcity/larp) | NVIDIA and AMD | Ported and it builds, but **it has never been started in VR**. No F1 menu or mod menu in the headset there. Expect the first run to need fixes |
| [VODKA](https://github.com/skuza-oss/vodka) | NVIDIA and AMD, **on Windows** | Ported and it builds, but **it has never been started**, on Windows or anywhere. The Crusty launcher does not run on Windows: the steps are in [docs/WINDOWS.md](docs/WINDOWS.md) |
| [victory-linux-nvidia](https://github.com/dfmbrollins/victory-linux-nvidia) | NVIDIA | Not yet. It has no look hook and its pad and present code differ; it needs someone with an NVIDIA card |
| A port in a folder on your PC | any | Crusty tries each VR change it has on your checkout and changes nothing when none fits |

Adding a port: get the VR mode working in a checkout of it (the code is the same Rust files; what differs between
ports is the few places it hooks in), add the port to `vr/ports.json` with the commit you worked from, and write its
change with `tools/make-patch.sh <port id> <your checkout>`. `scripts/vr-port.sh check <folder>` says which files
of a checkout a change does not fit.

## What works in VR

| Part | State |
| --- | --- |
| Picture in the headset through OpenXR (WiVRn, Monado, SteamVR by Proton's `wineopenxr`) | Works |
| 3D from the frame's depth map (`VICTORY_VR_3D=depth`, both eyes every frame) | Works |
| True per-eye views on alternate frames (`VICTORY_VR_3D=eyes`) | Works, but moving things double; `depth` is the default |
| Camera locked to the character's eyes by his head bone; the head turns and tilts the view | Works |
| Controllers as the gamepad; right stick turns the whole body | Works |
| Arms follow the controllers (two-bone IK on the skeleton, also in cars) | Works in test runs; needs more headset time |
| Gun rides the right hand and points where the controller points; shots go there | Works in test runs (pistol); needs more headset time |
| VR settings menu from the controllers (right grip + left menu button; `F4` on the keyboard) | Works in test runs; not confirmed in the headset |
| [Menyoo DX12](https://github.com/joeplenty/menyoo-dx12) mod menu shown in the headset | Built; not confirmed in the headset |
| Crouch by headset height | Not working, off by default |
| Two-handed grip: the left hand on the barrel steers it | Works in test runs (pistol, assault rifle); not confirmed in the headset |
| A crosshair where the gun aims | Works in test pictures; not confirmed in the headset |
| Reload by hand: grab the magazine, hand to the hip, back to the gun | Works in test runs (the game reloads); the magazine itself is not in the hand |
| Dual wielding | Not done: the game holsters a second gun instead of putting it in the left hand |

In the headset, hold the right grip and press the left controller's menu button for the **VR settings menu**
(on the keyboard: `F4`): the sticks select and change, X resets, B closes. HUD size, field of view, zoom, the
minimap's place and the rest are there, and they apply as you change them.

Everything still open is in [TODO.md](TODO.md).

## Settings and notes

The VR settings are the `VICTORY_VR_*` rows in the port's `run.conf.default` once the VR mode is in it; set them in
the port's `run.conf`. How the VR mode is built, and the addresses in the game it depends on (Xbox Series build
`1.0.2.1`), are in [docs/VR-NOTES.md](docs/VR-NOTES.md). Unattended test runs without a headset: `tools/vr-test.sh`
in the port.

## Credits and licence

The VR change is made of changes to a port's code, so it carries that port's licence: GPL-3.0, see
[LICENSE](LICENSE). The ports are the work of their own authors and contributors, named in each port's README.
The first-person camera place and several game addresses come from
[Menyoo DX12](https://github.com/joeplenty/menyoo-dx12).
