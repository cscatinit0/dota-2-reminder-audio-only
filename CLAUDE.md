# Dota 2 audio reminder

Reads the game clock of Dota 2 and plays audio reminders. A window edits them. No overlay, no screen reading.
Windows only, Python standard library only. PyInstaller only builds the exe.

## Files
Data of the user is in `%APPDATA%\Dota2Reminder`: `reminders`, `TTS_options.txt` (voices with ids), `last_hero.txt`, `last_team.txt`, `last_role.txt`, `volume.txt` (0 to 100). The first start makes it. The exe works in any folder.

- `start.pyw`: starts `src/gui.py` without a console, autostart uses it too. `start.bat` does the same
- `src/files.py`: folders, `prepare()` (first start)
- `src/gui.py`: window (tkinter), edits the reminder files, starts the server
- `src/theme.py`: colors and style
- `src/rune_reminder.py`: reads rules, clock and reminders, server for Dota on port 44444, beeps, speech
- `src/tts_options.py`: voices. `src/setup.py`: Dota config, launch option check, autostart (file in the Startup folder). The .bat files run them with Python, not the exe
- `src/exe.spec`: settings of PyInstaller, leaves out what the app does not use, because the exe unpacks itself at every start
- `reminders/<hero>.txt`: Shadow Fiend = `shadow_fiend.txt`. `default.txt` is for heroes without a file. The folder in the project is only copied at the first start.
- `src/default.txt`: used if there is no `default.txt`. It has no voice, ids are different on every computer. `src/heroes.txt`: hero list.
- `src/*.png`: `banner_day`, `banner_night`, `planets` (orrery that shows the PC time), `digits` (game clock), `sun`, `moon`, `checked`, `unchecked`, `mixed` (checkboxes), `icons` (buttons).
- `gamestate_integration_runes.cfg`: Dota config, `setup.bat` installs it. Keep `heartbeat` at 0.1, with 1.0 our clock is not exact. Restart Dota after a change.
- `tts_options.bat`: finds the voices, old ids stay the same. The button beside Default TTS does the same.
- `icon.ico`, `icon.svg`: own drawing, the gap at the top of the ring is right. `README.md`, `screenshots`: for users.

## Build and test
- `build.bat`: makes `Dota2Reminder.exe` with PyInstaller in `build/venv`. The exe and `build` are not in git.
- No tests in the project. `python src\gui.py` shows messages and errors.
- Test beside the real app: set `REMINDER_PORT=44555` and another `APPDATA` folder, and send fake Dota data.

## Clock
- Dota sends only `map`: clock in whole seconds, match id, game state, day or night. The user chooses the hero.
- The data is late and has gaps of 11 seconds. So `run_clock()` in `rune_reminder.py` counts the seconds and plays the rules, and messages of Dota correct it (`set_clock`), except old ones.
- Dota cuts off decimals: -49.5 comes as -49, and 0 comes from -1 to 1 (`limits`).
- The clock stops while the game is paused. The match is over after 15 seconds without data, 45 while paused.
- Day and night come from Dota (`daytime`, `nightstalker_night`). Never calculate them, some heroes change them.
- "Clock is 0 seconds." at 0:00 is in the code, to check sync.

## Window
- A rule is one reminder line. Disabled = `//` in front and at least 6 `|`, shown gray. Rules that will not play again (`is_ended`) are dim, bad ones red.
- `side` of a rule is common, radiant or dire. `role` is common or one of `ROLES`. The comboboxes Side and Role at the top choose the team (`state["team"]`) and the role (`state["role"]`) of the player, both work at once and are not part of the file. Rules of the other team or another role do not play (`run_reminders`), and the whole row with its icons fades on a darker background (`OTHERS`). This is separate from the checkbox: never change `//` for it.
- Changes stay in the table until "Save and apply". Undo and Redo work until another hero is chosen. Saving keeps comments and other lines, and makes the hero file if there is none.
- A file is loaded at match start, when a hero is chosen, and after it changed.
- Cells are edited in place (`editor`). Rows can be dragged. Duplicate and Delete are icons beside the table (canvas `row_icons`). Delete asks first.
- Add makes a row without text. It is disabled until it gets a text.
- Play after the reminder reads the text once, without `count` (`play`, `start_preview`). Previews have a number, rules of the match have 0, so Stop never stops the match.
- A rule that plays glows gold for 4 seconds (list `fired`), also while muted. A preview does not glow.
- Mute stops everything at once and is not saved. Volume changes the next sounds, 100 = as loud as the voices are. Beeps have the same loudness as speech at every volume (`loudness`), voices still differ from each other. A rule can have its own `volume`, in percent of this one (`part_of`).
- Column order: `SHOWN` = table, `COLUMNS` = file. The table calls `voice` TTS.
- Low CPU: one timer `tick()`, 4 times per second. Draw only what changed, and nothing while minimized or covered (`is_covered`).
- All text is Consolas from Windows. Do not add the font file, its license prohibits it.
- Closing the window stops the app.

## Python
- A ttk table can show pictures only in its first column. So the Play icons are on a canvas over an empty column (`play_icons`).
- Icons and checkboxes of the other team and the other roles are the same pictures, loaded with `-alpha` (`FADED`). So they fade on every row color.
- Tk draws the whole table or banner again for every change, also if the value is the same. Compare first.
- Tk can not show SVG and draws only on whole pixels, so `planets.png` has 16 rows, each moved by 1/4 pixel.
- One PowerShell speaks: PowerShell 7 (`pwsh`) if installed, else Windows PowerShell, which finds fewer voices. `stop_speech` closes it and `speak` starts a new one at once, so the next text is not late.

## Reminder file
```
// comment
/* comment block */
TTS: 1

reminder     | start | end | interval  | reading speed | count | voice |
[beep]       | 00:00 | inf | 00:15     |               |       |       |
ping runes   | 00:00 | inf | 02:00     | x2            |       | 2     |
pull         | 00:48 | inf | 01:00     |               |       |       | radiant | 50%    | hard support |
```
- `[beep]` and `[ping]` are sounds, other text is spoken. Quotes around the text are ignored.
- Empty: start = 00:00, end = inf, interval = once, speed = x1, count = 1 (1 to 20, times in a row), voice = the `TTS:` line, side = common, volume = 100%, role = common.
- `side`, `volume` and `role` are the last cells, old files do not have them. The first rule with one adds the names to the header line (`name_columns`).
- `TTS:` is an id or a full voice name. Wrong = Windows default voice.
- Bad line or unknown voice id: the line is skipped and the app says so.
- Rules of the same second play one after another, top row first (`play_all`).

## Rules
- Simple code, basic features.
- Do not change reminder lines in `reminders/` unless the user asks.
