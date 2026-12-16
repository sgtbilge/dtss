# DTSS — Dartmouth Time-Sharing System Emulators

Zero-dependency Python 3 emulators of the **Dartmouth Time-Sharing System (DTSS)** across two historic eras:

1. **`ge265.py` — Bare-Metal 1965 GE-265 Hardware Emulator** (original 1965 machine code!)
2. **`dtss.py` — 1979/1980 DTSS Shell Emulator** (`SIMON`, SBASIC, ALGOL 60, DXPL/XPL, Dartmouth Digital Synthesizer, `:MUD` multi-user catalog)
3. **`macOS/DTSSTerminal.xcodeproj` — Native macOS CRT & Model 33 ASR Teletype App** (SwiftUI app bundling both emulators in a simulated phosphor CRT monitor or tractor-feed paper-roll Teletype with procedural mechanical audio)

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
- *A Compiler Generator* (McKeeman, Horning & Wortman, 1970) & *Scientific XPL for ABLE* (New England Digital, 1978)
- *Bregman Electronic Music Studio & Dartmouth Digital Synthesizer* (Jon Appleton, Sydney A. Alonso & Cameron Jones, 1973–1979)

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
- **Dartmouth DXPL / XPL / Scientific XPL:** Switch to `SYSTEM DXPL` (or `SYSTEM XPL`, DTSS System Code `0o14`) for PL/I-derived systems programming with `LITERALLY` macros, `FIXED`/`BIT(n)`/`CHARACTER`/`FLOATING` types, `0..N` arrays, `INITIAL`/`DATA`, `DO ... TO ... BY`, `DO WHILE`, `DO CASE`, recursive `PROCEDURE`s, `SUBSTR`/`BYTE`/`SHL`/`SHR`/`COREWORD`/`||`, Scientific XPL math, DTSS catalog file I/O (`OPEN`/`CLOSE`/`MORE`/`INPUT(ch)`/`OUTPUT(ch)`), and ABLE/DDS `WRITE(port)`/`READ(port)` audio bridge ports (`50`–`58`).
- **Bregman Electronic Music Studio & Dartmouth Digital Synthesizer (`SYNTH` / `SCRIPT` / `DDS` / `MUSIC`):** Interactive digital synthesis honoring Jon Appleton, Sydney A. Alonso, and Cameron Jones, featuring `KLANG` (2-op FM), `SING` (16-partial additive), and `WIND` engines, Cameron Jones's alphanumeric `SCRIPT` score notation (including Appleton microtonal cent offsets like `C4+25C`), Teletype ASCII oscilloscope (`WAVE`) and Bessel/harmonic spectrum plots (`SPECTRUM`), pure-Python 16-bit PCM `.wav` rendering (`RENDER`), and interactive playback (`PLAY`).
- **Curated Late-70s / Early-80s `***` Program Library & Sublibraries** (run `LIBINDEX***` to search by keyword; all source code is readable in `SCODELIB***`):
  - *System & Docs:* `CCNEWS***`, `DOCUMENT***`, `SUBLIBS***`, `NEWFILE***`, `LIBINDEX***`, `SUGGEST***`, `SBINDENT***`, `BASICLIB***:DATESUBS`
  - *Classic Games (`GAMES***` & top-level `***`):* `STARTREK***`, `WUMPUS***`, `ADVENT***`, `HAMURABI***`, `OREGON***`, `ELIZA***`, `HANGMAN***`, `MASTER***`, `CIVILW***`, `BATNUM***`, `BANDIT***`, `BLACK1***`, `DIGITS***`, `FOOTBALL***`, `LIFE***`
  - *Simulations (`SIMLIB***`):* `WORLD` (Meadows *Limits to Growth* 1970–2050), `LUNAR79` (SBASIC Apollo lander), `KING`, `QUEUE` (Kiewit M/M/1 load model)
  - *Text & Printer Tools (`TEXTLIB***`):* `RUNOFF***` (dot-command document formatter), `BANNER***` (block-letter line-printer banner), `KWIC` (keyword-in-context indexer)
  - *Math, Signal Processing & Finance (`MATHLIB***`):* `MATDEMO***`, `SOLVE`, `CURVEFIT` (`MAT TRN`/`MAT INV`), `DFT` (Fourier spectrum + ASCII plot), `REGRESS` (IMPRESS statistics), `FINANCE` (Tuck School amortization), `MARKOV` (Kemeny & Snell), `RK4ODE` (Kreider), `MONTEPI` (Snell)
  - *Physics & Astronomy (`PHYSLIB***`, Project COEXIST):* `SCHROD`, `WAVES`, `ORBIT`, `WHDWARF` (Wegner white-dwarf astrophysics)
  - *Chemistry (`CHEMLIB***`):* `TITRATE`, `KINETICS` (Spencer amine catalysis), `HUCKEL` (Ditchfield HMO), `MOLWT`
  - *Thayer School of Engineering (`ENGINLIB***`):* `RLC`, `BEAM`, `HEAT1D`, `PIPEFLOW` (Wallis)
  - *Biology & Dartmouth Medical School (`BIOLIB***`):* `LOTKA`, `HARDYW`, `ENZYME`, `PHARMK`, `SIR`
  - *Earth Sciences / Geology (`GEOLIB***`):* `RADDATE`, `SEISMO`, `STRIKE`
  - *Sociology & Project IMPRESS (`SOCLIB***`):* `IMPRESS` (Meyers/Davis survey crosstab), `CHISQ`
  - *Economics & Tuck School (`ECONLIB***`):* `LEONTIEF` (`MAT INV`), `ISLM`, `NPVIRR`, `COBWEB`
  - *Psychology (`PSYCHLIB***`):* `SIGDET`, `RESWAG`, `PSYCHOPH` (Baird)
  - *Classics, Languages & Philosophy (`LANGLIB***`):* `LATIN` (Waite *Calculi*), `RASSIAS`, `TRUTHTBL` (Gert/Moor), `STYLOM`
  - *Geography (`GEOGLIB***`):* `GRTCIRC` (Huke), `GRAVITY`
  - *Structured SBASIC (`SBASIC***`):* `QUICKSORT`, `MAZE`
  - *Multi-User Conferencing (`CONFLIB***` & `XCALIBER` / `JOIN` / `LIN`):* `XCALIBER***` (`XCALIBUR***` / `X$C***` — Conference `XYZ` "the Con", Arthurian `CAMELOT` with `/SWORD` & `/JOUST`, `KIEWIT` Terminal Room), plus sister conferences `CONFLIB***:FANTASIE` and `CONFLIB***:SPECTRE` (try `XCALIBER`, `JOIN XYZ`, or `LIN XYZ * X$C` at `READY`!)
  - *Baker Library Online Catalog (`BAKER` / `LIBRARY` / `DCIS`):* 1979–1982 BRS/DTSS Pilot terminal catalog with Boolean `AND`/`OR`/`NOT`, `$` truncation, BRS paragraph tags (`.AU.`, `.TI.`, `.DE.`), numbered search sets (`S1 AND S2`), `DISPLAY LONG`/`MARC`, and **BOTH** a 72-volume offline 1981 Dartmouth branch catalog (Baker, Kresge, Feldberg, Dana, Sanborn, Sherman Art, Paddock Music, Special Collections) **AND** a live pre-1983 bridge (`BAKER LIVE` or `LIVE ON`) to Dartmouth College Library's real public Alma SRU server (`01DCL_INST`) returning genuine Dartmouth MARC21 records and shelf holdings!
  - *Dartmouth ALGOL 60 (`ALGOLIB***`):* `PRIMES`, `FACT`, `STATS`, `INTEGRAL`
  - *Dartmouth DXPL / Scientific XPL (`DXPLIB***`):* `HELLO`, `SIEVE`, `EXPRCALC`, `FMSPECT`, `ABLEIO`, `FFT`, `COMPILR`, `DDSPLAY`, `SCRGEN`
  - *Bregman Electronic Music Studio (`MUSLIB***`):* `BREGMAN`, `EARTRAIN` (Sloan CAI ear-training), `FMCHART`, `KLANGSIM` (DXPL wavetable), `SCRIPT`, `SYDSING`

> **Historical Accuracy Note:** While `ge265/src1965/` preserves genuine 1965 Dartmouth GE-265 machine code and library programs, the `dtss/` DXPL compiler, Dartmouth Digital Synthesizer (`SYNTH`), and clean-room departmental libraries (`DXPLIB***`, `MUSLIB***`, `PHYSLIB***`, `CHEMLIB***`, `ENGINLIB***`, `BIOLIB***`, `GEOLIB***`, `SOCLIB***`, `ECONLIB***`, `PSYCHLIB***`, `LANGLIB***`, `GEOGLIB***`) are modern clean-room reconstructions/demonstrations based on published documentation rather than recovered archival artifacts.

### Things to Try (Interactive Walkthroughs)

Launch `python3 dtss.py --demo` (add `--baud 110` for Model 33 Teletype pacing) and try any of the following at `READY`:

#### 1. Play & Visualize Digital Synthesis in the Bregman Studio (`SYNTH`)

When run interactively on macOS/Linux (`afplay`/`aplay`/`paplay`), `PLAY` synthesizes 16-bit PCM WAV files into `~/.dtss/audio/` and plays them live:

```text
SYNTH
STUDY SYDSING           ! Microtonal 2-voice FM/additive study (after Appleton's 1976 piece)
WAVE                    ! Teletype ASCII oscilloscope
SPECTRUM                ! FM Bessel sideband bar chart
PLAY                    ! Synthesize & play audio
TIMBRE BELL
SET FM_INDEX 4.2
PLAY E5                 ! Ring a Chowning/Appleton FM bell
CLEAR
PITCH C4 D4+25C E4-14C G4 C5
RHYTHM 8 8 8 4 2
PLAY                    ! Hear a microtonal Cameron Jones SCRIPT phrase
STORE MYTUNE            ! Save to your DTSS catalog
BYE
```

#### 2. Write, Compile & Run `DXPL` / `Scientific XPL`

```text
/OLD DXPLIB***:EXPRCALC/RUN    ! Recursive-descent arithmetic parser in DXPL
/OLD DXPLIB***:COMPILR/RUN     ! Infix-to-bytecode compiler, disassembler & stack VM
/OLD DXPLIB***:FFT/RUN         ! 16-point Radix-2 Cooley-Tukey FFT in Scientific XPL
/OLD DXPLIB***:DDSPLAY/RUN     ! Direct ABLE/DDS ports 50..58 audio synth (plays WAV!)
/OLD DXPLIB***:SCRGEN/RUN      ! Writes SCRIPT file XPLSCORE via OPEN/OUTPUT(1)/CLOSE
/OLD DXPLIB***:ABLEIO/RUN      ! Virtual NED ABLE 16-bit I/O ports & phase accumulator
/OLD MUSLIB***:KLANGSIM/RUN    ! 12-bit DDS wavetable & ADSR envelope in DXPL
```

Direct ABLE/DDS audio ports (`50`–`58`): `50`=voice, `51`=Hz, `52`=ms, `53`=timbre preset (`0`–`7`), `54`=FM index×10, `55`=mod ratio×100, `56`=gate (`1`=queue note, `0`=clear), `57`=12-bit DAC sample (`-2048..2047`), `58`=render (`1`=render+play WAV, `2`=silent WAV; `READ(58)`=samples). DTSS catalog I/O supports `OPEN(ch, filename[, 'R'|'W'|'A'])`, `OUTPUT(ch) = expr;`, `LINE = INPUT(ch);`, `MORE(ch)`, and `CLOSE(ch)`.

Or write and compile your own (`COMPILE` creates an `OBJECT` file that blocks `LIST`, just like Kiewit's DTSS):

```text
NEW TESTXPL
SYSTEM XPL
100 DECLARE TRUE LITERALLY '1';
110 DECLARE I FIXED;
120 DO I = 1 TO 6;
130   OUTPUT = '2^' || I || ' = ' || SHL(1, I);
140 END;
150 EOF
COMPILE
LIST
RUN
```

#### 3. Tour Dartmouth's Departments with `/` Command Sequences

- **Physics & Astronomy (`PHYSLIB***`):**
  - `/OLD PHYSLIB***:WHDWARF/RUN` — 40 Eridani B gravitational redshift (`23.45 km/s`, honoring Gary Wegner)
  - `/OLD PHYSLIB***:SCHROD/RUN` — 1D quantum well wavefunctions $|\psi_n(x)|^2$ (Project COEXIST)
  - `/OLD PHYSLIB***:WAVES/RUN` — Two-slit diffraction/interference ASCII fringe plot
- **Chemistry (`CHEMLIB***`):**
  - `/OLD CHEMLIB***:MOLWT/RUN` — Enter `C27H46O` (cholesterol), `C8H10N4O2` (caffeine), or `NA2SO4`
  - `/OLD CHEMLIB***:KINETICS/RUN` — Amine-catalyzed reaction decay & half-life (honoring Thomas A. Spencer)
  - `/OLD CHEMLIB***:HUCKEL/RUN` — Benzene $\pi$-topology matrix & resonance energy via `MAT` ops (honoring Robert Ditchfield)
- **Engineering, Biology & Geology (`ENGINLIB***`, `BIOLIB***`, `GEOLIB***`):**
  - `/OLD ENGINLIB***:RLC/RUN`, `/OLD ENGINLIB***:HEAT1D/RUN`, `/OLD ENGINLIB***:PIPEFLOW/RUN` (Thayer School / Wallis)
  - `/OLD BIOLIB***:LOTKA/RUN` (predator–prey oscillation), `/OLD BIOLIB***:SIR/RUN` (epidemic curve)
  - `/OLD GEOLIB***:RADDATE/RUN` (C-14, K–Ar & Rb–Sr isochron age dating)
- **Social Sciences, Economics, Math, Psychology, Humanities & Geography:**
  - `/OLD SOCLIB***:IMPRESS/RUN` — Project IMPRESS survey crosstabs & Pearson $\chi^2$
  - `/OLD ECONLIB***:LEONTIEF/RUN` (`MAT INV` input–output), `/OLD MATHLIB***:MARKOV/RUN` (Kemeny & Snell's Land of Oz)
  - `/OLD PSYCHLIB***:RESWAG/RUN` (Rescorla–Wagner learning curve)
  - `/OLD LANGLIB***:LATIN/RUN` (Waite *Calculi*), `/OLD LANGLIB***:RASSIAS/RUN`, `/OLD LANGLIB***:TRUTHTBL/RUN`
  - `/OLD GEOGLIB***:GRTCIRC/RUN` — Great-circle distance & bearing from Hanover, NH (honoring Robert E. Huke)

#### 4. Query Baker Library Offline (1981) or LIVE (`01DCL_INST`)

```text
BAKER
FIND AUTHOR WEGNER
FIND AUTHOR SPENCER
FIND AUTHOR APPLETON
DISPLAY MARC 1
LIVE ON
SET YEAR ALL
FIND AUTHOR WEGNER      ! Queries Dartmouth College Library's live Alma SRU server
BYE
```

#### 5. Kiewit Conferencing, Classic Games, Permissions & Easter Eggs

- `JOIN CAMELOT` — Enter XCaliber (`X$C`) and try `/SWORD`, `/JOUST LANCELOT`, `/WHO`, `/ROOMS`.
- `/OLD STARTREK***/RUN`, `/OLD ADVENT***/RUN`, `/OLD ELIZA***/RUN`, `/OLD SIMLIB***:WORLD/RUN`.
- `EXPLAIN CAT` — Authentic ASCII-art cat easter egg from p. 58 of the 1980 DTSS manual.
- `OLD *431887:HELLO` / `RUN`, `OLD *431887:SECRET,KIEWIT`, or `HELLO` as Kemeny (`431887,KEM`) to unlock `OLD *431887:GRPDEMO`.
- `/OLD BANNER***/RUN` and `/OLD LIBINDEX***/RUN` (search by keyword: `MUSIC`, `WEGNER`, `COEXIST`, `XPL`, `TUCK`).

#### 6. Boot the Real 1965 Bare-Metal GE-265 Machine Code

```bash
python3 ge265.py --tty33
```

Log in as `123456`, choose `BASIC` -> `OLD` -> `PIE   ***` -> `RUN` (or switch via `SYSTEM` -> `ALGOL` -> `OLD ALGHAN***` -> `RUN`) to watch the preserved 1965 Datanet-30 Executive and GE-235 compilers run live at 110 baud.

---

## 3. Native macOS CRT & Model 33 Teletype App (`macOS/DTSSTerminal.xcodeproj`)

A native SwiftUI desktop terminal wrapper that bundles both `dtss.py` (1979/80 DTSS) and `ge265.py` (1965 GE-265) inside a real POSIX pseudoterminal (`forkpty`):

- **5 Era Themes:** `VT100 Green` (P31 phosphor), `P3 Amber`, `Tektronix 4010` storage tube, `IBM P4 White`, and `Model 33 TTY` (72-column tractor-feed paper roll with sprocket holes, tear-off bar, overprinted bold ink, and live print-head carriage).
- **CRT Optics Calibration:** Scanlines, curved glass silhouette, phosphor bloom, corner vignette, 60 Hz micro-flicker, and type size.
- **Hardware Controls & Audio:** `INSTANT` / `300` / `110` baud switch, `PWR`/`ONL`/`TX`/`RX`/`BEL` hardware LEDs, red `BREAK` (`Ctrl-C`) button, guided Tour menu, and procedurally synthesized Model 33 typebox hammer clacks, carriage return ratchet, and brass margin bell.

### Build & Launch on macOS

```bash
xcodegen generate --spec macOS/project.yml --project macOS
xcodebuild -project "macOS/DTSSTerminal.xcodeproj" -scheme DTSSTerminal -configuration Debug -derivedDataPath "macOS/build/DerivedData" build
open "macOS/build/DerivedData/Build/Products/Debug/DTSS Terminal.app"
```

### Launch on Windows & Linux (Zero Dependencies)

A cross-platform desktop-window app (`dtss_app.py`) delivers the same 5 themes (`VT100 Green`, `P3 Amber`, `Tektronix 4010`, `IBM P4 White`, `Model 33 TTY`), live theme switching with `localStorage` persistence, `110`/`300`/`INSTANT` baud pacing, procedural Web Audio Teletype sounds + DDS WAV playback, `TX`/`RX`/`BEL` LEDs, and `1979/80 DTSS` / `1965 GE-265` switching via a local PTY/pipe server in a standalone browser app window:

- **Windows:** Double-click `windows/DTSS Terminal.bat` (or run `powershell -ExecutionPolicy Bypass -File "windows\DTSS Terminal.ps1"`)
- **Linux:** Run `./linux/dtss-terminal.sh` (or `./linux/install-desktop.sh` to install an application launcher icon in `~/.local/share/applications/dtss-terminal.desktop`)
- **Direct Python (Windows / Linux / macOS):** `python3 dtss_app.py` (add `--system ge265`, `--no-demo`, or `--no-open`)

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

---

## Repository Structure

```text
dtss.py              # 1979/1980 DTSS shell emulator CLI entrypoint
dtss_app.py          # Windows / Linux / macOS CRT & Teletype desktop window app
dtss/
  webapp.py          # Localhost HTTP/SSE server & cross-platform PTY/pipe bridge
  webapp_ui.html     # Zero-dependency CRT & Model 33 Teletype web UI
  simon.py           # SIMON executive, LOGIN, EDIT, PERFORM, MAIL, CATALOG
  basic.py           # Dartmouth BASIC (4th-6th Ed.) + SBASIC + MAT + FILE I/O
  algol.py           # 1964 Dartmouth ALGOL 60 interpreter
  xpl.py             # Dartmouth DXPL / XPL / Scientific XPL compiler & interpreter
  music.py           # Bregman Studio Dartmouth Digital Synthesizer (KLANG/SING/SCRIPT)
  fs.py              # Hierarchical :MUD filesystem & dual access permissions
  explain.py         # Online EXPLAIN help tree (including EXPLAIN CAT)
  library.py         # Public program library (***) & sublibraries
  library_70s80s.py  # Late-70s/early-80s games, sims, tools & XCaliber (X$C)
  library_xpl_music.py # DXPLIB*** and MUSLIB*** (Bregman Studio / DDS) libraries
  library_sciences.py  # PHYSLIB***, CHEMLIB***, and expanded MATHLIB*** libraries
  library_eng_bio_geo.py # ENGINLIB***, BIOLIB***, and GEOLIB*** libraries
  library_soc_hum.py   # SOCLIB***, ECONLIB***, PSYCHLIB***, LANGLIB***, GEOGLIB***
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

macOS/               # Native SwiftUI macOS app (DTSSTerminal.xcodeproj)
windows/             # Windows .bat and PowerShell launchers for DTSS Terminal
linux/               # Linux launcher & .desktop installer scripts
```

## Historical Sources & Credits

- **Dartmouth College (1964–1982):** John G. Kemeny, Thomas E. Kurtz, Stephen J. Garland, Emily Fayen, and the Kiewit Computation Center staff who created DTSS, BASIC, Dartmouth ALGOL, and the Baker Library Online Catalog.
- **Archival Materials:** [Bitsavers (`pdf/dartmouth/`)](https://bitsavers.org/pdf/dartmouth/) and [`larsbrinkhoff/dtss-backup`](https://github.com/larsbrinkhoff/dtss-backup) (preserving the 1965 `dtss.dartmouth.edu` GE-265 source listings and compiler images).
- **Live Catalog Integration:** Dartmouth College Library's public Alma SRU endpoint (`01DCL_INST`), queried read-only when `BAKER LIVE` or `--live-catalog` is used.

## License

Original emulator code is released under the [MIT License](LICENSE). Preserved 1965 Dartmouth historical source files under `ge265/src1965/` remain historical archival works of Dartmouth College; see [LICENSE](LICENSE) for details.
