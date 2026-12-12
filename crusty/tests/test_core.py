import json
import tempfile
import unittest
from pathlib import Path

from crusty_vr import core


def port(state, id="x"):
    real = core.load_ports()[0]
    return core.Port(id, "X", "any", state, "", binary=real.binary, game=real.game, vr_marker=real.vr_marker,
                     steps=real.steps, play_vr=real.play_vr, play_flat=real.play_flat, needs_fsr=real.needs_fsr)


BINARY = core.load_ports()[0].binary


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def checkout(self, vr=False):
        folder = self.tmp / "port"
        folder.mkdir()
        (folder / "run.sh").write_text("VICTORY_VR=1\n" if vr else "echo\n")
        (folder / "setup.sh").write_text("")
        return folder

    def test_config_round_trip_and_bad_file(self):
        path = self.tmp / "c" / "config.json"
        config = core.Config(port="folder", folder="/a", game="/g", done={"/a": ["warm"]}, stale={"/a": ["vr"]}, mirror=True)
        config.save(path)
        self.assertEqual(core.Config.load(path), config)
        path.write_text("not json")
        self.assertEqual(core.Config.load(path), core.Config())
        path.write_text(json.dumps({"port": "folder", "unknown": 1}))
        self.assertEqual(core.Config.load(path).port, "folder")

    def test_ports_file(self):
        ports = core.load_ports()
        self.assertEqual(len({p.id for p in ports}), len(ports))
        self.assertTrue(all(p.state in ("works", "untested", "windows", "folder", "not-yet") for p in ports))
        for p in ports:
            if p.state in ("works", "untested", "windows"):
                self.assertTrue(p.url and len(p.commit) == 40)
                self.assertTrue((core.ROOT / "vr" / "patches" / f"{p.id}.patch").is_file())
        self.assertEqual(core.Config().port, "")

    def test_port_folder(self):
        config = core.Config(folder="/a")
        self.assertEqual(core.port_folder(config, port("folder")), Path("/a"))
        self.assertIsNone(core.port_folder(core.Config(), port("folder")))
        self.assertEqual(core.port_folder(config, port("works", "p")), core.ROOT / "ports" / "p")

    def test_check_port(self):
        self.assertFalse(core.check_port(self.tmp, port("not-yet"))[0])
        self.assertFalse(core.check_port(self.tmp, port("windows"))[0])
        self.assertFalse(core.check_port(None, port("folder"))[0])
        self.assertFalse(core.check_port(self.tmp, port("folder"))[0])
        ok, text = core.check_port(self.tmp / "absent", port("works"))
        self.assertTrue(ok)
        self.assertIn("Downloaded", text)
        folder = self.checkout(vr=True)
        ok, text = core.check_port(folder, port("folder"))
        self.assertTrue(ok)
        self.assertIn("VR is in it", text)

    def test_check_game(self):
        self.assertFalse(core.check_game("")[0])
        self.assertFalse(core.check_game(str(self.tmp))[0])
        (self.tmp / core.GAME_EXE).write_text("")
        self.assertTrue(core.check_game(str(self.tmp))[0])

    def test_write_game_keeps_other_lines(self):
        folder = self.checkout()
        (folder / "run.conf.example").write_text("# top\nGAME=/path/to/your/dump\nVICTORY_FSR=performance\n")
        core.write_game(folder, "/my games/gta 6")
        text = (folder / "run.conf").read_text()
        self.assertIn("GAME='/my games/gta 6'\n", text)
        self.assertIn("VICTORY_FSR=performance", text)
        self.assertEqual(text.count("GAME="), 1)
        core.write_game(folder, "/other")
        self.assertIn("GAME=/other\n", (folder / "run.conf").read_text())
        self.assertEqual(core.read_setting(folder, "VICTORY_FSR"), "performance")
        self.assertEqual(core.read_setting(folder, "GAME"), "/other")

    def test_write_game_without_example(self):
        folder = self.checkout()
        core.write_game(folder, "/g")
        self.assertEqual((folder / "run.conf").read_text(), "GAME=/g\n")

    def test_steps_done_by_disk_and_by_note(self):
        folder = self.checkout()
        config = core.Config()
        p = port("folder")
        by_id = {s.id: s for s in core.steps(folder, p)}
        self.assertNotIn("download", by_id)
        self.assertFalse(core.step_done(config, folder, p, by_id["vr"]))
        self.assertFalse(core.step_done(config, folder, p, by_id["setup"]))
        (folder / BINARY).parent.mkdir(parents=True)
        (folder / BINARY).write_text("")
        self.assertTrue(core.step_done(config, folder, p, by_id["setup"]))
        self.assertFalse(core.step_done(config, folder, p, by_id["warm"]))
        core.mark_done(config, folder, by_id["warm"])
        core.mark_done(config, folder, by_id["warm"])
        self.assertEqual(config.done[str(folder)], ["warm"])
        # What the port's list says a step makes decides, not the note.
        self.assertFalse(core.step_done(config, folder, p, by_id["warm"]))
        (folder / "local/cache/pipelines/a").mkdir(parents=True)
        self.assertTrue(core.step_done(config, folder, p, by_id["warm"]))
        noted = core.Step("other", "Other", "", ("true",))
        self.assertFalse(core.step_done(config, folder, p, noted))
        core.mark_done(config, folder, noted)
        self.assertTrue(core.step_done(config, folder, p, noted))
        self.assertFalse(core.step_done(config, folder, p, by_id["shaders"]))
        (folder / "local/cache/shaders/key").mkdir(parents=True)
        self.assertTrue(core.step_done(config, folder, p, by_id["shaders"]))

    def test_a_build_from_before_the_vr_change_is_made_again(self):
        folder = self.checkout()
        config = core.Config()
        p = port("folder")
        by_id = {s.id: s for s in core.steps(folder, p)}
        (folder / BINARY).parent.mkdir(parents=True)
        (folder / BINARY).write_text("")
        core.mark_done(config, folder, by_id["vr"])
        self.assertFalse(core.step_done(config, folder, p, by_id["setup"]))
        core.mark_done(config, folder, by_id["setup"])
        self.assertTrue(core.step_done(config, folder, p, by_id["setup"]))

    def test_downloaded_port_steps(self):
        p = port("works", "victory-xmem")
        folder = self.tmp / "none"
        ids = [s.id for s in core.steps(folder, p)]
        self.assertEqual(ids[:2], ["download", "vr"])
        self.assertFalse(core.step_done(core.Config(), folder, p, core.steps(folder, p)[0]))
        self.assertFalse(core.vr_current(folder, p))

    def test_blockers_name_what_is_missing(self):
        folder = self.checkout()
        why = core.vr_blockers(core.Config(), folder, port("folder"))
        self.assertTrue(any("Not installed" in w for w in why))
        self.assertTrue(any("game" in w for w in why))

    def test_play_fills_the_ports_command(self):
        p = core.Port("x", "X", "any", "works", "", binary="b.exe",
                      play_vr={"argv": ["linux/run.sh", "{game}"], "env": {"X_VR": "1", "X_DIR": "{port}/d"}},
                      play_flat={"argv": ["linux/run.sh", "{game}"], "env": {}})
        argv, env = core.play(Path("/p"), p, "/g", True)
        self.assertEqual(argv, ("linux/run.sh", "/g"))
        self.assertEqual(env, {"X_VR": "1", "X_DIR": "/p/d"})
        self.assertEqual(core.play(Path("/p"), p, "/g", False)[1], {})
        real = core.load_ports()[0]
        self.assertEqual(core.play(Path("/p"), real, "/g", True)[0][-2:], ("VICTORY_VR=1", "VICTORY_VR_MIRROR=0"))
        self.assertEqual(core.play(Path("/p"), real, "/g", True, True)[0][-1], "VICTORY_VR_MIRROR=1")
        self.assertEqual(core.play(Path("/p"), real, "/g", False, True)[0][-1], "VICTORY_VR=0")

    def test_the_view_on_screen_needs_no_headset(self):
        import os
        os.environ["XDG_CONFIG_HOME"] = str(self.tmp / "nothing")
        real = core.load_ports()[0]
        folder = self.checkout()
        off = core.vr_blockers(core.Config(), folder, real)
        on = core.vr_blockers(core.Config(mirror=True), folder, real)
        self.assertTrue(any("OpenXR runtime" in w for w in off))
        self.assertFalse(any("OpenXR runtime" in w for w in on))
        larp = next(p for p in core.load_ports() if p.id == "larp")
        self.assertTrue(any("OpenXR runtime" in w for w in core.vr_blockers(core.Config(mirror=True), folder, larp)))

    def test_a_port_without_commands_cannot_play(self):
        p = core.Port("x", "X", "any", "works", "")
        self.assertFalse(core.flat_ready(self.tmp, p))
        self.assertTrue(any("no way to start" in w for w in core.vr_blockers(core.Config(), self.tmp, p)))


if __name__ == "__main__":
    unittest.main()
