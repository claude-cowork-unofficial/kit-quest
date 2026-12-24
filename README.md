# Woof Quest

A 32-bit style platform adventure. Help Woof the dog cross four worlds (16 levels):
Green Meadows, Sunscorch Dunes, Frostpeak and Molten Depths, each ending in a castle boss.
Watch out for the squirrels.

## Download and play

Open the **Releases** page (right side of this repository) and pick **Woof Quest (latest build)**.

- **Windows:** download `WoofQuest.exe` and double-click it. If Windows says
  "Windows protected your PC", click **More info**, then **Run anyway**.
- **Android phone or tablet:** install `WoofQuest.apk` (you may need to allow "Install unknown apps"
  for your browser or file manager). It has on-screen touch buttons, works with a game controller,
  and lets you pick Normal or Invincible mode on the title screen.
- **Linux, Mac or any computer:** download `WoofQuest.html` and open it in a web browser.
  Everything (art, levels, music) is inside that one file.

Every change pushed to `main` rebuilds both automatically (see the Actions tab).

## Controls

| Action | Keys |
| --- | --- |
| Move | Left / Right arrows |
| Jump (hold = higher) | Z, Space or Up |
| Run / throw fire | Hold X |
| Crouch (when big) | Down |
| Pause | Enter or Esc |
| Sound on/off (starts muted) | M |
| Fullscreen | F11 |

## How the code is organized

| Folder | What is in it |
| --- | --- |
| `windows/` | The Windows game in C# (.NET Framework 4.8). `src/` holds the code, `assets/` the art. |
| `web/` | The browser version: `game.js` and `audio.js`, built into one `WoofQuest.html` by `build.py`. |
| `android/` | The Android app: a full-screen wrapper around the browser version. `build.sh` builds `WoofQuest.apk` without Gradle. |
| `linux/` | The original Python + Pygame version. Its `kq/levels.py` is where levels are designed, and `kq/sprites.py` holds the enemy and item pixel designs. |
| `tools/hd_art.py`, `tools/hd_dog.py` | Draw the 2x-detail tiles, backgrounds, fonts and the dog, and upscale the other sprites. |
| `tools/export_assets.py` | Writes the art and levels into `windows/` (used by the Windows and browser versions). |
| `tools/playtest_bot.py` | A test bot that beats each level and records its key presses in `tools/recordings/`. |
| `tools/replay-test/`, `web/replay.js` | Replay those recordings in the Windows and browser code to prove every level can still be beaten. |

To change a level: edit `linux/kq/levels.py`, run `python3 tools/export_assets.py`,
then `python3 tools/playtest_bot.py 1-1` (for the level you changed) to make a new recording.

## License

Free for personal use. You may install and run it, but not copy, change, share or sell it. See [LICENSE](LICENSE).
