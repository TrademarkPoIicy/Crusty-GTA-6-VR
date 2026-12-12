# Windows: VR in VODKA

> [!WARNING]
> **Nobody has ever started this.** The VR mode was written and tested on Linux, in another port. For VODKA it
> was ported by reading the code, and it compiles; it has not been run on Windows, in a headset or otherwise.
> Expect the first run to need fixes. If you have an AI coding tool, give it this page, `docs/VR-NOTES.md` and the
> log.

The Crusty launcher is for Linux. On Windows you put Crusty's VR change into [VODKA](https://github.com/skuza-oss/vodka)
yourself and use VODKA's own launcher.

## 1. Get VODKA's code with the VR change in it

In PowerShell, with [Git for Windows](https://git-scm.com/download/win) installed:

```powershell
git clone https://github.com/TrademarkPoIicy/Crusty-GTA-6-VR
git clone https://github.com/skuza-oss/vodka
cd vodka
git checkout ad61e45734ef790fe2de3f16e425eb566e48fc2d
git apply ..\Crusty-GTA-6-VR\vr\patches\vodka.patch
```

The change is made for exactly that commit of VODKA (release v0.7.0).

## 2. Build it

What you need is in VODKA's README under "Build from source": rustup, the Visual Studio Build Tools (C++ x64
workload and the Windows SDK) and an x64 `dxc`. Then, for the game runtime alone:

```powershell
$env:RUSTFLAGS='-C target-cpu=x86-64-v3'; cargo build --locked --release -p larp
```

Copy the `vodka.exe` it makes (under `target\release\`) over the `vodka.exe` of an installed VODKA v0.7.0, and keep
that install's `shader-replace` folder. VODKA's launcher needs no change. (`.\scripts\build-release.ps1
-SkipInstaller -AllowDirty` builds the whole portable folder instead.)

## 3. The OpenXR loader

Put the 64-bit `openxr_loader.dll` beside `vodka.exe`. It is in the Khronos
[OpenXR SDK release](https://github.com/KhronosGroup/OpenXR-SDK/releases) for Windows (the `x64\bin` folder of the
loader zip). It may need the Visual C++ redistributable.

## 4. Play

1. Make SteamVR, Meta Quest Link or Virtual Desktop the active OpenXR runtime and connect the headset.
2. Make a text file `vr.ini` beside `vodka.exe` with the line `LARP_VR=1` (or set the environment variable
   `LARP_VR=1` before starting VODKA's launcher). Take the line out, or set it to `0`, for flat play.
3. Start the game as usual and choose your game folder in VODKA's launcher. In the log, lines beginning with
   `vr:` say what happened; `vr: headset session open` means the headset is in use.

Use DLSS, FSR or XeSS as the upscaler (the 3D picture is made from its depth map); turn off VSync, HDR, frame
generation, Frame Warp and Ultrawide; and leave VODKA's own first person (F7) off, or hands and guns will not
follow the controllers.

The settings are `LARP_VR_...` names in `vr.ini` (one `NAME=value` a line) or the environment; the table is in the
"VR headset (experimental)" section the change adds to VODKA's README.

## What is not there

- The F1 settings menu and the Menyoo mod menu in the headset (VODKA has neither); its F10 menu and F9 overlay
  show in the window only.
- XInput is left alone on Windows: the controllers reach the game as its first gamepad only.

## What is most likely to go wrong first

- The OpenXR session not opening on a native runtime: it has only ever run through Proton's bridge.
- The runtime refusing the picture's format or its two-wide size (it then falls back to a flat picture).
- A change of resolution or renderer in play stops the headset picture until the game is started again.
- Controllers other than Touch rely on the runtime remapping them.
