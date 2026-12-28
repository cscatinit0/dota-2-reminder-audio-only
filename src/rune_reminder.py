import ctypes
import io
import json
import math
import os
import re
import subprocess
import threading
import time
import wave
from array import array
from functools import lru_cache
from itertools import count as count_up
from socketserver import StreamRequestHandler, TCPServer

from files import ROOT
from tts_options import POWERSHELL, read_options

PORT = int(os.environ.get("REMINDER_PORT", 44444))  # another port is only for tests, Dota uses the one of the .cfg
MAX_BODY = 1 << 20  # Dota sends less than 1 KB
REMINDERS = ROOT / "reminders"  # default.txt, oracle.txt, ...
VOLUME = ROOT / "volume.txt"    # volume bar of the window, 0 to 100
# 0 to 1, at volume 100: as loud as the voices of Windows (-18 LUFS). High tones sound louder, so ping is smaller
BEEP_VOLUME = 0.19
PING_VOLUME = 0.15

LOST = 15  # seconds without data from Dota until the match counts as over. Dota can be silent for 12 seconds
LOST_PAUSED = 45  # the same while paused: with an old .cfg Dota sends only every 30 seconds then

ROLES = ["hard support", "support", "mid lane", "safe lane", "off lane"]  # of the player. A rule can also be for all: common
HEADER = re.compile(r"reminder\s*\|\s*start\s*\|")  # line with the column names

said = set()
last_clock = 0
last_match = "0"
reminders = []    # lines of the loaded file
state = {"clock": None, "day": None, "hero": "default", "team": "radiant", "role": ROLES[0], "voice": "", "file": None,
         "muted": False, "volume": 100, "preview": 0}  # number of the rule that plays because the user clicked on Play, 0 = none
sync = {"clock": 0, "time": 0, "heard": 0, "runs": False, "behind_since": None}
# exact clock at a PC time, time of last data, False = paused, Dota sends an older clock than ours since this time
lock = threading.RLock()     # Dota data and run_clock() never work at the same time
new_data = threading.Event()
fired = []  # rules that just played, the window takes them out and lets them glow


def read_volume():
    try:
        return max(0, min(100, int(VOLUME.read_text(encoding="utf-8"))))
    except (OSError, ValueError):  # no file yet
        return 100


def read_time(text):
    """"02:30" -> 150"""
    minutes, seconds = text.lstrip("-").split(":")
    total = int(minutes) * 60 + int(seconds)
    return -total if text.startswith("-") else total


def read_voice(text):
    """Voice id from TTS_options.txt -> voice name. A name stays a name."""
    if not text.isdigit():
        return text
    options = read_options()
    if text not in options:
        raise ValueError
    return options[text]


def read_side(text):
    """Team that a rule is for: "radiant" or "dire", empty = common."""
    side = text.lower()
    if side not in ["", "common", "radiant", "dire"]:
        raise ValueError
    return "" if side == "common" else side


def read_role(text):
    """Role that a rule is for: one of ROLES, empty = common."""
    role = text.lower()
    if role not in ["", "common"] + ROLES:
        raise ValueError
    return "" if role == "common" else role


def read_percent(text):
    """"50%" or "50" -> 50"""
    number = text.removesuffix("%").strip()
    if not number.isdigit() or int(number) > 100:
        raise ValueError
    return int(number)


def clean_percent(text):
    """How the table and the file show a volume: "50" -> "50%", and 100 is empty. Wrong text stays."""
    try:
        number = read_percent(text)
    except ValueError:
        return text
    return "" if number == 100 else f"{number}%"


def read_line(line):
    """Turn one table line into a reminder. ValueError = bad line."""
    cells = [cell.strip() for cell in line.split("|")] + [""] * 10
    text, start, end, interval, speed, count, voice_id, side, volume, role = cells[:10]
    text = text.strip('"\u201c\u201d')  # old files have quotes
    sound = text[1:-1].lower() if text.startswith("[") and text.endswith("]") else ""
    if "|" not in line or not text or sound and sound not in SOUNDS:
        raise ValueError
    reminder = {
        "sound": sound,  # [beep] or [ping], empty = speak the text
        "text": text,
        "start": read_time(start or "00:00"),
        "end": math.inf if end in ["", "inf"] else read_time(end),
        "interval": read_time(interval) if interval else 0,  # 0 = once
        "speed": float(speed.lower().strip("x ") or 1),
        "count": int(count or 1),  # play this many times in a row
        "voice": read_voice(voice_id),  # empty = voice of the TTS line
        "side": read_side(side),  # empty = common
        "volume": read_percent(volume or "100"),  # percent of the volume of the app
        "role": read_role(role),  # empty = common
    }
    if "|" not in line or not text or reminder["interval"] < 0 or not 0 < reminder["speed"] < 100 or not 1 <= reminder["count"] <= 20:
        raise ValueError
    return reminder


def find_file(hero):
    """Return (path, time of last change) of this hero's file, or of default.txt."""
    for path in [REMINDERS / f"{hero}.txt", REMINDERS / "default.txt"]:
        try:
            return path, path.stat().st_mtime_ns
        except OSError:  # no such file
            pass
    return path, 0


def load_reminders(hero):
    """Load file of this hero, or default.txt. Return text to speak."""
    state["file"] = find_file(hero)
    path = state["file"][0]
    if path.stem != hero:
        print(f"No {hero}.txt, using default.txt", flush=True)
    reminders.clear()
    state["voice"] = ""
    if not path.exists():
        return "No reminder file."
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    say = f"{path.stem} reminders ready."
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("//") or HEADER.match(line):
            continue
        try:
            if line.upper().startswith("TTS:") and "|" not in line:
                state["voice"] = read_voice(line[4:].strip())
            else:
                reminders.append(read_line(line))
        except ValueError:
            print("BAD LINE:", line, flush=True)
            say = f"{path.stem} reminders have a bad line."
    print(f"Loaded {path.name}: {len(reminders)} reminders", flush=True)
    return say


def is_due(name, event_time, clock):
    """True once, in the 5 seconds after event_time."""
    if event_time <= clock < event_time + 5 and (name, event_time) not in said:
        said.add((name, event_time))
        return True
    return False


def check(clock):
    """Return text to speak, or empty string."""
    # read the real clock at game start, to confirm sync
    return f"Clock is {clock} seconds." if is_due("start", 0, clock) else ""


def is_ended(reminder, clock):
    """True if this rule will not play again in this match."""
    if clock is None or clock < reminder["start"]:
        return False
    if not reminder["interval"]:  # only once
        return clock > reminder["start"]
    times = (clock - reminder["start"]) // reminder["interval"] + 1
    return clock > reminder["end"] or reminder["start"] + times * reminder["interval"] > reminder["end"]


def run_reminders(clock):
    """Return the reminders of the file that are due now, in the order of the file."""
    due_now = []
    for reminder in reminders:
        if clock < reminder["start"] or reminder["side"] not in ["", state["team"]] or reminder["role"] not in ["", state["role"]]:
            continue
        interval = reminder["interval"]
        number = (clock - reminder["start"]) // interval if interval else 0
        due = reminder["start"] + number * interval
        name = tuple(reminder.values())  # stays the same when other rows change
        if due > reminder["end"] or not is_due(name, due, clock):
            continue
        if not reminder["sound"] or clock - due <= 2:  # late beep is wrong beep
            due_now.append(reminder)
    fired.extend(due_now)
    return due_now


def play_all(text, due_now, preview=0):
    """Speak the text, then play reminders of the same time one after another, top row first."""
    if text:
        speak(text, voice_name=state["voice"])
    for reminder in due_now:
        if reminder["sound"]:
            play(SOUNDS[reminder["sound"]], reminder["count"], preview, reminder["volume"])
        else:
            voice_name = reminder["voice"] or ("" if preview else state["voice"])
            for i in range(reminder["count"]):
                speak(reminder["text"], reminder["speed"], voice_name, preview, reminder["volume"])


previews = count_up(1)


def is_stopped(preview):
    """True if this must be silent now: muted, or a preview that the user stopped. Reminders of the match have the number 0."""
    return state["muted"] or preview != 0 and preview != state["preview"]


def start_preview(reminder):
    """Play one rule because the user wants to hear it. Another preview stops."""
    stop_preview()
    state["preview"] = preview = next(previews)

    def run():
        play_all("", [reminder], preview)
        if state["preview"] == preview:
            state["preview"] = 0  # ready, the window shows it

    threading.Thread(target=run, daemon=True).start()


def stop_preview():
    state["preview"] = 0
    stop_speech()


def part_of(volume, percent):
    """Volume of a rule: percent of the volume of the app. Never 0 by rounding."""
    return max((volume * percent + 50) // 100, 1) if volume and percent else 0


def loudness(volume):
    """Volume 0 to 100 -> 0 to 1. Speech of Windows gets 0.25 dB quieter with each step, so the sounds must do the same."""
    return 10 ** ((volume - 100) * 0.25 / 20) if volume else 0


def make_sound(tone, seconds, count, volume):
    """Make a small wav sound in memory: count beeps with short pauses. volume is 0 to 1."""
    rate = 44100
    beep = array("h", [int(math.sin(2 * math.pi * tone * n / rate) * volume * 32767) for n in range(int(rate * seconds))])
    pause = bytes(int(rate * 0.08) * 2)
    file = io.BytesIO()
    with wave.open(file, "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(2)
        sound.setframerate(rate)
        sound.writeframes((beep.tobytes() + pause) * count)
    return file.getvalue()


BEEP_SOUND = make_sound(800, 0.25, 1, BEEP_VOLUME)
SOUNDS = {"beep": BEEP_SOUND, "ping": make_sound(1500, 0.15, 3, PING_VOLUME)}  # words without quotes in the file
HEAD = 44  # bytes before the samples in a wav file


@lru_cache(maxsize=16)  # calculate again only if the volume changed
def with_volume(sound, volume):
    samples, loud = array("h", sound[HEAD:]), loudness(volume)
    return sound[:HEAD] + array("h", [int(sample * loud) for sample in samples]).tobytes()


sound_lock = threading.Lock()  # one sound at a time


def play(sound, count=1, preview=0, volume=100):
    """volume is percent of the volume of the app."""
    import winsound
    with sound_lock:
        try:
            for i in range(count):
                if is_stopped(preview):
                    return
                if i:
                    time.sleep(0.2)
                winsound.PlaySound(with_volume(sound, part_of(state["volume"], volume)), winsound.SND_MEMORY)
        except RuntimeError as error:
            print("Sound ERROR:", error, flush=True)


voice = None  # PowerShell that speaks
voice_lock = threading.Lock()
speaking = None  # number of the preview that speaks now, 0 = reminder of the match
speaking_lock = threading.Lock()


def start_voice():
    """PowerShell that reads lines aloud."""
    command = (
        "Add-Type -AssemblyName System.Speech; "
        "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$default = $voice.Voice.Name; "
        "while ($line = [Console]::In.ReadLine()) { "
        "$name, $rate, $volume, $text = $line -split '\\|', 4; "
        "if (-not $name) { $name = $default }; "
        "try { $voice.SelectVoice($name) } "
        "catch { Write-Host 'Voice not found:' $name; $voice.SelectVoice($default) }; "
        "$voice.Rate = $rate; $voice.Volume = $volume; $voice.Speak($text); [Console]::WriteLine('done') }"
    )
    return subprocess.Popen(
        [POWERSHELL, "-NoProfile", "-Command", command], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, errors="replace",
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def speak(text, speed=1, voice_name="", preview=0, volume=100):
    """One PowerShell stays open and reads lines aloud. Starting it every time is slow. Returns when the text was spoken."""
    global voice, speaking
    # Windows speed is -10 to 10, 10 = 3 times faster
    rate = max(-10, min(10, round(10 * math.log(speed, 3))))
    with voice_lock:
        with speaking_lock:
            speaking = preview
        try:
            if voice is None or voice.poll() is not None:
                voice = start_voice()
            if is_stopped(preview):  # after "speaking" and "voice" are set, so stop_speech() never misses a text
                return
            print(text, flush=True)
            voice.stdin.write(f"{voice_name}|{rate}|{part_of(state['volume'], volume)}|{text}\n")
            voice.stdin.flush()
            for answer in voice.stdout:
                if answer.strip() == "done":
                    return
                print(answer.strip(), flush=True)
            # it was stopped: start a new one now, so the next text is not late. It died: the next text starts it
            voice = start_voice() if is_stopped(preview) else None
        except OSError:  # the same, while it got the text
            voice = None
        finally:
            with speaking_lock:
                speaking = None


def stop_speech():
    """After muting or stopping a preview: stop the text that is being spoken. PowerShell can not stop it, so close it."""
    with speaking_lock:
        if speaking is not None and is_stopped(speaking) and voice:
            voice.kill()
            voice.wait()  # so the next text does not use it


def reload_voices():
    """After TTS_options.txt changed: a new PowerShell finds new voices, and the reminder file is read again."""
    global voice
    with voice_lock:  # not while it speaks
        if voice:
            voice.stdin.close()  # PowerShell stops
        voice = None
    state["file"] = None


def exact_clock():
    """Game clock right now, with parts of a second."""
    return sync["clock"] + (time.monotonic() - sync["time"] if sync["runs"] else 0)


def limits(clock):
    """Dota cuts off the decimals: 100 is 100.0 to 100.99, but in the countdown -49 is -49.99 to -49.0, and 0 is -0.99 to 0.99."""
    return clock if clock > 0 else clock - 1, clock if clock < 0 else clock + 1


def set_clock(clock, stopped):
    """Correct our own clock with the one of Dota. Every message only says between which times the clock is, and the first
    one after a new second makes it exact. It comes a bit late, so our clock can be 0.1 seconds ahead of it."""
    low, high = limits(clock)
    exact = exact_clock()
    if state["clock"] is None or exact < low or exact > high + 1:
        exact = low
    sync.update(clock=min(exact, high + 0.1), time=time.monotonic(), runs=not stopped)


def next_second():
    """Seconds until the game clock changes, or None if it does not run."""
    return 1 - exact_clock() % 1 if state["clock"] is not None and sync["runs"] else None


def run_clock():
    """Dota sometimes sends nothing for more than 10 seconds. So count the seconds here, Dota only corrects them."""
    while True:
        new_data.wait(next_second() or (5 if state["clock"] is not None else None))  # paused: 5, no match: sleep
        new_data.clear()
        with lock:
            if state["clock"] is None:
                continue
            if time.monotonic() - sync["heard"] > (LOST if sync["runs"] else LOST_PAUSED):  # disconnected, or Dota was closed
                state["clock"] = state["day"] = None
                continue
            clock = math.floor(exact_clock())
            if clock != state["clock"]:
                state["clock"] = clock
                play_due(clock)


def play_due(clock, ready=""):
    text = f"{ready} {check(clock)}".strip()
    due_now = run_reminders(clock)
    if text or due_now:
        threading.Thread(target=play_all, args=(text, due_now), daemon=True).start()


def handle(data):
    with lock:
        read_data(data)
    new_data.set()


def read_data(data):
    global last_match, last_clock
    game = data.get("map") or {}
    # pre game = 90 seconds before 0:00
    playing = game.get("game_state") in [
        "DOTA_GAMERULES_STATE_PRE_GAME",
        "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS",
    ]
    if not playing:
        state["clock"] = state["day"] = None
        return

    clock = game.get("clock_time", 0)
    match = str(game.get("matchid") or "0")
    # after 11 seconds of silence Dota first sends an old clock: ignore it. If it is still behind after 1 second, it is right
    sync["heard"] = now = time.monotonic()
    behind = state["clock"] is not None and match == last_match and not game.get("paused") and limits(clock)[1] + 0.3 < exact_clock()
    if not behind:
        sync["behind_since"] = None
    else:
        if sync["behind_since"] is None:
            sync["behind_since"] = now
        if now - sync["behind_since"] < 1:
            return
    stopped = game.get("paused") or clock == last_clock and (behind or not sync["runs"])  # Dota repeats the same clock: it does not run
    if match != last_match:  # same id after disconnect: keep everything
        said.clear()
        last_match = match
    # bot and demo games have match id 0: new match = clock went back
    if match == "0" and clock < last_clock - 5:
        said.clear()
    last_clock = clock
    hero = state["hero"]  # chosen in the window
    ready = ""
    if state["clock"] is None:  # match start
        ready = load_reminders(hero)
    elif find_file(hero) != state["file"]:  # other hero or edited file: load again, speak only if something is wrong
        ready = load_reminders(hero)
        if ready.endswith("ready."):
            ready = ""
    set_clock(clock, stopped)
    state["clock"] = clock = math.floor(exact_clock())
    # Dota says if it is day. Do not count minutes: Night Stalker and other heroes change day and night
    state["day"] = game["daytime"] and not game.get("nightstalker_night") if "daytime" in game else None
    play_due(clock, ready)


class Handler(StreamRequestHandler):
    """Reads one POST of Dota. Python's http.server can do it too, but it loads slowly and needs more CPU."""
    timeout = 5  # seconds. A broken program can not block Dota

    def handle(self):
        size = 0
        while line := self.rfile.readline().strip():  # the headers end with an empty line
            name, _, value = line.partition(b":")
            if name.lower() == b"content-length":
                size = int(value)
        if size > MAX_BODY:
            return
        body = self.rfile.read(size)
        self.wfile.write(b"HTTP/1.0 200 OK\r\n\r\n")
        if body:
            handle(json.loads(body))


def start_server():
    """Listen to Dota in the background. Return False if the port is used."""
    # below normal priority: Dota goes first
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
    try:
        server = TCPServer(("127.0.0.1", PORT), Handler)
    except OSError:  # it runs already
        return False
    state["volume"] = read_volume()
    print("Sound test: you should hear 1 beep", flush=True)
    threading.Thread(target=play, args=(BEEP_SOUND,), daemon=True).start()
    print("Waiting for match...", flush=True)
    threading.Thread(target=run_clock, daemon=True).start()
    threading.Thread(target=server.serve_forever, args=(None,), daemon=True).start()  # None = sleep until Dota sends data
    return True
