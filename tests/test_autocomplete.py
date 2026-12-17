"""Unit and PTY tests for DTSS, DDS, Baker, and GE-265 Tab autocomplete."""

from __future__ import annotations

import importlib.util
import io
import os
import pty
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from dtss.complete import (
    make_baker_completer,
    make_calculate_completer,
    make_dds_completer,
    make_ge265_completer,
    make_login_user_completer,
    make_new_or_old_completer,
    make_old_file_completer,
    make_simon_completer,
)
from dtss.fs import DTSSFileSystem
from dtss.music import DartmouthSynthSession
from dtss.simon import SIMON
from dtss.tty import Terminal, format_completion_columns, longest_common_prefix
from ge265.system import GE265System

DTSS_ROOT = Path(__file__).resolve().parent.parent


def _load_cli_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read_until(fd: int, needle: str, timeout: float = 5.0) -> str:
    deadline = time.monotonic() + timeout
    chunks: list[bytes] = []
    while time.monotonic() < deadline:
        r, _, _ = select.select([fd], [], [], 0.1)
        if fd in r:
            try:
                data = os.read(fd, 4096)
            except OSError:
                break
            if not data:
                break
            chunks.append(data)
            text = b"".join(chunks).decode("utf-8", errors="ignore")
            if needle in text:
                return text
    return b"".join(chunks).decode("utf-8", errors="ignore")


class TestDTSSCompleters(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.fs = DTSSFileSystem(data_dir=self.tmp.name)
        self.term = Terminal(stdin=io.StringIO(), stdout=io.StringIO(), interactive=False)
        self.simon = SIMON(fs=self.fs, term=self.term)
        self.simon.user = self.fs.users["431887"]
        self.simon.current_catalog = self.fs.user_catalogs["431887"]
        self.simon.current_catalog_path = "*431887"
        self.comp = make_simon_completer(self.simon)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_cli_flags_default_off(self) -> None:
        dtss_cli = _load_cli_module(DTSS_ROOT / "dtss.py", "dtss_cli_entry")
        ge265_cli = _load_cli_module(DTSS_ROOT / "ge265.py", "ge265_cli_entry")
        self.assertFalse(dtss_cli.build_parser().parse_args([]).autocomplete)
        self.assertTrue(dtss_cli.build_parser().parse_args(["--autocomplete"]).autocomplete)
        self.assertFalse(ge265_cli.parse_args([]).autocomplete)
        self.assertTrue(ge265_cli.parse_args(["--autocomplete"]).autocomplete)
        self.assertFalse(self.term.autocomplete)

    def test_lcp_and_columns(self) -> None:
        self.assertEqual(longest_common_prefix(["CATALOG", "CALCULATE"]), "CA")
        self.assertEqual(longest_common_prefix(["ALPHA", "BETA"]), "")
        cols = format_completion_columns(["BASIC", "ALGOL", "DXPL", "DATA"], max_width=20)
        self.assertIn("ALGOL", cols)
        self.assertIn("DATA", cols)

    def test_simon_commands_and_slash_chains(self) -> None:
        res = self.comp("CAT")
        self.assertIsNotNone(res)
        assert res is not None
        self.assertEqual(res.matches, ["CATALOG"])
        self.assertTrue(res.append_space)

        res_noarg = self.comp("BY")
        self.assertIsNotNone(res_noarg)
        assert res_noarg is not None
        self.assertEqual(res_noarg.matches, ["BYE"])
        self.assertFalse(res_noarg.append_space)

        # Slash command chain completes only the segment after '/'
        res_slash = self.comp("/OLD DXPLIB***:FFT/RU")
        self.assertIsNotNone(res_slash)
        assert res_slash is not None
        self.assertEqual(res_slash.replace_start, len("/OLD DXPLIB***:FFT/"))
        self.assertEqual(res_slash.matches, ["RUN", "RUNNH"])

    def test_treename_completion_and_subcatalogs(self) -> None:
        # Local file in *431887
        res_local = self.comp("OLD HEL")
        self.assertIsNotNone(res_local)
        assert res_local is not None
        self.assertIn("HELLO", res_local.matches)

        # Sublibrary DXPLIB***:
        res_sublib = self.comp("OLD DXPLIB***:DD")
        self.assertIsNotNone(res_sublib)
        assert res_sublib is not None
        self.assertEqual(res_sublib.replace_start, len("OLD DXPLIB***:"))
        self.assertIn("DDSPLAY", res_sublib.matches)

        # Another user's catalog *431887:
        res_user = self.comp("OLD *431887:GRP")
        self.assertIsNotNone(res_user)
        assert res_user is not None
        self.assertEqual(res_user.replace_start, len("OLD *431887:"))
        self.assertEqual(res_user.matches, ["GRPDEMO"])

        # CATALOG OF and ENTER
        res_cat = self.comp("CATALOG OF DXPL")
        self.assertIsNotNone(res_cat)
        assert res_cat is not None
        self.assertIn("DXPLIB***", res_cat.matches)

        res_enter = self.comp("ENTER *43188")
        self.assertIsNotNone(res_enter)
        assert res_enter is not None
        self.assertIn("*431887", res_enter.matches)

    def test_edit_explain_system_synth_baker_calc_and_login(self) -> None:
        res_edit = self.comp("EDIT RES")
        self.assertIsNotNone(res_edit)
        assert res_edit is not None
        self.assertEqual(res_edit.matches, ["RESEQUENCE"])

        res_edit_exp = self.comp("EDIT EXPLAIN AP")
        self.assertIsNotNone(res_edit_exp)
        assert res_edit_exp is not None
        self.assertEqual(res_edit_exp.matches, ["APPEND"])

        res_explain = self.comp("EXPLAIN EDIT AP")
        self.assertIsNotNone(res_explain)
        assert res_explain is not None
        self.assertEqual(res_explain.matches, ["APPEND"])

        res_sys = self.comp("SYSTEM SB")
        self.assertIsNotNone(res_sys)
        assert res_sys is not None
        self.assertEqual(res_sys.matches, ["SBASIC"])

        res_synth = self.comp("SYNTH SYD")
        self.assertIsNotNone(res_synth)
        assert res_synth is not None
        self.assertIn("SYDSING", res_synth.matches)

        res_join = self.comp("JOIN CAM")
        self.assertIsNotNone(res_join)
        assert res_join is not None
        self.assertEqual(res_join.matches, ["CAMELOT"])

        res_mail = self.comp("MAIL 43188")
        self.assertIsNotNone(res_mail)
        assert res_mail is not None
        self.assertIn("431887", res_mail.matches)

        # Free-form / code lines must NOT autocomplete
        self.assertIsNone(self.comp("10 PRINT"))
        self.assertIsNone(self.comp("NEW MYFILE"))
        self.assertIsNone(self.comp("RENAME MYFILE"))

        # Login / NEW OR OLD / OLD FILE NAME / CALCULATE / DDS / Baker
        login_comp = make_login_user_completer(self.fs)
        self.assertIn("431887", login_comp("43188").matches)  # type: ignore[union-attr]
        self.assertIsNone(login_comp("431887,K"))

        no_comp = make_new_or_old_completer()
        self.assertEqual(no_comp("O").matches, ["OLD"])  # type: ignore[union-attr]

        old_comp = make_old_file_completer(self.simon)
        self.assertEqual(old_comp("GR").matches, ["GRPDEMO"])  # type: ignore[union-attr]

        calc_comp = make_calculate_completer()
        self.assertEqual(calc_comp("2+SI").matches, ["SIN("])  # type: ignore[union-attr]

        studio = DartmouthSynthSession(self.term, fs=self.fs, user=self.simon.user, current_catalog=self.simon.current_catalog)
        dds_comp = make_dds_completer(studio)
        self.assertEqual(dds_comp("STUDY SYD").matches, ["SYDSING"])  # type: ignore[union-attr]
        self.assertEqual(dds_comp("TIMBRE BE").matches, ["BELL"])  # type: ignore[union-attr]

        baker_comp = make_baker_completer()
        self.assertEqual(baker_comp("FIND SUB").matches, ["SUBJECT"])  # type: ignore[union-attr]
        self.assertEqual(baker_comp("SET YEAR 198").matches, ["1980", "1981", "1982"])  # type: ignore[union-attr]

    def test_ge265_completer(self) -> None:
        sys_em = GE265System()
        ge_comp = make_ge265_completer(sys_em)

        sys_em.last_prompt_text = "USER NUMBER--"
        self.assertEqual(ge_comp("123").matches, ["123456"])  # type: ignore[union-attr]

        sys_em.last_prompt_text = "SYSTEM--"
        self.assertEqual(ge_comp("BA").matches, ["BASIC"])  # type: ignore[union-attr]

        sys_em.last_prompt_text = "NEW OR OLD--"
        self.assertEqual(ge_comp("O").matches, ["OLD"])  # type: ignore[union-attr]

        sys_em.last_prompt_text = "OLD PROBLEM NAME--"
        self.assertEqual(ge_comp("PIE").matches, ["PIE   ***"])  # type: ignore[union-attr]

        sys_em.last_prompt_text = "NEW PROBLEM NAME--"
        self.assertIsNone(ge_comp("MYPROG"))

        sys_em.last_prompt_text = "? "
        self.assertIsNone(ge_comp("10"))

        sys_em.last_prompt_text = "READY."
        self.assertIsNone(ge_comp("10 PRINT"))
        self.assertEqual(ge_comp("CAT").matches, ["CATALOG"])  # type: ignore[union-attr]
        self.assertEqual(ge_comp("OLD LUN").matches, ["LUNAR ***"])  # type: ignore[union-attr]


class TestDTSSPTYAutocomplete(unittest.TestCase):
    def test_dtss_pty_tab_and_live_signals(self) -> None:
        with tempfile.TemporaryDirectory() as data_dir:
            master_fd, slave_fd = pty.openpty()
            env = os.environ.copy()
            env["TERM"] = "dumb"
            env["PYTHONUNBUFFERED"] = "1"
            env["PYTHONPATH"] = str(DTSS_ROOT)

            proc = subprocess.Popen(
                [sys.executable, "-u", str(DTSS_ROOT / "dtss.py"), "--data-dir", data_dir, "--demo"],
                stdin=slave_fd,
                stdout=slave_fd,
                stderr=slave_fd,
                cwd=str(DTSS_ROOT),
                env=env,
                start_new_session=True,
                close_fds=True,
            )
            os.close(slave_fd)

            try:
                boot_out = _read_until(master_fd, "READY", timeout=6.0)
                self.assertIn("READY", boot_out)

                # Off by default: Tab should not complete "CAT"
                os.write(master_fd, b"CAT\t")
                time.sleep(0.2)
                os.write(master_fd, b"\x15")  # Ctrl-U clear

                # Enable live via SIGUSR1
                os.kill(proc.pid, signal.SIGUSR1)
                time.sleep(0.1)

                # 1st Tab on "CA" -> LCP "CA" + bell, 2nd Tab -> lists CALCULATE / CATALOG & redraws
                os.write(master_fd, b"CA\t\t")
                list_out = _read_until(master_fd, "CATALOG", timeout=3.0)
                self.assertIn("CALCULATE", list_out)
                self.assertIn("CATALOG", list_out)

                # Unique completion: append "T\t" -> completes "CATALOG "
                os.write(master_fd, b"T\t")
                comp_out = _read_until(master_fd, "ALOG", timeout=3.0)
                self.assertIn("ALOG", comp_out)

                # Disable live via SIGUSR2
                os.kill(proc.pid, signal.SIGUSR2)
                time.sleep(0.1)
                os.write(master_fd, b"\x15BYE\r")
                bye_out = _read_until(master_fd, "OFF", timeout=4.0)
                self.assertIn("OFF", bye_out)
            finally:
                try:
                    os.close(master_fd)
                except OSError:
                    pass
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=3.0)


if __name__ == "__main__":
    unittest.main()
