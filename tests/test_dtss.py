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


if __name__ == "__main__":
    unittest.main()
