# 1572: The Lost Expedition -- PC version (work in progress)

## About

A PC version of **1572: The Lost Expedition**, the solitaire print-and-play game by **Mike Heiman**, published here with his permission.
This is a fan-made companion app, not an official product. The game design, board art and rules are Mike Heiman's work.
The printed board and rulebook are not included in this repository.

A Python version of Mike Heiman's solitaire print-and-play game.
You roll, decide, and map; the app does the dice, the tables, and the bookkeeping.

**Where things stand:** the complete rules engine, a text-mode player, **the graphical board (PySide6)** with result pop-ups, and 218 automated
tests are done.

## One-time setup (Windows + VS Code)

Keep the virtual environment **out of OneDrive** (thousands of small files, and venvs break when synced).
Open a PowerShell window and run:

```powershell
cd "<the folder where you cloned or unzipped this project>"
py -3.12 -m venv "$env:USERPROFILE\venvs\1572"
& "$env:USERPROFILE\venvs\1572\Scripts\Activate.ps1"
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and retry.

Then in VS Code: open this folder, press `Ctrl+Shift+P`, choose **Python: Select Interpreter**,
**Enter interpreter path...**, and paste `C:\Users\<you>\venvs\1572\Scripts\python.exe`.

Optional but handy: copy the two files in `vscode_config\` into a `.vscode\` folder here. They add
**Play (GUI)** and **Play (text mode)** entries to VS Code's Run and Debug panel and switch on pytest in the Testing panel.

### Moving a venv that is currently inside OneDrive
A venv can't be moved (its scripts contain absolute paths), but it is disposable. For each project:
1. In the project's terminal run `pip freeze > requirements.txt` (skip if the project already has one).
2. Delete the `.venv` folder.
3. Create a new venv at `%USERPROFILE%\venvs\<project>` as above, `pip install -r requirements.txt`,
   and select it with **Python: Select Interpreter**.

## Running it

| What | How |
|---|---|
| **Play with the board (GUI)** | double-click **`play_1572.bat`** (runs the current source; accepts `--new`, `--seed N`, `--load FILE`), or `python -m lost_expedition.gui` (or **Play (GUI)** in Run and Debug) |
| GUI, new game, fixed dice | `python -m lost_expedition.gui --new --seed 1` |
| GUI, open a save | `python -m lost_expedition.gui --load savegame.json` |
| Play in the terminal | `python -m lost_expedition` (or the **Play (text mode)** entry in VS Code's Run and Debug panel) |
| Fixed dice for repeatable games | `python -m lost_expedition --seed 1` |
| Run the tests | `python -m pytest` (or the Testing panel in VS Code) |
| Resume a saved game | `python -m lost_expedition --load` |

### Using the GUI
- **Map:** the app shows just the hex map (`lost_expedition\gui\assets\map_background.jpg`, cropped from your `Board.jpg` with the
  Morale chart and text boxes painted out), so `Board.jpg` is no longer needed to play. `python -m lost_expedition.gui --board Board.jpg`
  still shows the full printed board. To rebuild the crop: `python tools\make_map_background.py Board.jpg` (needs numpy, pillow, scipy).
- **Result pop-ups:** after each die roll (and after events such as a lost Conquistador, a fever, a new village or an Interest) a small
  card appears over the map: an icon for the result, the dice, a one-line headline and what changed on the trackers. It closes itself
  after 5 seconds (hover over it to pause the countdown), or press **Space**, **Esc**, or click it. **Enter** closes everything and
  carries straight on. Several results in a row queue up. Auto-roll waits while a pop-up is showing.
  *View → Result pop-ups* chooses **Die rolls and events** (default), **Everything** (also your moves, camping and rations) or **Off**,
  and how long they stay (3, 5, 8 or 12 seconds). The log still records everything.
  Each pop-up also has a shaded **What this means** box in plain language: what the phase is for, what the result does to
  your expedition (Fever, villages, trails, an Advanced Empire, each Interest, terrain bonuses, why Morale moved...). It adds
  reading time to the countdown. Once you know the game, turn it off with *View → Result pop-ups → Explain what each result means*.
- **Dice:** press **Enter** (or Space) to roll with the animation, or type the dice and press Enter. **A** toggles auto-roll,
  so you are only asked about real decisions.
- **Choices:** click a highlighted hex on the map or use the buttons. Highlighted hexes show direction, Morale change and move cost.
- **Map:** mouse wheel zooms, drag pans, **F** fits the map. View menu: terrain tints, hex coordinates.
- **Graphics style:** *View → Graphics style* switches between **Classic pencil sketches** (the rulebook art), **Illustrated** and **Vintage inked chart**
  (colour terrain, huts, pyramid, rapids, interest badges). Your choice is remembered. Illustrated also swaps in a **painted map**
  (parchment land, watercolour sea, soft hex grid, the same river and coastline); "Start Here", the three starting mountains and the Interest
  magnifier are redrawn in the new style. In Classic the printed map and its pencil sketches are used. The illustrated icons are generated by
  `tools\make_illustrated_assets.py` and the painted map by `tools\make_illustrated_map.py`. **Vintage** is a
  sixteenth-century look: stained vellum, a verdigris sea engraved with echoing shore lines, a compass rose, galleons, a sea serpent and
  a dated ribbon, with pen-and-ink hatched terrain, huts and medallions, dotted footpaths and a wax-seal party token. It is generated by
  `tools\make_vintage_assets.py` (SVGs) and `tools\make_vintage_map.py` (the map); both styles fall back to Classic if their files are missing.
- **Undo** `Ctrl+Z`; **undo to start of day** `Ctrl+Shift+Z`; **Save** `Ctrl+S`; the game also autosaves and offers to resume.
- **Trackers:** the small **−/+** buttons make a manual correction (logged, and kept through undo/save/load).
- **New to the game? (Help menu)** `F1` opens *How to play*: the goal, how to win and lose, a plain-English walk through the twelve phases,
  Planning, the five tables, terrain, trackers, Interests, and a "how not to make a stupid mistake" checklist. `F2` jumps to the section for the
  step you are on. A **Heads-up** box under the title always shows your goal (hexes to the Delta, Conquistadors, day) and warns about likely
  mistakes (no Food, low Morale, a Fever, no Muskets, too little Movement Progress, too few days left). On the Planning screens a live preview
  lists which tables your current dice will make you roll and with what bonuses (extra dice, terrain, Botany, peaceful villages). The first
  launch offers the guide once; the Heads-up box can be hidden under Help. The text lives in `lost_expedition/guide.py` (tables are generated
  from `data/tables.json`).
- **Reference tables:** `F3` (it used to be `F1`; `F1` is now *How to play*). Also under View and Help.

While playing in the text version, at any prompt: `u` undo one step, `U` undo to the start of the day, `s` save, `status` show trackers and map, `q` save and quit.
At a dice prompt press Enter to roll, or type the dice yourself (e.g. `3 5`) -- handy for testing a situation.

## How it is built

```
lost_expedition/
  engine.py        the rules: a generator that asks for dice and decisions, never rolls or prompts itself
  requests.py      the questions the engine asks (Roll, Choice, SelectDice, AssignWilds, Journal, Notice)
  session.py       records every answer -> undo, save/load, deterministic replay
  hexmap.py        hex geometry, adjacency, river order, pixel positions in Board.jpg coordinates
  tables.py        dice tables;   data/tables.json = the charts,  data/map.json = hexes + river
  drivers.py       automatic players (tests, simulation)
  cli.py           text-mode front end
  gui/             PySide6 front end: app.py, main_window.py, board_view.py (map layer), actions.py (dice/choices),
                   panels.py (trackers, log), dice_widget.py, controller.py, events.py (log -> 'what happened' summaries),
                   guide.py (the first-time-player guide, Heads-up advice and dice preview; lives next to engine.py, no Qt), help_dialog.py (the How-to-play window), explain.py (the plain-language 'What this means' text), toast.py (the result pop-up); assets/ = map background, terrain sketches, illustrated SVGs, tracker icons
tools/extract_map.py   reads Board.jpg and produces data/map.json (hex centres + river path)
tools/make_map_background.py     crops Board.jpg to the map and paints out the chart, text boxes and leftover lettering
tools/make_illustrated_map.py    paints the Illustrated-style map background from the classic coastline and river
tools/make_illustrated_assets.py generates the illustrated SVGs (terrain, huts, interest badges, pop-up icons)
tools/make_vintage_map.py        paints the Vintage-style map (vellum, engraved sea, compass rose, ships) from the classic coastline and river
tools/make_vintage_assets.py     generates the vintage SVGs (pen-and-ink terrain, huts, pyramid, rapids, medallions)
tests/                 rule-by-rule scenarios, board geometry, fuzzing, undo/save round trips
RULES_INTERPRETATIONS.md   every ambiguity in the rulebook and how I resolved it -- please read
```

Because every die roll and every decision passes through a `Session` as an "answer", a game is just a list of
answers: undo and save/load are replays, and the GUI talks to the engine exactly the way the text player does.

## Roadmap
1. **Engine + text mode + tests** -- done (this folder).
2. **Board GUI (PySide6)** -- done (first version): board, clickable hexes, terrain sketches, trackers, animated dice and type-in, journal, undo/save, final score.
3. **Polish** -- based on your play-testing: look and feel, sounds, settings, score history.

## Making a copy for another PC (no Python needed there)

PyInstaller bundles the game, Python and Qt into one folder that runs on a PC with nothing installed. It cannot cross-compile,
so build on **this Windows dev PC** to get a Windows program:

```powershell
& "$env:USERPROFILE\venvs\1572\Scripts\Activate.ps1"
cd "<the folder where you cloned or unzipped this project>"
python -m pip install -r requirements-dev.txt        # first time only (adds PyInstaller)
python tools\build_exe.py
```

**Shortcut:** double-click (or run) **`build_exe.bat`** in the project folder. It finds your `venvs\1572` Python, installs PySide6/PyInstaller if
needed, runs the tests, builds, self-tests and zips. Options: `--skip-tests`, `--out D:\builds`. If it can't find Python, run
`set PYTHON=C:\path\to\python.exe` first. Each step logs to `%USERPROFILE%\1572-build\logs` (`pip.log`, `tests.log`, `build.log`); if anything fails the
window shows the last lines of the relevant log. The manual steps are the same thing spelled out:

It takes a few minutes, writes to `C:\Users\<you>\1572-build` (outside OneDrive on purpose), runs the packaged program's
`--selftest`, and produces `1572-TheLostExpedition-windows.zip` (about 100 MB). Copy that zip to the laptop (USB stick, or
a OneDrive folder that is *not* inside the dev tree), unzip it anywhere, and double-click **1572 The Lost Expedition.exe**.

- The first launch of an unsigned program usually shows Windows SmartScreen: choose **More info -> Run anyway**.
- Saved games (`Ctrl+S`) are plain files, so you can carry a game between the two PCs. The autosave and View-menu settings are per PC.
- Rebuild after any change you want on the laptop. `python tools\make_app_icon.py` regenerates the icon if you restyle the medallion.
- A 64-bit Windows 10/11 laptop is assumed. (The build script also ran cleanly on Linux, but only a Windows build was the goal here.)
