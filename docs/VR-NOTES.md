# VR mode: state and findings (2026-12-12)

Working notes for the VR mode: what exists, what was found, and the addresses it depends on. Never build while
an instance of the game runs.

## What exists

- `crates/victory-vr`: pose math, play rig, two-bone IK, stick helpers (portable, tested).
- `crates/victory-gpu/src/vr.rs` + `vr/xr.rs`: OpenXR session on its own thread and queue (hand-written bindings,
  loader from `deps/openxr/openxr_loader.dll`), head pose, controllers, two quad layers (one per eye) on a screen
  placed where the head looked when the frame's camera was set. A report line every 2 s (`vr: last 2 s`).
- `crates/victory-gpu/src/host/vr.rs`: the presented frame into the session's image. Modes (`VICTORY_VR_3D`):
  `depth` (default; both eyes every frame from the frame and its depth map), `eyes` (camera moved per eye on
  alternate frames; each frame shown to the eye it was drawn for), `0` (flat copy). The interface plane is drawn
  around the middle at `VICTORY_VR_UI_SCALE`.
- `crates/victory-hle/src/mousehook.rs`: the head's heading and pitch change added to the look hook's deltas.
- `crates/victory-hle/src/vrcam.rs`: detour of the camera-update function; first person (camera at the player's
  position + eye height, ahead along the heading), wide field of view, per-eye shift.
- `crates/victory-hle/src/modules/gameinput.rs`: controllers as the first pad (also through XInput); right stick
  button toggles first person; right grip held (no weapon in the hand): left stick is the D-pad.
- Self-runs are allowed by the user since 2026-12-12 (press A at the start screen: `VICTORY_AUTO_ENTER=1`).
- `run.sh`: `VICTORY_VR=1` block (bridge manifest into the prefix, loader path; MAKO, frame generation, NR and
  Menyoo off for the run). Without VR the runtime is hidden (`XR_RUNTIME_JSON=/nonexistent`).

## Things found the hard way

- A visible OpenXR runtime at device creation breaks the unified memory: Proton's vkd3d asks `wineopenxr` for
  Vulkan extensions and each 3.8 GB mirror then takes seconds (the title's 30 s watchdog ends the start). So
  `wineopenxr` is disabled by the prefix's `DllOverrides` until the device stands (`vr::before_device`), then
  allowed for the session's own load.
- The session must not be bound to the host's queue (own queue on the same device).
- Menyoo reads pads from XInput only, never from the title's GameInput; it has no setting to start in first person.

## Addresses for build 1.0.2.1 (from Menyoo DX12 v3.0.1's source and address table,
`xmem/game/menyooStuff/rvas.json`)

- Rendered camera frame `0xa02cf40`: rows right `+0x00`, forward `+0x10`, up `+0x20`, position `+0x30` (x and y
  within a 32 m sector, z, sector numbers packed in the fourth word), vertical field of view in degrees `+0x50`.
- Camera update function `0x5489f0`, called once from `0xa81960`; the caller copies the frame right after.
- Local player ped pointer `0xab56e38`; ped matrix rows at `+0x40..`, packed position `+0x70`; entity id `+0x9c`.
- Frame clock in ms `0xabbef40`. Frame viewport table `0xa94bbb0` (records of `0x730`).
- Ped skinning: function `0x355b170(draw_buf, ped, mode, frame, flag)`, called from `0x35ac160`.
- Skeleton pose buffer (Menyoo `with_scaled_player_skeleton`): `buf = *(skel)`, bone count `skel+0x1d4`, slot
  count `skel+0x1d8`; a bone's slot is the `i16` at `buf + slots*0x60 + 0x30 + bone*2`; a slot's transform is at
  `buf + (slots+1)*0x30 + slot*0x30`: quaternion `+0x00`, position `+0x10`, scale `+0x20`, in the ped's space.
  Bone id to index: function `0x746e0`. Menyoo looks bones up by name (`find_bone(b"SKEL_Head")`, `src/hook.rs`).

## Open, in the order the user wants them

1. Camera glued to the eyes: done in `vrcam.rs` (2026-12-12). The player's skeleton is reached as Menyoo does:
   `0x4d9fa40(entity id at ped+0x9c)` gives the ped's slot table, `0x4db7870(table)` its animation owner, the
   skeleton is `*(*(owner+0x80)+0x40)`; the head bone is `SKEL_Head` (index 218) by `0x746e0`. A self-run
   (`VICTORY_VR_TEST=1 VICTORY_AUTO_ENTER=1 VICTORY_BENCH_ROUTE=downtown`) logs "the player's skeleton is
   found" and "head bone: followed". What it looks like in the headset is for the user to say; the eye offset
   from the bone is `VICTORY_VR_HEAD_UP` / `VICTORY_VR_HEAD_FORWARD`.
   The player's ped is not the entity the ped skinning function (`0x355b170`) takes, and the entity block
   look-up `0x4eaa5c0` does not know its id: neither leads to the skeleton.
2. Hands: written 2026-12-12 (`crates/victory-hle/src/vrhands.rs`), seen working only in the log so far.
   - `vr.rs` has a grip pose action for each controller (`/user/hand/*/input/grip/pose`), located against the
     view space each frame: `victory_gpu::vr::hands()`.
   - The three functions that make skinning matrices are detoured (`0x4e333f0(job)`, the skeleton in the job's
     first word; `0x534dba0(skeleton, out, count, remap)`; `0x534d620(out, skeleton, remap, count, dq)`; each
     begins with pushes). For the player's skeleton the arms are turned in the pose buffer before the call and
     put back after: two-bone IK on `SKEL_[LR]_UpperArm` / `Forearm` / `Hand` (indices 117-119 and 325-327),
     the hand laid as the grip lies by its finger roots (`SKEL_[LR]_Finger10/20/40`). Parents: `i16`s at
     `*(*(skel+0x18)+0x40)` for the first `*(skel+0x1d0)` bones, `*(skel+0x198)` for the rest. Quaternions are
     x, y, z, w and turn vectors the usual way; the ped's space is x right, y forward, z up, origin near the
     pelvis (head bone about z 0.6, shoulders x ±0.19, arm 0.56 m).
   - The hand's place: eyes (head bone + `vrcam::eye_from_head`) plus the grip's position along the camera's
     right, up and forward, through the ped's matrix. `VICTORY_VR_HANDS=0` leaves the arms to the title.
   - `VICTORY_VR_TEST=1` runs without a runtime now (`run.sh`) and holds two hands out ahead of the chest when
     no controller is tracked; "vr: hands: last 2 s" gives calls, arms moved and, for each arm, shoulder, head,
     wrist asked for and reached. A self-run gave the wrists where asked whenever the route's camera faced
     the way the ped does.
   - The body faces where the head looks (`VICTORY_VR_BODY`, on by default): before the arms are placed every
     bone is turned about the head bone's upright axis by the angle between the camera's forward and the
     ped's; in a vehicle (`current_vehicle` `0xab760c8` not null) only `SKEL_Spine0` (bone 109) and what
     hangs on it, about the waist, at most 69 degrees. Without it the hands were placed from the camera while
     the body faced where the ped walks, so the arms went behind the back. Seen in a captured frame in the
     car; on foot only in the log (turned 60 to 99 degrees, wrists reached).
   - Later the same day, after the user's headset test (looking far down flipped the body; on foot only the
     upper body turned): the turn is now taken from the camera's right (level at any pitch), and "in a seat"
     needs the vehicle pointer and the knee about level with the hip (`SKEL_L_Thigh` / `SKEL_L_Calf`), since
     the pointer is `[inference]` not cleared on getting out. The body is left to the title outside first
     person. `VICTORY_VR_TEST_TURN=<degrees>` with `VICTORY_VR_FIRST_PERSON=0` (test runs) turns the body in
     the title's own camera: a capture from behind showed legs and trousers turning with the torso on foot.
     The whole-ped skinning function (`0x355b170`) is hooked too but is never called with the player's ped.
   - Crouch from the headset (`VICTORY_VR_CROUCH`): `vr.rs` keeps the head's height (stage space where the
     runtime has one) and the standing height (the tallest lately); 35 cm below it `vrcam.rs` calls
     `set_ped_stance` `0x4be0420(ped, 1, 1)`, within 22 cm `(ped, 0, 1)`, on the change only, not in a
     vehicle. `VICTORY_VR_TEST_CROUCH=1` toggles it every 4 s: the calls ran clean; no crouched frame seen.
   - 2026-12-12, later: crouching from the headset does not work and is off by default. A test from an
     outside camera (`tools/vr-test.sh ... VICTORY_VR_TEST_CROUCH=1 VICTORY_VR_TEST_CAM=1.8,1.2,0.3`) showed
     the player upright after `set_ped_stance(ped, 1, 1)` and after the left stick's button (which
     switched something else: the picture went darker and the HUD left). What crouches the player in this
     build is not known. The right stick's button no longer switches first person off (the user turned
     with that stick, pressed it in by accident and saw the title's camera above the head): first
     person is only switched by `VICTORY_VR_FIRST_PERSON`. Menyoo is loaded in VR again (`run.sh`,
     `VICTORY_VR_MENYOO=0` leaves it out; the test script does). The interface plane is narrower than it
     is tall now (`VICTORY_VR_UI_WIDTH` 0.36 of the picture's width, `VICTORY_VR_UI_SCALE` 0.5 of its
     height): at 96 degrees from top to bottom a 16:9 picture is 126 degrees wide, and at 0.6 of it the
     interface's corners were 50 degrees to the side. Unseen in a headset.
   - 2026-12-12, evening. The camera is placed at the eyes whether or not the head steers (it used to stop
     when the headset was not tracked, and the title's camera behind the head showed). Menyoo draws over
     the swap chain's picture inside `Present`, after the headset's picture is taken: `host/vr.rs` keeps a
     copy of the window's picture before the present (`vr_before_present`) and the buffer after it
     (`vr_presented`), and the next frame draws where the two differ (red channel, `pad` 3 in the shader)
     into each eye, sized as the interface. Unseen in a headset. Beside Menyoo `XInputGetState` begins
     `55 48 83 ec 30`, not Wine's hot-patch instruction: both are detoured now. With a view for each eye
     on alternate frames each eye's screen stays where its own frame's head looked (`screens`), and a
     frame drawn from the head's whole orientation is shown on a screen tilted the same (`view_applied`).
   - Not done: the forearm does not twist with the wrist; fingers keep the title's animation; what the ped
     holds (a weapon) is placed by the title from the pose it animated, so it does not follow the moved hand.
   - The settings menu from the controllers: right grip held + the left controller's menu button opens and
     closes it; open, a stick selects and changes, A applies, X resets, B closes (`vr::menu_keys`, read by
     `host/panel.rs`); the pad is neutral for the title meanwhile. The menu's texture is drawn into each eye's
     picture (`host/vr.rs`, `panel::VR_MENU`), not in the flat mode. Unseen in a headset so far.
   - Weapons, first part done 2026-12-12 (`crates/victory-hle/src/vrguns.rs`): what a hand holds goes with
     the moved hand, and points where the controller points.
     - How the title places a carried weapon was found with `vrwatch.rs` (a page made read-only, the writers
       of a range noted): one function, `0x11d0a0(entity, matrix, tell)`, copies 64 bytes to `entity + 0x40`
       (rows right, forward, up, then the packed position) and with `tell` calls the entity's method at
       `+0x1a0` of its table. It is detoured (`c5 fc 10 02 c5 fc 10 4a 20` begin it); for a weapon in a hand
       of the player's the matrix is turned and moved as that hand was (from where the title animated the
       hand bone to where the arm's solution has it, `vrguns::hand_moved`), and the title's own update,
       drawing and attachments follow. Writing `entity + 0x70` later in the frame, or the weapon's own
       skeleton during its skinning, changes nothing that is drawn.
     - The weapons a ped carries: `get_ped_weapon_mgr` `0x51cada0(entity id)`, equipped slots at
       `manager + 0x1410 + 0x88 + point` (18 attach points, `0xff` none), the slots' array at `+0x1488`,
       `resolve_slot_weapon_obj` `0x1d89d0(slot + 0x80, owner)`. Point 0 is the right hand; 2 a holster
       (the pistol is tucked in the waistband at the back); 1 `[inference]` the left hand.
       `get_ped_held_weapon_obj` gave nothing in these runs. A weapon's skeleton (76 bones for the pistol)
       has its parent matrix pointer (second word) at `object + 0x40`.
     - Pointing: `vr.rs` has an aim pose for each controller (`aims()`); the hand bone is turned so that the
       weapon, lying in the hand as the title holds it (`vrguns::lie_in_hand`), has its barrel along the
       ray. The pistol's model has its barrel along its own -X and its top along +Z.
       (Corrected later the same day: the barrel is along the model's +X. It is learned for each weapon
       while the left trigger is held: the title's animation then holds the barrel along the title's
       camera, so the model's axis nearest the camera's forward is the barrel's; +X until learned.)
     - The view and the aim are apart (`VICTORY_VR_AIM`, on): in first person `vrcam::head_view` writes the
       head's own orientation (heading, pitch and roll) into the rendered camera frame's rows, from the
       headset's rotation and the world heading of its heading 0 (taken from the title's camera after a
       gap; the right stick turns it, `VICTORY_VR_TURN_SPEED`). The title's own camera, which the shot
       follows, is turned through the look hook (`vrcam::steer`, replacing what the title put in the look
       block) to where the head looks or, with a weapon in the right hand, to the point 25 m out along the
       controller's aim ray. The camera function does not fill the frame on every call: a forward equal to
       the one written last is ours, and only a fresh one says where the title's camera points. A test
       (`VICTORY_VR_TEST_HEAD=0 VICTORY_VR_TEST_AIM_YAW=-30 VICTORY_VR_TEST_AIM=fire`) had the title's
       camera settle on the wanted heading to 0.01 degrees and the pistol's shots land on a pillar 30
       degrees right of the view's middle.
     - Not done: the title's crosshair is still drawn in the middle of the picture and no longer says where
       the shot goes; nothing for the second hand on a long gun; no weapon in the left hand (the title
       carries one weapon; dual wielding needs a second object placed and fired by us); a holstered weapon
       is only in the hand while the title draws it (aiming); the stand-in right arm is out of reach in
       the aiming stance in test runs (cause not looked at); only the pistol was tried.
   - Test runs without anyone playing: `tools/vr-test.sh <name> [seconds] VAR=value...` starts the diagnostics
     build (`PROFILE=diag PKG=victory ./build.sh build`), saves a frame every 3 s once the player's
     skeleton is found, stops the game and prints the VR lines of the log. Switches: `VICTORY_VR_TEST_GUN=
     7f0243fe` (the player is given a pistol and takes it), `VICTORY_VR_TEST_AIM=1|fire` (left trigger held,
     right pulled every other second), `VICTORY_VR_TEST_CAM=right,forward,up` (the camera that far from the
     player, looking at them; the stand-in hands are then ahead of the ped), `VICTORY_VR_FIRST_PERSON=0`
     with `VICTORY_VR_TEST_TURN=<degrees>`, `VICTORY_VR_TEST_CROUCH=1`, `VICTORY_VR_TEST_WATCH=1` (the
     writers of the held weapon's matrix). Without a route the player stands on a pavement downtown.
   VR settings are live: `victory_gpu::vr::setting` reads `run.conf` every second (group "VR" in
   `run.conf.default`, so the F1 menu and the launcher list them) and `adjust` changes one in play (right grip
   held: right stick the eyes, Y/X the interface size, B/A the field of view).
3. True stereo at full rate is not possible by a hook (the scene would be drawn twice); `eyes` mode halves the
   rate for each eye, `depth` keeps it. `[inference]` a hybrid (true view for one eye, depth view for the other)
   has not been tried.
4. Unconfirmed in the headset: interface plane placement, wide field of view while aiming, eye matching in
   `eyes` mode after the frame-clock fix.

## Guns in the hand (2026-12-12, later)

- The weapon used to be moved by the hand's change from the title's animation, as seen at the last skinning: a
  frame late, and with every play of the animated hand (recoil) in it. Measured in a test run with the hand held
  still: up to 360 mm and 168 degrees out of the drawn hand.
- Now `set_matrix` asks `vrhands::hand_now`: the player's pose is copied, posed exactly as the skinning hooks pose
  it, and the weapon is put in that hand by one grip (rotation and origin seen from the hand bone). The grip is the
  way the title holds the weapon most (`held_as` counts the ways it sees); it is kept for as long as that weapon is
  in that hand, since the title leaves the matrix alone for about a quarter of a second through a shot.
- With a grip and an aim the wrist's goal is the controller minus the weapon's origin in the turned hand, so the
  weapon's origin is at the controller.
- The camera frame holds the title's own camera for a part of each update: what goes by the head's view reads
  `vrcam::view_rows()`, not the frame.
- The figure to watch: `vr: guns: grip: how far the weapon moved in the drawn hand` (0.4 to 0.5 mm, 0 degrees once
  the grip has settled; still, waving `VICTORY_VR_TEST_HANDS_MOVE=0.15`, walking `VICTORY_VR_TEST_WALK=1`, firing).
- The aim's mark (`vr::aim_mark`, `Stereo::record_mark`): where the title's camera points, seen from the head's
  view; the middle of the interface plane is left out while it shows. `VICTORY_VR_TEST=1` compiles the headset
  pass once, so a shader mistake shows without a headset.

## The headset's picture without a headset, the interface and depth in a car (2026-12-12, evening)

- `VICTORY_VR_TEST=1` with a diagnostics build and `VICTORY_CAPTURE`: with no session the stereo pass runs into an
  image of the host's (two frames wide) and every `VICTORY_VR_TEST_EVERY`th is saved as `frame-9<count>.png`. This is
  how to look at depth, the interface and the aim's mark without a headset; the eyes' offset of a thing is measured
  by matching a patch of the left half in the right.
- In a car everything inside measured the same offset: the pass held what is nearer than a third of the screen's
  distance (1 m) there. It now holds from 0.25 m; the inside then measures 0.25 to 0.6 m as it should.
- The interface: `interface_box()` (plain play: `VICTORY_VR_UI_WIDTH` 0.24, `VICTORY_VR_UI_SCALE` 0.28,
  `VICTORY_VR_UI_DOWN` 0.03; a menu or the wheel: `VICTORY_VR_MENU_*` 0.36 by 0.5), each eye's copy moved for
  `VICTORY_VR_UI_DISTANCE` (0.8 m). `map_zone()`: the minimap's part of the plane drawn by itself while
  `mousehook::hud_in_play()` says plain play, and left out of the plane.
- The weapon wheel: `VICTORY_VR_TEST_WHEEL=1` with `VICTORY_VR_TEST_HEAD_SWEEP=25` shows the view standing still while
  the wheel is open: the camera update is not run then. Not solved.

## The headset's view in the window (2026-12-12, night)

- `VICTORY_VR_MIRROR=1` (`vr::mirror()`): `vr_show` copies the left half of the headset's image into a texture of
  the host's (`vr_keep_for_window`); `vr_mirror`, called before the window's buffer is shown, copies that over it
  when the two have the same size and kind of format. With no session `vr_test_image` gives the image, in the
  window's kind of format. The Crusty launcher's switch adds the setting to the start.
- The pictures a test run saves as `frame-<n>.png` are taken before this copy; `frame-8<count>.png` is the window's
  buffer after it.

## The VR menu (2026-12-12, night)

- `Menu::load_vr`: the `VICTORY_VR...` rows of `run.conf.default` alone, no rows below them. `F4`, and
  `vr::menu_keys` bit 9 (right grip with the menu button), open and close it; the sticks, X and B work it.
- A menu's texture is GDI's: light text on black, alpha 0. The headset's pass drew it by its alpha, so no menu was
  ever seen there; pad 2 now lays it on a dark card.
- `move_to_eye` used to return while a menu was open, which gave the title's own third-person camera; it goes on
  now, and `vr::adjust` holds still instead.
- A test's menu keys change real settings: `tools/vr-test.sh` gives the run a copy of `run.conf` as its menu file.

## Two hands on one gun; a second gun (2026-12-12, night)

- `vrhands::with_support`: left hand within 10 cm of the barrel's line (20 cm to keep hold), 12 cm or more ahead of
  the right hand: the right aim's rotation is rebuilt with -Z from the right hand to the left and the right
  controller's up. `right_aim()` is what the hands, the weapon, the mark and the steering all use.
- Weapon hashes are in Menyoo's `names.json` (`weapons`): pistol `7f0243fe`, Assault Rifle `a13bcf8e`,
  Hawk & Little .38 `b0942fb7`.
- `equip(ped, weapon, 1, point, 1, 1, 0)` with point 1 for a second handgun: the weapon came to attach point 2 (a
  holster); the right hand kept the first. The title does not carry one in each hand by that call.
- The left hand's place: `vrguns::SUPPORT`, the animated left hand seen from the weapon while the title aims it
  (`set_matrix`, with `hand_now(0)`); `pose_player` solves the right arm first and puts the left wrist at the drawn
  weapon times that place (`move_arm`'s `hold`).

## The hold on a gun (2026-12-13)

- `with_support`: by the right hand's weapon (`NEAR`) the left grip (`pad.left_grip`) takes hold and keeps it while
  squeezed (`SUPPORTED`); `gameinput` then does not pass it on as the left shoulder (the weapon wheel).
- The left hand's place: `vrguns::SUPPORT`, learned only at `aim_rests()` and only while the title's left hand is by
  the barrel's line (along -0.10 to 0.75 m, within 0.14 m of it): at other times it hangs 40 cm off. Not used
  beyond the arm's reach. Unknown: `GRABBED`, where the hand took hold.
- Fingers: `vrhands::FINGERS`, each bone on a hand seen from the hand bone at `aim_rests()`, put back with
  `Buffer::place` whenever the weapon is in the hand (the left hand's only while it holds by the title's place).
- The firing grip: `held_as` takes the first aim at rest (25 sights within 0.8 mm and 0.25 degrees) and keeps it;
  re-taking it at every rest made the weapon shift 11 mm and 4 degrees between shots.
- The hand-to-weapon relation hardly differs between carrying and aiming (3 to 5 mm for the rifle); what differs is
  the fingers and the left hand.
- `aim_pulse`: a weapon just drawn gets the left trigger for up to 3.5 s. In runs with no pad the title only
  sometimes aimed on it (and sometimes did not draw the weapon at all without the trigger held).
- Tests must not call `equip` again while a weapon is being drawn: it puts it away.

## Reload by hand; a weapon's parts (2026-12-13)

- A skeleton's parts: count at `+0x14`, pointers from `+0x18`; each part has a table at `+0x20` (size at `+0x18`,
  a power of two) of 8-byte entries, hash of the name and bone number (`0xffffffff`: empty), and its bone count
  at `+0x6c`. The look-up `0x746e0` walks these (`0x47dc0` for one part).
- The assault rifle's model (86 bones): `wpn_root` 0, `wap_receiver` 1, `wpn_holster` 2, `wpn_main` 3, `wap_barrel`
  5, `wap_bolt` 6, `wap_handguard` 8, `wap_mag` 9, `wap_sight_r` 12, `wap_stock` 13, `wap_trigger` 14,
  `wpn_anim_ammo_01..03`, `wpn_anim_safety` 27, `wpn_vfx_eject` 28, `wap_muzzle` 30, `wpn_anim_bolt` 33,
  `wpn_anim_mag` 55 (at 0.064, 0, 0.012; five cartridges hang on it), `wpn_vfx_muzzle` 62. Barrel +X, top +Z.
- `vrhands::reload_step`: No, Out (left grip within 13 cm of the magazine's middle), Fresh (hand 42 cm below the
  head and not out ahead), then back at the magazine: `reload_press()` holds the title's B for 250 ms. The
  ammunition counter in a test run went back to 40 with the reserve down by 40.
- Writing the magazine's bones in the weapon's pose when its matrix is set does not move what is drawn, and
  those runs were black for most of their frames.
- The reload is B on the pad.

## The magazine in the hand: three dead ends (2026-12-13)

- The pose write: no effect on what is drawn (above).
- The writers of the magazine's transform in the pose buffer the skinned skeleton names (`vrwatch`): inside
  `0x4da4e20` (`(skeleton-like, bone)`, about 300 000 calls a second) and `0x4da5670` (about 1 500). Hooked, neither
  was ever given the skinned skeleton, anything with its pose as first word, anything pointing back into the weapon,
  or anything with the weapon's count of slots: the writes seen come from other skeletons through the same memory
  (they also land at other offsets in it), which is scratch space. Hooks on these are costly and were taken out.
- During the title's reload two more entities have their matrix set by the weapon (`0x11d0a0`): one at the
  magazine's bone to within 2 mm, one about 20 cm below and behind (the title's left hand). Set 25 cm above the
  weapon instead, nothing showed there: they are not what is drawn as the magazine.
- Not tried: the weapon's render data itself, a reader trace (the tracer only catches writes), spawning a magazine
  prop of our own.

## The grip from the title's real aim (2026-12-13)

- `held_as` and the fingers took the first rest with the aim held; right after a weapon is drawn that is not the
  aim yet (hand open, relation 0.1395, 0.0516, 0.0036 for the rifle against 0.152, 0.0735, -0.017 in the aim).
  They are now taken only while the barrel is within about 18 degrees of `vrcam::title_aim()`.
- To judge a hold: `VICTORY_VR_TEST_CAM=0.75,0.8,0.2,0.3` (from the right, ahead), once with `VICTORY_VR_HANDS=0`
  (the title's own hold) and once with the hands on.

## The right grip on a weapon, the grip against the reload, the picture's look (2026-12-13)

- From a headset session's log: with a weapon in the right hand the right grip is held as a matter of course, and
  it was still the old modifier (right stick: eyes up and ahead; buttons: interface size and field of view; left
  stick: D-pad; sticks and A/B/X/Y not passed on). The eyes went from 0.13 m to 0.75 m ahead of the head bone in two
  seconds, the hands with them, out of the arms' reach: the weapon hung behind. The adjustments in play are gone
  (the VR menu has those rows); while `vrguns::armed()` the right grip is no modifier and no right shoulder. Right
  grip with the menu button still opens the VR menu. Unarmed, right grip + left stick is still the D-pad.
- A pistol held with both hands lost the left hand after one to three seconds: its magazine is in the grip, the
  reload by hand began whenever the squeezed hand was within 13 cm of it, and held the hand off the weapon for up to
  10 s. Now a hand that holds the weapon keeps hold; the magazine is taken only by a fresh squeeze at it (nearer to
  it than to the hand's place on the weapon, with 5 cm in the magazine's favour where the two are over 10 cm
  apart), and a fresh squeeze on the weapon gives a begun reload up. Each squeeze is logged ("the left grip is
  squeezed with a weapon in the right hand").
- The left hand's place on a weapon is taken once, in the title's real aim (it used to follow the title's own
  reload to the magazine).
- The headset's picture: `VICTORY_VR_BRIGHTNESS` (0.85), `VICTORY_VR_CONTRAST` (1.05), `VICTORY_VR_SHARPEN` (0.5),
  applied to the game's picture only, in the eye pass (rows in the VR menu). In a test picture the headset's
  half is 0.80 of the window's mean light. Not seen in a headset.
- Measured in a headset session: the headset shows 60 pictures a second, the game makes 18 to 26 (FSR quality,
  1706x960 to 2560x1440, hardware ray tracing on). That frame rate, more than the picture's size, is what is left
  to gain.
- A test run (`VICTORY_VR_TEST=1`) no longer goes to a headset left connected (`XR_RUNTIME_JSON=/nonexistent`).
- The release binary's stamp is of the commit checked out: commit first, then build, or `run.sh` refuses to start.

## The mod menu from the controllers and in the middle of the view (2026-12-13)

- Menyoo opens on the right shoulder with D-pad left, and that chord pressed again closes it; it does not say
  whether it is open. Both sticks pressed in send the chord. The right stick alone pressed in and held makes the
  left stick the D-pad with no shoulder (to move through the menu: left in the menu would be the chord again). The
  right grip does this only without a weapon in the hand.
- Menyoo draws at the window's left edge; the whole window used to be shown as a menu-sized box, which put the menu
  far to the left of the view. Now only the window's left part (`VICTORY_VR_MODMENU_PART`, 0.42) is shown, in the
  middle, `VICTORY_VR_MODMENU_SIZE` (1.3) times a menu's size. Not seen in a picture: a test run's headset picture
  has no overlay in it.
- `VR_TEST_MENYOO=1 tools/vr-test.sh ... VICTORY_VR_TEST_MODMENU=1` loads Menyoo in a test run and presses the
  chord at the twelfth second (Menyoo's log then says its open menu was drawn).

## The mod menu's shortcut (2026-12-13)

- Both sticks pressed in are the streaming runtime's own shortcut (WiVRn shows its window and the game is left).
  The mod menu's shortcut is A and X held together for three seconds (the right shoulder with D-pad left, held
  300 ms; neither A nor X is passed on while both are held). The right stick pressed in and held makes the left
  stick the D-pad, to move through the menu.
- A list of menus at the left wrist (watch pose, pointed at with the right controller) was built and taken out
  again the same day: in the headset the pose was mostly not recognised, and it was not wanted.

## The sharpest picture and frame generation in the headset (2026-12-13)

- The headset's image is made at the size of the frame presented, the game's output: 2560x1440 so far, of which
  the headset shows the middle. `VICTORY_VR_SHARP` (on unless 0) sets the output to 3840x2160 for a VR run alone
  (FSR quality then renders 2560x1440). If the runtime gives no image of that size for two eyes side by side
  (7680x2160), one of 2560x1440 an eye is asked for and the eyes' pass draws into it.
- Frame generation was off in VR. MAKO's works on the window's swap chain and cannot reach the headset. AMD's on
  VIctory's own queue (direct) presents a generated picture, then the real one half a frame later; the headset
  only ever got the real frame (`vr_show` in `present_planes`). Now `present_direct` gives the headset the
  generated picture when it is presented and `flush_deferred` the real one (the generator's own copy, without
  the interface) when the window's is; a present with nothing generated gives the real frame as before.
  `VICTORY_VR_FRAMEGEN` (on unless 0, where `deps/fsr4` has the generator and FSR is on).
- Test runs (no headset): 41 headset pictures a second before with 44 game frames; with it 56 to 58 with 25 to
  30 game frames, at 2560x1440 and at 3840x2160. The pictures look right. Not seen in a headset; the depth map
  the eyes' pass uses for a generated picture is the real frame's.
- `tools/vr-test.sh` runs with both off unless asked (`VICTORY_VR_SHARP=1 VICTORY_VR_FRAMEGEN=1`).
- In the headset (the same day): sharper, but "a thing in the middle" of the view, and the mod menu did not show
  on its shortcut (the log says the shortcut was pressed). The mod menu's layer (the window's picture before and
  after its present, `vr_before_present` / `vr_presented`) was only taken on the plain present path; with frame
  generation on VIctory's own queue neither was called, so the layer was the difference to a stale picture, shown
  in the mod menu's box. Both are now called for the real frame's present (`copy_real`, `present_real`). Not seen
  in a headset yet; a test run's headset picture has no such layer.
- From that session's log: the headset gets 21 to 26 new pictures a second whatever the game presents (58 a second
  before, 64 with frame generation): one image of the swap chain is in flight at a time, released at the first
  headset frame after its copy has run behind the game's own work on the queue, and only then is the next
  acquired. Frame generation adds nothing in the headset until that is changed.
- Still in the headset after that: with the mod menu open only "its background" showed in the middle, not the
  menu. With it closed a test run's picture (4K, frame generation) has nothing there. Not found: no picture of the
  open menu under frame generation could be made (the desktop refuses screenshots, the test's shortcut opened
  Menyoo in one run of four, the window's mirror saves nothing in play). Frame generation for the headset is now
  off unless `VICTORY_VR_FRAMEGEN=1`, so the mod menu's layer comes from the plain present as before it.

## The mod menu opened from the controllers, shown in a test (2026-12-13)

- Menyoo v4.1.0 (no source here; the repository beside it is 3.0.1) opens on the right shoulder with D-pad
  *down* (`pad_open_combo_mask = 0x0880`, "hold the first, press the second"), not D-pad left as 3.x did. Given
  through XInput (0x0202, both at once or the shoulder first) it still did not open in test runs. Its keyboard key
  does: A and X held for three seconds now press F7 (`keybd_event`, 150 ms).
- It hears a controller and its key only while the title's window is the one in front (`GetForegroundWindow`).
  In VR the window is asked to be in front once a second while it is not (`host::bring_to_front`).
- Shown larger: the window's left 0.32 and top 0.8, 1.9 times a menu's size.
- Proof: `VR_TEST_MENYOO=1 tools/vr-test.sh menu-4k 34 VICTORY_VR_TEST_MODMENU=1 VICTORY_VR_SHARP=1
  VICTORY_VR_TEST_EVERY=60` presses F7 twelve seconds into play; Menyoo's log says its open menu was drawn, and
  the headset's test picture has its main menu in the middle of each eye. An earlier picture of an open menu was
  the user opening it by hand in the test's window; a test run needs nobody at that window.
- In the headset the mod menu still took nothing from the controllers (it was opened with an Xbox pad). The
  session's log has A and X from the controllers and no shortcut: buttons given through XInput's `XInputGetState`
  do not move Menyoo 4.1.0 (in test runs neither, with 0x0202 given). Its keys do. Now the controllers are its
  keyboard: A and X held three seconds press F7 and switch `MOD_MENU` on; while it is on (or the right stick is
  held pressed in) either stick is numpad 8/2/4/6, A numpad 5, B numpad 0, and the title's pad gets nothing; a
  trigger pulled switches it off.
- `VICTORY_VR_TEST_MODMENU=1` now feeds a stand-in `vr::Pad` through the same code as a real one (A and X held,
  the stick down three times, A): Menyoo's log has its menu opened, and the headset's test picture shows its
  Vehicle page (the fourth row, selected) in the middle of each eye, at 4K.
