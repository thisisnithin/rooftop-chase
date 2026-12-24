# Rooftop Chase

A masked hero chases a helicopter across the rooftops of Singapore, at night, in a storm. One chase, about 90 seconds.

## Play

Open `ClaudeGame.uproject` in Unreal Engine 5.9 and press Alt+P. The finished game for Windows is made with *Platforms > Windows > Package Project* (settings are in `Config/DefaultGame.ini`).

| | |
|---|---|
| Right mouse, hold and release | Stomp and launch. It also starts the chase |
| W A S D, mouse, Shift, Space | Run, look, sprint, jump |
| E | Throw the rope, grab the helicopter |
| R | Start again |
| F2, Esc | Picture quality, quit (only in the finished game) |

## What is where

- `Source/` the game in C++
- `Tools/` scripts that make the city, vehicles, helicopter, roofs, hero, water and sound. `ArtSource/City/README.md` gives the order
- `ArtSource/` what those scripts start from
- `Content/` the finished pieces
- `DECISIONS.md` why things are the way they are, `GAME.md` the design, `taste.md` the look, `LEARNED.md` terms

## Keep in mind

This repository holds Epic content (mannequin, MetaHumans) as project files, so it must stay private. The finished game, pictures and videos may be shared.

Credits for anything shared: map data © OpenStreetMap contributors (ODbL), surfaces from Poly Haven, movement study from the CMU motion capture database, animations by Quaternius, sound effects made with ElevenLabs (free plan: not for commercial use), Unreal Engine by Epic Games.
