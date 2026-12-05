"""Automated test suite for the bare-metal 1965 GE-265 DTSS hardware emulator."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile
import unittest

from ge265.asm235 import GE235Assembler
from ge265.asm_d30 import Datanet30Assembler
from ge265.bcd import decode_bcd_words, pack_source_sectors
from ge265.cpu235 import GE235CPU
from ge265.exec235 import load_tru_image
from ge265.system import GE265System, SRC1965_DIR


def _run_standalone_basic(src: str, max_steps: int = 500_000) -> str:
    img = load_tru_image(os.path.join(SRC1965_DIR, "tru", "BASICCOMPILER.TRU"))
    cpu = GE235CPU()
    cpu.load_image(img)
    words = pack_source_sectors(src)
    for i, w in enumerate(words):
        cpu.mem[0o06000 + i] = w
    n_sec = len(words) // 64
    cpu.mem[0o04002] = n_sec
    cpu.mem[0o04003] = n_sec
    cpu.mem[0o00203] = 0o20000
    cpu.P = 0o20001
    out = []
    for _ in range(max_steps):
        if cpu.P in (0o20000, 0o17777):
            if cpu.A == 0:
                out.append(decode_bcd_words(cpu.mem[0o04100:0o06000]))
                return "".join(out)
            if cpu.A == 1:
                exon = cpu.mem[0o04001] & 0o37777
                end = 0o04100 + (exon if 0 < exon < 0o1700 else 0o1700)
                out.append(decode_bcd_words(cpu.mem[0o04100:end]))
                cpu.mem[0o04001] = 0
                cpu.mem[0o04100] = 0o777755
                cpu.P = (cpu.mem[4 * cpu.G + 1] + 1) & 0o37777
                continue
        cpu.step()
    raise AssertionError(f"BASIC program did not finish within {max_steps} steps")


def _run_standalone_algol(src: str, max_steps: int = 500_000) -> str:
    tru_dir = os.path.join(SRC1965_DIR, "tru")
    img_comp = load_tru_image(os.path.join(tru_dir, "ALGOLCOMPILER.TRU"))
    img_con = load_tru_image(os.path.join(tru_dir, "ALGOLCONSTANTS.TRU"))
    img_rt = load_tru_image(os.path.join(tru_dir, "ALGOLRUNTIME.TRU"))

    cpu = GE235CPU()
    cpu.load_image(img_comp)
    words = pack_source_sectors(src)
    for i, w in enumerate(words):
        cpu.mem[0o06000 + i] = w
    n_sec = len(words) // 64
    cpu.mem[0o04002] = n_sec
    cpu.mem[0o04003] = n_sec
    cpu.mem[0o00203] = 0o20000
    cpu.P = 0o20001
    for _ in range(max_steps):
        if cpu.P in (0o20000, 0o17777):
            if cpu.A == 0:
                return decode_bcd_words(cpu.mem[0o04100:0o06000])
            if cpu.A == 3:
                x1 = cpu.get_x(1)
                ov_raw = cpu.mem[(x1 + 2) & 0o37777]
                ov_num = ov_raw & 0o777777
                if ov_num == 1:
                    cpu.load_image(img_con)
                elif ov_num == 2:
                    cpu.load_image(img_rt)
                else:
                    raise AssertionError(f"Unexpected ALGOL overlay {ov_raw:07o}")
                cpu.P = 0o20001 if (ov_raw & 0o2000000) else ((x1 + 5) & 0o37777)
                continue
        cpu.step()
    raise AssertionError(f"ALGOL program did not finish within {max_steps} steps")


class TestAssemblers(unittest.TestCase):
    def test_d30_exec_assembles_cleanly(self) -> None:
        with open(os.path.join(SRC1965_DIR, "D30Exec.txt"), encoding="latin-1") as f:
            res = Datanet30Assembler().assemble(f.read(), "D30Exec.txt")
        self.assertEqual(res.errors, [])
        self.assertGreater(len(res.memory), 5000)
        self.assertEqual(res.symbols["INTER"], 0o10000)
        self.assertEqual(res.symbols["OTABLE"], 0o07000)
        self.assertEqual(res.symbols["ITABLE"], 0o07100)
        self.assertEqual(res.entry, res.symbols["LOAD"])
        # TTABLE must be even-aligned so STEX1 stepping by +2 hits STERM (13770)
        self.assertEqual(res.symbols["TTABLE"] % 2, 0)

    def test_ge235_compilers_assemble_zero_errors(self) -> None:
        for group in (
            ["BA-1", "BA-2", "BA-3"],
            ["AC-1", "AC-2", "AC-3", "AC-4"],
            ["AR-1", "AR-2"],
        ):
            srcs = [
                (name, Path(os.path.join(SRC1965_DIR, name)).read_text(encoding="latin-1"))
                for name in group
            ]
            res = GE235Assembler().assemble(srcs)
            self.assertEqual(res.errors, [], f"Errors assembling {group}: {res.errors}")
            self.assertGreater(len(res.memory), 3000)


class TestGE235CPUAndAAU(unittest.TestCase):
    def test_1965_basic_transcendentals(self) -> None:
        src = (
            "10 PRINT SQR(2), EXP(1), LOG(2)\n"
            "20 PRINT SIN(3.14159265/6), COS(0), ATN(1)*4\n"
            "30 END\n"
        )
        out = _run_standalone_basic(src)
        self.assertIn("1.41421", out)
        self.assertIn("2.71828", out)
        self.assertIn(".693147", out)
        self.assertIn(".5", out)
        self.assertIn("3.14159", out)

    def test_1965_basic_lib_pie_and_quad(self) -> None:
        with open(os.path.join(SRC1965_DIR, "lib", "PIE"), encoding="latin-1") as f:
            pie_out = _run_standalone_basic(f.read())
        self.assertIn("3.14159", pie_out)

        with open(os.path.join(SRC1965_DIR, "lib", "QUAD"), encoding="latin-1") as f:
            quad_out = _run_standalone_basic(f.read())
        self.assertIn("QUADRATIC EQUATION", quad_out)
        self.assertIn("TWO REAL ROOTS", quad_out)
        self.assertIn("COMPLEX ROOTS", quad_out)
        self.assertIn("SQUARE ROOT OF NEGATIVE NUMBER IN  40", quad_out)
        self.assertIn("OUT OF DATA IN  10", quad_out)

    def test_1965_algol_compiler_and_runtime(self) -> None:
        src = (
            "100 BEGIN\n"
            "110 INTEGER I;\n"
            "120 FOR I := 1 STEP 1 UNTIL 4 DO PRINT(I, SQRT(I), EXP(I))\n"
            "130 END\n"
        )
        out = _run_standalone_algol(src)
        self.assertIn("1.41421", out)
        self.assertIn("2.71828", out)
        self.assertIn("54.5981", out)

    def test_1965_era_library_math_science_and_algol(self) -> None:
        lib = os.path.join(SRC1965_DIR, "lib")
        # Verify classic 1965 BASIC numerical & science library programs
        basic_checks = {
            "PRIMES": "TOTAL PRIMES FOUND: 46",
            "GAUSS": "2.",
            "SIMPSN": "3.14159",
            "NEWTON": ".739085",
            "MARKOV": ".4",
            "ORBIT": "GEOSYNCHRONOUS",
            "COMPOU": "RULE OF 72",
            "STATS": "CORRELATION COEFFICIENT",
            "SINPLT": "*",
            "MONTE": "ESTIMATED PI",
        }
        for name, expected in basic_checks.items():
            src = Path(os.path.join(lib, name)).read_text(encoding="latin-1")
            out = _run_standalone_basic(src)
            self.assertIn(expected, out, f"{name} output mismatch:\n{out}")

        # Verify 1965 ALGOL library programs (including MPY-dependent float literals!)
        algol_checks = {
            "ALGRK4": ".980067",
            "ALGINT": "2.00001",
            "ALGHAN": "TOTAL MOVES =   15",
            "ALGMAT": "DET(A) =        1",
            "ALGPRI": "GOLDBACH",
        }
        for name, expected in algol_checks.items():
            src = Path(os.path.join(lib, name)).read_text(encoding="latin-1")
            out = _run_standalone_algol(src)
            self.assertIn(expected, out, f"{name} output mismatch:\n{out}")

    def test_1965_era_interactive_games_compile_and_prompt(self) -> None:
        lib = os.path.join(SRC1965_DIR, "lib")
        img = load_tru_image(os.path.join(SRC1965_DIR, "tru", "BASICCOMPILER.TRU"))
        for name in ("NIM", "CRAPS", "BLKJCK", "TICTAC", "LUNAR", "SLOTS", "BATTLE", "CALEND"):
            src = Path(os.path.join(lib, name)).read_text(encoding="latin-1")
            cpu = GE235CPU()
            cpu.load_image(img)
            words = pack_source_sectors(src)
            for i, w in enumerate(words):
                cpu.mem[0o06000 + i] = w
            n_sec = len(words) // 64
            cpu.mem[0o04002] = cpu.mem[0o04003] = n_sec
            cpu.mem[0o00203] = 0o20000
            cpu.P = 0o20001
            hit_input = False
            for _ in range(300_000):
                if cpu.P in (0o20000, 0o17777):
                    if cpu.A == 2:
                        hit_input = True
                        break
                    if cpu.A == 0:
                        out = decode_bcd_words(cpu.mem[0o04100:0o06000])
                        self.fail(f"{name} exited before INPUT:\n{out}")
                cpu.step()
            self.assertTrue(hit_input, f"{name} did not reach SYSEX A=2 INPUT")


class TestDualProcessorGE265(unittest.TestCase):
    def test_full_basic_algol_input_catalog_and_library(self) -> None:
        sys_em = GE265System(date_str="10/15/65")
        sys_em.boot(dial_in=True)

        # Sign on via real D30Exec HELLO sequence
        self.assertIn("USER NUMBER--", sys_em.send_line("HELLO"))
        self.assertIn("SYSTEM--", sys_em.send_line("123456"))
        self.assertIn("NEW OR OLD--", sys_em.send_line("BASIC"))
        self.assertIn("NEW PROBLEM NAME--", sys_em.send_line("NEW"))
        self.assertIn("READY.", sys_em.send_line("SQTEST"))

        # Enter an interactive BASIC program, edit a line, LIST, SAVE, CATALOG
        sys_em.send_line('10 PRINT "NUM"')
        sys_em.send_line("20 INPUT X")
        sys_em.send_line("30 PRINT X * X + 1")
        sys_em.send_line("30 PRINT X * X")  # Overwrite line 30 via EDIT!
        sys_em.send_line("40 END")

        listed = sys_em.send_line("LIST")
        self.assertIn("SQTEST", listed)
        self.assertIn("30 PRINT X * X", listed)
        self.assertNotIn("+ 1", listed)

        self.assertIn("READY.", sys_em.send_line("SAVE"))
        cat = sys_em.send_line("CATALOG")
        self.assertIn("SQTEST", cat)

        # Run with interactive INPUT (? prompt -> 9 -> 81)
        run_prompt = sys_em.send_line("RUN")
        self.assertIn("NUM", run_prompt)
        self.assertIn("?", run_prompt)
        run_res = sys_em.send_line("9")
        self.assertIn("81", run_res)
        self.assertIn("TIME", run_res)

        # Load and run 1965 library program PIE***
        self.assertIn("OLD PROBLEM NAME--", sys_em.send_line("OLD"))
        self.assertIn("READY.", sys_em.send_line("PIE   ***"))
        pie_run = sys_em.send_line("RUN")
        self.assertIn("3.14159", pie_run)

        # Switch to 1965 ALGOL and run a program
        self.assertIn("ENTER SYSTEM NAME--", sys_em.send_line("SYSTEM"))
        self.assertIn("READY.", sys_em.send_line("ALGOL"))
        self.assertIn("NEW PROBLEM NAME--", sys_em.send_line("NEW"))
        self.assertIn("READY.", sys_em.send_line("ALGDM"))
        sys_em.send_line("100 BEGIN")
        sys_em.send_line("110 INTEGER N;")
        sys_em.send_line("120 FOR N := 1 STEP 1 UNTIL 3 DO PRINT(N, N*N*N)")
        sys_em.send_line("130 END")
        alg_out = sys_em.send_line("RUN")
        self.assertIn("27", alg_out)

        # Reload saved SQTEST and UNSAVE it
        self.assertIn("OLD PROBLEM NAME--", sys_em.send_line("OLD"))
        self.assertIn("READY.", sys_em.send_line("SQTEST"))
        self.assertIn("READY.", sys_em.send_line("UNSAVE"))
        self.assertNotIn("SQTEST", sys_em.send_line("CATALOG"))

        # Log off cleanly
        bye = sys_em.send_line("BYE")
        self.assertIn("*** OFF AT", bye)
        self.assertTrue(sys_em.is_disconnected())

    def test_dsu_disk_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            disk_file = os.path.join(tmpdir, "dsu204.json")

            # Session 1: SAVE a program and persist disk
            s1 = GE265System(disk_path=disk_file, date_str="10/15/65")
            s1.boot(dial_in=True)
            s1.send_line("HELLO")
            s1.send_line("222222")
            s1.send_line("BASIC")
            s1.send_line("NEW")
            s1.send_line("KEEP")
            s1.send_line("10 PRINT 42")
            s1.send_line("20 END")
            self.assertIn("READY.", s1.send_line("SAVE"))
            s1.save_disk()

            # Session 2: Cold-boot from persisted disk and OLD/RUN KEEP
            s2 = GE265System(disk_path=disk_file, date_str="10/15/65")
            s2.boot(dial_in=True)
            s2.send_line("HELLO")
            s2.send_line("222222")
            s2.send_line("BASIC")
            s2.send_line("OLD")
            self.assertIn("READY.", s2.send_line("KEEP"))
            out = s2.send_line("RUN")
            self.assertIn("42", out)


if __name__ == "__main__":
    unittest.main()
