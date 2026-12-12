"""What the launcher knows and decides, without any window: its saved choices,
the ports, what is ready, and the commands each button runs."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME_EXE = "game_scarlett_master.exe"


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "crusty-gta6-vr" / "config.json"


@dataclass
class Config:
    port: str = ""  # empty: the first port in the list
    folder: str = ""
    game: str = ""
    done: dict[str, list[str]] = field(default_factory=dict)
    stale: dict[str, list[str]] = field(default_factory=dict)
    mirror: bool = False  # the game's window shows the headset's view
    rebuilds: tuple = ("setup", "build")  # step ids that build the port again

    @classmethod
    def load(cls, path: Path | None = None) -> "Config":
        path = path or config_path()
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        known = {k: data[k] for k in ("port", "folder", "game", "done", "stale", "mirror") if k in data}
        try:
            return cls(**known)
        except TypeError:
            return cls()

    def save(self, path: Path | None = None) -> None:
        path = path or config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        keep = {k: v for k, v in self.__dict__.items() if k != "rebuilds"}
        part.write_text(json.dumps(keep, indent=2) + "\n")
        part.replace(path)


@dataclass(frozen=True)
class Port:
    id: str
    name: str
    cards: str
    state: str  # "works", "untested" (VR builds in it, never run), "not-yet" (no VR change), "windows" (not for this launcher) or "folder"
    note: str
    url: str = ""
    commit: str = ""
    # How this port is driven. In argv and paths: {port} its folder, {crusty}
    # this folder, {game} the game folder, {binary} the path below.
    binary: str = ""  # the built program, from the port's folder
    game: str = ""  # "run.conf": GAME= is written there; else the game folder goes in by {game}
    vr_marker: str = ""  # a file of the port that names VR once the VR change is in
    steps: tuple = ()  # after the download and the VR change: dicts id, title, detail, argv, made, after_vr
    play_vr: dict = field(default_factory=dict)  # argv and env
    play_flat: dict = field(default_factory=dict)
    needs_fsr: str = ""  # a run.conf setting that must be on for VR
    # Added to the VR start's argv for the headset's view in the game's window
    # (which also lets VR start with no headset), and for no such view.
    mirror_args: tuple = ()
    mirror_off_args: tuple = ()


def load_ports(path: Path | None = None) -> list[Port]:
    data = json.loads((path or ROOT / "vr" / "ports.json").read_text())
    return [
        Port(**{
            **p,
            "steps": tuple(p.get("steps", ())),
            "mirror_args": tuple(p.get("mirror_args", ())),
            "mirror_off_args": tuple(p.get("mirror_off_args", ())),
        })
        for p in data["ports"]
    ]


def port_folder(config: Config, port: Port) -> Path | None:
    """The checkout the chosen port lives in (it may not be downloaded yet)."""
    if port.state == "folder":
        return Path(config.folder) if config.folder else None
    return ROOT / "ports" / port.id


def check_port(folder: Path | None, port: Port) -> tuple[bool, str]:
    if port.state == "not-yet":
        return False, "There is no VR change for this port yet"
    if port.state == "windows":
        return False, "This port is for Windows: see docs/WINDOWS.md"
    if folder is None:
        return False, "Choose the port's folder"
    if port.state == "folder":
        if not (folder / "run.sh").is_file() or not (folder / "setup.sh").is_file():
            return False, f"{folder} is not a port of the game (no run.sh and setup.sh)"
        if has_vr(folder, port):
            return True, f"{folder} (VR is in it)"
        return True, f"{folder} (VR is added to it when you install, if a VR change fits)"
    never = " (builds with VR, never run: expect to fix things)" if port.state == "untested" else ""
    if not (folder / ".git").is_dir():
        return True, f"Downloaded into {folder} when you install{never}"
    return True, f"{folder}{never}"


def has_vr(folder: Path, port: Port) -> bool:
    try:
        return "_VR" in (folder / (port.vr_marker or "run.sh")).read_text(errors="replace")
    except OSError:
        return False


def fill(text: str, folder: Path, port: Port, game: str = "") -> str:
    return (text.replace("{port}", str(folder)).replace("{crusty}", str(ROOT))
            .replace("{game}", game).replace("{binary}", port.binary))


def vr_current(folder: Path, port: Port) -> bool:
    """Whether the port has the VR change this copy of Crusty carries: for a
    downloaded port by the note the change leaves, else by its run.sh."""
    if port.state == "folder":
        return has_vr(folder, port)
    patch = ROOT / "vr" / "patches" / f"{port.id}.patch"
    try:
        mark = (folder / ".git" / "crusty-vr").read_text().strip()
        return mark == hashlib.sha256(patch.read_bytes()).hexdigest()
    except OSError:
        return False


def check_game(game: str) -> tuple[bool, str]:
    if not game:
        return False, "Choose the folder with your own copy of the game"
    folder = Path(game)
    if not folder.is_dir():
        return False, f"{game} is not a folder"
    if not (folder / GAME_EXE).is_file():
        return False, f"{game} has no {GAME_EXE}"
    return True, game


_GAME_LINE = re.compile(r"^\s*GAME=.*$", re.M)


def write_game(folder: Path, game: str) -> None:
    """Puts GAME= into the port's run.conf: made from its example (or empty)
    when there is none, and only that line changed when there is one."""
    conf = folder / "run.conf"
    line = "GAME=" + shlex.quote(game)
    if conf.is_file():
        text = conf.read_text()
    elif (folder / "run.conf.example").is_file():
        text = (folder / "run.conf.example").read_text()
    else:
        text = ""
    if _GAME_LINE.search(text):
        text = _GAME_LINE.sub(lambda _: line, text, count=1)
    else:
        text = line + "\n" + text
    part = conf.with_suffix(".conf.part")
    part.write_text(text)
    part.replace(conf)


def read_setting(folder: Path, name: str) -> str:
    """The last value run.conf gives a setting ('' when it has none)."""
    try:
        text = (folder / "run.conf").read_text(errors="replace")
    except OSError:
        return ""
    value = ""
    for found in re.finditer(rf"^\s*{re.escape(name)}=(.*)$", text, re.M):
        parts = shlex.split(found.group(1), comments=True)
        value = parts[0] if parts else ""
    return value


@dataclass(frozen=True)
class Step:
    id: str
    title: str
    detail: str
    argv: tuple[str, ...]
    at_root: bool = False  # runs in Crusty's folder, not the port's (which may not be there yet)


def steps(folder: Path, port: Port, game: str = "") -> list[Step]:
    """Everything between nothing and Play, in order: the download and the
    VR change, then the port's own steps (vr/ports.json)."""
    tool = str(ROOT / "scripts")
    out = []
    if port.state != "folder":
        out.append(Step("download", "The port", "Downloads the port's code", (f"{tool}/vr-port.sh", "fetch", port.id), True))
    out.append(Step("vr", "VR mode in the port", "Puts the VR change into the port's code",
                    (f"{tool}/vr-port.sh", "apply", str(folder)), True))
    for step in port.steps:
        out.append(Step(step["id"], step["title"], step["detail"],
                        tuple(fill(a, folder, port, game) for a in step["argv"])))
    return out


def _made(folder: Path, port: Port, pattern: str) -> bool:
    """Whether what a step makes is there: a path, or a folder with entries ("dir/*")."""
    pattern = fill(pattern, folder, port)
    if pattern.endswith("/*"):
        return _has_entries(folder / pattern[:-2])
    return (folder / pattern).exists()


def step_done(config: Config, folder: Path, port: Port, step: Step) -> bool:
    """Whether a step needs no run: by what is on disk where the port's list
    says what it makes, else by the note kept when it last finished here."""
    if step.id == "download":
        return (folder / "run.sh").is_file() or (folder / "linux" / "run.sh").is_file()
    if step.id == "vr":
        return vr_current(folder, port)
    spec = next((s for s in port.steps if s["id"] == step.id), {})
    # A build from before the VR change went in does not count.
    if spec.get("after_vr") and "vr" in config.stale.get(str(folder), []):
        return False
    if spec.get("made"):
        return _made(folder, port, spec["made"])
    return step.id in config.done.get(str(folder), [])


def _has_entries(folder: Path) -> bool:
    try:
        return any(folder.iterdir())
    except OSError:
        return False


def mark_done(config: Config, folder: Path, step: Step) -> None:
    done = config.done.setdefault(str(folder), [])
    if step.id not in done:
        done.append(step.id)
    stale = config.stale.setdefault(str(folder), [])
    if step.id == "vr" and "vr" not in stale:
        stale.append("vr")  # the port must be built again with the change in it
    if step.id != "vr" and "vr" in stale and step.id in config.rebuilds:
        stale.remove("vr")


def headset_runtime() -> tuple[bool, str]:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    active = Path(base) / "openxr" / "1" / "active_runtime.json"
    if not active.exists():
        return False, "No OpenXR runtime is running. Start WiVRn (or Monado, SteamVR) and connect the headset"
    try:
        name = json.loads(active.read_text()).get("runtime", {}).get("name", "")
    except (OSError, ValueError, AttributeError):
        name = ""
    return True, name or "An OpenXR runtime is active"


def vr_blockers(config: Config, folder: Path, port: Port) -> list[str]:
    """Why Play in VR cannot start yet (empty when it can)."""
    why = []
    for step in steps(folder, port):
        if not step_done(config, folder, port, step):
            why.append(f"Not installed yet: {step.title}")
    if not port.play_vr.get("argv"):
        why.append("This port has no way to start in VR yet")
    ok, text = check_game(config.game)
    if not ok:
        why.append(text)
    if port.needs_fsr and (folder / "run.conf").is_file() and read_setting(folder, port.needs_fsr) in ("", "0"):
        why.append(f"FSR is off in run.conf (VR needs {port.needs_fsr}=performance, balanced or quality)")
    # With the headset's view on screen VR starts without a headset too.
    ok, text = headset_runtime()
    if not ok and not (config.mirror and port.mirror_args):
        why.append(text)
    return why


def play(folder: Path, port: Port, game: str, vr: bool, mirror: bool = False) -> tuple[tuple[str, ...], dict[str, str]]:
    """The command that starts the game, and what it adds to the environment."""
    how = port.play_vr if vr else port.play_flat
    argv = tuple(fill(a, folder, port, game) for a in how.get("argv", ()))
    if vr and argv:
        argv += port.mirror_args if mirror else port.mirror_off_args
    env = {k: fill(v, folder, port, game) for k, v in how.get("env", {}).items()}
    return argv, env


def flat_ready(folder: Path, port: Port) -> bool:
    return bool(port.binary and port.play_flat.get("argv")) and (folder / port.binary).is_file()


STOP = "pkill -TERM -f 'victory\\.exe run'; sleep 4; systemctl --user stop 'um-play-*.scope' 2>/dev/null; true"
