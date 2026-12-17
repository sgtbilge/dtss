"""Comprehensive test suite for the DTSS 1979/1980 Emulator."""

from __future__ import annotations

import io
import tempfile
import unittest

from dtss.algol import AlgolError, AlgolInterpreter
from dtss.basic import BasicError, BasicInterpreter
from dtss.fs import DTSSFileSystem
from dtss.simon import SIMON
from dtss.tty import Terminal


def run_dtss_script(
    lines: list[str],
    *,
    data_dir: str,
    auto_user: str | None = "123456",
    auto_pass: str | None = "STU",
    model33: bool = False,
) -> str:
    stdin = io.StringIO("\n".join(lines) + "\n")
    stdout = io.StringIO()
    fs = DTSSFileSystem(data_dir=data_dir)
    term = Terminal(stdin=stdin, stdout=stdout, model33=model33, interactive=False)
    simon = SIMON(fs=fs, term=term)
    simon.run_session(auto_user=auto_user, auto_pass=auto_pass)
    return stdout.getvalue()


class TestDTSSLoginAndSimon(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_interactive_login_and_hello_switch(self) -> None:
        out = run_dtss_script(
            [
                "431887,KEM",
                "NEW TRYOUT",
                '10 PRINT "HI FROM KEMENY"',
                "20 END",
                "RUNNH",
                "HELLO",
                "123456",
                "STU",
                "OLD *431887:HELLO",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
            auto_user=None,
            auto_pass=None,
        )
        self.assertIn("DARTMOUTH TIME-SHARING", out)
        self.assertIn("HI FROM KEMENY", out)
        self.assertIn("HELLO FROM USER 431887 (JOHN KEMENY)!", out)
        self.assertIn("OFF AT", out)

    def test_command_sequences_and_error_numbering(self) -> None:
        out = run_dtss_script(
            [
                "/NEW PROG1/10 PRINT 6*7/20 END/RUNNH",
                "SAVE",
                "/OLD PROG1/SAVE/OLD NONEXIST",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("42", out)
        self.assertIn("4) READY", out)
        self.assertIn('2) SAVE DENIED--DUPLICATE FILENAME "PROG1"', out)

    def test_alter_file_and_ignore(self) -> None:
        out = run_dtss_script(
            [
                "NEW ALT",
                "10 PRINT 1",
                "20 PRINT 2",
                "LISTNH",
                "30 PRINT 3",
                "LISTNH ALTERS",
                "IGNORE",
                "LISTNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("30 PRINT 3", out)
        # After IGNORE, 30 should not appear in final listing
        after_ignore = out.split("30 PRINT 3", 1)[1]
        self.assertNotIn("30 PRINT 3", after_ignore)

    def test_explain_and_cat_easter_egg(self) -> None:
        out = run_dtss_script(
            [
                "EXP CAT",
                "EXP LISTPRM",
                "EXP CAT CUR",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("(@) (@)", out)
        self.assertIn("EXPLAIN CATALOG COMMAND", out)
        self.assertIn('"LISTPERM"', out)
        self.assertIn(".RESULT.", out)

    def test_permissions_public_group_password_and_compile(self) -> None:
        # Student 123456 (group 12345): can access PUBLIC HELLO, NOT GROUP GRPDEMO,
        # can access SECRET only with password KIEWIT!
        out_stu = run_dtss_script(
            [
                "OLD *431887:HELLO",
                "OLD *431887:GRPDEMO",
                "OLD *431887:SECRET",
                "OLD *431887:SECRET,KIEWIT",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
            auto_user="123456",
            auto_pass="STU",
        )
        self.assertIn('"GRPDEMO" IS NOT AVAILABLE', out_stu)
        self.assertIn('"SECRET" IS NOT AVAILABLE', out_stu)
        self.assertIn("YOU SUPPLIED THE FILE PASSWORD 'KIEWIT'!", out_stu)

        # Thomas Kurtz 431882 (group 43188): CAN access GROUP GRPDEMO!
        out_kur = run_dtss_script(
            [
                "OLD *431887:GRPDEMO",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
            auto_user="431882",
            auto_pass="KUR",
        )
        self.assertIn("ONLY ACCESSIBLE TO GROUP 43188", out_kur)

    def test_compile_prevents_list_and_runs(self) -> None:
        out = run_dtss_script(
            [
                "NEW COMP",
                "10 PRINT 123 + 456",
                "20 END",
                "COMPILE",
                "LIST",
                "RUNNH",
                "SAVE COMPDEMO",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("COMPILATION SUCCESSFUL", out)
        self.assertIn('"OBJECT" MAY NOT BE LISTED', out)
        self.assertIn("579", out)

    def test_catalog_options_and_subcatalogs(self) -> None:
        out = run_dtss_script(
            [
                "NEW ALPHA",
                "10 PRINT 1",
                "SAVE",
                "CREATE SUB1",
                "ENTER SUB1",
                "NEW BETA",
                "10 PRINT 2",
                "SAVE;P",
                "CATALOG ALL SYSTEM",
                "ENTER *MYCAT",
                "CATALOG OF GAMES***",
                "CATALOG CURRENT",
                "TTY",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("BETA", out)
        self.assertIn("RWALP,RWALP", out)
        self.assertIn("BATNUM", out)
        self.assertIn("FILE .RESULT.", out)

    def test_edit_commands(self) -> None:
        out = run_dtss_script(
            [
                "NEW EDTEST",
                "10 PRINT \"FOO\"",
                "20 GOTO 10",
                "30 END",
                "EDIT STRING /FOO/BAR/",
                "EDIT RESEQUENCE 100,10",
                "LISTNH",
                "EDIT LIST",
                "EDIT LOCATE BAR",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn('100 PRINT "BAR"', out)
        self.assertIn("110 GOTO 100", out)
        # EDIT LIST prints descending: 120 before 100
        self.assertLess(out.find("120 END\n110 GOTO 100"), out.find('100 PRINT "BAR"\nREADY\nBYE') + 10000)

    def test_perform_script_with_args_and_input(self) -> None:
        out = run_dtss_script(
            [
                "NEW ADDER",
                "10 INPUT A, B",
                "20 PRINT A + B",
                "30 END",
                "SAVE",
                "NEW RUNADD",
                "BUILD",
                "$REMARK TEST PERFORM FILE",
                "$PRINT RUNNING $1",
                "OLD $1",
                "RUNNH",
                "? 19, 23",
                "",
                "",
                "SAVE",
                "PERFORM RUNADD; ADDER",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("RUNNING ADDER", out)
        self.assertIn(" 42 ", out)
        self.assertIn("PERFORM TOTAL TIME:", out)

    def test_mail_calculate_back_brief_and_model33(self) -> None:
        out = run_dtss_script(
            [
                "CALCULATE (2 + 3) * 7",
                "MAIL 431887",
                "Hello Dr. Kemeny!",
                ".",
                "BACK",
                "STATUS",
                "BRIEF",
                "TIME",
                "NBRIEF",
                "BYE",
            ],
            data_dir=self.data_dir,
            model33=True,
        )
        self.assertIn(" 35", out)
        self.assertIn("MAIL SENT TO 431887", out)
        self.assertIn("***JOB ACCEPTED", out)
        self.assertIn("BAK101", out)
        # Model 33 forces uppercase
        self.assertEqual(out, out.upper())

        # Verify 431887 receives the mail
        out2 = run_dtss_script(
            ["MAIL", "BYE"],
            data_dir=self.data_dir,
            auto_user="431887",
            auto_pass="KEM",
        )
        self.assertIn("YOU HAVE 1 MAIL MESSAGE", out2)
        # Model 33 Teletype forces uppercase keyboard input!
        self.assertIn("HELLO DR. KEMENY!", out2)


class TestDartmouthBasicAndLibrary(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_mat_operations_and_library_matdemo(self) -> None:
        out = run_dtss_script(
            [
                "OLD MATDEMO***",
                "RUNNH",
                "OLD MATHLIB***:SOLVE",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("DETERMINANT DET = -1", out)
        self.assertIn("X =  1   Y = -2   Z = -2", out)

    def test_datesubs_library_and_sbasic(self) -> None:
        out = run_dtss_script(
            [
                "NEW DTEST",
                '10 LIBRARY "BASICLIB***:DATESUBS"',
                '20 LET D$ = "02/24/77"',
                '30 CALL "DATCON": D$, F$',
                '40 CALL "DATEXP": F$, M$',
                '50 CALL "DATEFORM": M$, E$',
                '60 CALL "WEEKDAY": M$, W$',
                '70 PRINT F$; " -> "; W$; ", "; E$',
                "80 END",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("770224 -> Thursday, 24 FEB 77", out)

    def test_sbasic_do_while_if_then_else_and_file_io(self) -> None:
        out = run_dtss_script(
            [
                "SYSTEM SBASIC",
                "NEW FTEST",
                '10 FILE #1: "*"',
                '20 PRINT #1: "ALPHA"',
                '30 PRINT #1: "BETA"',
                "40 RESET #1",
                "50 LET C = 0",
                "60 DO WHILE MORE #1",
                "70 LINPUT #1: L$",
                "80 IF L$ = \"ALPHA\"",
                "90 THEN",
                '100 PRINT "FOUND ALPHA"',
                "110 ELSE",
                '120 PRINT "OTHER: "; L$',
                "130 CONTINUE",
                "140 LET C = C + 1",
                "150 LOOP",
                '160 PRINT "COUNT="; C',
                "170 END",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("FOUND ALPHA", out)
        self.assertIn("OTHER: BETA", out)
        self.assertIn("COUNT= 2", out)

    def test_change_def_fn_and_print_using(self) -> None:
        out = run_dtss_script(
            [
                "NEW ADV",
                "10 DEF FNSQ(X) = X * X",
                "20 DEF FNFACT(N)",
                "30 LET R = 1",
                "40 FOR I = 2 TO N",
                "50 LET R = R * I",
                "60 NEXT I",
                "70 LET FNFACT = R",
                "80 FNEND",
                '90 LET A$ = "DTSS"',
                "100 CHANGE A$ TO V",
                "110 LET V(1) = V(1) + 1",
                "120 CHANGE V TO B$",
                '130 PRINT B$; " "; FNSQ(7); " "; FNFACT(5)',
                '140 PRINT USING "VALUE=###.##", 12.345',
                "150 END",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("ETSS  49   120", out)
        self.assertIn("VALUE= 12.35", out)

    def test_libindex_sbindent_and_games(self) -> None:
        out = run_dtss_script(
            [
                "OLD LIBINDEX***",
                "LIST",
                "RUNNH",
                "DATE",
                "STOP",
                "OLD SCODELIB***:DATESUBS",
                "LISTNH 100-140",
                "OLD LIFE***",
                "RUNNH",
                "1",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        # LIBINDEX*** is compiled so LIST fails; SCODELIB***:DATESUBS is listable!
        self.assertIn('"LIBINDEX" MAY NOT BE LISTED', out)
        self.assertIn("BASICLIB***:DATESUBS", out)
        self.assertIn("100 'NAME: BASICLIB***:DATESUBS", out)
        self.assertIn("GENERATION  1", out)

    def test_sbindent_indents_saved_program(self) -> None:
        out = run_dtss_script(
            [
                "NEW MYLOOP",
                "10 FOR I = 1 TO 3",
                "20 PRINT I",
                "30 NEXT I",
                "40 END",
                "SAVE",
                "/OLD SBINDENT***/RUNNH",
                "MYLOOP, INDENTED",
                "OLD INDENTED",
                "LISTNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("10 FOR I = 1 TO 3", out)
        self.assertIn("20    PRINT I", out)
        self.assertIn("30 NEXT I", out)


class TestDartmouthAlgol(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_algol_library_programs(self) -> None:
        out = run_dtss_script(
            [
                "OLD ALGOLIB***:PRIMES",
                "RUNNH",
                "OLD ALGOLIB***:FACT",
                "RUNNH",
                "OLD ALGOLIB***:STATS",
                "RUNNH",
                "OLD ALGOLIB***:INTEGRAL",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("SYSTEM CHANGED TO ALGOL", out)
        self.assertIn("TOTAL PRIMES FOUND = 25", out)
        self.assertIn("3628800", out)  # 10!
        self.assertIn("MEAN   = 13.5", out)
        self.assertIn("INTEGRAL OF SIN(X) FROM 0 TO PI = 2", out)

    def test_algol_switch_while_logic_and_errors(self) -> None:
        out = run_dtss_script(
            [
                "SYSTEM ALGOL",
                "NEW ATEST",
                "10 BEGIN",
                "20   INTEGER I, S;",
                "30   SWITCH SW := L1, L2;",
                "40   BOOLEAN P, Q;",
                "50   P := TRUE; Q := FALSE;",
                "60   PRINT(P IMPLY Q, P EQUIV NOT Q);",
                "70   S := 0;",
                "80   FOR I := 1, 2, 3, I + 1 WHILE I <= 6 DO S := S + I;",
                "90   PRINT(S);",
                "100  GOTO SW[2];",
                "110 L1: PRINT(999);",
                "120 L2: PRINT(7 \\ 2)",
                "130 END",
                "RUNNH",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("FALSE", out)
        self.assertIn("TRUE", out)
        self.assertIn(" 21 ", out)  # 1+2+3+4+5+6
        self.assertNotIn("999", out)
        self.assertIn(" 3 ", out)  # 7 \ 2 = 3

        # Verify authentic Dartmouth ALGOL runtime error message
        stdout = io.StringIO()
        term = Terminal(stdin=io.StringIO(""), stdout=stdout, interactive=False)
        interp = AlgolInterpreter(term)
        with self.assertRaises(AlgolError) as ctx:
            interp.run("10 BEGIN REAL X; X := SQRT(-4.0) END")
        self.assertIn("sqrt of -4", str(ctx.exception))


class TestLate70sEarly80sSoftware(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_games_startrek_wumpus_advent_eliza_and_oregon(self) -> None:
        out = run_dtss_script(
            [
                "OLD STARTREK***",
                "RUN",
                "LRS",
                "SHE",
                "200",
                "QUIT",
                "OLD WUMPUS***",
                "RUN",
                "Q",
                "OLD ADVENT***",
                "RUN",
                "E",
                "TAKE ALL",
                "W",
                "S",
                "S",
                "D",
                "E",
                "TAKE GOLD",
                "N",
                "TAKE DIAMOND",
                "S",
                "S",
                "TAKE EMERALD",
                "N",
                "W",
                "U",
                "N",
                "N",
                "E",
                "DROP ALL",
                "SCORE",
                "QUIT",
                "OLD ELIZA***",
                "RUN",
                "I AM WORRIED ABOUT MY COMPUTER",
                "I FEEL GREAT",
                "BYE",
                "OLD OREGON***",
                "RUN",
                "250",
                "200",
                "50",
                "100",
                "1",
                "0",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("STAR TREK", out)
        self.assertIn("SHIELDS NOW AT  200", out)
        self.assertIn("HUNT THE WUMPUS", out)
        self.assertIn("GRAND MASTER ADVENTURER", out)
        self.assertIn("DO COMPUTERS WORRY YOU?", out)
        self.assertIn("DO YOU OFTEN FEEL GREAT?", out)
        self.assertIn("THE OREGON TRAIL", out)

    def test_simlib_textlib_mathlib_and_sbasic(self) -> None:
        out = run_dtss_script(
            [
                "OLD SIMLIB***:WORLD",
                "RUN",
                "OLD SIMLIB***:QUEUE",
                "RUN",
                "OLD RUNOFF***",
                "RUN",
                "OLD BANNER***",
                "RUN",
                "DTSS 79",
                "OLD TEXTLIB***:KWIC",
                "RUN",
                "BASIC",
                "OLD MATHLIB***:CURVEFIT",
                "RUN",
                "OLD MATHLIB***:DFT",
                "RUN",
                "OLD MATHLIB***:REGRESS",
                "RUN",
                "OLD MATHLIB***:FINANCE",
                "RUN",
                "OLD SBASIC***:QUICKSORT",
                "RUN",
                "OLD SBASIC***:MAZE",
                "RUN",
                "OLD LIBINDEX***",
                "RUN",
                "TREK",
                "FOURIER",
                "STOP",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("LIMITS TO GROWTH", out)
        self.assertIn("2050", out)
        self.assertIn("M/M/1 TERMINAL QUEUE", out)
        self.assertIn("TECHNICAL MEMORANDUM TM-1979", out)
        self.assertIn("####   #####  #####  #####", out)  # Crisp DTSS 79 top banner row!
        self.assertIn("STRUCTURED", out)
        self.assertIn("FITTED COEFFICIENTS:", out)
        self.assertIn("1.000    ####################", out)
        self.assertIn("0.500    ##########", out)
        self.assertIn("TUCK BUSINESS SCHOOL", out)
        self.assertIn("4   8   12   17   29   35   42   55   63   71   88   93", out)
        self.assertIn("+---+", out)
        self.assertIn("STARTREK***", out)
        self.assertIn("MATHLIB***:DFT", out)

    def test_xcaliber_conferencing_and_sister_rooms(self) -> None:
        out = run_dtss_script(
            [
                "EXPLAIN XCALIBER",
                "OLD SCODELIB***:XCALIBER",
                "LIST 100-130",
                "OLD XCALIBER***",
                "RUN",
                "SIRPETER",
                "HELLO EVERYONE!",
                "/WHO",
                "/ROOMS",
                "/WHISPER MERLIN MEET ME AT CAMELOT",
                "LIN CAMELOT * X$C",
                "/SWORD",
                "/SWORD",
                "/SWORD",
                "/JOUST LANCELOT",
                "/EMOTE RAISES A CHALICE",
                "/BYE",
                "JOIN FANTASIE",
                "BARD",
                "/BYE",
                "LIN SPECTRE * X$C",
                "PHREAK",
                "/BYE",
                "OLD LIBINDEX***",
                "RUN",
                "XCALIBER",
                "STOP",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("KIEWIT COMPUTATION CENTER MULTI-USER CONFERENCING", out)
        self.assertIn("100 'NAME: XCALIBER***", out)
        self.assertIn("SIRPETER HAS JOINED XYZ", out)
        self.assertIn("TOTAL USERS LINKED TO X$C: 13", out)
        self.assertIn("CONFERENCE XYZ", out)
        self.assertIn("[WHISPER FROM MERLIN]", out)
        self.assertIn("LINKED TO CONFERENCE CAMELOT VIA X$C.", out)
        self.assertIn("DRAWS EXCALIBUR CLEAN FROM THE STONE!", out)
        self.assertIn("THE CAMELOT TRUMPETS SOUND! SIRPETER VS. LANCELOT", out)
        self.assertIn("* SIRPETER RAISES A CHALICE", out)
        self.assertIn("UNLINKED FROM X$C", out)
        self.assertIn("BARD HAS JOINED FANTASIE", out)
        self.assertIn("PHREAK HAS JOINED SPECTRE", out)
        self.assertIn("XCALIBER***", out)

    def test_baker_library_offline_and_live_sru_parser(self) -> None:
        from dtss.baker_catalog import (
            BakerCatalogSession,
            build_dartmouth_cql,
            parse_marcxml_records,
        )

        # 1. Interactive offline Baker Library BRS session inside SIMON
        out = run_dtss_script(
            [
                "EXPLAIN BAKER",
                "BAKER",
                "FIND AUTHOR KEMENY",
                "FIND TITLE BASIC",
                "FIND S1 AND S2",
                "DISPLAY LONG 1",
                "DISPLAY MARC 1",
                "FIND COMPUT$.DE. NOT PHYSICS",
                "BROWSE KRESGE",
                "HISTORY",
                "SET YEAR 1975",
                "FIND TITLE COSMOS",
                "SET YEAR 1982",
                "FIND TITLE COSMOS",
                "BYE",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("EXPERIMENTAL ONLINE CATALOG (1981)", out)
        self.assertIn("RESULT SET S1:", out)
        self.assertIn("RESULT SET S3: 2 DOCUMENT(S) FOUND.", out)
        self.assertIn("QA76.5 .K4", out)
        self.assertIn("=== MARC21 RECORD 1", out)
        self.assertIn("245  $a BASIC", out)
        self.assertIn("VOLUMES IN KRESGE.", out)
        self.assertIn("SET   HITS   QUERY", out)
        self.assertIn("PUBLICATION YEAR CUTOFF SET TO <= 1975.", out)
        self.assertIn("RESULT SET S6: 0 DOCUMENTS FOUND.", out)
        self.assertIn("Cosmos (1980)", out)
        self.assertIn("BRS/DARTMOUTH LIBRARY LINK CLOSED", out)

        # 2. Live Dartmouth Alma SRU CQL builder & MARCXML parser (offline deterministic)
        cql = build_dartmouth_cql("AUTHOR", "KEMENY AND KURTZ", era_cap=1982)
        self.assertEqual(
            cql, 'alma.creator="KEMENY" and alma.creator="KURTZ" and alma.main_pub_date<=1982'
        )
        sample_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/">
          <version>1.2</version>
          <numberOfRecords>2</numberOfRecords>
          <records>
            <record>
              <recordData>
                <record xmlns="http://www.loc.gov/MARC21/slim">
                  <controlfield tag="001">991019070209705706</controlfield>
                  <datafield tag="050"><subfield code="a">QA76.5</subfield><subfield code="b">.K4</subfield></datafield>
                  <datafield tag="100"><subfield code="a">Kemeny, John G.</subfield></datafield>
                  <datafield tag="245"><subfield code="a">BASIC: a manual for BASIC</subfield></datafield>
                  <datafield tag="260"><subfield code="a">[Hanover] :</subfield><subfield code="b">Dartmouth College,</subfield><subfield code="c">1966.</subfield></datafield>
                  <datafield tag="650"><subfield code="a">BASIC (Computer program language)</subfield></datafield>
                  <datafield tag="AVA"><subfield code="b">BAKER</subfield><subfield code="c">Cook</subfield><subfield code="d">QA76.5 .K4</subfield><subfield code="e">available</subfield><subfield code="q">Baker-Berry Library</subfield></datafield>
                </record>
              </recordData>
            </record>
            <record>
              <recordData>
                <record xmlns="http://www.loc.gov/MARC21/slim">
                  <controlfield tag="001">999999999</controlfield>
                  <datafield tag="245"><subfield code="a">Future Book From 2024</subfield></datafield>
                  <datafield tag="264"><subfield code="c">2024.</subfield></datafield>
                </record>
              </recordData>
            </record>
          </records>
        </searchRetrieveResponse>"""
        total, recs = parse_marcxml_records(sample_xml, era_cap=1982)
        self.assertEqual(total, 2)
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0].year, 1966)
        self.assertEqual(recs[0].call_number, "QA76.5 .K4")
        self.assertEqual(recs[0].holdings[0].library, "BAKER LIBRARY")

        # 3. Live session with mocked fetcher + graceful error fallback
        def fake_fetcher(field_name: str, query_text: str, **kwargs):
            return parse_marcxml_records(sample_xml, era_cap=kwargs.get("era_cap"))

        inp = io.StringIO("FIND AUTHOR KEMENY\nDISPLAY LONG 1\nBYE\n")
        out_buf = io.StringIO()
        term = Terminal(stdin=inp, stdout=out_buf, interactive=False)
        sess = BakerCatalogSession(term, live_mode=True, era_cap=1982, live_fetcher=fake_fetcher)
        sess.run()
        live_text = out_buf.getvalue()
        self.assertIn("LIVE DARTMOUTH COLLEGE LIBRARY SRU (01DCL_INST)", live_text)
        self.assertIn("BASIC: a manual for BASIC", live_text)
        self.assertIn("COOK", live_text)

    def test_forced_uppercase_input_and_exit_paths(self) -> None:
        # 1. Forced uppercase input converts all lowercase input (including string literals)
        stdin = io.StringIO('new upper\n10 print "hello dtss"\n20 end\nrun\nquit\n')
        stdout = io.StringIO()
        fs = DTSSFileSystem(data_dir=self.data_dir)
        term = Terminal(stdin=stdin, stdout=stdout, interactive=False, uppercase_input=True)
        SIMON(fs=fs, term=term).run_session(auto_user="123456", auto_pass="STU")
        out = stdout.getvalue()
        self.assertIn("HELLO DTSS", out)
        self.assertIn("OFF AT", out)

        # 2. BYE at NEW OR OLD-- disconnects immediately without looping
        stdin2 = io.StringIO("123456,STU\nBYE\n")
        stdout2 = io.StringIO()
        fs2 = DTSSFileSystem(data_dir=self.data_dir)
        term2 = Terminal(stdin=stdin2, stdout=stdout2, interactive=False, uppercase_input=True)
        SIMON(fs=fs2, term=term2).run_session()
        out2 = stdout2.getvalue()
        self.assertIn("NEW OR OLD--", out2)
        self.assertIn("OFF AT", out2)


class TestDartmouthXPL(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_system_dxpl_and_xpl_alias_compile_and_execute(self) -> None:
        out = run_dtss_script(
            [
                "NEW MYXPL",
                "SYSTEM XPL",
                "SYSTEM",
                "100 DECLARE N LITERALLY '5';",
                "110 FACT: PROCEDURE(K) FIXED RECURSIVE;",
                "120   DECLARE K FIXED;",
                "130   IF K <= 1 THEN RETURN 1;",
                "140   RETURN K * FACT(K - 1);",
                "150 END FACT;",
                "160 OUTPUT = 'FACT(' || N || ')=' || FACT(N);",
                "170 EOF",
                "SAVE",
                "COMPILE",
                "LIST",
                "RUN",
                "EXECUTE MYXPL",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("CURRENT SYSTEM IS DXPL", out)
        self.assertIn("COMPILATION SUCCESSFUL", out)
        self.assertIn("MAY NOT BE LISTED", out)
        self.assertIn("FACT(5)=120", out)
        self.assertGreaterEqual(out.count("FACT(5)=120"), 2)

    def test_dxpl_unnumbered_build_language_features_and_errors(self) -> None:
        out = run_dtss_script(
            [
                "NEW RAWXPL",
                "SYSTEM DXPL",
                "BUILD",
                "DECLARE MASK LITERALLY '\"(4)0F\"', MSG CHARACTER INITIAL('ABCD');",
                "DECLARE ARR(3) FIXED DATA(10, 20, 30, 40);",
                "DECLARE I FIXED, X FLOATING, V FIXED;",
                "BYTE(MSG, 1) = 88;",
                "OUTPUT = 'MSG=' || MSG || ' LEN=' || LENGTH(MSG) || ' SUB=' || SUBSTR(MSG, 1, 2);",
                "OUTPUT = 'BITS=' || (\"1010\" | \"0101\") || ' OCT=' || \"(3)77\" || ' HEX=' || (\"(4)FF\" & MASK);",
                "OUTPUT = 'SHL=' || SHL(3, 4) || ' SHR=' || SHR(32, 2);",
                "DO CASE 2;",
                "  OUTPUT = 'C0';",
                "  OUTPUT = 'C1';",
                "  OUTPUT = 'C2:' || ARR(2);",
                "END;",
                "I = 0;",
                "DO WHILE I < 2;",
                "  I = I + 1;",
                "END;",
                "IF I = 2 THEN GOTO SKIP_LBL; ELSE OUTPUT = 'BAD';",
                "OUTPUT = 'SHOULD SKIP';",
                "SKIP_LBL: X = SQRT(16.0) + SIN(0.0);",
                "PRINT 'FLOAT:', X;",
                "INPUT V;",
                "WRITE(7) = V + 1;",
                "OUTPUT = 'PORT7=' || READ(7);",
                "EOF",
                "",
                "",
                "RUN",
                "41",
                "NEW BADXPL",
                "SYSTEM DXPL",
                "100 OUTPUT = UNDECLARED_VAR;",
                "RUN",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("MSG=AXCD LEN=4 SUB=XC", out)
        self.assertIn("BITS=15 OCT=63 HEX=15", out)
        self.assertIn("SHL=48 SHR=8", out)
        self.assertIn("C2:30", out)
        self.assertNotIn("SHOULD SKIP", out)
        self.assertIn("FLOAT: 4", out)
        self.assertIn("PORT7=42", out)
        self.assertIn("undeclared identifier 'UNDECLARED_VAR' at line no. 100", out)

    def test_dxplib_all_programs_and_explain(self) -> None:
        out = run_dtss_script(
            [
                "EXPLAIN DXPL",
                "EXPLAIN XPL",
                "CATALOG OF DXPLIB***",
                "OLD DXPLIB***:HELLO",
                "RUN",
                "OLD DXPLIB***:SIEVE",
                "RUN",
                "OLD DXPLIB***:EXPRCALC",
                "RUN",
                "OLD DXPLIB***:FMSPECT",
                "RUN",
                "OLD DXPLIB***:ABLEIO",
                "RUN",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("DARTMOUTH DXPL / XPL / SCIENTIFIC XPL", out)
        self.assertIn("Alias for DXPL", out)
        self.assertIn("CHECK PASSED: SUM OF SQUARES(1..6) = 91", out)
        self.assertIn("TOTAL PRIMES FOUND = 17", out)
        self.assertIn("3 + 4 * (2 + 5)  =>  31", out)
        self.assertIn("(100 - 25) / 3 + 7  =>  32", out)
        self.assertIn("2 * (3 + 4 * (5 - 1))  =>  38", out)
        self.assertIn("FM TIMBRE WAVEFORM", out)
        self.assertIn("ABLE CONSOLE STATUS PORT(0) = 1", out)
        self.assertIn("VOICE 4  FREQ=523 HZ  IDX=8", out)

    def test_dxplib_fft_compilr_ddsplay_scrgen(self) -> None:
        import wave
        from pathlib import Path

        out = run_dtss_script(
            [
                "OLD DXPLIB***:FFT",
                "RUN",
                "OLD DXPLIB***:COMPILR",
                "RUN",
                "OLD DXPLIB***:DDSPLAY",
                "RUN",
                "OLD DXPLIB***:SCRGEN",
                "RUN",
                "SYNTH",
                "LOAD XPLSCORE",
                "RENDER XPL_SCORE",
                "BYE",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        # FFT verification
        self.assertIn("16-POINT RADIX-2 COOLEY-TUKEY FFT", out)
        self.assertIn("01   1", out)
        self.assertIn("03   0.5", out)
        self.assertIn("FFT PEAKS AT BIN 1 (1.00) AND BIN 3 (0.50).", out)

        # COMPILR verification
        self.assertIn("DXPL MINI-COMPILER, BYTECODE DISASSEMBLER & STACK VM", out)
        self.assertIn(": PUSH 3", out)
        self.assertIn(": MUL", out)
        self.assertIn(": HALT", out)
        self.assertIn("VM RESULT = 29", out)
        self.assertIn("VM RESULT = 24", out)

        # DDSPLAY verification
        self.assertIn("DXPL DDS AUDIO RENDERED:", out)
        self.assertIn("SAMPLES RENDERED =", out)
        dxpl_wav = Path(self.data_dir) / "audio" / "DXPL_OUT.wav"
        self.assertTrue(dxpl_wav.exists())
        with wave.open(str(dxpl_wav), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 22050)
            self.assertGreater(wf.getnframes(), 10000)

        # SCRGEN -> SYNTH LOAD XPLSCORE verification
        self.assertIn("LOADED XPLSCORE: DXPL ALGORITHMIC ETUDE (10 EVENTS).", out)
        self.assertIn("RENDERED 10 EVENTS", out)
        xpl_score_wav = Path(self.data_dir) / "audio" / "XPL_SCORE.wav"
        self.assertTrue(xpl_score_wav.exists())
        with wave.open(str(xpl_score_wav), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 22050)
            self.assertGreater(wf.getnframes(), 10000)

    def test_dxpl_file_io_input_expr_and_dac_port(self) -> None:
        import wave
        from pathlib import Path

        out = run_dtss_script(
            [
                # Terminal INPUT expression & file OPEN/OUTPUT(1)/APPEND/MORE/INPUT(2)/CLOSE
                "NEW XPLIO",
                "SYSTEM DXPL",
                "BUILD",
                "DECLARE NAME CHARACTER, LINE CHARACTER, CNT FIXED;",
                "NAME = INPUT;",
                "CALL OPEN(1, 'IOTEST', 'W');",
                "OUTPUT(1) = 'HELLO ' || NAME;",
                "OUTPUT(1) = 'LINE TWO';",
                "CALL CLOSE(1);",
                "CALL OPEN(1, 'IOTEST', 'A');",
                "OUTPUT(1) = 'LINE THREE';",
                "/* Leave channel 1 open to verify auto-flush before exit */",
                "EOF",
                "",
                "",
                "RUN",
                "DARTMOUTH",
                "NEW XPLREAD",
                "SYSTEM DXPL",
                "BUILD",
                "DECLARE LINE CHARACTER, CNT FIXED;",
                "CALL OPEN(2, 'IOTEST', 'R');",
                "CNT = 0;",
                "DO WHILE MORE(2);",
                "   LINE = INPUT(2);",
                "   CNT = CNT + 1;",
                "   OUTPUT = CNT || ':' || LINE;",
                "END;",
                "CALL CLOSE(2);",
                "EOF",
                "",
                "",
                "RUN",
                # Direct 12-bit DAC streaming on port 57 + silent WAV port 58=2
                "NEW XPLDAC",
                "SYSTEM DXPL",
                "BUILD",
                "DECLARE I FIXED, S FIXED;",
                "WRITE(56) = 0;",
                "DO I = 0 TO 1599;",
                "   S = INT(1500.0 * SIN(6.2831853 * 440.0 * FLOATING(I) / 8000.0));",
                "   WRITE(57) = S;",
                "END;",
                "WRITE(58) = 2;",
                "OUTPUT = 'DAC=' || READ(58);",
                "EOF",
                "",
                "",
                "RUN",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("1:HELLO DARTMOUTH", out)
        self.assertIn("2:LINE TWO", out)
        self.assertIn("3:LINE THREE", out)
        self.assertIn("DAC=1600", out)
        self.assertIn("1600 SAMPLES (0.20 SEC, 8000 HZ)", out)

        dac_wav = Path(self.data_dir) / "audio" / "DXPL_OUT.wav"
        self.assertTrue(dac_wav.exists())
        with wave.open(str(dac_wav), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 8000)
            self.assertEqual(wf.getnframes(), 1600)


class TestBregmanElectronicMusicAndDDS(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_muslib_catalog_and_programs(self) -> None:
        out = run_dtss_script(
            [
                "CATALOG OF MUSLIB***",
                "OLD MUSLIB***:BREGMAN",
                "LIST",
                "OLD MUSLIB***:KLANGSIM",
                "RUN",
                "OLD MUSLIB***:EARTRAIN",
                "RUN",
                "1",
                "2",
                "UNISON",
                "MAJOR THIRD",
                "PERFECT FOURTH",
                "0",
                "OLD MUSLIB***:FMCHART",
                "RUN",
                "440",
                "2.0, 0",
                "0",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("Jon Appleton", out)
        self.assertIn("The Sydsing Camklang", out)
        self.assertIn("KLANGSIM -- CAMERON JONES DDS 12-BIT WAVETABLE", out)
        self.assertIn("DAC12=", out)
        self.assertIn("5:4", out)
        self.assertIn("SCORE:  3  OUT OF 3.", out)
        self.assertIn("SHIFTED CARRIER:  440", out)
        self.assertIn("1320", out)

    def test_interactive_synth_script_wav_and_baker_music_records(self) -> None:
        import wave
        from pathlib import Path

        out = run_dtss_script(
            [
                "EXPLAIN SYNTH",
                "EXPLAIN BREGMAN",
                "SYNTH",
                "STUDIES",
                "STUDY SYDSING",
                "SCORE",
                "TIMBRE BELL",
                "SET FM_INDEX 3.5",
                "WAVE",
                "SPECTRUM",
                "LOAD MUSLIB***:SCRIPT",
                "SCORE",
                "CLEAR",
                "TIMBRE KLANG",
                "SET TEMPO 120",
                "PITCH C4 D4+25C E4 G4",
                "RHYTHM 8 8 4 2",
                "STORE MYSCORE",
                "RENDER TEST_DDS",
                "PLAY A4 ! pure A440",
                "BYE",
                "OLD MYSCORE",
                "LIST",
                "BAKER",
                "FIND AUTHOR APPLETON",
                "FIND AUTHOR MCKEEMAN",
                "FIND TITLE XPL",
                "BYE",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("BREGMAN ELECTRONIC MUSIC STUDIO -- DARTMOUTH DIGITAL SYNTHESIZER", out)
        self.assertIn("SYDSING STUDY (BREGMAN STUDIO 1976)", out)
        self.assertIn("TIMBRE SET TO BELL (KLANG).", out)
        self.assertIn("DDS WAVEFORM: BELL", out)
        self.assertIn("DDS SPECTRUM: BELL", out)
        self.assertIn("HANOVER CHORALE STUDY", out)
        self.assertIn("STORED SCRIPT SCORE AS MYSCORE.", out)
        self.assertIn("RENDERED 4 EVENTS", out)
        self.assertIn("SYNTHESIZED 1 EVENTS", out)
        self.assertIn("C4 D4+25C E4 G4", out)
        self.assertIn("RESULT SET S1: 4 DOCUMENT(S) FOUND.", out)
        self.assertIn("RESULT SET S2: 1 DOCUMENT(S) FOUND.", out)
        self.assertIn("RESULT SET S3: 1 DOCUMENT(S) FOUND.", out)

        wav_path = Path(self.data_dir) / "audio" / "TEST_DDS.wav"
        self.assertTrue(wav_path.exists())
        with wave.open(str(wav_path), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getsampwidth(), 2)
            self.assertEqual(wf.getframerate(), 22050)
            self.assertGreater(wf.getnframes(), 10000)

    def test_nocturne_one_minute_four_voice_piece_and_muslib(self) -> None:
        from dtss.music import BUILTIN_STUDIES, parse_script_score, synthesize_score

        score = parse_script_score(BUILTIN_STUDIES["NOCTURNE"])
        voice_dur: dict[int, float] = {}
        for ev in score.events:
            voice_dur[ev.voice] = voice_dur.get(ev.voice, 0.0) + ev.duration_sec
        self.assertEqual(sorted(voice_dur.keys()), [1, 2, 3, 4])
        for v, dur in voice_dur.items():
            self.assertAlmostEqual(dur, 62.222, places=2, msg=f"voice {v} duration")

        samples, stats = synthesize_score(score, sample_rate=4000)
        self.assertGreater(stats["duration_sec"], 60.0)
        self.assertEqual(stats["voices"], 4)
        self.assertGreater(len(samples), 240_000)

        out = run_dtss_script(
            [
                "OLD MUSLIB***:NOCTURNE",
                "LIST",
                "SYNTH",
                "STUDY NOCTURNE",
                "SCORE",
                "BYE",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("HANOVER NOCTURNE (4-VOICE DDS STUDY)", out)
        self.assertIn("LOADED STUDY NOCTURNE", out)


class TestDartmouthSciencesAndKresgeCatalog(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_physlib_chemlib_and_expanded_mathlib(self) -> None:
        out = run_dtss_script(
            [
                "CATALOG OF PHYSLIB***",
                "CATALOG OF CHEMLIB***",
                "CATALOG OF MATHLIB***",
                "OLD PHYSLIB***:SCHROD",
                "RUN",
                "2",
                "0",
                "OLD PHYSLIB***:WAVES",
                "RUN",
                "OLD PHYSLIB***:ORBIT",
                "RUN",
                "OLD PHYSLIB***:WHDWARF",
                "RUN",
                "1",
                "0",
                "OLD CHEMLIB***:TITRATE",
                "RUN",
                "1",
                "0",
                "OLD CHEMLIB***:KINETICS",
                "RUN",
                "1",
                "0",
                "OLD CHEMLIB***:HUCKEL",
                "RUN",
                "OLD CHEMLIB***:MOLWT",
                "RUN",
                "H2O",
                "C6H6",
                "C27H46O",
                "STOP",
                "OLD MATHLIB***:MARKOV",
                "RUN",
                "OLD MATHLIB***:RK4ODE",
                "RUN",
                "OLD MATHLIB***:MONTEPI",
                "RUN",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        # Physics & Astronomy
        self.assertIn("STATE N = 2    ENERGY E_N = 1.504  EV", out)
        self.assertIn("TWO-SLIT WAVE INTERFERENCE", out)
        self.assertIn("KEPLERIAN ORBIT INTEGRATOR", out)
        self.assertIn("-19.739", out)
        self.assertIn("40 ERIDANI B (O2 ERI B)", out)
        self.assertIn("23.45  KM/S", out)
        # Chemistry
        self.assertIn("EQUIVALENCE VOLUME =  25  ML", out)
        self.assertIn("8.73", out)
        self.assertIn("HALF-LIFE T1/2 =  8.15  MIN", out)
        self.assertIn("BENZENE (C6H6)", out)
        self.assertIn("2  BETA", out)
        self.assertIn("MOLAR MASS OF H2O =  18.015  G/MOL", out)
        self.assertIn("MOLAR MASS OF C6H6 =  78.114  G/MOL", out)
        self.assertIn("MOLAR MASS OF C27H46O =  386.664  G/MOL", out)
        # Math
        self.assertIn("EXACT STATIONARY VECTOR: W = (0.400, 0.200, 0.400)", out)
        self.assertIn("RK4 ODE SOLVER", out)
        self.assertIn("GAMBLER'S RUIN", out)

    def test_kresge_faculty_records_in_baker_catalog(self) -> None:
        out = run_dtss_script(
            [
                "BAKER",
                "FIND AUTHOR WEGNER",
                "FIND AUTHOR SPENCER",
                "FIND AUTHOR DITCHFIELD",
                "FIND AUTHOR MERRILL",
                "FIND AUTHOR HUGGINS",
                "FIND AUTHOR KREIDER",
                "FIND AUTHOR SNELL",
                "BYE",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        self.assertIn("RESULT SET S1: 2 DOCUMENT(S) FOUND.", out)  # Wegner
        self.assertIn("RESULT SET S2: 2 DOCUMENT(S) FOUND.", out)  # Spencer
        self.assertIn("RESULT SET S3: 2 DOCUMENT(S) FOUND.", out)  # Ditchfield
        self.assertIn("RESULT SET S4: 1 DOCUMENT(S) FOUND.", out)  # Merrill
        self.assertIn("RESULT SET S5: 1 DOCUMENT(S) FOUND.", out)  # Huggins
        self.assertIn("RESULT SET S6: 2 DOCUMENT(S) FOUND.", out)  # Kreider
        self.assertIn("RESULT SET S7: 2 DOCUMENT(S) FOUND.", out)  # Snell
        self.assertIn("white dwarf o2 Eri B", out)
        self.assertIn("Amine catalysis", out)
        self.assertIn("Using computers in physics", out)


class TestAllDartmouthDepartments(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_enginlib_biolib_and_geolib(self) -> None:
        out = run_dtss_script(
            [
                "CATALOG OF ENGINLIB***",
                "CATALOG OF BIOLIB***",
                "CATALOG OF GEOLIB***",
                "OLD ENGINLIB***:RLC",
                "RUN",
                "OLD ENGINLIB***:BEAM",
                "RUN",
                "OLD ENGINLIB***:HEAT1D",
                "RUN",
                "OLD ENGINLIB***:PIPEFLOW",
                "RUN",
                "1",
                "0",
                "OLD BIOLIB***:LOTKA",
                "RUN",
                "OLD BIOLIB***:HARDYW",
                "RUN",
                "OLD BIOLIB***:ENZYME",
                "RUN",
                "OLD BIOLIB***:PHARMK",
                "RUN",
                "OLD BIOLIB***:SIR",
                "RUN",
                "OLD GEOLIB***:RADDATE",
                "RUN",
                "1",
                "0.25",
                "2",
                "0.10",
                "3",
                "0.015",
                "0",
                "OLD GEOLIB***:SEISMO",
                "RUN",
                "OLD GEOLIB***:STRIKE",
                "RUN",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        # ENGINLIB***
        self.assertIn("RESONANT FREQ F0 = 318.31 HZ   Q = 5", out)
        self.assertIn("SIMPLY-SUPPORTED BEAM", out)
        self.assertIn("260.42", out)
        self.assertIn("STEP 80 :", out)
        self.assertIn("REYNOLDS NUMBER =  99800", out)
        self.assertIn("TURBULENT (BLASIUS)", out)
        # BIOLIB***
        self.assertIn("LOTKA-VOLTERRA PREDATOR-PREY", out)
        self.assertIn("0.36", out)
        self.assertIn("0.48", out)
        self.assertIn("MICHAELIS-MENTEN ENZYME KINETICS", out)
        self.assertIn("STEADY-STATE CMAX_SS = 38.97 MG/L", out)
        self.assertIn("SIR EPIDEMIC MODEL", out)
        # GEOLIB***
        self.assertIn("CARBON-14 AGE =  11460  YEARS BP", out)
        self.assertIn("K-AR AGE =", out)
        self.assertIn("RB-SR ISOCHRON AGE =", out)
        self.assertIn("HANOVER-NH", out)
        self.assertIn("STRIKE AZIMUTH =", out)

    def test_soclib_econlib_psychlib_langlib_and_geoglib(self) -> None:
        out = run_dtss_script(
            [
                "CATALOG OF SOCLIB***",
                "CATALOG OF ECONLIB***",
                "CATALOG OF PSYCHLIB***",
                "CATALOG OF LANGLIB***",
                "CATALOG OF GEOGLIB***",
                "OLD SOCLIB***:IMPRESS",
                "RUN",
                "1",
                "2",
                "0",
                "OLD SOCLIB***:CHISQ",
                "RUN",
                "OLD ECONLIB***:LEONTIEF",
                "RUN",
                "OLD ECONLIB***:ISLM",
                "RUN",
                "OLD ECONLIB***:NPVIRR",
                "RUN",
                "OLD ECONLIB***:COBWEB",
                "RUN",
                "OLD PSYCHLIB***:SIGDET",
                "RUN",
                "OLD PSYCHLIB***:RESWAG",
                "RUN",
                "OLD PSYCHLIB***:PSYCHOPH",
                "RUN",
                "OLD LANGLIB***:LATIN",
                "RUN",
                "1",
                "2",
                "PUELLA",
                "PUELLAE",
                "PUELLAE",
                "0",
                "OLD LANGLIB***:RASSIAS",
                "RUN",
                "1",
                "2",
                "PARLE",
                "PARLES",
                "PARLE",
                "0",
                "OLD LANGLIB***:TRUTHTBL",
                "RUN",
                "OLD LANGLIB***:STYLOM",
                "RUN",
                "OLD GEOGLIB***:GRTCIRC",
                "RUN",
                "OLD GEOGLIB***:GRAVITY",
                "RUN",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        # SOCLIB***
        self.assertIn("VARIABLE: PARTY   N = 20", out)
        self.assertIn("PEARSON CHI-SQUARE =", out)
        self.assertIn("CRAMER'S V =", out)
        # ECONLIB***
        self.assertIn("REQUIRED TOTAL OUTPUT X = INV(I - A) * D:", out)
        self.assertIn("EQUILIBRIUM INCOME Y*        =  2090.91", out)
        self.assertIn("INTERNAL RATE OF RETURN (IRR) =  18.64 %", out)
        self.assertIn("COBWEB PRICE DYNAMICS", out)
        # PSYCHLIB***
        self.assertIn("SENSITIVITY D' = 1.989", out)
        self.assertIn("RESCORLA-WAGNER LEARNING CURVE", out)
        self.assertIn("WEBER-FECHNER VS. STEVENS POWER LAW", out)
        # LANGLIB***
        self.assertIn("PUELLARUM", out)
        self.assertIn("PARLONS", out)
        self.assertIn("MODUS PONENS VERIFIED AS TAUTOLOGY.", out)
        self.assertIn("TOTAL WORDS = 16", out)
        # GEOGLIB***
        self.assertIn("BOSTON, MA", out)
        self.assertIn("TOKYO, JP", out)
        self.assertIn("SPATIAL GRAVITY MODEL", out)

    def test_baker_catalog_all_departments(self) -> None:
        out = run_dtss_script(
            [
                "BAKER",
                "FIND AUTHOR TRIBUS",
                "FIND AUTHOR WALLIS",
                "FIND AUTHOR MEYERS",
                "FIND AUTHOR LIKENS",
                "FIND AUTHOR STOIBER",
                "FIND AUTHOR BAIRD",
                "FIND AUTHOR WAITE",
                "FIND AUTHOR RASSIAS",
                "FIND AUTHOR GERT",
                "FIND AUTHOR HUKE",
                "BYE",
                "BYE",
            ],
            data_dir=self.data_dir,
        )
        for idx in range(1, 11):
            self.assertIn(f"RESULT SET S{idx}: 1 DOCUMENT(S) FOUND.", out)
        self.assertIn("Rational descriptions, decisions and designs", out)
        self.assertIn("Time-sharing computation in the social sciences", out)
        self.assertIn("Calculi: newsletter of the Department of Classics", out)
        self.assertIn("Shadows on the land", out)


class TestCrossPlatformWebApp(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _read_sse_until(self, host: str, port: int, actions_fn, target_substr: str, timeout_sec: float = 8.0) -> str:
        import http.client
        import json
        import threading
        import time

        conn = http.client.HTTPConnection(host, port, timeout=timeout_sec)
        conn.request("GET", "/api/stream")
        resp = conn.getresponse()
        self.assertEqual(resp.status, 200)

        collected: list[str] = []
        found = threading.Event()

        def reader() -> None:
            while not found.is_set():
                line = resp.readline()
                if not line:
                    break
                decoded = line.decode("utf-8", errors="ignore")
                if decoded.startswith("data: "):
                    try:
                        ev = json.loads(decoded[6:])
                    except Exception:
                        continue
                    if ev.get("type") == "output":
                        collected.append(ev.get("text", ""))
                    elif ev.get("type") == "audio":
                        collected.append(f"[AUDIO:{ev.get('url', '')}]")
                    if target_substr in "".join(collected):
                        found.set()
                        break

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        try:
            actions_fn()
            deadline = time.monotonic() + timeout_sec
            while time.monotonic() < deadline and not found.is_set():
                t.join(timeout=0.05)
        finally:
            found.set()
            conn.close()
        return "".join(collected)

    def test_webapp_pty_switch_audio_and_security(self) -> None:
        import json
        import threading
        import urllib.error
        import urllib.request
        from pathlib import Path
        from dtss.music import write_wav
        from dtss.webapp import DTSSAppServer, EmulatorBridge

        bridge = EmulatorBridge(data_dir=self.data_dir, force_pipe=False)
        server = DTSSAppServer(bridge=bridge, host="127.0.0.1", port=0)
        port = server.server_address[1]
        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()

        try:
            bridge.start(system="dtss", auto_demo=True)
            base_url = f"http://127.0.0.1:{port}"

            # 1. HTML UI contains all 5 themes & localStorage persistence
            with urllib.request.urlopen(f"{base_url}/", timeout=5) as r:
                html = r.read().decode("utf-8")
            for tid in ("vt100", "amber", "tektronix", "p4white", "tty33"):
                self.assertIn(tid, html)
            self.assertIn("dtss_terminal_theme", html)

            # 2. Status endpoint
            with urllib.request.urlopen(f"{base_url}/api/status", timeout=5) as r:
                st = json.loads(r.read().decode("utf-8"))
            self.assertTrue(st["running"])
            self.assertEqual(st["system"], "dtss")

            # 3. Stream output over SSE & switch live to GE-265
            def drive_pty() -> None:
                req = urllib.request.Request(
                    f"{base_url}/api/input",
                    data=json.dumps({"text": "EXPLAIN CAT\r"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5):
                    pass

            out = self._read_sse_until("127.0.0.1", port, drive_pty, "(@) (@)")
            self.assertIn("(@) (@)", out)

            def switch_ge265() -> None:
                req = urllib.request.Request(
                    f"{base_url}/api/start",
                    data=json.dumps({"system": "ge265", "auto_demo": False}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5):
                    pass

            out_ge = self._read_sse_until("127.0.0.1", port, switch_ge265, "USER NUMBER--")
            self.assertIn("GE-265", out_ge)
            self.assertIn("USER NUMBER--", out_ge)

            # 4. Audio WAV serving & path traversal rejection
            wav_path = Path(self.data_dir) / "audio" / "WEB_TEST.wav"
            write_wav([0.0, 0.25, -0.25, 0.0], wav_path, sample_rate=8000)
            with urllib.request.urlopen(f"{base_url}/api/audio/WEB_TEST.wav", timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertEqual(r.headers.get("Content-Type"), "audio/wav")
                self.assertEqual(r.read()[:4], b"RIFF")

            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"{base_url}/api/audio/..%2Fdtss_disk.json", timeout=5)
            self.assertIn(ctx.exception.code, (400, 403, 404))
            ctx.exception.close()
        finally:
            server.shutdown_cleanly()
            srv_thread.join(timeout=2.0)

    def test_webapp_windows_pipe_transport(self) -> None:
        import json
        import threading
        import urllib.request
        from dtss.webapp import DTSSAppServer, EmulatorBridge

        bridge = EmulatorBridge(data_dir=self.data_dir, force_pipe=True)
        server = DTSSAppServer(bridge=bridge, host="127.0.0.1", port=0)
        port = server.server_address[1]
        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()

        try:
            st = bridge.start(system="dtss", auto_demo=True)
            self.assertEqual(st["mode"], "pipe")
            base_url = f"http://127.0.0.1:{port}"

            def send_calc() -> None:
                req = urllib.request.Request(
                    f"{base_url}/api/input",
                    data=json.dumps({"text": "CALCULATE 6 * 7\r"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=5):
                    pass

            out = self._read_sse_until("127.0.0.1", port, send_calc, "42")
            self.assertIn("42", out)
        finally:
            server.shutdown_cleanly()
            srv_thread.join(timeout=2.0)

    def test_webapp_late_sse_subscriber_receives_initial_prompt(self) -> None:
        import threading
        import time
        from dtss.webapp import DTSSAppServer, EmulatorBridge

        bridge = EmulatorBridge(data_dir=self.data_dir, force_pipe=False)
        server = DTSSAppServer(bridge=bridge, host="127.0.0.1", port=0)
        port = server.server_address[1]
        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()

        try:
            bridge.start(system="dtss", auto_demo=True)
            # Wait so initial banner & READY have already been emitted before browser connects
            time.sleep(0.6)
            out = self._read_sse_until("127.0.0.1", port, lambda: None, "READY")
            self.assertIn("DARTMOUTH TIME-SHARING", out)
            self.assertIn("READY", out)
        finally:
            server.shutdown_cleanly()
            srv_thread.join(timeout=2.0)


if __name__ == "__main__":
    unittest.main()
