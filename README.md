# Kit Quest

A 16-bit platform adventure. Help Kit the fox cross four worlds (16 levels):
Green Meadows, Sunscorch Dunes, Frostpeak and Molten Depths, each ending in a castle boss.

## Download and play

Open the **Releases** page (right side of this repository) and pick **Kit Quest (latest build)**.

- **Windows:** download `KitQuest.exe` and double-click it. If Windows says
  "Windows protected your PC", click **More info**, then **Run anyway**.
- **Linux:** download `KitQuest-linux`, then in a terminal:
  `chmod +x KitQuest-linux && ./KitQuest-linux`

Every change pushed to `main` rebuilds both programs automatically (see the Actions tab).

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
| `linux/` | The original Python + Pygame version. Its `kq/levels.py` is where levels are designed. |
| `tools/export_assets.py` | Copies the art and levels from the Python version into `windows/`. |
| `tools/playtest_bot.py` | A test bot that beats each level and records its key presses in `tools/recordings/`. |
| `tools/replay-test/` | Replays those recordings in the Windows code to prove every level can still be beaten. |

To change a level: edit `linux/kq/levels.py`, run `python3 tools/export_assets.py`,
then `python3 tools/playtest_bot.py 1-1` (for the level you changed) to make a new recording.
