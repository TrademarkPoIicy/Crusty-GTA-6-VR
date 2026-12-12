"""The window: port, game folder, install, play."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from crusty_vr import core  # noqa: E402

APP_ID = "io.github.crusty_gta6_vr.Launcher"
OK_ICON = "object-select-symbolic"
TODO_ICON = "view-more-horizontal-symbolic"
BAD_ICON = "dialog-warning-symbolic"


def game_running() -> bool:
    try:
        out = subprocess.run(
            ["systemctl", "--user", "list-units", "um-play-*", "--no-legend"],
            capture_output=True, text=True, timeout=5,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(out.strip())


class Window(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title="Crusty GTA 6 VR", default_width=760, default_height=int(os.environ.get("CRUSTY_HEIGHT", "900")))
        self.config = core.Config.load()
        self.ports = core.load_ports()
        self.process: subprocess.Popen | None = None
        self.busy = ""  # "", "install" or "play"

        folder = self.folder()
        if not self.config.game and folder is not None:
            self.config.game = core.read_setting(folder, "GAME")

        view = Adw.ToolbarView()
        view.add_top_bar(Adw.HeaderBar())
        self.toasts = Adw.ToastOverlay()
        view.set_content(self.toasts)
        page = Adw.PreferencesPage()
        self.toasts.set_child(page)
        self.set_content(view)

        # 1. Port
        group = Adw.PreferencesGroup(title="1. Port", description="Which port of the game you use")
        self.port_row = Adw.ComboRow(title="Port", model=Gtk.StringList.new([p.name for p in self.ports]))
        ids = [p.id for p in self.ports]
        self.port_row.set_selected(ids.index(self.config.port) if self.config.port in ids else 0)
        self.port_row.connect("notify::selected", self.on_port)
        group.add(self.port_row)
        self.port_state = Adw.ActionRow(title="State", subtitle_selectable=True)
        self.port_icon = Gtk.Image()
        self.port_state.add_prefix(self.port_icon)
        self.port_choose = Gtk.Button(label="Choose folder", valign=Gtk.Align.CENTER)
        self.port_choose.connect("clicked", self.on_choose, "folder")
        self.port_state.add_suffix(self.port_choose)
        group.add(self.port_state)
        page.add(group)

        # 2. Game
        group = Adw.PreferencesGroup(
            title="2. Game files",
            description=f"Your own copy of the game: the folder with {core.GAME_EXE}. Nothing in it is changed",
        )
        self.game_row = Adw.ActionRow(title="Game folder", subtitle_selectable=True)
        self.game_icon = Gtk.Image()
        self.game_row.add_prefix(self.game_icon)
        button = Gtk.Button(label="Choose folder", valign=Gtk.Align.CENTER)
        button.connect("clicked", self.on_choose, "game")
        self.game_row.add_suffix(button)
        group.add(self.game_row)
        page.add(group)

        # 3. Install
        self.install_button = Gtk.Button(label="Install", valign=Gtk.Align.CENTER)
        self.install_button.add_css_class("suggested-action")
        self.install_button.connect("clicked", self.on_install)
        group = Adw.PreferencesGroup(
            title="3. Install",
            description="Builds what is missing, in order. The first time takes a long while",
            header_suffix=self.install_button,
        )
        self.install_group = group
        self.step_rows: dict[str, tuple[Adw.ActionRow, Gtk.Image]] = {}
        self.build_steps()
        page.add(group)

        # 4. Play
        group = Adw.PreferencesGroup(title="4. Play")
        self.vr_row = Adw.ActionRow(title="In the headset", subtitle_selectable=True)
        self.vr_icon = Gtk.Image()
        self.vr_row.add_prefix(self.vr_icon)
        self.play_vr = Gtk.Button(label="Play in VR", valign=Gtk.Align.CENTER)
        self.play_vr.add_css_class("suggested-action")
        self.play_vr.connect("clicked", self.on_play, True)
        self.vr_row.add_suffix(self.play_vr)
        group.add(self.vr_row)
        self.mirror_row = Adw.SwitchRow(
            title="VR view on screen",
            subtitle="The game's window shows what the headset's left eye sees. "
            "With it on, Play in VR also starts with no headset connected",
        )
        self.mirror_row.set_active(self.config.mirror)
        self.mirror_row.connect("notify::active", self.on_mirror)
        group.add(self.mirror_row)
        flat = Adw.ActionRow(title="On the screen", subtitle="The same port without VR")
        self.play_flat = Gtk.Button(label="Play flat", valign=Gtk.Align.CENTER)
        self.play_flat.connect("clicked", self.on_play, False)
        flat.add_suffix(self.play_flat)
        self.stop_button = Gtk.Button(label="Stop", valign=Gtk.Align.CENTER)
        self.stop_button.add_css_class("destructive-action")
        self.stop_button.connect("clicked", self.on_stop)
        flat.add_suffix(self.stop_button)
        group.add(flat)
        page.add(group)

        # Output
        group = Adw.PreferencesGroup(title="Output")
        self.log = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                top_margin=8, bottom_margin=8, left_margin=8, right_margin=8)
        scroll = Gtk.ScrolledWindow(min_content_height=220, child=self.log)
        scroll.add_css_class("card")
        group.add(scroll)
        page.add(group)

        self.refresh()
        GLib.timeout_add_seconds(3, self.tick)

    def build_steps(self) -> None:
        """The install rows of the chosen port (a downloaded one has one more)."""
        for row, _icon in self.step_rows.values():
            self.install_group.remove(row)
        self.step_rows = {}
        for step in core.steps(self.folder() or core.ROOT, self.chosen()):
            row = Adw.ActionRow(title=step.title, subtitle=step.detail)
            icon = Gtk.Image()
            row.add_prefix(icon)
            self.install_group.add(row)
            self.step_rows[step.id] = (row, icon)

    # What is chosen

    def chosen(self) -> core.Port:
        ids = [p.id for p in self.ports]
        return self.ports[ids.index(self.config.port)] if self.config.port in ids else self.ports[0]

    def port(self) -> core.Port:
        return self.chosen()

    def folder(self) -> Path | None:
        return core.port_folder(self.config, self.chosen())

    def tick(self) -> bool:
        if not self.busy:
            self.refresh()
        return True

    def refresh(self) -> None:
        port = self.port()
        folder = self.folder()
        port_ok, text = core.check_port(folder, port)
        self.port_state.set_subtitle(f"{text}\n{port.note}\nGraphics cards: {port.cards}")
        self.port_icon.set_from_icon_name(OK_ICON if port_ok else BAD_ICON)
        self.port_choose.set_visible(port.state == "folder")

        game_ok, text = core.check_game(self.config.game)
        self.game_row.set_subtitle(text)
        self.game_icon.set_from_icon_name(OK_ICON if game_ok else BAD_ICON)

        pending = False
        for step in core.steps(folder or core.ROOT, port):
            done = port_ok and folder is not None and core.step_done(self.config, folder, port, step)
            pending = pending or not done
            self.step_rows[step.id][1].set_from_icon_name(OK_ICON if done else TODO_ICON)

        idle = not self.busy
        self.install_button.set_sensitive(idle and port_ok and game_ok and pending)
        self.install_button.set_label("Install" if pending else "Installed")
        why = core.vr_blockers(self.config, folder, port) if port_ok and folder is not None else ["Choose a port first"]
        self.mirror_row.set_sensitive(bool(port.mirror_args))
        if why:
            self.vr_row.set_subtitle("\n".join(why))
            self.vr_icon.set_from_icon_name(BAD_ICON)
        else:
            headset, name = core.headset_runtime()
            self.vr_row.set_subtitle(f"Ready: {name}" if headset else "Ready: on screen only, no headset is connected")
            self.vr_icon.set_from_icon_name(OK_ICON)
        self.play_vr.set_sensitive(idle and not why)
        flat_ready = port_ok and game_ok and folder is not None and core.flat_ready(folder, port)
        self.play_flat.set_sensitive(idle and flat_ready)
        self.stop_button.set_sensitive(self.busy != "")

    # Choices

    def on_mirror(self, row, *_):
        self.config.mirror = row.get_active()
        self.config.save()
        self.refresh()

    def on_port(self, *_):
        self.config.port = self.ports[self.port_row.get_selected()].id
        self.config.save()
        self.build_steps()
        self.refresh()

    def on_choose(self, _button, what: str):
        dialog = Gtk.FileDialog(title="The port's folder" if what == "folder" else "The game's folder")
        dialog.select_folder(self, None, self.on_chosen, what)

    def on_chosen(self, dialog, result, what: str):
        try:
            path = dialog.select_folder_finish(result).get_path()
        except GLib.Error:
            return
        if what == "folder":
            self.config.folder = path
        else:
            self.config.game = path
            folder = self.folder()
            if core.check_game(path)[0] and folder is not None and self.writes_game(folder):
                core.write_game(folder, path)
        self.config.save()
        self.refresh()

    # Running things

    def say(self, text: str) -> None:
        buffer = self.log.get_buffer()
        buffer.insert(buffer.get_end_iter(), text)
        self.log.scroll_to_mark(buffer.create_mark(None, buffer.get_end_iter(), False), 0, False, 0, 0)

    def writes_game(self, folder: Path) -> bool:
        return self.port().game == "run.conf" and (folder / "run.sh").is_file()

    def run(self, argv, folder: Path, after, env=None) -> None:
        """Starts a command in the port's folder; its output goes to the
        window and `after(exit code)` is called when it ends."""
        self.say(f"\n$ {' '.join(argv)}\n")
        try:
            self.process = subprocess.Popen(
                list(argv), cwd=folder, env={**os.environ, **(env or {})}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True,
            )
        except OSError as error:
            self.say(f"{error}\n")
            after(127)
            return
        process = self.process

        def read():
            for line in process.stdout:
                GLib.idle_add(self.say, line)
            GLib.idle_add(after, process.wait())

        threading.Thread(target=read, daemon=True).start()

    def finish(self, message: str) -> None:
        self.busy = ""
        self.process = None
        self.config.save()
        self.toasts.add_toast(Adw.Toast(title=message))
        self.refresh()

    def on_install(self, *_):
        folder = self.folder()
        if folder is None:
            return
        if game_running():
            self.toasts.add_toast(Adw.Toast(title="The game is running: close it before installing"))
            return
        self.busy = "install"
        self.refresh()
        self.next_step(folder)

    def next_step(self, folder: Path) -> None:
        port = self.port()
        step = next((s for s in core.steps(folder, port, self.config.game)
                     if not core.step_done(self.config, folder, port, s)), None)
        if step is None:
            self.finish("Everything is installed")
            return
        row, icon = self.step_rows[step.id]
        icon.set_from_icon_name("media-playback-start-symbolic")

        def after(code: int):
            if self.busy != "install":
                return
            if code != 0:
                icon.set_from_icon_name(BAD_ICON)
                self.say(f"\n{step.title}: stopped (exit code {code}). What it said is above.\n")
                self.finish(f"{step.title} did not finish")
                return
            core.mark_done(self.config, folder, step)
            self.config.save()
            if not core.step_done(self.config, folder, port, step):
                self.say(f"\n{step.title}: ended without an error but what it makes is not there.\n")
                self.finish(f"{step.title} did not finish")
                return
            icon.set_from_icon_name(OK_ICON)
            self.next_step(folder)

        if self.writes_game(folder):
            core.write_game(folder, self.config.game)
        self.run(step.argv, core.ROOT if step.at_root else folder, after)

    def on_play(self, _button, vr: bool):
        folder = self.folder()
        if folder is None:
            return
        if game_running():
            self.toasts.add_toast(Adw.Toast(title="The game is already running"))
            return
        self.busy = "play"
        self.refresh()
        if self.writes_game(folder):
            core.write_game(folder, self.config.game)
        argv, env = core.play(folder, self.port(), self.config.game, vr, self.config.mirror)
        self.run(argv, folder, lambda code: self.finish(f"The game closed (exit code {code})"), env)

    def on_stop(self, *_):
        was = self.busy
        self.busy = ""
        if self.process is not None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)  # the command and what it started
            except OSError:
                pass
        subprocess.Popen(["sh", "-c", core.STOP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.say("\nStopped.\n")
        self.finish("Stopped" if was else "Nothing was running")


def save_picture(window: Gtk.Window, path: str) -> bool:
    """For tests (CRUSTY_PICTURE=<file.png>): saves what the window shows and closes it."""
    snapshot = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(window).snapshot(snapshot, window.get_width(), window.get_height())
    node = snapshot.to_node()
    if node is not None:
        window.get_native().get_renderer().render_texture(node, None).save_to_png(path)
    window.get_application().quit()
    return False


def main() -> int:
    app = Adw.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activate(a):
        window = a.props.active_window or Window(a)
        window.present()
        if os.environ.get("CRUSTY_PICTURE"):
            GLib.timeout_add(1500, save_picture, window, os.environ["CRUSTY_PICTURE"])

    app.connect("activate", activate)
    return app.run(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
