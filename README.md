<img src="icon.svg" width="120" alt="">

# Dota 2 audio reminder

Plays beeps and speaks reminders at the right game time in Dota 2: runes, lotus, wisdom, or anything you write.
You choose your hero in a small window and edit the reminders there, also during a match.

It only reads the game clock that Dota sends (Game State Integration). It does not read the screen or change the game.

![The app during a match: rules that just played glow gold](screenshots/match.png)

## You need
- Windows
- [Python 3](https://www.python.org/downloads/), tick "Add python.exe to PATH" when you install it
- Optional: [PowerShell 7](https://aka.ms/powershell), the app finds more voices with it

No other packages are needed.

## Install
1. Download this project and put it in any folder.
2. Run `setup.bat`. It copies the config to your Dota folder and asks if the app should start with Windows. Press Enter for no.
3. In Steam: Dota 2 > Properties > Launch Options, add `-gamestateintegration`.
4. Restart Dota.
5. Run `tts_options.bat` to list the voices of your computer. The voice ids in the reminder files must exist in this list.

## Use
1. Double click `start.pyw`. You hear 1 beep as a sound test.
2. Choose your hero. Click the hero box, type a part of the name, press Enter.
3. Choose your **side** beside it, radiant or dire, and your **role**: hard support, support, mid lane, safe lane or off lane.
4. Play. At match start the app says which file it uses, like "oracle reminders ready." At 0:00 it says "Clock is 0 seconds."

The app does not see which hero, team and role you play, so choose them before each match. It remembers the last ones.
Rules for the other team or another role are dark and do not play, see **side** and **role** below. You can change both during a match too.
**Mute** (top right) silences everything at once, also a text that is being spoken, press **Unmute** to hear it again. Missed reminders are not played later.
The **volume bar** beside it changes the volume of beeps and speech, for all rules together: click, drag, or use the mouse wheel. You hear a beep to check it, and the app remembers it.
The picture at the top left is an orrery that shows the time of your PC: inner planet = hour, middle = minute, outer = second, 12 is at the top. The big numbers on the right show the game clock. The banner changes with day and night of the game.
The sun or moon beside the game clock shows if it is day or night in the match, as Dota reports it.
When a rule plays, its row glows gold for a few seconds, also while muted.
The app needs almost no CPU during a game: it draws nothing while Dota covers its window.
Closing the window stops the app.

## Make an .exe (optional)
Run `build.bat`. It downloads PyInstaller into the `build` folder and makes `Dota2Reminder.exe` in this folder. Close the app first.

- It works in any folder and needs no other files. It uses the same reminders and settings as `start.pyw`.
- To use it on another computer without Python, copy `Dota2Reminder.exe`. Put `gamestate_integration_runes.cfg` by hand in `dota 2 beta\game\dota\cfg\gamestate_integration`. To take your reminders with you, copy the folder below too. Voices can be different there.
- `Dota2Reminder.exe` has the app icon. `start.pyw` always has the Python icon, as every .pyw file.
- The .exe is not signed, so Windows or an antivirus can show a warning.
- After changing the Python code, run `build.bat` again.

## Your files
Your reminders and settings are in `%APPDATA%\Dota2Reminder`. Press Win+R and paste this to open it. The first start makes this folder. If there is a `reminders` folder in the project, it copies your files from there once, and does not use the old ones any more.

## Edit reminders in the window
![One click on a cell opens it](screenshots/edit.png)

The buttons show only icons. Keep the mouse on a button to see its name.

- **Edit**: click a cell. Enter = ready, Tab = next cell, Escape = cancel.
- **Add**: makes an empty rule below the selected one. It is off until you write its text.
- **Play**: click the icon right after the reminder to hear its text once, with its voice, speed and volume. While it plays the icon is a red square, click it to stop. It works also for rules that are off or not saved, but not while muted.
- **Duplicate**, **Delete**: click the icons at the end of a row. The Delete key works too. The app asks before it deletes.
- **Drag** a row with the mouse to move it. Rules of the same time play one after another, top rule first.
- **Checkbox**: turn a rule (one reminder line) on or off without deleting it. The Space key does the same for the selected rule. The checkbox at the top turns all rules on or off.
- **Side**: choose radiant or dire if a rule is only for this team, common is for both. Rules of the other team do not play and their whole row is dark, with its icons, but their checkbox stays as it is and you can still edit them.
- **Role**: the same for your role, common is for all roles. A rule with a side and a role plays only if both are right.
- Rules that are off, and rules that will not play again in this match, are dim too.
- **Undo**, **Redo**: also Ctrl+Z and Ctrl+Y.
- **Default TTS**: voice for all rows without their own TTS. The button beside it loads the voices of Windows again.
- **Save and apply**: saves the file. The app uses it at once, no restart.

A hero without its own file uses `default.txt`. The first "Save and apply" makes a file for this hero.
Bad rows are red. The app skips them.
Drag the line between two column names to resize a column.

## Columns
| Column | Meaning | Empty |
| --- | --- | --- |
| reminder | `[beep]` or `[ping]` plays a sound, other text is spoken | rule is off |
| start | first time, mm:ss of game time, can be negative like -01:00 | 00:00 |
| end | last time, or `inf` for no end | inf |
| interval | play again after this time | play once |
| reading speed | `x1.5`, `x2`, `x3` | x1 |
| count | how many times in a row, 1 to 20 | 1 |
| TTS | voice, id from `TTS_options.txt`. In the file this column is `voice` | default TTS |
| side | `common`, `radiant` or `dire`: the rule plays only for this team | common |
| volume | `0%` to `100%` of the volume bar at the top, for this rule only | 100% |
| role | `hard support`, `support`, `mid lane`, `safe lane` or `off lane`: the rule plays only for this role | common |

The window shows the columns in another order than the file.

Example: speak ping runes every 2 minutes, two times faster:

```
ping runes | 00:00 | inf | 02:00 | x2 | | |
```

## Edit reminders in a text editor
Files are in the folder `%APPDATA%\Dota2Reminder\reminders`: `oracle.txt`, `shadow_fiend.txt`, and so on. Small letters, `_` for spaces.

```
// comment
/* comment block */
TTS: 1

reminder     | start | end | interval  | reading speed | count | voice |
[beep]       | 00:00 | inf | 00:15     |               |       |       |
ping runes   | 00:00 | inf | 02:00     | x2            |       | 2     |
```

A rule for one team or role, or with its own volume, has more cells at the end. Files without these columns work too.

```
reminder     | start | end | interval  | reading speed | count | voice | side    | volume | role         |
pull         | 00:48 | inf | 01:00     |               |       |       | radiant | 50%    | hard support |
```

- `[beep]` and `[ping]` are sounds, all other text is spoken. Quotes are not needed.
- `//` in front of a row disables this reminder. Keep all `|` of the row, or the window does not show it.
- `TTS:` is the default TTS of the file, an id from `TTS_options.txt`.

## Voices
Add voices in Windows Settings > Time & Language > Speech, then click the reload button beside **Default TTS**. It updates all voice lists. `tts_options.bat` does the same. Old ids stay the same.
Not every Windows voice works in the app. `TTS_options.txt` shows the ones that do.

## Problems
- **Window stays on "WAITING FOR MATCH"**: run `setup.bat`, check the launch option, restart Dota.
- **"Already running, or port is used by another program."**: the app is already open, or another program uses port 44444.
- **"... reminders have a bad line."**: fix the red row in the window.
- **Wrong reminders**: check the hero in the window.
- **No sound**: check that the app is not muted and the volume bar is not at 0%, and check the volume of Python and PowerShell in the Windows volume mixer.
- **App does not open**: open a terminal in the app folder and run `python src\gui.py`, it shows the error.

## Files
- `start.pyw`: starts the app. `start.bat` does the same, but a console flashes for a moment
- `build.bat`: makes `Dota2Reminder.exe`
- `setup.bat`: installs the Dota config
- `tts_options.bat`: fills `TTS_options.txt` in `%APPDATA%\Dota2Reminder`
- `reminders`: reminder files for the first start
- `icon.ico`: icon of the app, `icon.svg`: animated version, open it in a browser
- `src`: Python code, pictures, hero names and first reminders
