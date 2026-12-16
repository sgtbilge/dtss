"""Curated DTSS Public Program Library (:DLIBRARY / ***) and Sublibraries.

Populates:
- Main library (***): CCNEWS***, DOCUMENT***, SUBLIBS***, NEWFILE***,
  LIBINDEX***, SUGGEST***, SBINDENT***, BATNUM***, BANDIT***, BLACK1***,
  DIGITS***, FOOTBALL***, LIFE***, MATDEMO***
- SCODELIB***: Listable source code for every compiled library program
- BASICLIB***: Compiled BASIC subprogram library (DATESUBS)
- GAMES***: Classic 1972 DTSS games
- MATHLIB***: Dartmouth BASIC matrix & numerical programs
- ALGOLIB***: 1964 Dartmouth ALGOL 60 demonstration programs
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from dtss.basic import compile_basic
from dtss.fs import DTSSFile, DTSSFileSystem
from dtss.library_70s80s import (
    ADVENT_SRC,
    BANNER_SRC,
    CIVILW_SRC,
    CURVEFIT_SRC,
    DFT_SRC,
    ELIZA_SRC,
    FANTASIE_SRC,
    FINANCE_SRC,
    HAMURABI_SRC,
    HANGMAN_SRC,
    KING_SRC,
    KWIC_SRC,
    LUNAR79_SRC,
    MASTER_SRC,
    MAZE_SRC,
    OREGON_SRC,
    QUEUE_SRC,
    QUICKSORT_SRC,
    REGRESS_SRC,
    RUNOFF_SRC,
    SPECTRE_SRC,
    STARTREK_SRC,
    WORLD_SRC,
    WUMPUS_SRC,
    XCALIBER_SRC,
)
from dtss.library_xpl_music import (
    DXPL_ABLEIO_SRC,
    DXPL_EXPRCALC_SRC,
    DXPL_FMSPECT_SRC,
    DXPL_HELLO_SRC,
    DXPL_SIEVE_SRC,
    MUSLIB_BREGMAN_TEXT,
    MUSLIB_EARTRAIN_SRC,
    MUSLIB_FMCHART_SRC,
    MUSLIB_KLANGSIM_SRC,
    MUSLIB_SCRIPT_TEXT,
    MUSLIB_SYDSING_TEXT,
)
from dtss.library_sciences import (
    CHEM_HUCKEL_SRC,
    CHEM_KINETICS_SRC,
    CHEM_MOLWT_SRC,
    CHEM_TITRATE_SRC,
    MATH_MARKOV_SRC,
    MATH_MONTEPI_SRC,
    MATH_RK4ODE_SRC,
    PHYS_ORBIT_SRC,
    PHYS_SCHROD_SRC,
    PHYS_WAVES_SRC,
    PHYS_WHDWARF_SRC,
)
from dtss.library_eng_bio_geo import (
    BIO_ENZYME_SRC,
    BIO_GENET_SRC,
    BIO_LOTKA_SRC,
    BIO_PHARM_SRC,
    BIO_SIR_SRC,
    ENG_BEAM_SRC,
    ENG_FLUID_SRC,
    ENG_HEAT_SRC,
    ENG_RLC_SRC,
    GEO_DIP_SRC,
    GEO_RADDATE_SRC,
    GEO_SEISM_SRC,
)
from dtss.library_soc_hum import (
    ECON_COBWEB_SRC,
    ECON_ISLM_SRC,
    ECON_LEONTIEF_SRC,
    ECON_NPV_SRC,
    GEOG_GRAVITY_SRC,
    GEOG_GRTCIRC_SRC,
    LANG_FRENCH_SRC,
    LANG_LATIN_SRC,
    LANG_STYLOM_SRC,
    LANG_TRUTH_SRC,
    PSYCH_FECHNER_SRC,
    PSYCH_RESWAG_SRC,
    PSYCH_SDT_SRC,
    SOC_CHI2_SRC,
    SOC_IMPRESS_SRC,
)

# ----------------------------------------------------------------------
# System News & Documentation (DATA files)
# ----------------------------------------------------------------------

CCNEWS_TEXT = """KIEWIT COMPUTATION CENTER - DARTMOUTH COLLEGE - HANOVER, N.H.
DTSS INCORPORATED -- SYSTEM NEWS BULLETIN (31 OCT 79)
================================================================

1. DTSS RELEASE 1979/1980 ONLINE
   Simple Monitor (SIMON) now supports full CATALOG options,
   command sequences (/OLD PROG/RUN), PERFORM scripts (.SIGNON.),
   SBASIC structured statements (DO WHILE/LOOP, IF/THEN/ELSE/CONTINUE),
   Dartmouth ALGOL 60 (SYSTEM ALGOL), and Dartmouth DXPL / Scientific XPL
   (SYSTEM DXPL).

2. PUBLIC PROGRAM LIBRARY (***)
   Run LIBINDEX*** to search the public program library by keyword.
   Compiled library programs cannot be LISTed directly; their readable
   source code is available in sublibrary SCODELIB*** (for example:
   OLD SCODELIB***:DATESUBS). Departmental sublibraries include
   MATHLIB***, PHYSLIB***, CHEMLIB***, ENGINLIB***, BIOLIB***, GEOLIB***,
   SOCLIB***, ECONLIB***, PSYCHLIB***, LANGLIB***, GEOGLIB***, ALGOLIB***,
   DXPLIB***, and MUSLIB***.

3. DEMO USER ACCOUNTS ON THIS INSTALLATION
   431887 / KEM   (John G. Kemeny - Group 43188, Operator)
   431882 / KUR   (Thomas E. Kurtz - Group 43188, Librarian)
   123456 / STU   (Dartmouth Student - Group 12345)
   GUEST  / GUE   (Visiting Guest)
   000001 / OPR   (Kiewit Operator)

   Try cross-user file permissions! User 431887 has saved:
     OLD *431887:HELLO          (PUBLIC access)
     OLD *431887:GRPDEMO        (GROUP 43188 access only)
     OLD *431887:SECRET,KIEWIT  (Password-protected FETCH access)

4. MULTI-USER CONFERENCING & BAKER LIBRARY ONLINE CATALOG
   Type XCALIBER, JOIN XYZ, or LIN XYZ * X$C (or OLD XCALIBER*** / RUN)
   to enter Kiewit multi-user conferencing, Camelot, Fantasie, and Spectre.
   Type LIBRARY or BAKER (or BAKER LIVE) to search Dartmouth College's
   1979-1982 Baker Library Online Catalog (BRS Pilot & Live NhD SRU).
   Type SYNTH (or SCRIPT, DDS, MUSIC) to launch the Bregman Electronic
   Music Studio / Dartmouth Digital Synthesizer (KLANG, SING, SCRIPT).

5. NEED HELP?
   Type EXPLAIN TOPICS, EXPLAIN COMMANDS, EXPLAIN XCALIBER, EXPLAIN BAKER,
   or EXPLAIN CAT. To leave a suggestion for Kiewit staff, RUN SUGGEST***.
"""

DOCUMENT_TEXT = """DTSS DOCUMENTATION AND TECHNICAL MEMORANDA (1972-1980)
======================================================

PUB. 1059  DTSS System Programming Reference Manual (31 OCT 79)
TM001      User's Guide to the Dartmouth Time-Sharing System
TM009      Multiple Terminal Programming (LINK / JOIN)
TM041      The CATALOG Command and Options
TM059      DTSS Executive Interface (MME Calls & Traps)
BASIC      BASIC Sixth Edition & SBASIC Structured Extensions
ALGOL      Dartmouth ALGOL Compiler Notes (S. J. Garland, 1964/65)
DXPL       DTSS XPL / Scientific XPL Systems Language (System Code 14)
DDS        Dartmouth Digital Synthesizer & SCRIPT (Bregman Studio)
BOOK       G. M. Bull, "The Dartmouth Time-Sharing System" (1980)

ONLINE HELP:
  Type 'EXPLAIN TOPICS' for interactive online documentation.
  Type 'OLD LIBINDEX***' then 'RUN' to search library programs.
  Type 'CATALOG OF ***' to list the main public library.
"""

SUBLIBS_TEXT = """DTSS PUBLIC PROGRAM SUBLIBRARIES (1979-1982)
============================================

SCODELIB***  Source code versions of compiled library programs
BASICLIB***  BASIC subprogram libraries (e.g. BASICLIB***:DATESUBS)
GAMES***     Classic games (STARTREK, WUMPUS, ADVENT, HAMURABI, OREGON,
             ELIZA, HANGMAN, MASTER, CIVILW, BATNUM, BANDIT, BLACK1,
             DIGITS, FOOTBALL, LIFE)
SIMLIB***    Simulations (WORLD [Limits to Growth], LUNAR79, KING, QUEUE)
TEXTLIB***   Text & printer tools (RUNOFF, BANNER, KWIC)
MATHLIB***   Matrix algebra, FFT, finance, Markov, RK4 ODE & Monte Carlo
             (MATDEMO, SOLVE, CURVEFIT, DFT, REGRESS, FINANCE, MARKOV, RK4ODE, MONTEPI)
PHYSLIB***   Physics & Astronomy (Project COEXIST: SCHROD, WAVES, ORBIT, WHDWARF)
CHEMLIB***   Chemistry (TITRATE, KINETICS, HUCKEL, MOLWT)
ENGINLIB***  Thayer School of Engineering (RLC, BEAM, HEAT1D, PIPEFLOW)
BIOLIB***    Biology & Medical School (LOTKA, HARDYW, ENZYME, PHARMK, SIR)
GEOLIB***    Earth Sciences / Geology (RADDATE, SEISMO, STRIKE)
SOCLIB***    Sociology & Project IMPRESS (IMPRESS, CHISQ)
ECONLIB***   Economics & Tuck School (LEONTIEF, ISLM, NPVIRR, COBWEB)
PSYCHLIB***  Psychology (SIGDET, RESWAG, PSYCHOPH)
LANGLIB***   Classics, Languages & Philosophy (LATIN, RASSIAS, TRUTHTBL, STYLOM)
GEOGLIB***   Geography (GRTCIRC, GRAVITY)
SBASIC***    Structured BASIC examples (QUICKSORT, MAZE)
CONFLIB***   Multi-user conferences (XCALIBER / X$C, FANTASIE, SPECTRE)
ALGOLIB***   Dartmouth ALGOL 60 programs (PRIMES, FACT, STATS, INTEGRAL)
DXPLIB***    Dartmouth DXPL / Scientific XPL (HELLO, SIEVE, EXPRCALC, FMSPECT, ABLEIO)
MUSLIB***    Bregman Electronic Music Studio & DDS (BREGMAN, EARTRAIN, FMCHART, KLANGSIM, SCRIPT, SYDSING)

EXAMPLES:
  CATALOG OF GAMES***
  OLD STARTREK***
  OLD XCALIBER***
  OLD CONFLIB***:FANTASIE
  OLD SIMLIB***:WORLD
  OLD TEXTLIB***:RUNOFF
  OLD MATHLIB***:DFT
  OLD SBASIC***:QUICKSORT
  OLD SCODELIB***:STARTREK
"""

NEWFILE_TEXT = """RECENT ADDITIONS TO THE DTSS PUBLIC PROGRAM LIBRARY (1979-1982)
===============================================================

15 JAN 81  BAKER / LIBRARY       Dartmouth Baker Library Online Catalog (BRS Pilot)
15 JAN 81  SYNTH / SCRIPT / DDS  Bregman Studio Dartmouth Digital Synthesizer
15 JAN 81  DXPLIB***             Dartmouth DXPL / Scientific XPL compiler & demos
15 JAN 81  MUSLIB***             Bregman Electronic Music Studio & SCRIPT scores
15 JAN 81  PHYSLIB***            Physics & Astronomy (SCHROD, WAVES, ORBIT, WHDWARF)
15 JAN 81  CHEMLIB***            Dartmouth Chemistry (TITRATE, KINETICS, HUCKEL, MOLWT)
15 JAN 81  MATHLIB***            Added MARKOV, RK4ODE, and MONTEPI
15 JAN 81  ENGINLIB***           Thayer Engineering (RLC, BEAM, HEAT1D, PIPEFLOW)
15 JAN 81  BIOLIB***             Biology & Medical School (LOTKA, HARDYW, ENZYME, PHARMK, SIR)
15 JAN 81  GEOLIB***             Earth Sciences (RADDATE, SEISMO, STRIKE)
15 JAN 81  SOCLIB***             Project IMPRESS & Sociology (IMPRESS, CHISQ)
15 JAN 81  ECONLIB***            Economics & Tuck School (LEONTIEF, ISLM, NPVIRR, COBWEB)
15 JAN 81  PSYCHLIB***           Psychology (SIGDET, RESWAG, PSYCHOPH)
15 JAN 81  LANGLIB***            Classics, Languages & Philosophy (LATIN, RASSIAS, TRUTHTBL, STYLOM)
15 JAN 81  GEOGLIB***            Geography (GRTCIRC, GRAVITY)
15 JAN 81  CONFLIB***:XCALIBER   XCaliber (X$C) Conference XYZ & Camelot chat
15 JAN 81  CONFLIB***:FANTASIE   Fantasie sister DTSS conference room
15 JAN 81  CONFLIB***:SPECTRE    Spectre late-night dial-up conference
15 JAN 81  GAMES***:STARTREK     Star Trek galaxy tactical game
15 JAN 81  GAMES***:WUMPUS       Hunt the Wumpus (20-room dodecahedron)
15 JAN 81  GAMES***:ADVENT       Kiewit Cavern text adventure
15 JAN 81  GAMES***:HAMURABI     Govern ancient Sumeria (10-year sim)
15 JAN 81  GAMES***:OREGON       The Oregon Trail (1978 edition)
15 JAN 81  GAMES***:ELIZA        DOCTOR / ELIZA psychotherapist
15 JAN 81  SIMLIB***:WORLD       Limits to Growth world dynamics model
15 JAN 81  TEXTLIB***:RUNOFF     DTSS RUNOFF document formatter
15 JAN 81  TEXTLIB***:BANNER     Line-printer block-letter banner tool
15 JAN 81  MATHLIB***:CURVEFIT   Least-squares fit via MAT TRN & MAT INV
15 JAN 81  MATHLIB***:DFT        Discrete Fourier Transform spectrum
15 JAN 81  MATHLIB***:FINANCE    Tuck School loan amortization schedule
15 JAN 81  SBASIC***:QUICKSORT   Structured SBASIC Quicksort demo
31 OCT 79  BASICLIB***:DATESUBS  Date conversion subprogram library
31 OCT 79  SBINDENT***           Indenter for BASIC/SBASIC programs
"""

# ----------------------------------------------------------------------
# Classic DTSS Library Programs (Dartmouth BASIC / SBASIC)
# ----------------------------------------------------------------------

LIBINDEX_SRC = """100 'NAME: LIBINDEX***
110 'BY: Kiewit Computation Center Staff
120 'DESCRIPTION: Keyword search over the DTSS Public Program Library
130 PRINT "FOR INSTRUCTIONS, TYPE A '?' AFTER 'ENTER KEYWORDS'"
140 PRINT "ENTER KEYWORDS ";
150 LINPUT K$
160 LET K$ = UCASE$(K$)
170 IF K$ = "" OR K$ = "STOP" THEN 600
180 IF K$ <> "?" THEN 260
190 PRINT "LIBINDEX*** TRIES TO FIND ALL FILES IN THE PUBLIC PROGRAM"
200 PRINT "LIBRARY WHICH PERTAIN TO PARTICULAR TOPICS."
210 PRINT "ENTER A KEYWORD (E.G. GAME, DATE, MATRIX, ALGOL, INDENT, NEWS)."
220 PRINT "TO STOP THIS PROGRAM, PUSH RETURN OR TYPE STOP."
230 PRINT
240 GOTO 140
260 PRINT CHR$(34); K$; CHR$(34)
270 RESTORE
280 LET F = 0
290 READ N$, D$
300 IF N$ = "END" THEN 360
310 IF POS(UCASE$(N$ & " " & D$), K$, 1) = 0 THEN 290
320 PRINT N$; TAB(24); D$
330 LET F = F + 1
340 GOTO 290
360 IF F = 0 THEN PRINT "NO MATCHING LIBRARY ENTRIES FOUND."
370 PRINT
380 GOTO 140
400 DATA "CCNEWS***", "KIEWIT SYSTEM NEWS AND ANNOUNCEMENTS"
405 DATA "DOCUMENT***", "LIST OF DTSS MANUALS AND TECHNICAL MEMORANDA"
410 DATA "SUBLIBS***", "DIRECTORY OF PUBLIC SUBLIBRARIES"
415 DATA "NEWFILE***", "RECENT ADDITIONS TO THE PROGRAM LIBRARY"
420 DATA "LIBINDEX***", "KEYWORD SEARCH OF THE PUBLIC PROGRAM LIBRARY"
425 DATA "SUGGEST***", "COMMUNICATIONS GAP? LEAVE A SUGGESTION FOR KIEWIT"
430 DATA "SBINDENT***", "BRINGS OUT THE STRUCTURE OF SBASIC/BASIC PROGRAMS BY INDENTATION"
435 DATA "BASICLIB***:DATESUBS", "SUBPROGRAMS FOR PROCESSING DATE STRINGS"
440 DATA "BATNUM***", "NIM STRATEGY GAME AGAINST THE COMPUTER (GAMES***)"
445 DATA "BANDIT***", "ONE-ARMED BANDIT SLOT MACHINE GAME (GAMES***)"
450 DATA "BLACK1***", "LAS VEGAS BLACKJACK GAME (GAMES***)"
455 DATA "DIGITS***", "PATTERN RECOGNITION NUMBER GUESSING GAME (GAMES***)"
460 DATA "FOOTBALL***", "DARTMOUTH COLLEGE FOOTBALL SIMULATION (GAMES***)"
465 DATA "LIFE***", "CONWAY'S GAME OF LIFE CELLULAR AUTOMATON (GAMES***)"
466 DATA "STARTREK***", "STAR TREK GALAXY TACTICAL SIMULATION (GAMES***)"
467 DATA "WUMPUS***", "HUNT THE WUMPUS IN A 20-ROOM CAVE (GAMES***)"
468 DATA "ADVENT***", "KIEWIT CAVERN TEXT ADVENTURE GAME (GAMES***)"
469 DATA "HAMURABI***", "GOVERN ANCIENT SUMERIA FOR 10 YEARS (GAMES***)"
470 DATA "OREGON***", "THE OREGON TRAIL WAGON SIMULATION (GAMES***)"
471 DATA "ELIZA***", "DOCTOR / ELIZA ROGERIAN PSYCHOTHERAPIST (GAMES***)"
472 DATA "HANGMAN***", "TELETYPE WORD GUESSING GAME (GAMES***)"
473 DATA "MASTER***", "MASTERMIND / BAGELS 4-DIGIT CODE BREAKER (GAMES***)"
474 DATA "CIVILW***", "CIVIL WAR HISTORICAL BATTLE SIMULATION (GAMES***)"
475 DATA "SIMLIB***:WORLD", "MEADOWS LIMITS TO GROWTH WORLD DYNAMICS (1970-2050)"
476 DATA "SIMLIB***:LUNAR79", "APOLLO LUNAR MODULE LANDER IN SBASIC"
477 DATA "SIMLIB***:KING", "ISLAND KINGDOM ECOLOGY & ECONOMY SIMULATOR"
478 DATA "SIMLIB***:QUEUE", "M/M/1 KIEWIT TIMESHARING QUEUEING ANALYSIS"
479 DATA "RUNOFF***", "DTSS RUNOFF DOCUMENT FORMATTER (TEXTLIB***)"
480 DATA "BANNER***", "BIG BLOCK-LETTER LINE-PRINTER BANNER (TEXTLIB***)"
481 DATA "TEXTLIB***:KWIC", "KEY-WORD-IN-CONTEXT LIBRARY TITLE INDEXER"
482 DATA "MATDEMO***", "DARTMOUTH BASIC MAT MATRIX ALGEBRA DEMO (MATHLIB***)"
483 DATA "MATHLIB***:SOLVE", "SOLVE LINEAR EQUATIONS A*X=B USING MAT INV"
484 DATA "MATHLIB***:CURVEFIT", "QUADRATIC LEAST-SQUARES FIT USING MAT TRN & MAT INV"
485 DATA "MATHLIB***:DFT", "DISCRETE FOURIER TRANSFORM SPECTRUM ANALYZER"
486 DATA "MATHLIB***:REGRESS", "IMPRESS STATISTICAL SUMMARY & LINEAR REGRESSION"
487 DATA "MATHLIB***:FINANCE", "TUCK BUSINESS SCHOOL LOAN AMORTIZATION SCHEDULE"
488 DATA "SBASIC***:QUICKSORT", "STRUCTURED SBASIC ITERATIVE QUICKSORT DEMO"
489 DATA "SBASIC***:MAZE", "STRUCTURED SBASIC RANDOM ASCII MAZE GENERATOR"
490 DATA "XCALIBER***", "XCALIBER (X$C) CONFERENCE XYZ & CAMELOT CHAT (CONFLIB***)"
491 DATA "CONFLIB***:FANTASIE", "FANTASIE SISTER DTSS MULTI-USER CONFERENCE"
492 DATA "CONFLIB***:SPECTRE", "SPECTRE LATE-NIGHT DIAL-UP DTSS CONFERENCE"
493 DATA "BAKER / LIBRARY", "DARTMOUTH BAKER LIBRARY ONLINE CATALOG (BRS PILOT & LIVE SRU)"
494 DATA "ALGOLIB***:PRIMES", "SIEVE OF ERATOSTHENES IN 1964 DARTMOUTH ALGOL"
495 DATA "ALGOLIB***:FACT", "RECURSIVE FACTORIAL PROCEDURE IN DARTMOUTH ALGOL"
496 DATA "ALGOLIB***:STATS", "MEAN AND STD DEV USING ALGOL DATA/READATA"
497 DATA "ALGOLIB***:INTEGRAL", "SIMPSON'S RULE NUMERICAL INTEGRATION IN ALGOL"
498 DATA "DXPLIB***:HELLO", "INTRO TO DARTMOUTH DXPL (XPL) SYSTEMS LANGUAGE"
499 DATA "DXPLIB***:SIEVE", "SIEVE OF ERATOSTHENES USING XPL BIT(1) ARRAY"
500 DATA "DXPLIB***:EXPRCALC", "RECURSIVE-DESCENT EXPRESSION PARSER IN DXPL"
501 DATA "DXPLIB***:FMSPECT", "SCIENTIFIC XPL FM SYNTHESIS WAVEFORM GENERATOR"
502 DATA "DXPLIB***:ABLEIO", "NED ABLE 16-BIT I/O PORT & DDS PHASE ACCUMULATOR"
503 DATA "MUSLIB***:BREGMAN", "BREGMAN ELECTRONIC MUSIC STUDIO & DDS OVERVIEW"
504 DATA "MUSLIB***:EARTRAIN", "SLOAN CAI MUSICAL INTERVAL & RATIO TRAINER"
505 DATA "MUSLIB***:FMCHART", "DDS FM SIDEBAND & MICROTONAL TUNING CALCULATOR"
506 DATA "MUSLIB***:KLANGSIM", "CAMERON JONES KLANG/SING WAVETABLE IN DXPL"
507 DATA "MUSLIB***:SCRIPT", "CAMERON JONES ALPHANUMERIC SCRIPT TWO-VOICE SCORE"
508 DATA "MUSLIB***:SYDSING", "BREGMAN STUDIO MICROTONAL STUDY (APPLETON 1976)"
509 DATA "SYNTH / SCRIPT / DDS", "INTERACTIVE DARTMOUTH DIGITAL SYNTHESIZER STUDIO"
510 DATA "PHYSLIB***:SCHROD", "1D QUANTUM PARTICLE-IN-A-BOX (PROJECT COEXIST)"
511 DATA "PHYSLIB***:WAVES", "TWO-SLIT INTERFERENCE & DIFFRACTION (COEXIST)"
512 DATA "PHYSLIB***:ORBIT", "SYMPLECTIC KEPLERIAN ORBIT INTEGRATOR"
513 DATA "PHYSLIB***:WHDWARF", "WHITE DWARF GRAVITATIONAL REDSHIFT & LOG(G) (WEGNER)"
514 DATA "CHEMLIB***:TITRATE", "WEAK ACID / STRONG BASE TITRATION CURVE & PH PLOT"
515 DATA "CHEMLIB***:KINETICS", "FIRST-ORDER / AMINE-CATALYZED KINETICS (SPENCER)"
516 DATA "CHEMLIB***:HUCKEL", "HUCKEL MOLECULAR ORBITAL PI-ENERGIES VIA MAT OPS"
517 DATA "CHEMLIB***:MOLWT", "CHEMICAL FORMULA PARSER & MOLAR MASS CALCULATOR"
518 DATA "MATHLIB***:MARKOV", "KEMENY & SNELL FINITE MARKOV CHAIN (LAND OF OZ)"
519 DATA "MATHLIB***:RK4ODE", "4TH-ORDER RUNGE-KUTTA ODE SOLVER (KREIDER)"
520 DATA "MATHLIB***:MONTEPI", "MONTE CARLO PI & GAMBLER'S RUIN PROBABILITY (SNELL)"
521 DATA "ENGINLIB***:RLC", "THAYER SERIES RLC RESONANCE & AC BODE RESPONSE"
522 DATA "ENGINLIB***:BEAM", "THAYER SIMPLY-SUPPORTED BEAM SHEAR & DEFLECTION"
523 DATA "ENGINLIB***:HEAT1D", "THAYER 1D FINITE-DIFFERENCE HEAT CONDUCTION"
524 DATA "ENGINLIB***:PIPEFLOW", "THAYER PIPE REYNOLDS NUMBER & DARCY DROP (WALLIS)"
525 DATA "BIOLIB***:LOTKA", "LOTKA-VOLTERRA PREDATOR-PREY POPULATION DYNAMICS"
526 DATA "BIOLIB***:HARDYW", "HARDY-WEINBERG EQUILIBRIUM & NATURAL SELECTION"
527 DATA "BIOLIB***:ENZYME", "MICHAELIS-MENTEN ENZYME KINETICS & LINEWEAVER-BURK"
528 DATA "BIOLIB***:PHARMK", "DARTMOUTH MEDICAL MULTI-DOSE PHARMACOKINETICS"
529 DATA "BIOLIB***:SIR", "KERMACK-MCKENDRICK SIR EPIDEMIC MODEL"
530 DATA "GEOLIB***:RADDATE", "RADIOMETRIC AGE DATING (C-14, K-AR, RB-SR)"
531 DATA "GEOLIB***:SEISMO", "SEISMIC P/S TRAVEL-TIME EPICENTRAL DISTANCE"
532 DATA "GEOLIB***:STRIKE", "STRUCTURAL GEOLOGY 3-POINT STRIKE & DIP"
533 DATA "SOCLIB***:IMPRESS", "PROJECT IMPRESS SOCIAL SCIENCE SURVEY ANALYZER"
534 DATA "SOCLIB***:CHISQ", "2X2 CONTINGENCY TABLE CHI-SQUARE & CRAMER'S V"
535 DATA "ECONLIB***:LEONTIEF", "3-SECTOR LEONTIEF INPUT-OUTPUT VIA MAT INV"
536 DATA "ECONLIB***:ISLM", "KEYNESIAN IS-LM MACROECONOMIC EQUILIBRIUM"
537 DATA "ECONLIB***:NPVIRR", "TUCK SCHOOL CAPITAL BUDGETING NPV & IRR"
538 DATA "ECONLIB***:COBWEB", "SUPPLY-AND-DEMAND COBWEB PRICE DYNAMICS"
539 DATA "PSYCHLIB***:SIGDET", "SIGNAL DETECTION THEORY D-PRIME & BETA"
540 DATA "PSYCHLIB***:RESWAG", "RESCORLA-WAGNER ASSOCIATIVE LEARNING CURVE"
541 DATA "PSYCHLIB***:PSYCHOPH", "WEBER-FECHNER VS STEVENS POWER LAW (BAIRD)"
542 DATA "LANGLIB***:LATIN", "DARTMOUTH CLASSICS LATIN MORPHOLOGY (CALCULI)"
543 DATA "LANGLIB***:RASSIAS", "DARTMOUTH FRENCH RASSIAS VERB CONJUGATION DRILL"
544 DATA "LANGLIB***:TRUTHTBL", "DARTMOUTH PHILOSOPHY PROPOSITIONAL TRUTH TABLE"
545 DATA "LANGLIB***:STYLOM", "HUMANITIES COMPUTING TEXT STYLOMETRY (CALCULI)"
546 DATA "GEOGLIB***:GRTCIRC", "GREAT-CIRCLE DISTANCE & BEARING FROM HANOVER (HUKE)"
547 DATA "GEOGLIB***:GRAVITY", "SPATIAL GRAVITY TRADE INTERACTION MODEL"
599 DATA "END", "END"
600 END
"""

SUGGEST_SRC = """100 'NAME: SUGGEST***
110 'DESCRIPTION: Interactive Kiewit Computation Center Suggestion Box
120 PRINT "KIEWIT COMPUTATION CENTER -- DTSS SUGGESTION BOX"
130 PRINT "PLEASE ENTER YOUR SUGGESTION (BLANK LINE TO FINISH):"
140 LET C = 0
150 LINPUT L$
160 IF L$ = "" THEN 200
170 LET C = C + 1
180 GOTO 150
200 IF C = 0 THEN 240
210 PRINT
220 PRINT "THANK YOU! YOUR "; C; " LINE SUGGESTION HAS BEEN LOGGED ON "; DAT$; " AT "; CLK$; "."
230 GOTO 260
240 PRINT "NO SUGGESTION RECORDED."
260 END
"""

SBINDENT_SRC = """100 'NAME: SBINDENT***
110 'DESCRIPTION: Indents structured BASIC/SBASIC programs (Sec. 3.8.1 of DTSS 1980)
120 PRINT "Source file, output file--";
130 INPUT S$, O$
140 FILE #1: S$
150 FILE #2: O$
160 IF MORE #2 THEN 180
170 GOTO 210
180 PRINT "Scratch output file "; O$; " before running SBINDENT***."
190 STOP
210 LET IND = 0
220 DO WHILE MORE #1
230 LINPUT #1: L$
240 LET P = POS(L$, " ", 1)
250 IF P = 0 THEN 380
260 LET N$ = SEG$(L$, 1, P)
270 LET B$ = SEG$(L$, P + 1, LEN(L$))
280 DO WHILE LEN(B$) > 0 AND SEG$(B$, 1, 1) = " "
290 LET B$ = SEG$(B$, 2, LEN(B$))
300 LOOP
310 LET U$ = UCASE$(B$)
320 IF U$ = "LOOP" OR U$ = "ELSE" OR U$ = "CONTINUE" OR U$ = "DEFEND" OR SEG$(U$, 1, 4) = "NEXT" THEN LET IND = MAX(0, IND - 3)
330 PRINT #2: N$; SPACE$(IND); B$
340 IF SEG$(U$, 1, 2) = "DO" OR SEG$(U$, 1, 3) = "FOR" OR U$ = "THEN" OR U$ = "ELSE" OR SEG$(U$, 1, 6) = "DEFINE" THEN LET IND = IND + 3
350 GOTO 400
380 PRINT #2: L$
400 LOOP
410 END
"""

DATESUBS_SRC = """100 'NAME: BASICLIB***:DATESUBS
110 'BY: Pearson, Smith, Loomis, and Luehrmann (DTSS 1980 Sec. 3.8.2)
120 'DESCRIPTION: A BASIC library file of subprograms for handling date strings.
130 'INSTRUCTIONS: Include LIBRARY "BASICLIB***:DATESUBS" in your program.
140 '  DATCON   - Converts MM/DD/YY to YYMMDD
150 '  DATEXP   - Converts YYMMDD to MM/DD/YY
160 '  DATEFORM - Converts MM/DD/YY to DD MMM YY
170 '  WEEKDAY  - Returns day of week for MM/DD/YY
180 '
1000 SUB "DATCON": D$, B$
1010 IF LEN(D$) = 8 THEN 1040
1020 LET B$ = "ERROR"
1030 GOTO 1050
1040 LET B$ = SEG$(D$, 7, 8) & SEG$(D$, 1, 2) & SEG$(D$, 4, 5)
1050 SUB END
1100 SUB "DATEXP": K$, M$
1110 IF LEN(K$) = 6 THEN 1140
1120 LET M$ = "ERROR"
1130 GOTO 1150
1140 LET M$ = SEG$(K$, 3, 4) & "/" & SEG$(K$, 5, 6) & "/" & SEG$(K$, 1, 2)
1150 SUB END
1200 SUB "DATEFORM": M$, E$
1210 LET MO = VAL(SEG$(M$, 1, 2))
1220 LET DA$ = SEG$(M$, 4, 5)
1230 LET YR$ = SEG$(M$, 7, 8)
1240 LET MS$ = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC"
1250 IF MO < 1 OR MO > 12 THEN LET E$ = "ERROR" ELSE LET E$ = DA$ & " " & SEG$(MS$, (MO - 1) * 3 + 1, MO * 3) & " " & YR$
1260 SUB END
1300 SUB "WEEKDAY": M$, W$
1310 LET MO = VAL(SEG$(M$, 1, 2))
1320 LET DA = VAL(SEG$(M$, 4, 5))
1330 LET YR = 1900 + VAL(SEG$(M$, 7, 8))
1340 IF MO < 3 THEN LET MO = MO + 12
1350 IF MO > 12 THEN LET YR = YR - 1
1360 LET K = YR - 100 * INT(YR / 100)
1370 LET J = INT(YR / 100)
1380 LET H = (DA + INT(13 * (MO + 1) / 5) + K + INT(K / 4) + INT(J / 4) + 5 * J) MOD 7
1390 IF H = 0 THEN LET W$ = "Saturday"
1400 IF H = 1 THEN LET W$ = "Sunday"
1410 IF H = 2 THEN LET W$ = "Monday"
1420 IF H = 3 THEN LET W$ = "Tuesday"
1430 IF H = 4 THEN LET W$ = "Wednesday"
1440 IF H = 5 THEN LET W$ = "Thursday"
1450 IF H = 6 THEN LET W$ = "Friday"
1460 SUB END
"""

BATNUM_SRC = """100 'NAME: BATNUM***
110 'DESCRIPTION: Classic Dartmouth Battle of Numbers (Nim) - 1972 DTSS Library
120 PRINT "THIS PROGRAM IS A 'BATTLE OF NUMBERS' GAME, WHERE THE"
130 PRINT "COMPUTER IS YOUR OPPONENT."
140 PRINT
150 PRINT "ENTER PILE SIZE";
160 INPUT N
170 IF N < 1 THEN 150
180 PRINT "ENTER WIN OPTION - 1 TO TAKE LAST, 2 TO AVOID LAST";
190 INPUT M
200 IF M <> 1 AND M <> 2 THEN 180
210 PRINT "ENTER MIN AND MAX DRAW (E.G. 1, 3)";
220 INPUT A, B
230 IF A < 1 OR B < A THEN 210
240 PRINT "ENTER START OPTION - 1 COMPUTER FIRST, 2 YOU FIRST";
250 INPUT S
260 IF S = 2 THEN 400
300 'COMPUTER MOVE
310 LET Q = N
320 IF M = 2 THEN LET Q = N - 1
330 IF M = 1 AND N <= B THEN 370
340 IF M = 2 AND N <= A THEN 380
350 LET C = A + B
360 LET P = Q - C * INT(Q / C)
362 IF P < A THEN LET P = A
364 IF P > B THEN LET P = B
366 GOTO 385
370 LET P = N
372 GOTO 385
380 LET P = N
385 LET N = N - P
390 PRINT "COMPUTER TAKES "; P; " AND LEAVES "; N
392 IF N <= 0 THEN 500
400 'PLAYER MOVE
410 PRINT "YOUR MOVE";
420 INPUT P
430 IF P < A OR P > B OR P > N THEN 460
440 LET N = N - P
445 PRINT "YOU TAKE "; P; " AND LEAVE "; N
450 IF N <= 0 THEN 540
455 GOTO 300
460 PRINT "ILLEGAL MOVE -- PICK BETWEEN "; A; " AND "; MIN(B, N)
470 GOTO 410
500 IF M = 1 THEN PRINT "COMPUTER WINS!" ELSE PRINT "CONGRATULATIONS, YOU WIN!"
510 GOTO 580
540 IF M = 1 THEN PRINT "CONGRATULATIONS, YOU WIN!" ELSE PRINT "COMPUTER WINS!"
580 PRINT "PLAY AGAIN (1=YES, 0=NO)";
590 INPUT R
600 IF R = 1 THEN 150
610 END
"""

BANDIT_SRC = """100 'NAME: BANDIT***
110 'DESCRIPTION: Classic Dartmouth One-Armed Bandit Slot Machine (1972 Library)
120 RANDOMIZE
130 DIM S$(6)
140 LET S$(1) = "CHERRY"
150 LET S$(2) = "LEMON "
160 LET S$(3) = "ORANGE"
170 LET S$(4) = "PLUM  "
180 LET S$(5) = "BELL  "
190 LET S$(6) = "BAR   "
200 LET B = 100
210 PRINT "WELCOME TO THE KIEWIT ONE-ARMED BANDIT!"
220 PRINT "YOU START WITH $100. ENTER BET (0 TO QUIT)."
230 PRINT
240 IF B <= 0 THEN 480
250 PRINT "BALANCE: $"; B; "  YOUR BET";
260 INPUT W
270 IF W = 0 THEN 500
280 IF W < 0 OR W > B THEN 250
290 LET R1 = INT(RND * 6) + 1
300 LET R2 = INT(RND * 6) + 1
310 LET R3 = INT(RND * 6) + 1
320 PRINT "  [ "; S$(R1); " ]  [ "; S$(R2); " ]  [ "; S$(R3); " ]"
330 IF R1 = 6 AND R2 = 6 AND R3 = 6 THEN 410
340 IF R1 = R2 AND R2 = R3 THEN 430
350 IF R1 = 1 AND R2 = 1 THEN 450
360 IF R1 = 1 THEN 460
370 LET B = B - W
380 PRINT "SORRY, YOU LOSE $"; W
390 GOTO 240
410 LET P = W * 20
415 PRINT "*** JACKPOT! THREE BARS! YOU WIN $"; P; " ***"
420 LET B = B + P
425 GOTO 240
430 LET P = W * 5
435 PRINT "THREE OF A KIND! YOU WIN $"; P
440 LET B = B + P
445 GOTO 240
450 LET P = W * 2
455 PRINT "TWO CHERRIES! YOU WIN $"; P
458 LET B = B + P
459 GOTO 240
460 PRINT "ONE CHERRY! YOU BREAK EVEN."
465 GOTO 240
480 PRINT "YOU ARE BROKE! BETTER LUCK NEXT TIME."
490 END
500 PRINT "YOU LEAVE WITH $"; B; ". THANKS FOR PLAYING!"
510 END
"""

BLACK1_SRC = """100 'NAME: BLACK1***
110 'DESCRIPTION: Las Vegas Blackjack - 1972 DTSS Program Library
120 RANDOMIZE
130 LET BANK = 500
140 PRINT "DARTMOUTH LAS VEGAS BLACKJACK (BLACK1***)"
150 PRINT "YOU HAVE $500. ENTER BET (0 TO QUIT)."
160 IF BANK <= 0 THEN 500
170 PRINT
180 PRINT "BANK: $"; BANK; "  BET";
190 INPUT BET
200 IF BET = 0 THEN 510
210 IF BET < 1 OR BET > BANK THEN 180
220 LET P = 0
230 LET PA = 0
240 LET D = 0
250 LET DA = 0
260 GOSUB 600
270 LET P = P + V
272 IF V = 11 THEN LET PA = PA + 1
275 LET C1$ = C$
280 GOSUB 600
290 LET P = P + V
292 IF V = 11 THEN LET PA = PA + 1
295 LET C2$ = C$
298 IF P > 21 AND PA > 0 THEN LET P = P - 10
299 IF P > 21 AND PA > 0 THEN LET PA = PA - 1
300 GOSUB 600
310 LET D = D + V
312 IF V = 11 THEN LET DA = DA + 1
315 LET D1$ = C$
320 GOSUB 600
330 LET D = D + V
332 IF V = 11 THEN LET DA = DA + 1
335 LET D2$ = C$
340 PRINT "DEALER SHOWS: "; D1$
350 PRINT "YOUR HAND:    "; C1$; "  "; C2$; "  (TOTAL = "; P; ")"
355 IF P = 21 THEN 440
360 PRINT "HIT (H) OR STAND (S)";
370 INPUT A$
380 LET A$ = UCASE$(SEG$(A$, 1, 1))
390 IF A$ = "S" THEN 440
400 IF A$ <> "H" THEN 360
410 GOSUB 600
412 LET P = P + V
414 IF V = 11 THEN LET PA = PA + 1
416 IF P > 21 AND PA > 0 THEN LET P = P - 10
418 IF P > 21 AND PA > 0 THEN LET PA = PA - 1
420 PRINT "YOU DRAW: "; C$; "  (TOTAL = "; P; ")"
425 IF P > 21 THEN 480
430 GOTO 360
440 PRINT "DEALER HAS: "; D1$; "  "; D2$; "  (TOTAL = "; D; ")"
445 DO WHILE D < 17
450 GOSUB 600
452 LET D = D + V
454 IF V = 11 THEN LET DA = DA + 1
456 IF D > 21 AND DA > 0 THEN LET D = D - 10
458 IF D > 21 AND DA > 0 THEN LET DA = DA - 1
460 PRINT "DEALER DRAWS: "; C$; "  (TOTAL = "; D; ")"
465 LOOP
470 IF D > 21 OR P > D THEN 490
472 IF P = D THEN PRINT "PUSH! BET RETURNED."
474 IF P = D THEN 160
480 PRINT "DEALER WINS! YOU LOSE $"; BET
485 LET BANK = BANK - BET
488 GOTO 160
490 PRINT "YOU WIN $"; BET; "!"
495 LET BANK = BANK + BET
498 GOTO 160
500 PRINT "OUT OF FUNDS! GAME OVER."
505 END
510 PRINT "FINAL BANK: $"; BANK; ". GOODBYE!"
515 END
600 'DRAW A CARD
610 LET R = INT(RND * 13) + 1
620 IF R = 1 THEN LET C$ = "ACE"
622 IF R = 1 THEN LET V = 11
624 IF R = 1 THEN RETURN
630 IF R >= 2 AND R <= 10 THEN LET C$ = STR$(R)
632 IF R >= 2 AND R <= 10 THEN LET V = R
634 IF R >= 2 AND R <= 10 THEN RETURN
640 IF R = 11 THEN LET C$ = "JACK"
642 IF R = 12 THEN LET C$ = "QUEEN"
644 IF R = 13 THEN LET C$ = "KING"
646 LET V = 10
648 RETURN
"""

DIGITS_SRC = """100 'NAME: DIGITS***
110 'DESCRIPTION: Pattern-recognition guessing game (1972 DTSS Library Guide p. 36)
120 DIM T(3, 3)
130 PRINT "DIGITS*** -- CAN THE COMPUTER OUTGUESS YOUR RANDOM DIGITS?"
140 PRINT "ENTER A SEQUENCE OF 0, 1, OR 2 (TYPE -1 TO STOP)."
150 LET W = 0
160 LET L = 0
170 LET P = 0
180 FOR I = 1 TO 15
190 'PREDICT MOST FREQUENT NEXT DIGIT AFTER P
200 LET G = 0
210 IF T(P, 1) > T(P, G) THEN LET G = 1
220 IF T(P, 2) > T(P, G) THEN LET G = 2
230 PRINT "ROUND "; I; " -- YOUR DIGIT (0, 1, OR 2)";
240 INPUT X
250 IF X < 0 THEN 330
260 IF X > 2 THEN 230
270 PRINT "  COMPUTER GUESSED "; G;
280 IF G = X THEN PRINT " -- COMPUTER RIGHT!" ELSE PRINT " -- YOU FOOLED IT!"
290 IF G = X THEN LET W = W + 1 ELSE LET L = L + 1
300 LET T(P, X) = T(P, X) + 1
310 LET P = X
320 NEXT I
330 PRINT
340 PRINT "FINAL SCORE: COMPUTER "; W; ", YOU "; L
350 END
"""

FOOTBALL_SRC = """100 'NAME: FOOTBALL***
110 'DESCRIPTION: Classic Dartmouth College Football Simulation
120 RANDOMIZE
130 PRINT "DARTMOUTH FOOTBALL -- BIG GREEN VS. YALE"
140 PRINT "PLAYS: 1=RUN, 2=SHORT PASS, 3=LONG PASS, 4=PUNT, 5=FIELD GOAL, 0=QUIT"
150 LET DSCORE = 0
160 LET YSCORE = 0
170 LET YD = 20
180 LET DN = 1
190 LET TOGO = 10
200 LET QTR = 1
210 PRINT
220 PRINT "QTR "; QTR; "  DARTMOUTH "; DSCORE; " - YALE "; YSCORE
230 PRINT "BALL ON "; YD; " YD LINE.  DOWN "; DN; ", "; TOGO; " TO GO."
240 PRINT "YOUR PLAY (1-5, 0=QUIT)";
250 INPUT P
260 IF P = 0 THEN 500
270 IF P = 4 THEN 420
280 IF P = 5 THEN 450
290 IF P = 1 THEN LET G = INT(RND * 11) - 2
300 IF P = 2 THEN LET G = INT(RND * 16) - 1
302 IF P = 2 AND RND < 0.35 THEN LET G = 0
310 IF P = 3 THEN LET G = INT(RND * 35) + 5
312 IF P = 3 AND RND < 0.55 THEN LET G = 0
320 PRINT "GAIN OF "; G; " YARDS."
330 LET YD = YD + G
340 IF YD >= 100 THEN 400
350 LET TOGO = TOGO - G
360 IF TOGO <= 0 THEN LET DN = 1
362 IF TOGO <= 0 THEN LET TOGO = 10
364 IF TOGO <= 0 THEN PRINT "FIRST DOWN DARTMOUTH!"
366 IF TOGO > 0 THEN LET DN = DN + 1
370 IF DN <= 4 THEN 230
380 PRINT "TURNOVER ON DOWNS! YALE DRIVES..."
385 GOTO 430
400 PRINT "*** TOUCHDOWN DARTMOUTH! (+7) ***"
405 LET DSCORE = DSCORE + 7
410 GOTO 430
420 PRINT "PUNT! YALE TAKES OVER..."
430 IF RND < 0.35 THEN LET YSCORE = YSCORE + 7
432 IF RND < 0.35 THEN PRINT "YALE SCORES A TOUCHDOWN!"
435 LET YD = 20
436 LET DN = 1
437 LET TOGO = 10
438 LET QTR = QTR + 1
440 IF QTR <= 4 THEN 210
445 GOTO 500
450 IF YD >= 65 AND RND < 0.7 THEN 460
455 PRINT "FIELD GOAL MISSED!"
458 GOTO 430
460 PRINT "*** FIELD GOAL IS GOOD! (+3) ***"
465 LET DSCORE = DSCORE + 3
468 GOTO 430
500 PRINT
510 PRINT "FINAL SCORE: DARTMOUTH "; DSCORE; " - YALE "; YSCORE
520 END
"""

LIFE_SRC = """100 'NAME: LIFE***
110 'DESCRIPTION: Conway's Game of Life (Glider Demo) in Dartmouth BASIC
120 DIM A(10, 14), B(10, 14)
130 MAT A = ZER(10, 14)
140 'SEED A GLIDER
150 LET A(2, 3) = 1
160 LET A(3, 4) = 1
170 LET A(4, 2) = 1
180 LET A(4, 3) = 1
190 LET A(4, 4) = 1
200 PRINT "CONWAY'S GAME OF LIFE -- GLIDER (HOW MANY GENERATIONS)";
210 INPUT GMAX
220 IF GMAX < 1 THEN LET GMAX = 4
230 FOR G = 0 TO GMAX
240 PRINT "GENERATION "; G
250 FOR R = 1 TO 10
260 LET L$ = ""
270 FOR C = 1 TO 14
280 IF A(R, C) = 1 THEN LET L$ = L$ & "*" ELSE LET L$ = L$ & "."
290 NEXT C
300 PRINT L$
310 NEXT R
320 PRINT
330 MAT B = ZER(10, 14)
340 FOR R = 1 TO 10
350 FOR C = 1 TO 14
360 LET N = 0
370 FOR DR = -1 TO 1
380 FOR DC = -1 TO 1
390 IF DR = 0 AND DC = 0 THEN 420
400 LET RR = R + DR
402 LET CC = C + DC
405 IF RR >= 1 AND RR <= 10 AND CC >= 1 AND CC <= 14 THEN LET N = N + A(RR, CC)
420 NEXT DC
425 NEXT DR
430 IF A(R, C) = 1 AND (N = 2 OR N = 3) THEN LET B(R, C) = 1
440 IF A(R, C) = 0 AND N = 3 THEN LET B(R, C) = 1
450 NEXT C
455 NEXT R
460 MAT A = B
470 NEXT G
480 END
"""

MATDEMO_SRC = """100 'NAME: MATDEMO***
110 'DESCRIPTION: Dartmouth BASIC 4th/6th Ed. MAT Matrix Algebra Demonstration
120 DIM A(3, 3), B(3, 3), C(3, 3), T(3, 3)
130 MAT READ A(3, 3)
140 DATA 2, 1, 1, 1, 3, 2, 1, 0, 0
150 PRINT "ORIGINAL MATRIX A:"
160 MAT PRINT A
170 MAT T = TRN(A)
180 PRINT "TRANSPOSE TRN(A):"
190 MAT PRINT T
200 MAT B = INV(A)
210 PRINT "INVERSE INV(A):   (DETERMINANT DET = "; DET; ")"
220 MAT PRINT B
230 MAT C = A * B
240 PRINT "VERIFICATION A * INV(A) = IDENTITY:"
250 MAT PRINT C
260 END
"""

SOLVE_SRC = """100 'NAME: MATHLIB***:SOLVE
110 'DESCRIPTION: Solves A*X = B linear system using Dartmouth MAT INV
120 DIM A(3, 3), AI(3, 3), B(3, 1), X(3, 1)
130 MAT READ A(3, 3)
140 MAT READ B(3, 1)
150 DATA 3, 2, -1, 2, -2, 4, -1, 0.5, -1
160 DATA 1, -2, 0
170 MAT AI = INV(A)
180 MAT X = AI * B
190 PRINT "SOLUTION TO 3X + 2Y - Z = 1, 2X - 2Y + 4Z = -2, -X + 0.5Y - Z = 0:"
200 PRINT "DET(A) = "; DET
210 PRINT "X = "; X(1, 1); "  Y = "; X(2, 1); "  Z = "; X(3, 1)
220 END
"""

# ----------------------------------------------------------------------
# 1964 Dartmouth ALGOL 60 Programs (ALGOLIB***)
# ----------------------------------------------------------------------

ALGOL_PRIMES_SRC = """10 BEGIN
20   COMMENT SIEVE OF ERATOSTHENES IN 1964 DARTMOUTH ALGOL;
30   INTEGER N, I, J, COUNT;
40   BOOLEAN ARRAY PRIME[2:100];
50   N := 100;
60   FOR I := 2 STEP 1 UNTIL N DO PRIME[I] := TRUE;
70   FOR I := 2 STEP 1 UNTIL 10 DO
80     IF PRIME[I] THEN
90       FOR J := I * I STEP I UNTIL N DO PRIME[J] := FALSE;
100  PRINT("PRIMES UP TO 100 (DARTMOUTH ALGOL 60):");
110  COUNT := 0;
120  FOR I := 2 STEP 1 UNTIL N DO
130    IF PRIME[I] THEN
140      BEGIN
150        PRINT("", I, "");
160        COUNT := COUNT + 1;
170        IF COUNT - (COUNT \\ 10) * 10 = 0 THEN PRINT("")
180      END;
190  PRINT("");
200  PRINT("TOTAL PRIMES FOUND =", "", COUNT)
210 END
"""

ALGOL_FACT_SRC = """10 BEGIN
20   COMMENT RECURSIVE FACTORIAL IN 1964 DARTMOUTH ALGOL;
30   INTEGER I;
40   INTEGER PROCEDURE FACT(N); VALUE N; INTEGER N;
50     FACT := IF N <= 1 THEN 1 ELSE N * FACT(N - 1);
60   PRINT(" N              N!");
70   FOR I := 1 STEP 1 UNTIL 10 DO
80     PRINT(I, FACT(I))
90 END
"""

ALGOL_STATS_SRC = """10 BEGIN
20   COMMENT DARTMOUTH ALGOL DATA / READATA AND BUILT-INS DEMO;
30   DATA SAMPLES := 12.5, 14.0, 11.8, 15.2, 13.5, 1.4$1;
40   INTEGER I, N;
50   REAL SUM, SUMSQ, MEAN, SD;
60   ARRAY X[1:6];
70   N := 6;
80   SUM := 0.0;
90   SUMSQ := 0.0;
100  FOR I := 1 STEP 1 UNTIL N DO
110    BEGIN
120      READATA(SAMPLES, X[I]);
130      SUM := SUM + X[I];
140      SUMSQ := SUMSQ + X[I] ^ 2
150    END;
160  MEAN := SUM / N;
170  SD := SQRT(SUMSQ / N - MEAN ^ 2);
180  PRINT("SAMPLES:", N);
190  PRINT("MEAN   =", "", MEAN);
200  PRINT("STD DEV=", "", SD)
210 END
"""

ALGOL_INTEGRAL_SRC = """10 BEGIN
20   COMMENT SIMPSON'S RULE INTEGRATION OF SIN(X) FROM 0 TO PI;
30   REAL PROCEDURE F(X); VALUE X; REAL X;
40     F := SIN(X);
50   REAL A, B, H, SUM, PI;
60   INTEGER I, N;
70   PI := 4.0 * ARCTAN(1.0);
80   A := 0.0;
90   B := PI;
100  N := 100;
110  H := (B - A) / N;
120  SUM := F(A) + F(B);
130  FOR I := 1 STEP 1 UNTIL N - 1 DO
140    SUM := SUM + (IF (I - (I \\ 2) * 2) = 1 THEN 4.0 ELSE 2.0) * F(A + I * H);
150  PRINT("INTEGRAL OF SIN(X) FROM 0 TO PI =", "", SUM * H / 3.0)
160 END
"""


def _ensure_sublib(fs: DTSSFileSystem, name: str) -> DTSSFile:
    if name not in fs.library.entries or not fs.library.entries[name].is_catalog:
        fs.library.entries[name] = DTSSFile(
            name=name,
            is_catalog=True,
            unprotected="CSR",
            protected="COSRA",
            is_library=True,
        )
    return fs.library.entries[name]


def _add_lib_program(
    target_cat: DTSSFile,
    scodelib: DTSSFile,
    name: str,
    source: str,
    *,
    system: str = "BASIC",
    compiled_in_main: bool = True,
    description: str = "",
) -> None:
    # Always place listable source in SCODELIB***
    scodelib.entries[name] = DTSSFile(
        name=name,
        content=source,
        system=system,
        unprotected="RL",
        protected="RWAL",
        compiled=False,
        is_library=True,
        owner_user="DLIBRARY",
        description=description,
    )

    if compiled_in_main and system in ("BASIC", "SBASIC"):
        obj = compile_basic(source)
        target_cat.entries[name] = DTSSFile(
            name=name,
            content=source,
            system=system,
            unprotected="RXC",
            protected="RWAXC",
            compiled=True,
            compiled_data=obj,
            is_library=True,
            owner_user="DLIBRARY",
            description=description,
        )
    else:
        target_cat.entries[name] = DTSSFile(
            name=name,
            content=source,
            system=system,
            unprotected="RL",
            protected="RWAL",
            compiled=False,
            is_library=True,
            owner_user="DLIBRARY",
            description=description,
        )


def populate_library(fs: DTSSFileSystem) -> None:
    """Ensure all curated DTSS public library and sublibrary files exist."""
    scodelib = _ensure_sublib(fs, "SCODELIB")
    basiclib = _ensure_sublib(fs, "BASICLIB")
    games = _ensure_sublib(fs, "GAMES")
    simlib = _ensure_sublib(fs, "SIMLIB")
    textlib = _ensure_sublib(fs, "TEXTLIB")
    mathlib = _ensure_sublib(fs, "MATHLIB")
    sbasiclib = _ensure_sublib(fs, "SBASIC")
    conflib = _ensure_sublib(fs, "CONFLIB")
    algolib = _ensure_sublib(fs, "ALGOLIB")
    dxplib = _ensure_sublib(fs, "DXPLIB")
    muslib = _ensure_sublib(fs, "MUSLIB")
    physlib = _ensure_sublib(fs, "PHYSLIB")
    chemlib = _ensure_sublib(fs, "CHEMLIB")
    enginlib = _ensure_sublib(fs, "ENGINLIB")
    biolib = _ensure_sublib(fs, "BIOLIB")
    geolib = _ensure_sublib(fs, "GEOLIB")
    soclib = _ensure_sublib(fs, "SOCLIB")
    econlib = _ensure_sublib(fs, "ECONLIB")
    psychlib = _ensure_sublib(fs, "PSYCHLIB")
    langlib = _ensure_sublib(fs, "LANGLIB")
    geoglib = _ensure_sublib(fs, "GEOGLIB")

    # Information / News files (listable DATA files)
    info_files: List[Tuple[str, str, str]] = [
        ("CCNEWS", CCNEWS_TEXT, "Kiewit Computation Center System News"),
        ("DOCUMENT", DOCUMENT_TEXT, "List of DTSS Manuals and Technical Memoranda"),
        ("SUBLIBS", SUBLIBS_TEXT, "List of DTSS Public Sublibraries"),
        ("NEWFILE", NEWFILE_TEXT, "Recent Additions to the Program Library"),
    ]
    for name, content, desc in info_files:
        fs.library.entries[name] = DTSSFile(
            name=name,
            content=content,
            system="DATA",
            unprotected="RL",
            protected="RWAL",
            is_library=True,
            owner_user="DLIBRARY",
            description=desc,
        )

    # Core compiled utilities in *** (source in SCODELIB***)
    _add_lib_program(fs.library, scodelib, "LIBINDEX", LIBINDEX_SRC, system="BASIC", compiled_in_main=True)
    _add_lib_program(fs.library, scodelib, "SUGGEST", SUGGEST_SRC, system="BASIC", compiled_in_main=True)
    _add_lib_program(fs.library, scodelib, "SBINDENT", SBINDENT_SRC, system="SBASIC", compiled_in_main=True)

    # Subprogram library BASICLIB***:DATESUBS (compiled; source in SCODELIB***:DATESUBS)
    _add_lib_program(basiclib, scodelib, "DATESUBS", DATESUBS_SRC, system="BASIC", compiled_in_main=True)

    # Classic 1972-1982 Games (available in both GAMES*** and main *** library!)
    for name, src in [
        ("BATNUM", BATNUM_SRC),
        ("BANDIT", BANDIT_SRC),
        ("BLACK1", BLACK1_SRC),
        ("DIGITS", DIGITS_SRC),
        ("FOOTBALL", FOOTBALL_SRC),
        ("LIFE", LIFE_SRC),
        ("STARTREK", STARTREK_SRC),
        ("WUMPUS", WUMPUS_SRC),
        ("ADVENT", ADVENT_SRC),
        ("HAMURABI", HAMURABI_SRC),
        ("OREGON", OREGON_SRC),
        ("ELIZA", ELIZA_SRC),
        ("HANGMAN", HANGMAN_SRC),
        ("MASTER", MASTER_SRC),
        ("CIVILW", CIVILW_SRC),
    ]:
        _add_lib_program(games, scodelib, name, src, system="BASIC", compiled_in_main=True)
        fs.library.entries[name] = games.entries[name]

    # Late-70s / Early-80s Simulations (SIMLIB***)
    for name, src, sys_name in [
        ("WORLD", WORLD_SRC, "BASIC"),
        ("LUNAR79", LUNAR79_SRC, "SBASIC"),
        ("KING", KING_SRC, "BASIC"),
        ("QUEUE", QUEUE_SRC, "BASIC"),
    ]:
        _add_lib_program(simlib, scodelib, name, src, system=sys_name, compiled_in_main=False)

    # Late-70s Text Processing & Line-Printer Utilities (TEXTLIB*** + top-level shortcuts)
    for name, src, top_level in [
        ("RUNOFF", RUNOFF_SRC, True),
        ("BANNER", BANNER_SRC, True),
        ("KWIC", KWIC_SRC, False),
    ]:
        _add_lib_program(textlib, scodelib, name, src, system="BASIC", compiled_in_main=False)
        if top_level:
            fs.library.entries[name] = textlib.entries[name]

    # Math, Matrix, Signal Processing & Finance (MATHLIB***)
    _add_lib_program(mathlib, scodelib, "MATDEMO", MATDEMO_SRC, system="BASIC", compiled_in_main=False)
    fs.library.entries["MATDEMO"] = mathlib.entries["MATDEMO"]
    for name, src in [
        ("SOLVE", SOLVE_SRC),
        ("CURVEFIT", CURVEFIT_SRC),
        ("DFT", DFT_SRC),
        ("REGRESS", REGRESS_SRC),
        ("FINANCE", FINANCE_SRC),
        ("MARKOV", MATH_MARKOV_SRC),
        ("RK4ODE", MATH_RK4ODE_SRC),
        ("MONTEPI", MATH_MONTEPI_SRC),
    ]:
        _add_lib_program(mathlib, scodelib, name, src, system="BASIC", compiled_in_main=False)

    # Structured SBASIC Showcase (SBASIC***)
    for name, src in [
        ("QUICKSORT", QUICKSORT_SRC),
        ("MAZE", MAZE_SRC),
    ]:
        _add_lib_program(sbasiclib, scodelib, name, src, system="SBASIC", compiled_in_main=False)

    # Multi-User Conferencing (CONFLIB*** + top-level XCALIBER*** / XCALIBUR*** / X$C***)
    for name, src in [
        ("XCALIBER", XCALIBER_SRC),
        ("FANTASIE", FANTASIE_SRC),
        ("SPECTRE", SPECTRE_SRC),
    ]:
        _add_lib_program(conflib, scodelib, name, src, system="BASIC", compiled_in_main=True)
    fs.library.entries["XCALIBER"] = conflib.entries["XCALIBER"]
    fs.library.entries["XCALIBUR"] = conflib.entries["XCALIBER"]
    fs.library.entries["X$C"] = conflib.entries["XCALIBER"]
    fs.library.entries["FANTASIE"] = conflib.entries["FANTASIE"]
    fs.library.entries["SPECTRE"] = conflib.entries["SPECTRE"]

    # 1964 Dartmouth ALGOL programs
    for name, src in [
        ("PRIMES", ALGOL_PRIMES_SRC),
        ("FACT", ALGOL_FACT_SRC),
        ("STATS", ALGOL_STATS_SRC),
        ("INTEGRAL", ALGOL_INTEGRAL_SRC),
    ]:
        _add_lib_program(algolib, scodelib, name, src, system="ALGOL", compiled_in_main=False)

    # Dartmouth DXPL / Scientific XPL programs (DXPLIB***)
    for name, src, desc in [
        ("HELLO", DXPL_HELLO_SRC, "Introduction to Dartmouth DXPL (XPL)"),
        ("SIEVE", DXPL_SIEVE_SRC, "Sieve of Eratosthenes using XPL BIT(1) array"),
        ("EXPRCALC", DXPL_EXPRCALC_SRC, "Recursive-descent expression evaluator in DXPL"),
        ("FMSPECT", DXPL_FMSPECT_SRC, "Scientific XPL FM waveform & timbre generator"),
        ("ABLEIO", DXPL_ABLEIO_SRC, "NED ABLE virtual I/O port & DDS phase accumulator"),
    ]:
        _add_lib_program(dxplib, scodelib, name, src, system="DXPL", compiled_in_main=False, description=desc)

    # Bregman Electronic Music Studio & Dartmouth Digital Synthesizer (MUSLIB***)
    for name, src, sys_name, desc in [
        ("BREGMAN", MUSLIB_BREGMAN_TEXT, "DATA", "Bregman Electronic Music Studio & DDS overview"),
        ("EARTRAIN", MUSLIB_EARTRAIN_SRC, "BASIC", "Sloan CAI music ear-training & ratio tutor"),
        ("FMCHART", MUSLIB_FMCHART_SRC, "BASIC", "DDS FM sideband & microtonal tuning calculator"),
        ("KLANGSIM", MUSLIB_KLANGSIM_SRC, "DXPL", "Cameron Jones KLANG/SING 12-bit wavetable in DXPL"),
        ("SCRIPT", MUSLIB_SCRIPT_TEXT, "DATA", "Two-voice Cameron Jones SCRIPT score"),
        ("SYDSING", MUSLIB_SYDSING_TEXT, "DATA", "Microtonal DDS study inspired by The Sydsing Camklang"),
    ]:
        if sys_name == "DATA":
            muslib.entries[name] = DTSSFile(
                name=name,
                content=src,
                system="DATA",
                unprotected="RL",
                protected="RWAL",
                is_library=True,
                owner_user="DLIBRARY",
                description=desc,
            )
        else:
            _add_lib_program(muslib, scodelib, name, src, system=sys_name, compiled_in_main=False, description=desc)

    # Dartmouth Physics & Astronomy (PHYSLIB***)
    for name, src, desc in [
        ("SCHROD", PHYS_SCHROD_SRC, "1D quantum particle-in-a-box (Project COEXIST)"),
        ("WAVES", PHYS_WAVES_SRC, "Two-slit wave interference & diffraction (COEXIST)"),
        ("ORBIT", PHYS_ORBIT_SRC, "Symplectic Keplerian orbit integrator"),
        ("WHDWARF", PHYS_WHDWARF_SRC, "White dwarf gravitational redshift & log(g)"),
    ]:
        _add_lib_program(physlib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Dartmouth Chemistry (CHEMLIB***)
    for name, src, desc in [
        ("TITRATE", CHEM_TITRATE_SRC, "Weak acid / strong base titration curve & pH plot"),
        ("KINETICS", CHEM_KINETICS_SRC, "First-order & amine-catalyzed reaction kinetics"),
        ("HUCKEL", CHEM_HUCKEL_SRC, "Huckel MO pi-energies & resonance via MAT ops"),
        ("MOLWT", CHEM_MOLWT_SRC, "Molecular formula parser & molar mass calculator"),
    ]:
        _add_lib_program(chemlib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Thayer School of Engineering (ENGINLIB***)
    for name, src, desc in [
        ("RLC", ENG_RLC_SRC, "Series RLC resonance & AC Bode response"),
        ("BEAM", ENG_BEAM_SRC, "Simply-supported beam shear, moment & deflection"),
        ("HEAT1D", ENG_HEAT_SRC, "1D explicit finite-difference heat conduction"),
        ("PIPEFLOW", ENG_FLUID_SRC, "Pipe Reynolds number, Darcy f & pressure drop"),
    ]:
        _add_lib_program(enginlib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Biology & Dartmouth Medical School (BIOLIB***)
    for name, src, desc in [
        ("LOTKA", BIO_LOTKA_SRC, "Lotka-Volterra predator-prey dynamics"),
        ("HARDYW", BIO_GENET_SRC, "Hardy-Weinberg equilibrium & natural selection"),
        ("ENZYME", BIO_ENZYME_SRC, "Michaelis-Menten enzyme kinetics & Lineweaver-Burk"),
        ("PHARMK", BIO_PHARM_SRC, "1-compartment multi-dose pharmacokinetics"),
        ("SIR", BIO_SIR_SRC, "Kermack-McKendrick SIR epidemic model"),
    ]:
        _add_lib_program(biolib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Earth Sciences / Geology (GEOLIB***)
    for name, src, desc in [
        ("RADDATE", GEO_RADDATE_SRC, "Radiometric age dating (C-14, K-Ar, Rb-Sr)"),
        ("SEISMO", GEO_SEISM_SRC, "Seismic P/S travel-time epicentral distance"),
        ("STRIKE", GEO_DIP_SRC, "Three-point strike & dip structural geology"),
    ]:
        _add_lib_program(geolib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Sociology, Government & Project IMPRESS (SOCLIB***)
    for name, src, desc in [
        ("IMPRESS", SOC_IMPRESS_SRC, "Project IMPRESS social science survey analyzer"),
        ("CHISQ", SOC_CHI2_SRC, "2x2 contingency chi-square & Cramer's V"),
    ]:
        _add_lib_program(soclib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Economics & Tuck School of Business (ECONLIB***)
    for name, src, desc in [
        ("LEONTIEF", ECON_LEONTIEF_SRC, "3-sector Leontief input-output model via MAT INV"),
        ("ISLM", ECON_ISLM_SRC, "Keynesian IS-LM macroeconomic equilibrium"),
        ("NPVIRR", ECON_NPV_SRC, "Tuck capital budgeting NPV & IRR calculator"),
        ("COBWEB", ECON_COBWEB_SRC, "Supply-and-demand Cobweb price dynamics"),
    ]:
        _add_lib_program(econlib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Psychology (PSYCHLIB***)
    for name, src, desc in [
        ("SIGDET", PSYCH_SDT_SRC, "Signal Detection Theory d-prime & beta"),
        ("RESWAG", PSYCH_RESWAG_SRC, "Rescorla-Wagner associative learning curve"),
        ("PSYCHOPH", PSYCH_FECHNER_SRC, "Weber-Fechner vs. Stevens power law"),
    ]:
        _add_lib_program(psychlib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Classics, Foreign Languages & Philosophy (LANGLIB***)
    for name, src, desc in [
        ("LATIN", LANG_LATIN_SRC, "Dartmouth Classics Latin morphology (Calculi)"),
        ("RASSIAS", LANG_FRENCH_SRC, "French -ER conjugation drill (Rassias method)"),
        ("TRUTHTBL", LANG_TRUTH_SRC, "Propositional logic truth table & tautology check"),
        ("STYLOM", LANG_STYLOM_SRC, "Humanities computing text stylometry analyzer"),
    ]:
        _add_lib_program(langlib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)

    # Geography (GEOGLIB***)
    for name, src, desc in [
        ("GRTCIRC", GEOG_GRTCIRC_SRC, "Great-circle distance & bearing from Hanover, NH"),
        ("GRAVITY", GEOG_GRAVITY_SRC, "Spatial gravity interaction model"),
    ]:
        _add_lib_program(geoglib, scodelib, name, src, system="BASIC", compiled_in_main=False, description=desc)
