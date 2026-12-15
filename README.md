# Wild Guns Player 2 AI

**English** · [Português](README.pt-BR.md) · [Español](README.es.md)

An AI plays Annie (Player 2) in Wild Guns (SNES) on RetroArch. You play Clint (Player 1).

Annie shoots, stays with her partner, dodges, uses the lasso, the gun butt and bombs, and has her own rules for several bosses. She is not invincible: see [limitations](#limitations).

## Screenshots
| Town stage | Desert sub-boss |
|---|---|
| <img src="docs/images/town.png" alt="Town stage" width="400"> | <img src="docs/images/desert.png" alt="Desert sub-boss" width="400"> |
| **Machine gun boss** | **Mine robot** |
| <img src="docs/images/gun-boss.png" alt="Machine gun boss" width="400"> | <img src="docs/images/mine-robot.png" alt="Mine robot" width="400"> |

Screenshots from Wild Guns, © Natsume. This project is not affiliated with or endorsed by Natsume.

## Requirements
- RetroArch 1.22 or newer, with the **Snes9x** core.
- Python 3.10 or newer.
- The **Wild Guns (USA)** ROM (CRC32 `85d8d14`), obtained legally. It is not part of this repository. Other versions use different memory addresses and do not work.

There are no other dependencies: the program uses only the Python standard library.

## Installation

### Linux
```
flatpak install flathub org.libretro.RetroArch
sudo apt install python3-tk          # needed for the window
```
In RetroArch, install the Snes9x core with the Online Updater.

### Windows
1. Install RetroArch with the official installer, then the Snes9x core with the Online Updater.
2. Install Python from python.org, ticking **Add Python to PATH**. The window toolkit (tkinter) is included.
3. In the commands below, use `py` instead of `python3`.

Windows **has not been tested yet**. Follow the checklist in [docs/TESTING.md](docs/TESTING.md) (in Portuguese).

## RetroArch setup
In *Settings → Network*, turn on **Network Commands** and **Network RetroPad**, the latter **for User 2 only**.

If your menu names differ, close RetroArch and check these lines in `retroarch.cfg`:
```
network_cmd_enable = "true"
network_cmd_port = "55355"
network_remote_enable = "true"
network_remote_base_port = "55400"
network_remote_enable_user_p1 = "false"
network_remote_enable_user_p2 = "true"
pause_nonactive = "false"
```
The last line keeps the game from pausing when you click Annie's window.

The game controls must be the default ones: **Y** shoots, **B** jumps, **X** drops a bomb.

## How to play
1. Open Wild Guns in RetroArch and start a **two-player** game.
2. In the project folder, open the window:
   ```
   python3 apps/desktop/main.py
   ```
3. Click **Iniciar a Annie** (start Annie). **Parar a Annie** (stop), or closing the window, releases every Player 2 button.

The window is in Portuguese. Its two options apply on the next start:

| Option | Values | Effect |
|---|---|---|
| Cooperação (cooperation) | Baixa, Normal, Alta (low, normal, high) | How much Annie favours enemies near Clint and stays close to him |
| Dificuldade (difficulty) | Fácil, Normal, Máxima (easy, normal, maximum) | Reaction time: 0.45 s, 0.2 s, immediate |

Without the window: `python3 scripts/run_annie.py` (Ctrl+C stops).

Run **only one** program controlling Annie at a time.

## Troubleshooting
| Symptom | What to check |
|---|---|
| "Sem resposta do RetroArch" (no answer from RetroArch) | RetroArch is open and *Network Commands* is on, port 55355 |
| "O jogo não é o Wild Guns" (the game is not Wild Guns) | The loaded content |
| Annie does not move | *Network RetroPad* is on for User 2; a stage is running with Player 2 in it |
| "Jogo pausado" (game paused) when you click the window | `pause_nonactive = "false"` |
| Errors | `logs/annie.log` |

## Limitations
- The behaviour was tuned by playing; several rules are not yet confirmed in game. The list is in [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md).
- The camera position is unknown, which limits how screen corners are computed.
- New enemies without their own rule are treated as ordinary ones.

## Development
```
pip install pytest
python3 -m pytest
python3 scripts/record.py    # plays while recording memory, for analysis
```
The project documents are written in Portuguese:
- [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md): current state and open items.
- [docs/TECHNICAL_RESEARCH.md](docs/TECHNICAL_RESEARCH.md): protocols and memory map.
- [profiles/wild_guns/memory_map.json](profiles/wild_guns/memory_map.json): addresses and per-enemy rules.

## License
[MIT](LICENSE): anyone may use, modify and share this project, keeping the copyright notice. It covers the code and documentation, not the game or its screenshots, which belong to Natsume.
