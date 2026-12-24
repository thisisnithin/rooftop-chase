# Decisions

| Date | Decision | Reason | What would change it |
|---|---|---|---|
| 2026-12-23 | Build the launch and rooftop chase first, not the opening | It is the heart of the game. If it is not fun, nothing else matters | It proves fun early |
| 2026-12-23 | Hero has an original face with a mask and coat | A real person's face is not recreated | Nothing |
| 2026-12-23 | Helicopter follows a set route and adjusts its speed | A chase that is always close is exciting. Free flight is unpredictable | Playing it feels fake |
| 2026-12-23 | The player plays everything except the opening, the helipad scene, the short scene before the dive and the closing shot. The stomp and the dive are button presses | The person wants to play it, not watch it | They ask for another scene |
| 2026-12-23 | Build our own city: script-made buildings in Blender, free scanned facades, roads and skies from ambientCG and Poly Haven, placed by Unreal PCG. Not Epic's City Sample | City Sample is reported at about 96 GB to download and over 200 GB on disk; the PC has 173 GB free. Building our own also lets the gaps fit the jumps | Our buildings do not look real enough close up |

## Controls and hooks

- Shift sprint, Space jump (also off walls and off the rope), right mouse stomp launch, E hook, R restart. Left mouse is kept free for the fight.
- Hooks are placed by hand in the level (ChaseHookPoint). Buildings can never be hooked.
- The same wall cannot be used twice in one jump.
- The swing pose is made by Tools/make_swing_pose.py.
- The run, air-run and standing clips are made by Tools/make_krrish_moves.py. The ground run is rotoscoped: side-view joint angles read off each frame of the side-on street shot (0.61 s a stride), with sideways swing and body twist from tracking the street and horse shots (Tools/read_run_track.py). The air run is one stride of his leap in the horse race, tracked with Unreal's markerless capture (Tools/read_leap_track.py) and played at 1.6 s. The tracking data stays out of Git. It is for this personal project only: remake it before publishing anything.
- Every clip we make by script must move the ik_foot and ik_hand bones with the real ones. ABP_Unarmed pulls the legs to them.
- After setting a new property on BP_Hero from a script, compile the blueprint, or the hero in play does not get it.
- His head is held level in code (ChaseHeroMesh), after the animation, so tipping his body in a jump never tips his eyes. On a rope or straight up a wall he looks where his body goes.
- The wide landing clips (A_Hero_Land1 to 3) are made by Tools/make_krrish_moves.py, read off his film landing. The harder he falls, the deeper the clip. Any direction, jump or charge cancels them.
- The running landing has no clip. ChaseHeroMesh sinks his hips and bends his knees over the normal run, so it fits any fall. A foot starts reaching 0.12 s before the ground.
- Landing fast with no direction held slides him to a stop in 0.4 s, and that slide never carries him off a ledge.
- Landing and stomp dust: Tools/make_dust.py makes the material, ChaseHero::BurstDust throws the puffs. Rain will need splashes instead.

- Landing camera: it rides on down a little and eases back over about a second (`CameraSettle` in ChaseHero.cpp, lower is softer). Only a planted landing shakes the view; a running one never does.
- Hands behind his back is its own slow clip, `A_Hero_HandsBack`, because a plain blend was too fast and would pass through his hips when slowed.

- Running landing: with a direction held, the fall is braked over the last `SoftLandingHeight` (500 cm) to `SoftLandingSpeed` (1400 cm/s), then his knees sink slowly (`DipDown`, `DipUp`). Forward speed is untouched. A planted landing still comes down at full speed.

- **Scope:** the game is the helicopter chase, and grabbing the helicopter is the ending. Water, street chase and fight are cut.
- Chase level: `Tools/build_chase.py` lays the roofs from one table (`ROOFS`) and writes `L_Chase`. Change the table, not the level.
- The helicopter can be grabbed any time after the first checkpoint, but only within `GrabReach` (3 m) of his hand. It moves up to `MeetShift` (25 m) to cross the path of his leap, so the helicopter is moved and never the player. Two early chances (`CHANCES` in `build_chase.py`) make it climb and slow; the roofs after them stay straight and wide so a miss still lands.
- Moving him by script uses `ETeleportType::None`. The teleport flag makes motion blur smear him as if he shook.
- The street counts as a fall: back to the last checkpoint, the clock keeps running.
- Air run: his legs speed up on the way down so a whole step finishes as he reaches for the ground (`GetAirRunRate`). `AIR_KNEES` in `make_krrish_moves.py` keeps his knees closer together than the film tracking had them.

## Singapore at night, in the rain

- The roofs and jumps come first. Where a real road runs under a chase building, the building stands on columns (a void deck). It is never moved.
- The splash water is a real fluid simulation, made ahead of time in Blender and played back in the game. The water he throws is the water that was on the roof: never add more. The sheet of water on the roof gives the simulation its amount.
- Every light in the city belongs to a lamp, window, sign, vehicle or lightning. No free-floating fill lights.
- The low cloud is our own pass (`M_LowCloud`). Unreal's volumetric cloud cost 9 ms and went blocky in lightning.
- Every building within 400 m has real rooms (`FrontReach` in `ChaseCity`). They go up a piece at a time inside a small time allowance per frame, and the flat front goes only when all are there. Further off, windows are painted light.
- Light inside rooms is worked out from the six ceiling panels in the material (`ROOM_LIGHT`), not traced: traced light arrived late and left the rooms dark, which made whole towers go dark as he came near. Far windows must show the same brightness (`Power` in `M_Glass`).
- He throws the rope only at real parts of Singapore buildings: the rail under a sky garden and a window-cleaning crane (`grapple_models.py`). The catch points themselves never move.
- The coat is one belted trench coat. The belt hides where the fitted top meets the simulated skirt. The skirt has a backstop (`Shell` in `ChaseCoat`), its flaps stay on their own side, and it can never rise far above the belt, or it turns inside out and stays there.
- The storm reaches the coat only in part (`CoatWindShare`): a full gust blows as hard as his own sprint. `ChaseSound` copies that number.
- The helicopter's searchlight follows him. It is what separates black leather from a black roof, so do not dim it.
- Headlights follow the UN dipped-beam table (`GetDipped` in `ChaseTraffic`). The glow in `M_CarHead` uses the same sums.
- Room materials (`M_Room...`) light themselves. Never put them on anything that is not in a room: the traffic lights glowed all over.
- `ChaseDirector` films the opening and the ending. A stomp always cuts straight to the chase. `chase.Opening 0` skips it in tests.
- After every `build_city.py`, call `place_sound(save=True)` from `make_sound.py`: the build clears the sound actor.
- Test one copy of the game at a time, with the editor closed: each copy can take 25 GB.
- People further than 160 m away are hidden and stop moving. The crowd had cost 2.6 ms.
- Wind comes in sudden gusts (`ChaseWeather`). Rain, leaves and umbrellas all read the same gust.
- Measure speed with the editor's own view paused (it took about half of the graphics card), or every number is wrong.
- After any change to the city, replay the chase with the test players. The times must not change.
- Hair wind: Unreal tells simulated hair only about changes of speed, so a steady sprint gave no wind. `MoveHair` in `ChaseHero` gives it the air his head runs into. `HairCling` (strands viscosity) stays near 0: at Unreal's own value of 1 the hair moves as one lump, like a wig.
- Hair is drawn after the low cloud (`r.HairStrands.ComposeAfterTranslucency=2`). Hair is not in the scene's depth, so the cloud was painted over it and he looked bald.
- Hair shape comes from `hero_hair.py`: wet locks that cling together, close to the skull, ending at the collar, with the hairline down to the mask. It restarts from rest when a camera cuts in close, so let a film shot run about 1.5 s first.
- His face is our own. Only costume, mask, build and hairstyle follow the film.
- Take-off and landing on normal jumps push a low ring of water from his feet (`Land` in `ChaseWeather`), far smaller than the stomp.
- Beside a wall-run the camera moves out from the wall (`WallCameraSide`) and stays there a moment after, or it swings into the building when the view turns. The boom is our own (`ChaseCameraArm`): a wall pushes it in at once, and it drifts back out.
- The storm reaches his hair only in part (`HairWindShare`), as with the coat.
