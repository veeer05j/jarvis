r"""
App registry for JARVIS.
------------------------
Add or edit entries here to control what "open <name>" launches.
Keys should be lowercase. Values are the command JARVIS will run.

For most installed programs, just the .exe name works if it's on your
Windows PATH (e.g. "chrome.exe", "code" for VS Code). For programs not
on PATH, use the full path in quotes, e.g.:
    "spotify": r'"C:\Users\YourName\AppData\Roaming\Spotify\Spotify.exe"'
"""

APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "files": "explorer.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "terminal": "wt.exe",
    "task manager": "taskmgr.exe",
    "control panel": "control.exe",
    "settings": "start ms-settings:",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "firefox": "firefox.exe",
    "vs code": "code",
    "vscode": "code",
    "visual studio code": "code",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "outlook": "outlook.exe",
    "spotify": "spotify.exe",
    "discord": "discord.exe",
    "roblox": "RobloxPlayerLauncher.exe",
}
