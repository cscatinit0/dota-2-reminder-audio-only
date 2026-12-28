# Dota 2 audio reminder

Reads the game clock from Dota 2 and plays audio reminders. A window edits the reminders. No overlay, no screen reading.
Windows only, Python standard library only, no pip packages (PyInstaller only to build the exe).

## Files
Python code, pictures and texts are in `src` (all inside the exe), everything the user opens is in the project folder. Everything the user or the app changes is in `%APPDATA%\Dota2Reminder`: `reminders`, `TTS_options.txt`, `last_hero.txt`, `volume.txt`. So the exe works in any folder.
- `src/files.py`: these folders. `prepare()` makes the one in `%APPDATA%` at the first start and copies the files that older versions had in the project folder.
- `src/gui.py`: the window (tkinter): choose hero, add, edit, duplicate, delete, enable, disable reminders, mute, choose default TTS, show the clock. Starts the server of `rune_reminder.py`.
- `src/theme.py`: colors and style of the window (dark blue, teal, gold, like Oracle). All text is Consolas, loaded from Windows by name. Do not add the font file: its license prohibits it. `src/banner_day.png`, `src/banner_night.png`: picture on top of the window, own drawing, follows day and night of the game, night if no match. It has an orrery that works as a clock: `src/planets.png` are its planets, inner = hour, middle = minute, outer = second of the PC time, 12 at the top. It has 16 rows, each moved by 1/4 pixel, because Tk draws only on whole pixels and the seconds would wiggle. `src/checked.png`, `src/unchecked.png`: checkbox of a rule. `src/digits.png`: glowing Consolas digits of the game clock. `src/sun.png`, `src/moon.png`: day and night. `src/icons.png`: icons of the buttons, `src/mixed.png`: box in the header if only some rules are on. All are also inside the exe.
- `src/rune_reminder.py`: the reminders. Local server on port 44444 gets data from Dota, then beeps or speaks.
- `reminders/<hero>.txt`: reminders of one hero. `reminders/default.txt`: heroes without a file. The user edits the ones in `%APPDATA%`. The folder in the project is only copied at the first start.
- `src/default.txt`: made if there is no `default.txt`. It has no voice, because voices are different on every computer.
- `src/heroes.txt`: names for the hero list. `last_hero.txt`: hero chosen last time, `volume.txt`: volume 0 to 100.
- `TTS_options.txt`: installed voices with ids. The first start makes it. `tts_options.bat` runs `src/tts_options.py` to fill it, old ids stay the same. The button beside Default TTS does the same (`reload_voices`) and updates all TTS lists.
- `gamestate_integration_runes.cfg`: tells Dota to send data about every 0.1 seconds (`heartbeat`). With heartbeat 1.0 a message came every 1.07 seconds, not when the clock changed (measured), so our clock needed up to 15 seconds to become exact. `src/setup.py` copies it to the Dota folder.
- `setup.bat`: runs `src/setup.py` (Dota config, launch option check, autostart).
- `start.pyw`: starts `src/gui.py` without a console window. Autostart uses it too.
- `start.bat`: does the same, but Windows shows a console for a moment, as for every .bat file. To see messages and errors: `python src\gui.py`.
- `build.bat`: makes `Dota2Reminder.exe` in the project folder with PyInstaller, installed only in `build/venv`. It uses the same reminders and settings as `start.pyw`. `build` and the exe are not in git.
- `src/exe.spec`: settings of PyInstaller. It leaves out files that the app never uses, because the exe unpacks itself at every start.
- `icon.ico`: icon of the window and the exe, own drawing: orrery like the one of Oracle, moon crescent at the bottom left of the sun, outer ring with red gems. The gap at the top of the ring belongs to the design, it is not broken. After changing it, run `build.bat`.
- `icon.svg`: animated version of the icon for browsers and the README. Tkinter can not show SVG, so the app uses the pictures in `src`.
- `README.md`: how to use the app, for users. `screenshots`: its pictures.

## Test
- There are no tests in the project. To see messages and errors: `python src\gui.py`.
- `REMINDER_PORT=44555` starts the app on another port, to send it fake Dota data while the real app runs. Also set `APPDATA` to another folder for that, so tests do not change files of the user.

## How it works
- One reminder line is called a rule.
- Sun or moon beside the game clock comes from Dota (`daytime`, `nightstalker_night` in `map`). Never count minutes for it: Night Stalker, Luna, Phoenix and Dawnbreaker change day and night. Not tested yet: if Dota sends Dawnbreaker's 6 seconds of day in `daytime`.
- A rule that plays glows gold in the table for 4 seconds: `rune_reminder.py` puts it in the list `fired`, `gui.py` takes it out. It glows also while muted.
- The checkbox of a rule turns it on or off, the box in the header does it for all. It needs "Save and apply", like all changes.
- Low CPU, because Dota needs it: the window has one timer, `tick()` in `gui.py`, 4 times per second. It draws only what changed, and nothing while the window is minimized or covered by one other window, like Dota (`is_covered`). Tk draws the whole table or banner again for every change, also if the new value is the same, so compare first.
- Dota sends the clock up to 0.6 seconds late, and about once per minute it sends nothing for 11 seconds while the game goes on, then first one old clock (measured in a real match, our server is not the cause). So `run_clock()` in `rune_reminder.py` counts the seconds itself and plays the rules, and every message of Dota corrects it (`set_clock`), except old ones. Dota sends only whole seconds, so the first message after a new second makes our clock exact. It cuts off the decimals: -49.5 comes as -49, and 0 comes for 2 seconds, from -1 to 1 (`limits`). It stops while the game is paused, or if Dota repeats the same clock. After 15 seconds without data (45 while paused) the match counts as over.
- The server sleeps until Dota sends data.
- Disabled rules and rules that will not play again in this match (`is_ended`) are dim.
- The table shows the columns in another order than the file (`SHOWN` and `COLUMNS` in `gui.py`), and calls the `voice` column TTS. The file format did not change.
- Dota sends only `map` (clock, match id, game state). The user chooses the hero in the window.
- File name is the hero name in small letters, with `_` for spaces: Shadow Fiend is `shadow_fiend.txt`.
- No hero file: `default.txt` is used. The first save in the window makes the hero file as a copy of it.
- File is loaded at match start or when another hero is chosen. A changed file is loaded again with the next Dota data, no restart.
- Changes in the window are kept in the table until "Save and apply" writes the file. Undo and Redo (Ctrl+Z, Ctrl+Y) also work after saving, until another hero is chosen.
- `gui.py` only edits the text files. It keeps comments and other lines as they are.
- A disabled reminder is a row with `//` in front and at least 6 `|`, so other comments are not shown. The window shows it in gray.
- Cells are edited in the table: one click or Enter opens a field over the cell (`editor`). Rows can be dragged. Duplicate and Delete are icons on a canvas beside the table (`row_icons`), because a ttk table can not show pictures there. Delete asks first.
- The Play icon after the reminder reads its text once, without `count` (`play` in `gui.py`, `start_preview` in `rune_reminder.py`). Every preview has a number, reminders of the match have 0: so Stop, a click on another Play or a change of the table stops only the preview. It never makes a row glow. A ttk table can not show pictures there, so the icons are on a canvas over the empty column (`play_icons`).
- Add makes a row without text below the selected one. A row without text is always disabled, it turns on when it gets a text.
- Mute silences everything at once, also a text that is being spoken (`stop_speech` closes PowerShell, and `speak` starts a new one at once, so the next text is not late), and is not saved. The volume bar beside it changes beeps and speech, from the next one on. 100 = as loud as the files and voices are.
- Closing the window stops the app.
- Restart Dota after changing the config.
- "Clock is 0 seconds." at 0:00 is in the code, to check sync. All other reminders are in the files.

## Reminder file format
```
// comment
/* comment block */
TTS: 1

reminder     | start | end | interval  | reading speed | count | voice |
[beep]       | 00:00 | inf | 00:15     |               |       |       |
ping runes   | 00:00 | inf | 02:00     | x2            |       | 2     |
```
- `[beep]` and `[ping]` = sound. All other text is spoken. Quotes around the text of old files are ignored.
- Rules of the same second play one after another, top row first (`play_all`).
- Empty start = 00:00, end = inf, interval = once, speed = x1, count = 1.
- `count`: how many times in a row the text or sound plays each time, 1 to 20.
- Bad line is skipped, and the app says so.
- `TTS:` is the voice of the whole file: id from `TTS_options.txt` or full voice name. Wrong name = Windows default voice.
- Speech uses PowerShell 7 (`pwsh`) if installed, else Windows PowerShell, which finds fewer voices.
- `voice` is the voice id of one row. Empty = voice of the `TTS:` line. Unknown id = bad line.

## Rules
- Simple code, basic features.
- Do not change reminder lines in `reminders/` unless the user asks.
