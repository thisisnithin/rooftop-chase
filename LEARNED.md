# Learned

- **Vertical slice:** one short piece of the game finished to final quality, to see what the rest will take.
- **Greybox:** a plain grey version used to get movement right before any art.
- **Player agency:** big moments happen because the player did them.
- **Modular kit:** snap-together pieces that build many different buildings.
- **Coyote time:** a jump still works for a moment after running off a ledge. Setting: CoyoteTime in DA_HeroMove.
- **Animation scrubbing:** a clip that is moved by the game instead of played. The rope swing uses it: his legs follow where he is on the arc.
- **IK (inverse kinematics):** the game places a hand or foot first, then works out the knee or elbow. Hidden IK bones are the targets. If a clip leaves them behind, the legs stop following it.
- **Motion capture from video and rotoscoping:** capture lets software work out the body from footage. Rotoscoping is reading the pose off each frame by eye. His leap is capture, his ground run is mostly rotoscoped. Setting to play with: RUN_LEAN in Tools/make_krrish_moves.py.
- **Animation cancelling:** the player can break out of a move early, so big poses never cost control. Pressing W cuts the wide landing short.
- **Overlapping action:** body parts do not stop together. Hips settle first, then chest, shoulders, arms and hands. It is what makes a move look alive instead of posed. Setting: LAND_LAG in Tools/make_krrish_moves.py.

- **Match on action**: cut in the middle of a movement and carry it on in the next shot, so the eye follows the move and not the cut.

- **Ease-out**: a movement that slows down before it stops. Setting to play with: `SoftLandingSpeed` in the move tuning, lower is lighter.

- **Rubber-banding**: the helicopter speeds up when he is close and slows when he is far. Setting: `RubberBand` on ChaseRoute in L_Chase, 0 turns it off.
- **Input buffering**: a button pressed a moment too early still counts. Used for jump (`JumpBuffer`) and the helicopter grab.

- **Aim assist**: helping the player do what they were clearly trying to do. Here the helicopter crosses the path of his leap. Setting: `MeetShift` on ChaseRoute, 0 turns it off.
- **Motion vectors**: the game tells the renderer how fast each thing moves, for blur and smoothing. Wrong ones look like shaking.

- **Void deck**: the open ground floor under a Singapore block, standing on columns. It lets our invented roofs stand over real roads.
- **Ray marching**: walking along the line of sight in small steps and adding up what is there. It draws the low storm cloud. Setting: `Thick` in Tools/make_city_materials.py (`M_LowCloud`), higher swallows more of the towers.
- **Fluid simulation, baked**: software works out how the water moves, once, and the game plays the result back. Setting: `SplashFull` at the top of ChaseWeather.cpp, the size of a hard footstep's splash.
