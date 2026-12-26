"""Run tts_options.bat. Fills TTS_options.txt with voices of this computer. Safe to run again: old ids stay."""
import shutil
import subprocess
import sys
from pathlib import Path

if getattr(sys, "frozen", False):  # running as .exe: files are next to it
    ROOT = Path(sys.executable).parent
else:
    ROOT = Path(__file__).parent.parent  # project folder, one above src
FILE = ROOT / "TTS_options.txt"
POWERSHELL = shutil.which("pwsh") or "powershell"  # PowerShell 7 finds more voices
# only voices that really work
COMMAND = """
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
foreach ($item in $voice.GetInstalledVoices()) {
    $info = $item.VoiceInfo
    try { $voice.SelectVoice($info.Name); "$($info.Name)|$($info.Culture)|$($info.Gender)" } catch {}
}
"""


def read_options():
    """Return {"1": "Microsoft Hazel Desktop", ...}"""
    options = {}
    if FILE.exists():
        for line in FILE.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            cells = [cell.strip() for cell in line.split("|")]
            if len(cells) > 1 and cells[0].isdigit():
                options[cells[0]] = cells[1]
    return options


def main():
    result = subprocess.run([POWERSHELL, "-NoProfile", "-Command", COMMAND], capture_output=True, encoding="utf-8")
    voices = [line.split("|") for line in result.stdout.splitlines() if "|" in line]
    if not voices:
        print("ERROR no voices found.", result.stderr)
        return
    ids = {name: int(number) for number, name in read_options().items()}
    last = max(ids.values(), default=0)
    rows = []
    for name, language, gender in voices:
        if name not in ids:
            last += 1
            ids[name] = last
        rows.append((ids[name], name, language, gender))
    lines = ["// Voices of this computer. Run tts_options.bat to fill again.", "// Use id in reminder files.", ""]
    lines.append(f"{'id':<3}| {'voice':<30}| {'language':<9}| gender")
    for number, name, language, gender in sorted(rows):
        lines.append(f"{number:<3}| {name:<30}| {language:<9}| {gender}")
    FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
