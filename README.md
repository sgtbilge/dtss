# DTSS — Dartmouth Time-Sharing System Emulators

Zero-dependency Python 3 emulators of the **Dartmouth Time-Sharing System (DTSS)** across two historic eras:

1. **`ge265.py` — Bare-Metal 1965 GE-265 Hardware Emulator** (original 1965 machine code!)
2. **`dtss.py` — 1979/1980 DTSS Shell Emulator** (`SIMON`, SBASIC, ALGOL 60, `:MUD` multi-user catalog)

---

## 1. Bare-Metal 1965 GE-265 Hardware Emulator (`ge265.py`)

Assembles and boots the **real 1965 Dartmouth Time-Sharing System** preserved from `dtss.dartmouth.edu` / [`dtss-backup`](https://github.com/larsbrinkhoff/dtss-backup) directly on emulated GE-265 dual-processor hardware:

- **18-bit GE Datanet-30 Front-End CPU (`ge265/cpu_d30.py`, `ge265/asm_d30.py`):** Assembles the unmodified 6,237-line 1965 Datanet-30 Executive (`ge265/src1965/D30Exec.txt` — 5,094 words, 0 errors) and executes it live with 16K bank-switched memory, Q-counter real-time `INTER` interrupts (`10000`), Bit-Buffer Unit (`BBU-931` / `SCN 1`) serial Teletype scanner, and `CIU-930` DMA.
- **20-bit GE-235 Mainframe CPU + 40-bit Auxiliary Arithmetic Unit (`ge265/cpu235.py`, `ge265/asm235.py`):** Executes the real 1965 **Dartmouth BASIC Rev. 1** (Kemeny & Kurtz) and **1965 Dartmouth ALGOL Compiler + Constants + Runtime** (Stephen Garland) with 40-bit normalized floating-point & double-precision fixed-point AAU arithmetic.
- **Shared Dual-Access DSU-204 Disk (`ge265/dsu.py`):** 64-word sector disk shared by Datanet-30 and GE-235 with authentic 1965 catalog layout (`KLIBA`, `LPCW3`), `SAVE`/`OLD`/`UNSAVE`/`CATALOG`, optional disk persistence (`--disk`), and a **36-program 1965 library** (`OLD LIBCAT***` then `LIST` to browse):
  - *Games & Simulations:* `FTBALL`, `GUESS`, `NIM`, `CRAPS`, `BLKJCK`, `TICTAC`, `LUNAR`, `SLOTS`, `BATTLE`
  - *Math, Science & Engineering:* `PIE`, `QUAD`, `GCD`, `GCD3NO`, `AVELOG`, `NORMAL`, `PRIMES`, `SINPLT`, `GAUSS`, `SIMPSN`, `NEWTON`, `MONTE`, `MARKOV`, `ORBIT`, `STATS`
  - *Finance & Utilities:* `MORT`, `COMPOU`, `CALEND`, `LIBCAT`
  - *1965 Dartmouth ALGOL 60 (`SYSTEM ALGOL`):* `ALGNOR`, `GUESSA`, `RATION`, `ALGPRI`, `ALGHAN`, `ALGRK4`, `ALGINT` (Jensen's Device call-by-name), `ALGMAT`

### Quick Start (`ge265.py`)

```bash
python3 ge265.py                          # Boot 1965 GE-265 and auto-send HELLO
python3 ge265.py --tty33                  # Authentic 110-baud (10 cps) Model 33 Teletype pacing
python3 ge265.py --disk dsu204.json       # Persist saved programs & catalogs across sessions
python3 ge265.py --raw                    # Start at bare dial-in carrier (type HELLO yourself)
```

### Example 1965 GE-265 Session

```text
USER NUMBER--123456
SYSTEM--BASIC
NEW OR OLD--OLD
OLD PROBLEM NAME--PIE   ***
READY.
RUN
...
SYSTEM
ENTER SYSTEM NAME--ALGOL
NEW
NEW PROBLEM NAME--DEMO
100 BEGIN
110 INTEGER I;
120 FOR I := 1 STEP 1 UNTIL 4 DO PRINT(I, SQRT(I), EXP(I))
130 END
RUN
BYE
```

*(Note: In 1965 DTSS, library `***` starts at column 7 after a 6-character problem name — e.g. `PIE   ***`, `QUAD  ***`, `FTBALL***`. Keyboard input auto-uppercases live; press `Ctrl-C` to send `STOP`, type `BYE` at `READY.`, or press `Ctrl-D` anytime to exit.)*

---

## 2. 1979/1980 DTSS Shell Emulator (`dtss.py`)

A high-level emulator of the **1979/1980 Dartmouth Time-Sharing System (DTSS)** based on the historical manuals archived at [Bitsavers (`pdf/dartmouth/dtss/`)](https://bitsavers.org/pdf/dartmouth/dtss/):

- *The Dartmouth Time-Sharing System* (Gordon M. Bull, 1980)
- *DTSS System Programming Reference Manual* (Pub. 1059, Oct 1979)
- *User's Guide to the Dartmouth Time-Sharing System* (Sept 1972)
- *A User's Guide to the DTSS Program Library* (Oct 1972)
- *Dartmouth BASIC* (4th–6th Edition & SBASIC extensions)
- *Dartmouth ALGOL* (Stephen J. Garland, Sept 1964 / Mar 1965)

### Quick Start (`dtss.py`)

```bash
python3 dtss.py                   # Interactive DTSS login
python3 dtss.py --demo            # Auto-login as student 123456/STU
python3 dtss.py --model33         # Model 33 Teletype mode (uppercase + overprinted password)
python3 dtss.py --baud 110        # Authentic 110-baud (10 cps) Teletype pacing
python3 dtss.py --live-catalog    # Default Baker Library Online Catalog to live Dartmouth SRU (<=1982)
python3 dtss.py --mixed-case      # Allow lowercase keyboard input (auto-UPPERCASE is on by default)
```

*(Keyboard input auto-uppercases live on interactive terminals—no Caps Lock needed. Type `BYE`, `GOODBYE`, `QUIT`, or `EXIT`, or press `Ctrl-D` anytime to exit; press `Ctrl-C` to `STOP` a running program.)*

### Pre-seeded User Accounts (`:MUD`)

| User Number | Password | Name | Group | Role |
|---|---|---|---|---|
| `431887` | `KEM` | John G. Kemeny | `43188` | Operator & Librarian |
| `431882` | `KUR` | Thomas E. Kurtz | `43188` | Librarian |
| `123456` | `STU` | Dartmouth Student | `12345` | Standard User |
| `GUEST` | `GUE` | Visiting Guest | `GUEST` | Standard User |
| `000001` | `OPR` | Kiewit Operator | `00000` | Operator & Librarian |

*(Use `VALIDATE <user> <pass> [Name]` inside DTSS to add new user numbers. All saved files, subcatalogs, permissions, and mail persist in `~/.dtss/dtss_disk.json`, or use `--data-dir`.)*

### Highlights (`dtss.py`)

- **Simple Monitor (`SIMON`) Executive:** Current file & alter file (`IGNORE`, `LIST ALTERS`), 3-letter command abbreviations, command sequences (`/OLD BATNUM***/RUN`), `BUILD`, `COMPILE`, `EXECUTE`, `EDIT` (`RESEQUENCE`, `STRING`, `LOCATE`, `LIST`, `MERGE`, ...), `PERFORM` scripts (with `$1`–`$9`, `$OUTPUT`, `?` input, and automatic `.SIGNON.`), `CALCULATE`, `MAIL`, `BACK`/`STATUS`, `BRIEF`/`NBRIEF`, `HELLO`, and `BYE`.
- **Online `EXPLAIN` Tree:** Structured help (`EXPLAIN TOPICS`, `EXPLAIN ACCESS`, `EXPLAIN CATALOG COMMAND`, fuzzy matching like `EXP LISTPRM`), including the authentic `EXPLAIN CAT` ASCII-art cat easter egg from p. 58 of the 1980 manual.
- **Hierarchical Catalogs & File Security:** Subcatalogs (`CREATE`, `ENTER`, `ENTER *MYCAT`), full `CATALOG` options (`ALL`, `ACCESS`, `OACCESSES`, `OF ***`, `CURRENT`), and dual unprotected/protected access permission sets (`R W A L X C P G F`) with file passwords (`SAVE MYFILE,PASS;RPL,RWAL`).
- **Dartmouth BASIC & SBASIC:** Full interpreter with `MAT` matrix algebra (`MAT READ`, `MAT PRINT`, `MAT INV`, `DET`, `TRN`, `ZER`, `CON`, `IDN`), `FILE #n:` I/O (`MORE #n`, `RESET`, `SCRATCH`, `"*"` scratch files), `CHANGE`, `SEG$`, `PRINT USING`, `DEF FN`/`FNEND`, `LIBRARY`/`SUB`/`CALL`, and SBASIC `DO WHILE/LOOP`, multi-line `IF/THEN/ELSE/CONTINUE`, and `DEFINE/DEFEND`.
- **1964 Dartmouth ALGOL 60:** Switch to `SYSTEM ALGOL` (or `OLD ALGOLIB***:PRIMES`) for block-structured ALGOL 60 with `PROCEDURE` recursion, `ARRAY`, `SWITCH`, `FOR ... STEP ... UNTIL / WHILE`, `DATA`/`READATA`, `PRINT`, `$` base-10 exponents, `\` integer division, and `IMPLY`/`EQUIV`.
- **Curated Late-70s / Early-80s `***` Program Library & Sublibraries** (run `LIBINDEX***` to search by keyword; all source code is readable in `SCODELIB***`):
  - *System & Docs:* `CCNEWS***`, `DOCUMENT***`, `SUBLIBS***`, `NEWFILE***`, `LIBINDEX***`, `SUGGEST***`, `SBINDENT***`, `BASICLIB***:DATESUBS`
  - *Classic Games (`GAMES***` & top-level `***`):* `STARTREK***`, `WUMPUS***`, `ADVENT***`, `HAMURABI***`, `OREGON***`, `ELIZA***`, `HANGMAN***`, `MASTER***`, `CIVILW***`, `BATNUM***`, `BANDIT***`, `BLACK1***`, `DIGITS***`, `FOOTBALL***`, `LIFE***`
  - *Simulations (`SIMLIB***`):* `WORLD` (Meadows *Limits to Growth* 1970–2050), `LUNAR79` (SBASIC Apollo lander), `KING`, `QUEUE` (Kiewit M/M/1 load model)
  - *Text & Printer Tools (`TEXTLIB***`):* `RUNOFF***` (dot-command document formatter), `BANNER***` (block-letter line-printer banner), `KWIC` (keyword-in-context indexer)
  - *Math, Signal Processing & Finance (`MATHLIB***`):* `MATDEMO***`, `SOLVE`, `CURVEFIT` (`MAT TRN`/`MAT INV`), `DFT` (Fourier spectrum + ASCII plot), `REGRESS` (IMPRESS statistics), `FINANCE` (Tuck School amortization)
  - *Structured SBASIC (`SBASIC***`):* `QUICKSORT`, `MAZE`
  - *Multi-User Conferencing (`CONFLIB***` & `XCALIBER` / `JOIN` / `LIN`):* `XCALIBER***` (`XCALIBUR***` / `X$C***` — Conference `XYZ` "the Con", Arthurian `CAMELOT` with `/SWORD` & `/JOUST`, `KIEWIT` Terminal Room), plus sister conferences `CONFLIB***:FANTASIE` and `CONFLIB***:SPECTRE` (try `XCALIBER`, `JOIN XYZ`, or `LIN XYZ * X$C` at `READY`!)
  - *Baker Library Online Catalog (`BAKER` / `LIBRARY` / `DCIS`):* 1979–1982 BRS/DTSS Pilot terminal catalog with Boolean `AND`/`OR`/`NOT`, `$` truncation, BRS paragraph tags (`.AU.`, `.TI.`, `.DE.`), numbered search sets (`S1 AND S2`), `DISPLAY LONG`/`MARC`, and **BOTH** a 45-volume offline 1981 Dartmouth branch catalog (Baker, Kresge, Feldberg, Dana, Sanborn, Sherman Art, Paddock Music, Special Collections) **AND** a live pre-1983 bridge (`BAKER LIVE` or `LIVE ON`) to Dartmouth College Library's real public Alma SRU server (`01DCL_INST`) returning genuine Dartmouth MARC21 records and shelf holdings!
  - *Dartmouth ALGOL 60 (`ALGOLIB***`):* `PRIMES`, `FACT`, `STATS`, `INTEGRAL`

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Repository Structure

```text
dtss.py              # 1979/1980 DTSS shell emulator CLI entrypoint
dtss/
  simon.py           # SIMON executive, LOGIN, EDIT, PERFORM, MAIL, CATALOG
  basic.py           # Dartmouth BASIC (4th-6th Ed.) + SBASIC + MAT + FILE I/O
  algol.py           # 1964 Dartmouth ALGOL 60 interpreter
  fs.py              # Hierarchical :MUD filesystem & dual access permissions
  explain.py         # Online EXPLAIN help tree (including EXPLAIN CAT)
  library.py         # Public program library (***) & sublibraries
  library_70s80s.py  # Late-70s/early-80s games, sims, tools & XCaliber (X$C)
  baker_catalog.py   # 1979-1982 Baker Library BRS catalog + live Dartmouth SRU
  tty.py             # Terminal/Teletype I/O, baud pacing & live uppercase echo

ge265.py             # Bare-metal 1965 GE-265 hardware emulator CLI entrypoint
ge265/
  cpu_d30.py         # 18-bit GE Datanet-30 CPU, BBU-931 TTY scanner & CIU DMA
  asm_d30.py         # Datanet-30 symbolic assembler (assembles 1965 D30Exec)
  cpu235.py          # 20-bit GE-235 mainframe CPU + 40-bit AAU floating point
  asm235.py          # GE-235 GAP symbolic assembler
  exec235.py         # GE-235 executive mailbox & SYSEX services
  dsu.py             # Dual-access DSU-204 disk controller & 1965 catalog layout
  bcd.py             # 6-bit DTSS BCD character tables
  system.py          # Dual-processor GE-265 orchestrator & interactive REPL
  src1965/           # Preserved 1965 D30Exec, BASIC/ALGOL .TRU images & 36-program lib

tests/
  test_dtss.py       # 1979/1980 DTSS, BASIC, ALGOL, XCaliber & Baker Catalog tests
  test_ge265.py      # 1965 GE-265 hardware, assemblers, compilers & library tests
```

## Historical Sources & Credits

- **Dartmouth College (1964–1982):** John G. Kemeny, Thomas E. Kurtz, Stephen J. Garland, Emily Fayen, and the Kiewit Computation Center staff who created DTSS, BASIC, Dartmouth ALGOL, and the Baker Library Online Catalog.
- **Archival Materials:** [Bitsavers (`pdf/dartmouth/`)](https://bitsavers.org/pdf/dartmouth/) and [`larsbrinkhoff/dtss-backup`](https://github.com/larsbrinkhoff/dtss-backup) (preserving the 1965 `dtss.dartmouth.edu` GE-265 source listings and compiler images).
- **Live Catalog Integration:** Dartmouth College Library's public Alma SRU endpoint (`01DCL_INST`), queried read-only when `BAKER LIVE` or `--live-catalog` is used.

## License

Original emulator code is released under the [MIT License](LICENSE). Preserved 1965 Dartmouth historical source files under `ge265/src1965/` remain historical archival works of Dartmouth College; see [LICENSE](LICENSE) for details.
