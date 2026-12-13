# Crusty GTA 6 VR: what still needs doing

Everything known to be open, by area. It will grow. Within each group, what the game is worst without comes first.
"Unconfirmed" means it is built but nobody has checked it with a headset on. If you fix one, say what you tested
it on.

## Camera and view

- [ ] Confirm the camera stays at the character's eyes in the headset (the fix for it floating above or behind him is built, unconfirmed)
- [ ] Head roll and turn speed with a real head (only checked with stand-in values)
- [ ] The game's own camera pitch does not always reach the wanted angle (seen in one log; cause not found)
- [ ] Two-eye mode (`VICTORY_VR_3D=eyes`) shows doubles on moving things; true per-eye rendering on every frame, without alternating, is the goal
- [ ] Depth mode smears near close objects, where what one eye should see behind an edge is filled from beside it (more visible now that a car's inside has its real depth)
- [ ] Cutscenes, vehicle interior cameras and scripted cameras: never looked at in VR
- [ ] Comfort options: snap turn, vignette while moving, seated mode, height calibration

## Body and hands

- [ ] Palm and wrist angles with real controllers (arms are verified only against stand-in targets)
- [ ] The right arm is out of reach in the aim stance (seen with stand-in hands)
- [ ] Crouch by headset height: not working, off by default; neither the game's stance call nor the stick click crouches
- [ ] Looking far down flipped the body: fixed in a test run, unconfirmed in the headset
- [ ] Fingers: no finger posing or grip animation
- [ ] Left hand in vehicles (steering wheel, door handles) and the body in vehicles beyond the spine turn
- [ ] Body turn while swimming, climbing, in ragdoll and in cover: untested

## Guns

- [ ] The aim mark and the hidden game crosshair are unconfirmed in the headset (the mark's place and the shader are checked in test runs, the picture itself is not)
- [ ] The grip takes about half a second to settle when a weapon is first drawn
- [ ] The gun's grip is verified with the pistol only; other weapons hold differently
- [ ] Some guns do not work from the weapon wheel; which ones is not known yet
- [ ] Two-handed grip: squeeze the left grip by the gun to take hold, release to let go. The left hand's place and both hands' finger poses come from the game's own aiming hold, and are only known once the game has really aimed that gun (hold the left trigger for a second). The brief automatic aim on drawing a gun is meant to do that for you but did not reliably make the game aim in test runs
- [ ] Until the game has aimed a gun: the fingers stay as the game carries it and the left hand holds where it grabbed
- [ ] Hand placement is checked by eye in test pictures with one rifle and one pistol only
- [ ] Dual wielding: not possible yet. Asked to carry a second handgun at the left-hand attach point, the game holsters it (attach point 2). It needs a way to make the game hold and fire a second weapon, or the holstered gun drawn in the left hand with its own firing
- [ ] Left-hand weapons (the left attach point is inferred, never seen in use)
- [ ] Bullets from the muzzle: shots go where the game's camera is steered to (the barrel's line at 25 m) and do not yet start at the muzzle
- [ ] Recoil is now none at all in the hand; a small kick of the gun itself would look better
- [ ] Barrel direction for every weapon (learned per weapon while aiming; only the pistol is verified)
- [ ] Aiming down sights by bringing the gun to the eye
- [ ] The holstered gun is shown in the hand when not aiming
- [ ] Reload by hand is in (left grip at the magazine, hand to the hip, back to the magazine: the game reloads; checked in a test run by the ammunition counter), unconfirmed in the headset. The magazine does not come out in the hand: it stays in the gun until the game's own reload swaps it, and the left hand does not follow that animation
- [ ] The magazine in the hand: not solved. Three ways were tried and none moved what is drawn: writing the magazine's bone (`wpn_anim_mag`) in the gun's pose; hooking the two functions that wrote that memory (`0x4da5670`, `0x4da4e20`), which turned out never to be called for the gun (the memory traced is shared scratch space); and re-placing the two entities the game sets by the gun during its reload (one at the magazine well, one in its left hand), which are not the visible magazine. What draws the magazine is still unknown
- [ ] Guns whose model has no `wpn_anim_mag` bone (revolvers, shotguns?) have no reload by hand yet
- [ ] Weapon switching by gesture, melee, throwables
- [ ] During cutscenes and fades the interface plane shows as a dark box in the middle of the view
- [ ] Hand placement on the gun: fixed for the assault rifle in side-camera test pictures (right hand closed on the pistol grip, left hand under the handguard when it holds, as the game's own aim has them); other guns and the headset unconfirmed. It still needs the game to have truly aimed that gun once
- [ ] Picking guns up from the world with the hands
- [ ] LARP and VODKA still have the older gun code (the gun trails the hand and shakes with recoil there): their VR changes need this fix carried over

## Menus and interface

- [ ] The weapon wheel: while it is open the game stops updating its camera, so the picture stays where it was and the head no longer turns the view (it feels like a flat screen). The wheel itself is now drawn larger; the view still needs to follow the head
- [ ] The new interface layout is checked in test pictures only, not in the headset: the interface within about 25 degrees of the middle, the minimap larger and low in the middle, the interface seen 0.8 m away
- [ ] The minimap's place in the interface plane is fixed for a 16:9 picture
- [ ] The VR view on screen (the launcher's switch) shows the left eye only, needs the window and the headset's picture to be the same size, and with no headset the hands stay where the game animates them
- [ ] The VR settings menu (right grip + left menu button, or `F4`): shown in test pictures, the controllers' part unconfirmed in the headset; the whole `F1` menu is keyboard only now
- [ ] If everything looks zoomed in: whether "VR zoom" or the field of view is the right fix is not known; the game also narrows its view when aiming
- [ ] The Menyoo DX12 mod menu in the headset: the overlay layer is built, unconfirmed
- [ ] Pause menu, map, phone and subtitles: placement in VR
- [ ] Health and the like as wrist or world-anchored panels instead of a plane

## Launcher and install

- [ ] A real first-time install on a clean machine (the download and the VR change are tested; the long build after them only against a stand-in port folder)
- [ ] The launcher's Play buttons with the real game
- [ ] The OpenXR loader the installer builds, in the game (the test PC uses one built earlier by hand)
- [ ] The package-install step of the one-line installer (the test PC already had everything)
- [ ] Image-based systems (Bazzite, SteamOS, Silverblue): the installer only names the packages there
- [ ] The VR settings as rows in the launcher (today only in the port's `run.conf`)
- [ ] Headset runtime help: find or start WiVRn, and say clearly when the headset is not connected
- [ ] Updates from the launcher, and a button that saves the log for a bug report

## Other ports

- [ ] LARP: the VR change builds but has never been run. First things to check: whether the headset runtime is reachable inside umu's container, whether the VR pass compiles with the prefix's shader compiler, the camera and first-person hooks next to LARP's own first person and field of view
- [ ] LARP on Windows: the same program should work there with `openxr_loader.dll` beside `larp.exe` and `LARP_VR=1`; never tried
- [ ] VODKA on Windows: the VR change builds but has never been run. First things to check: the OpenXR session on a native runtime (SteamVR, Meta Link, Virtual Desktop), the picture's format and size, the camera hooks next to VODKA's own first person
- [ ] A launcher for Windows (today VODKA's VR is set up by hand, `docs/WINDOWS.md`), or prebuilt programs so nobody has to build
- [ ] Every other port still needs a VR change made (`vr/patches/`)
- [ ] victory-linux-nvidia: no look hook, different pad and present code; needs porting and someone with an NVIDIA card to test
- [ ] Newer commits of the supported port: its VR change is made for one pinned commit, and three files conflict at the port's newest
- [ ] Separate the VR code from the port's own files so one change fits more ports
- [ ] Other builds of the game: every address is for Xbox build 1.0.2.1 only

## Stability and performance

- [ ] "Host GPU device removed" ended one test run; not reproduced, cause unknown
- [ ] Frame generation and OptiScaler NR are off in VR; whether either can work is not looked into
- [ ] No performance measurements in VR yet: frame rate, frame times, reprojection
- [ ] Other headsets and runtimes (SteamVR, Monado, Index, Pico): only a Quest 3 over WiVRn has been used

## Code housekeeping

- [ ] The test-only memory tracer (`vrwatch.rs`) and the `VICTORY_VR_TEST_*` switches are in the shipped build
- [ ] Formatting and a full test pass over the VR files
