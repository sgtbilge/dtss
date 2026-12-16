"""DTSS EXPLAIN online documentation database (Sec. 3.5 & 3.8.3 of DTSS 1980).

Includes authentic hierarchical topics, prefix/fuzzy matching (just like real
DTSS EXPLAIN), and the authentic ASCII-art 'EXPLAIN CAT' easter egg from p. 58
of Gordon Bull's "The Dartmouth Time-Sharing System" (1980).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# Authentic ASCII-art cat easter egg from p. 58 of The Dartmouth Time-Sharing System (1980)!
CAT_EASTER_EGG = r"""
"CAT"
   /\     /\
  /  \---/  \
 (  (@) (@)  )
  (    Y    )
   (-------)
Try
EXPLAIN CATALOG COMMAND
or
EXPLAIN CATALOG MEANING
""".strip("\n")

EXPLAIN_TOPICS: Dict[str, str] = {
    "TOPICS": """"TOPICS"
THE FOLLOWING MAJOR TOPICS ARE AVAILABLE VIA 'EXPLAIN <TOPIC>':

  ACCESS      - FILE ACCESS PERMISSIONS AND PASSWORDS (R,W,A,L,X,C,P,G,F)
  ALGOL       - DARTMOUTH ALGOL COMPILER AND CONVENTIONS
  BACK        - BACKGROUND JOB PROCESSING (BAKMON)
  BAKER       - DARTMOUTH BAKER LIBRARY ONLINE CATALOG (BRS PILOT & LIVE SRU)
  BASIC       - DARTMOUTH BASIC / SBASIC LANGUAGE SUMMARY
  BREGMAN     - BREGMAN ELECTRONIC MUSIC STUDIO & DARTMOUTH DIGITAL SYNTHESIZER
  BRIEF       - BRIEF AND NBRIEF TERMINAL MODES
  BUILD       - CREATING UNNUMBERED FILES
  CALCULATE   - ON-LINE DESK CALCULATOR
  CATALOG     - LISTING SAVED FILES AND OPTIONS (TRY 'EXPLAIN CATALOG COMMAND')
  COMMANDS    - OVERVIEW OF SIMON COMMANDS AND COMMAND SEQUENCES
  COMPILE     - COMPILING SOURCE PROGRAMS TO OBJECT FILES
  DXPL        - DARTMOUTH DXPL / XPL / SCIENTIFIC XPL SYSTEMS LANGUAGE
  EDIT        - THE DARTMOUTH LINE EDITOR (TRY 'EXPLAIN EDIT <FUNC>')
  ENTER       - CHANGING YOUR CURRENT CATALOG
  EXECUTE     - RUNNING A SAVED PROGRAM WITHOUT CHANGING CURRENT FILE
  LIST        - LISTING YOUR CURRENT FILE OR ALTER FILE
  LISTPERM    - WHY A FILE MAY NOT BE LISTED
  MAIL        - SENDING AND READING INTER-USER MAIL
  NOTAVAIL    - WHY A FILE IN ANOTHER CATALOG IS NOT AVAILABLE
  OLD         - CALLING UP A SAVED FILE OR LIBRARY PROGRAM
  PERFORM     - EXECUTING PERFORM COMMAND FILES AND .SIGNON.
  REPLACE     - REPLACING A SAVED FILE
  RUN         - COMPILING AND EXECUTING THE CURRENT FILE
  SAVE        - SAVING THE CURRENT FILE WITH OPTIONAL PASSWORD/ACCESSES
  SAVREP      - DUPLICATE FILENAME ON SAVE (SAVE VS REPLACE)
  SCRATCH     - ERASING THE CURRENT FILE OR A SAVED FILE
  SCRIPT      - CAMERON JONES ALPHANUMERIC MUSIC SCORE NOTATION (SEE SYNTH)
  SUBLIBS     - PUBLIC PROGRAM LIBRARY AND SUBLIBRARIES (***)
  SYNTH       - DARTMOUTH DIGITAL SYNTHESIZER (KLANG, SING, WIND, SCRIPT)
  SYSTEM      - SELECTING A COMPILER SYSTEM (BASIC, SBASIC, ALGOL, DXPL, DATA)
  UNSAVE      - DELETING A SAVED FILE FROM YOUR CATALOG
  XCALIBER    - MULTI-USER CONFERENCING (X$C, CONFERENCE XYZ, CAMELOT)""",

    "COMMANDS": """"COMMANDS"
SIMPLE MONITOR (SIMON) ACCEPTS COMMANDS WHENEVER YOU SEE 'READY' (OR '*' IN
BRIEF MODE). ALL COMMANDS MAY BE ABBREVIATED TO THEIR FIRST THREE LETTERS.

ELEMENTARY COMMANDS:
  NEW <filename>        Create a new empty current file
  OLD <treename>        Copy a saved or library file into your current file
  LIST [line]           List the current file (LISTNH omits header)
  SAVE [name][,pw][;ac] Save a copy of the current file in your catalog
  REPLACE [name]...     Replace an existing saved file with current file
  UNSAVE [name][,pw]    Delete a saved file from your catalog
  RUN [system]          Compile and run the current file (RUNNH omits header)
  SYSTEM <name>         Switch language system (BASIC, SBASIC, ALGOL, DXPL, DATA)
  BYE / GOODBYE         Sign off and disconnect from DTSS
  HELLO                 Sign off and sign on as another user without hanging up

ADDITIONAL COMMANDS:
  SCRATCH [name]        Erase current file (or zero out a saved file)
  RENAME <name>         Change the name of your current file
  BUILD                 Enter unnumbered text (two blank lines exit)
  IGNORE                Discard unsorted line-numbered alterations
  LENGTH                Print length of current file in 36-bit words
  COMPILE               Compile current file into an OBJECT file
  EXECUTE <treename>    Run another program without replacing current file
  CATALOG [options]     List files in a catalog (see EXPLAIN CATALOG COMMAND)
  ENTER <catalog>       Change current catalog (ENTER *MYCAT returns home)
  CREATE <subcatalog>   Create a new subcatalog in your current catalog
  EDIT <function> ...   Edit the current file (type EDIT HELP for functions)
  PERFORM <file>[;args] Execute a PERFORM script file
  EXPLAIN <topic>       Display online documentation
  CALCULATE [expr]      On-line desk calculator
  MAIL [user]           Read or send inter-user mail
  XCALIBER / JOIN <rm>  Enter XCaliber (X$C) multi-user conferencing (or LIN XYZ * X$C)
  BAKER / LIBRARY       Search Baker Library Online Catalog (BRS Pilot & Live SRU)
  SYNTH / SCRIPT / DDS  Launch Bregman Studio Dartmouth Digital Synthesizer
  BACK [file]           Submit a background job (STATUS checks queue)
  BRIEF / NBRIEF        Toggle terse output mode (* prompt)
  FULL / HALF           Toggle full/half duplex mode
  TTY / TIME / USERS    Display terminal status, time, or active user count

COMMAND SEQUENCES:
  Start a line with any non-alphanumeric delimiter (such as /) to execute
  multiple commands on one line, e.g.:  /OLD BATNUM***/RUN""",

    "SAVREP": """"SAVREP"
There is a file saved permanently under your user number having
the same name as that of your current file. If you want to
replace this saved file with your current file, type "REPLACE".
Alternatively, you may change the name of your current file by
typing "RENAME" and then save it with this new name by typing
"SAVE".
Other alternatives include:
1. typing "REPLACE <filename>" which replaces the saved
   copy of <filename> with your current file and does not
   change the name of your current file.
2. typing "SAVE <filename>" which saves a copy of your
   current file with the name <filename> but does not
   change the name of your current file.""",

    "NOTAVAIL": """"NOTAVAIL"
When you receive the message
  "<filename>" IS NOT AVAILABLE; TYPE 'EXPLAIN NOTAVAIL'
you have typed a command of the form
  OLD *<user number>:<filename>
and the file specified by "<filename>" is unavailable for one of
the following reasons:
1. The file is not saved in the specified user catalog.
2. The file is saved in the specified user catalog, but is not
   saved with group, public or fetch permission. For further
   information on permissions for saved files, type
   EXPLAIN ACCESS
3. The file is saved in the specified user catalog with group,
   public or fetch permission available provided the proper password
   is specified. You either did not specify a password in your OLD
   command, or you specified an incorrect password.
4. The user who owns the file is currently modifying it via a
   program or via a REPLACE, SCRATCH, or UNSAVE command.""",

    "LISTPERM": """"LISTPERM"
To list a file, LIST access permission must be available on
the file. As you referenced it in your OLD command, LIST
permission was not granted. (You may have forgotten to
supply a password in your OLD command.) For a complete
explanation of LIST permission, type
  EXPLAIN ACCESS
Also note that it is not possible to LIST a compiled file.
If your file is compiled, and you called it up from the main
program library (you typed something like OLD PROGRAM***) or
from a Kiewit-maintained sublibrary (you typed something
like OLD SUBLIB***:PROGRAM), you may list the non-compiled
version of the file, which is saved in sublibrary
SCODELIB***. For example, to obtain the listable source
code for DATESUBS, type
  OLD SCODELIB***:DATESUBS
and when the computer types READY, type LIST.""",

    "ACCESS": """"ACCESS"
All saved files have two sets of access permissions: unprotected
(available without a password) and protected (available when the
file password is supplied). Access permission letter codes are:

  R - READ:    Examine contents of the file
  W - WRITE:   Modify contents of the file
  A - APPEND:  Add information to the end of the file
  L - LIST:    Allow the file to be LISTed on a terminal
  X - EXECUTE: File is directly executable (compiled object)
  C - COMPILE: Added automatically when a file is compiled
  P - PUBLIC:  Available to any user via OLD *user:file
  G - GROUP:   Available to users sharing the same first 5 chars of user number
  F - FETCH:   Retrievable by programs or commands across catalogs
  S - SHARED:  Permits concurrent shared writing

SAVING WITH PASSWORDS AND ACCESSES:
  SAVE                        Default RWAL without/with password
  SAVE,PASS                   No access without password; RWAL with PASS
  SAVE;P                      Appends P -> RWALP,RWALP
  SAVE MYFILE,PASS;RPL,RWAL   RPL without password; RWAL with PASS
  SAVE,PASS;,RWAL             No access without password; RWAL with PASS

Note: RWA must appear in at least one access set.""",

    "SCRATCH": """"SCRATCH"
The SCRATCH command erases the current version of your file.
After you type SCRATCH, both your current file and alter
file contain no information. Saved files are not affected
by this command and the current file name is not changed.
Another form of the SCRATCH command, which should be used
with caution is:
  SCRATCH <filename>,<password>
This form of the SCRATCH command is used to discard the
contents of a file saved in your catalog; the file remains
saved but its length is set to zero. The current file is
not affected.""",

    "SAVE": """"SAVE"
Format: SAVE [<filename>][,<password>][;<accesses>]
Saves a copy of your current file into your current catalog.
If a file with the same name already exists, SAVE is denied;
use REPLACE instead. See EXPLAIN ACCESS and EXPLAIN SAVREP.""",

    "REPLACE": """"REPLACE"
Format: REPLACE [<filename>][,<password>][;<accesses>]
Replaces an existing saved file with a copy of your current file.
If accesses are omitted, existing access permissions are preserved.
See EXPLAIN ACCESS.""",

    "UNSAVE": """"UNSAVE"
Format: UNSAVE [<filename>][,<password>]
Deletes a saved file from your current catalog without affecting
your current file. If <filename> is omitted, the name of your
current file is used.""",

    "OLD": """"OLD"
Format: OLD <treename>[,<password>]
Copies a saved file into your current file.
Examples:
  OLD MYPROG                 From your current catalog
  OLD BATNUM***              From the public program library (:DLIBRARY)
  OLD SCODELIB***:DATESUBS   From a public sublibrary
  OLD *431887:HELLO          From another user's catalog (if PUBLIC/GROUP/FETCH)
  OLD *431887:SECRET,KIEWIT  With a file password""",

    "LIST": """"LIST"
Format: LIST [CURRENT | ALTERS] [<start>[-<end>]]
        LISTNH [CURRENT | ALTERS] [<start>[-<end>]]
Lists the current file in line-number order with a filename/date/time header.
LISTNH omits the header. LIST ALTERS shows unsorted alterations only.""",

    "RUN": """"RUN"
Format: RUN [<system>]   or   RUNNH [<system>]
Compiles (if source) and executes your current file using the current
language system (BASIC, SBASIC, or ALGOL). RUNNH suppresses the header.""",

    "COMPILE": """"COMPILE"
Format: COMPILE
Compiles the current file without executing it. Replaces the current file
with compiled object code, renames it to OBJECT, and sets permissions to
RWAXC (compiled files cannot be LISTed).""",

    "EXECUTE": """"EXECUTE"
Format: EXECUTE <treename>[,<password>]
Compiles (if needed) and runs the specified saved or library program
without modifying or replacing your current file.""",

    "SYSTEM": """"SYSTEM"
Format: SYSTEM <system name>
Changes the language system associated with your current file.
Supported systems on this DTSS installation:
  BASIC   - Dartmouth BASIC (6th Edition + MAT operations + FILE I/O)
  SBASIC  - Structured BASIC (DO WHILE/LOOP, IF/THEN/ELSE/CONTINUE, DEFINE)
  ALGOL   - Dartmouth ALGOL 60 (Garland 1964/65 specification)
  DXPL    - Dartmouth DXPL / XPL / Scientific XPL (System Code 14; alias XPL)
  DATA    - Data / text file (not executable)""",

    "BUILD": """"BUILD"
Format: BUILD
Enters unnumbered text entry mode. Every line you type is appended to
your current file without requiring line numbers. Press RETURN twice
(two consecutive blank lines) to return to READY state.""",

    "ENTER": """"ENTER"
Format: ENTER <catalog>
Changes your current catalog. Examples:
  ENTER SUBCAT        Enter subcatalog SUBCAT in your catalog
  ENTER *MYCAT        Return to your own user number catalog
  ENTER ***           Enter the public program library (:DLIBRARY)
  ENTER GAMES***      Enter the GAMES sublibrary
Use CREATE <name> to create a new subcatalog inside your catalog.""",

    "BRIEF": """"BRIEF"
BRIEF mode suppresses headers, CPU/CRU timing messages, and replaces
the READY prompt with an asterisk (*). Type NBRIEF to restore normal mode.""",

    "CALCULATE": """"CALCULATE"
Format: CALCULATE [<expression>]
Provides an on-line adding machine / desk calculator supporting
+, -, *, /, ^, parentheses, and BASIC functions (SIN, COS, SQR, LOG, EXP, ABS, INT).
If called without an expression, enters interactive mode (blank line or STOP exits).""",

    "MAIL": """"MAIL"
Format: MAIL            - Read mail waiting in your mailbox
        MAIL <usernum>  - Compose and send mail to another DTSS user
Enter text lines and end with a blank line or '.' on a line by itself.""",

    "BACK": """"BACK"
Format: BACK [<filename>]
Submits a background job file to BAKMON (Background Monitor).
Type STATUS to view your submitted background jobs.""",

    "PERFORM": """"PERFORM"
Format: PERFORM [<filename>][;<arg1>;<arg2>;...]
Executes a saved PERFORM command file as if typed at the terminal.
Within a PERFORM file:
  $1 .. $9             Replaced by semicolon-separated arguments
  $REMARK ...          Comment line (ignored)
  $PRINT ...           Print message to terminal
  $OUTPUT <filename>   Divert terminal output to a saved file
  $OUTPUT *TTY         Restore terminal output
  $NO OUTPUT           Suppress terminal output
  ? <text>             Supply input line to a running program
If a file named .SIGNON. is saved in your catalog, it is automatically
PERFORMed whenever you sign on to DTSS.""",

    "SUBLIBS": """"SUBLIBS"
Public Program Library (:DLIBRARY) files are accessed with *** (e.g. OLD BATNUM***).
Sublibraries are accessed as SUBLIB***:FILENAME (e.g. OLD GAMES***:BATNUM).
Available sublibraries on this DTSS system:
  SCODELIB***  - Listable source code for compiled library programs
  BASICLIB***  - Compiled BASIC subprogram libraries (e.g. DATESUBS)
  GAMES***     - Classic Dartmouth games (BATNUM, BANDIT, BLACK1, FOOTBALL, DIGITS, LIFE)
  MATHLIB***   - Mathematical, matrix, Markov, RK4 ODE & Monte Carlo demos
  PHYSLIB***   - Physics & Astronomy (Project COEXIST: SCHROD, WAVES, ORBIT, WHDWARF)
  CHEMLIB***   - Chemistry (TITRATE, KINETICS, HUCKEL, MOLWT)
  ENGINLIB***  - Thayer School of Engineering (RLC, BEAM, HEAT1D, PIPEFLOW)
  BIOLIB***    - Biology & Medical School (LOTKA, HARDYW, ENZYME, PHARMK, SIR)
  GEOLIB***    - Earth Sciences / Geology (RADDATE, SEISMO, STRIKE)
  SOCLIB***    - Sociology & Project IMPRESS (IMPRESS, CHISQ)
  ECONLIB***   - Economics & Tuck School (LEONTIEF, ISLM, NPVIRR, COBWEB)
  PSYCHLIB***  - Psychology (SIGDET, RESWAG, PSYCHOPH)
  LANGLIB***   - Classics, Languages & Philosophy (LATIN, RASSIAS, TRUTHTBL, STYLOM)
  GEOGLIB***   - Geography (GRTCIRC, GRAVITY)
  ALGOLIB***   - Dartmouth ALGOL demonstration programs
  DXPLIB***    - Dartmouth DXPL / Scientific XPL programs (HELLO, SIEVE, EXPRCALC, FMSPECT, ABLEIO)
  MUSLIB***    - Bregman Studio & DDS programs/scores (BREGMAN, EARTRAIN, FMCHART, KLANGSIM, SCRIPT, SYDSING)
Type 'CATALOG OF ***' or 'OLD LIBINDEX***' and 'RUN' to explore.""",

    "BASIC": """"BASIC"
DARTMOUTH BASIC / SBASIC SUMMARY:
  Statements: REM (or '), LET, PRINT (15-char zones, TAB, USING), INPUT, LINPUT,
              READ, DATA, RESTORE, IF..THEN..ELSE, ON..GOTO/GOSUB, GOTO, GOSUB,
              RETURN, FOR..TO..STEP..NEXT, DIM, DEF FN..FNEND, RANDOMIZE,
              STOP, END, CHANGE, LIBRARY, SUB..SUB END, CALL.
  SBASIC:     DO WHILE / DO UNTIL .. LOOP, multi-line IF..THEN..ELSE..CONTINUE,
              DEFINE <name> .. DEFEND and PERFORM <name>.
  MAT Ops:    MAT READ, MAT PRINT, MAT INPUT, MAT C = A + B | A - B | A * B,
              MAT C = (k)*A, MAT B = TRN(A) | INV(A) | ZER | CON | IDN, DET, NUM.
  Files:      FILE #n: "name" (or "*"), PRINT #n:, INPUT #n:, LINPUT #n:,
              RESET #n, SCRATCH #n, MARGIN #n: m, MORE #n / END #n.
  Functions:  SIN, COS, TAN, ATN, EXP, LOG, ABS, SQR, INT, SGN, RND, LEN, ASC,
              VAL, POS, CHR$, STR$, SEG$(s$,i,j), DAT$, CLK$, MAX, MIN, TIM.""",

    "ALGOL": """"ALGOL"
DARTMOUTH ALGOL (Stephen J. Garland, 1964/65):
  Line numbers (1-5 digits) prefix each line for editing and error messages.
  Types:      INTEGER, REAL, BOOLEAN, ARRAY, LABEL, SWITCH, PROCEDURE, DATA.
  Operators:  + - * / \\ (int div) ^ (power), = /= < <= > >=,
              AND OR NOT IMPLY EQUIV, := (assignment), $ (base-10 exponent, e.g. 14$-7).
  Control:    BEGIN..END, IF..THEN..ELSE, FOR v := e1 STEP e2 UNTIL e3 DO,
              FOR v := e WHILE cond DO, GOTO label, COMMENT ... ;
  I/O:        DATA blk := 1, 2.5, TRUE;  READATA(blk, x, y);
              PRINT(expr, "string", "", x);  ("" suppresses tab or trailing CR)
  Built-ins:  SIN, COS, ARCTAN, LN, EXP, SQRT, ABS, SIGN, ENTIER, RANDOM.
  Try: OLD ALGOLIB***:PRIMES  then RUN.""",

    "CATALOG": """"CATALOG"
Type EXPLAIN CATALOG COMMAND for full syntax and options, or
EXPLAIN CATALOG <option> for a specific option (e.g. LENGTH, ACCESS, CURRENT, OF).""",

    "CATALOG COMMAND": """"COMMAND"
CATALOG
CATALOG <options>
CATALOG <options>;<filename 1> <filename 2> ...

Common options (may be abbreviated to 3 characters):
  ACCESS      Access permissions (unprotected, protected)
  ALL         NAME, LENGTH, ACCESS, DLM, DLU, USE
  CURRENT     Write catalog listing into current file (renamed .RESULT.)
  DATES       DLM and DLU
  DLM / DLU   Date last modified / Date last used
  EVERYTHING  All available fields
  LENGTH      Length in 36-bit words (4 ASCII chars/word)
  NAME        File names (default)
  NHEADER     Suppress catalog header
  NSORT       Suppress alphabetical sorting
  OACCESSES   Octal representation of 36-bit access word
  OF <cat>    List another catalog (e.g. CATALOG OF ***, CATALOG OF GAMES***)
  OLENGTH     Octal representation of length
  RATIO       % of days file was used since DLM
  RSORT <k>   Sort descending by NAME, LENGTH, DLM, DLU, USE
  SORT <k>    Sort ascending by NAME, LENGTH, DLM, DLU, USE
  STORAGE     Include total catalog storage in header
  SYSTEM      Language system under which file was saved
  USE         Number of distinct days used""",

    "CATALOG MEANING": """"MEANING"
A catalog is a directory file containing entries for saved files and
subcatalogs. Your personal catalog is associated with your user number.""",

    "CATALOG CURRENT": """"CURRENT"
The CURRENT option causes information that would normally be printed
at the user's terminal to be written into the user's current file.
Since this replaces whatever was previously in the current file and
changes the current file name to .RESULT., preserve your current file
with SAVE or REPLACE first.""",

    "CATALOG LENGTH": """"LENGTH"
Prints the length of each file in 36-bit words. For ASCII text files,
each word holds 4 characters.""",

    "CATALOG ACCESS": """"ACCESS"
Prints the unprotected and protected access permission codes for each file.
See EXPLAIN ACCESS for the meaning of each letter code.""",

    "CATALOG OF": """"OF"
Prints information about files in the specified catalog. Examples:
  CATALOG OF ***
  CATALOG LENGTH OF GAMES***
  CATALOG ALL OF SCODELIB***""",

    "EDIT": """"EDIT"
Format: EDIT <function> [arguments]
Available functions: APPEND, DELETE, DESEQUENCE, DUPLICATE, EXPLAIN,
EXTRACT, HELP, INSERT, JOIN, LIST, LOCATE, MERGE, MOVE, PAGE, PRINT,
RESEQUENCE, SEQUENCE, STRING.
For an explanation of a function, type: EXPLAIN EDIT <function>""",

    "EDIT HELP": """"HELP"
Available functions are: APPEND, DELETE, DESEQUENCE, EXTRACT,
INSERT, JOIN, LIST, LOCATE, MOVE, PAGE, RESEQUENCE, PRINT,
SEQUENCE, DUPLICATE, MERGE, EXPLAIN, HELP AND STRING.""",

    "EDIT RESEQUENCE": """"RESEQUENCE"
Format: EDIT RESEQUENCE [<start>[,<increment>]]
Renumbers all lines in the current file (default: start 100, step 10).
Also updates GOTO, GOSUB, THEN, and ON..GOTO line references in BASIC files.""",

    "EDIT SEQUENCE": """"SEQUENCE"
Format: EDIT SEQUENCE [<start>[,<increment>]]
Adds line numbers to an unnumbered current file (default: start 100, step 10).""",

    "EDIT DESEQUENCE": """"DESEQUENCE"
Format: EDIT DESEQUENCE
Strips leading line numbers from all lines in the current file.""",

    "EDIT DELETE": """"DELETE"
Format: EDIT DELETE <line1>[-<line2>]
Deletes the specified line or inclusive range of lines from the current file.""",

    "EDIT EXTRACT": """"EXTRACT"
Format: EDIT EXTRACT <line1>-<line2>
Keeps only the lines in the specified range, deleting all others.""",

    "EDIT LOCATE": """"LOCATE"
Format: EDIT LOCATE <string>
Prints every line in the current file containing <string>.""",

    "EDIT STRING": """"STRING"
Format: EDIT STRING /<old>/<new>/[<start>-<end>]
Replaces occurrences of <old> with <new> in the current file (or line range).
Any non-alphanumeric character may be used as the delimiter instead of /.""",

    "EDIT LIST": """"LIST"
Format: EDIT LIST [<start>[-<end>]]
Lists the current file in descending (reverse) line-number order.""",

    "EDIT MERGE": """"MERGE"
Format: EDIT MERGE <treename>
Merges lines from the specified saved/library file into your current file.""",

    "EDIT APPEND": """"APPEND"
Format: EDIT APPEND <treename>
Appends the contents of the specified file to the end of your current file.""",

    "EDIT MOVE": """"MOVE"
Format: EDIT MOVE <start>-<end>,<dest>
Moves lines in range <start>-<end> to begin at line number <dest>.""",

    "EDIT DUPLICATE": """"DUPLICATE"
Format: EDIT DUPLICATE <start>-<end>,<dest>
Copies lines in range <start>-<end> to begin at line number <dest>.""",

    "XCALIBER": """"XCALIBER"
XCaliber (also spelled Xcalibur, linked via X$C) is Dartmouth's legendary
late-1970s/early-1980s multi-user conferencing and Arthurian social system
at Kiewit Computation Center, alongside sister conferences Fantasie and Spectre.

HOW TO ENTER:
  XCALIBER                 Launch XCaliber directly (Conference XYZ)
  JOIN XYZ                 Join Conference XYZ ("the Con")
  JOIN CAMELOT             Enter the Arthurian Round Table
  LIN XYZ * X$C            Classic DTSS TM009 Multiple Terminal link syntax
  OLD XCALIBER*** / RUN    Run from the Public Program Library (or OLD X$C***)
  OLD CONFLIB***:FANTASIE  Enter the Fantasie sister conference
  OLD CONFLIB***:SPECTRE   Enter the Spectre late-night dial-up conference
  OLD SCODELIB***:XCALIBER Inspect the Dartmouth BASIC source code

COMMANDS INSIDE XCALIBER:
  <text>                   Broadcast message to everyone in your conference
  /WHO  (or WHO)           List active handles, DTSS lines, and terminals
  /ROOMS                   List active conferences (XYZ, CAMELOT, KIEWIT,
                           FANTASIE, SPECTRE)
  /JOIN <room>             Switch conferences (or LIN <room> * X$C)
  /WHISPER <user> <msg>    Send a private message to another user
  /EMOTE <action>          Perform a roleplay action (/ME <action>)
  /SWORD                   Try to pull Excalibur from the Stone!
  /JOUST [knight]          Tilt lances in the Camelot tournament lists
  /NAME <handle>           Change your handle
  /BYE  (or QUIT)          Unlink from X$C and return to SIMON""",

    "JOIN": """"JOIN"
Format: JOIN [XYZ | CAMELOT | KIEWIT | FANTASIE | SPECTRE]
Links your terminal to a DTSS XCaliber (X$C) conference room.
See also: EXPLAIN XCALIBER""",

    "LINK": """"LINK"
Format: LIN <conference> * X$C   (or LINK <conference>)
Classic DTSS Multiple Terminal Programming (TM009) link syntax for joining
XCaliber conferences (e.g., LIN XYZ * X$C, LIN CAMELOT * X$C).
See also: EXPLAIN XCALIBER""",

    "BAKER": """"BAKER"
The Dartmouth College Library Experimental Online Catalog (1979-1982 BRS/DTSS
Pilot) connects your DTSS terminal to Baker Memorial Library and Dartmouth's
branch libraries (Kresge, Feldberg, Dana, Sanborn, Sherman Art, Paddock Music,
and Baker Special Collections).

HOW TO ENTER:
  BAKER                  Open offline 1981 Baker Library catalog (72 volumes)
  LIBRARY                Alias for BAKER (also DCIS / OPAC)
  BAKER LIVE             Connect live to Dartmouth College Library's public
                         Alma SRU server (01DCL_INST), filtered to <= 1982!
  BAKER FIND <query>     Launch and run a search immediately

BRS / DARTMOUTH ONLINE CATALOG COMMANDS:
  FIND [AUTHOR|TITLE|SUBJECT|CALL] <query>
                         Search using Boolean AND/OR/NOT, $ truncation
                         (COMPUT$), search sets (S1 AND S2), or BRS
                         paragraph qualifiers (KEMENY.AU., BASIC.TI.)
  DISPLAY [SHORT|LONG|MARC] [N | N-M | ALL]
                         Display search hits (or type a record number)
  BROWSE [branch]        Browse Baker, Kresge, Feldberg, Dana, Sanborn, etc.
  HISTORY                Show numbered BRS search sets (S1, S2, ...)
  LIVE ON / LIVE OFF     Toggle live Dartmouth Alma SRU (01DCL_INST) bridge
  SET YEAR <YYYY | ALL>  Change era cutoff year (default: 1982)
  BYE                    Disconnect from BRS and return to SIMON""",

    "LIBRARY": """"LIBRARY"
Alias for BAKER -- opens the 1979-1982 Dartmouth College Library Online
Catalog (BRS/DTSS Pilot & live pre-1983 Dartmouth Alma SRU bridge).
Type 'EXPLAIN BAKER' for full command documentation.""",

    "DXPL": """"DXPL"
DARTMOUTH DXPL / XPL / SCIENTIFIC XPL (DTSS System Code 0o14; alias XPL):
  Based on McKeeman, Horning & Wortman's XPL translator-writing language
  (1970) and New England Digital's Scientific XPL for the ABLE computer.
  Supports both DTSS line-numbered files and unnumbered BUILD source.

  Declarations: DECLARE / DCL, LITERALLY 'macro', FIXED, BIT[(n)],
                CHARACTER, FLOATING, LABEL, arrays A(N) (0..N inclusive),
                INITIAL(...) / DATA(...), EOF terminator.
  Procedures:   NAME: PROCEDURE[(p1, ...)] [type] [RECURSIVE]; ... END [NAME];
  Control:      DO;..END, DO WHILE cond;..END, DO v=s TO e [BY k];..END,
                DO CASE expr;..END, IF c THEN s [ELSE s], CALL, RETURN, GOTO.
  Operators:    || (concat), = ~= ^= <> < <= > >=, & AND | OR XOR ~ NOT, MOD.
  I/O & Built-ins:
                OUTPUT[(ch)] = expr; PRINT expr...; INPUT var...; S = INPUT[(ch)];
                OPEN(ch, file[, 'R'|'W'|'A']), CLOSE(ch), MORE(ch) DTSS file I/O;
                WRITE(port) = expr; READ(port); SUBSTR, BYTE, LENGTH,
                SHL, SHR, COREWORD, COREBYTE, DATE, TIME, CHR, OCTAL, HEX,
                SIN, COS, TAN, ATN, EXP, LOG, SQRT, INT, RND.
  ABLE/DDS Audio Ports (50..58):
                50=voice, 51=Hz, 52=ms, 53=timbre(0..7), 54=FM_idx*10, 55=mod*100,
                56=gate(1=queue,0=clear), 57=12-bit DAC sample, 58=render(1=play,2=wav).
  Library:      Try CATALOG OF DXPLIB*** and OLD DXPLIB***:SIEVE / RUN,
                plus FFT, COMPILR, DDSPLAY, and SCRGEN.""",

    "XPL": """"XPL"
Alias for DXPL (Dartmouth XPL / Scientific XPL).
Use 'SYSTEM DXPL' (or 'SYSTEM XPL') to write and run XPL programs.
Type 'EXPLAIN DXPL' for full language documentation.""",

    "SYNTH": """"SYNTH"
BREGMAN ELECTRONIC MUSIC STUDIO -- DARTMOUTH DIGITAL SYNTHESIZER (DDS):
  Emulates the 1973-1979 Dartmouth Digital Synthesizer created by Jon Appleton,
  Sydney A. Alonso, and Cameron Jones (precursor to the NED Synclavier).
  Launch from SIMON via SYNTH, SCRIPT, DDS, or MUSIC.

  Synthesis Engines:
    KLANG    2-operator Frequency Modulation (carrier/modulator ratios, FM index)
    SING     16-partial additive harmonic synthesis
    WIND     Soft-attack FM with breath modulation

  DDS Interactive Commands:
    STUDIES / PRESETS      List built-in Bregman studies and timbre presets
    STUDY <name>           Load SYDSING, FANFARE, BELLS, MICRO, or HARMONIC
    TIMBRE [<name>]        Select KLANG, SING, WIND, BELL, BRASS, ORGAN, CHIME, SYNCLAV
    SET <param> <val>      Adjust TEMPO, FM_INDEX, CARRIER_RATIO, MOD_RATIO, ADSR
    PITCH / RHYTHM         Enter Cameron Jones SCRIPT notation (e.g. C4+25C)
    WAVE / SPECTRUM        Teletype ASCII oscilloscope & harmonic/Bessel spectrum
    SCORE / LOAD / STORE   Inspect or load/save SCRIPT files in DTSS (MUSLIB***)
    RENDER / PLAY          Synthesize 16-bit PCM WAV (plays on interactive TTY)
    BYE                    Return to DTSS SIMON""",

    "SCRIPT": """"SCRIPT"
Cameron Jones's alphanumeric music score notation for the Dartmouth Digital
Synthesizer (paired PITCH: and RHYTHM: lines, VOICE, TIMBRE, TEMPO, and
Appleton microtonal cent offsets such as C4+25C or A4-33C).
Type SCRIPT at READY to enter the interactive DDS studio, or inspect
MUSLIB***:SCRIPT and MUSLIB***:SYDSING. See also: EXPLAIN SYNTH.""",

    "MUSIC": """"MUSIC"
Alias for SYNTH -- launches the Bregman Electronic Music Studio /
Dartmouth Digital Synthesizer. See also: EXPLAIN SYNTH and EXPLAIN BREGMAN.""",

    "BREGMAN": """"BREGMAN"
The Bregman Electronic Music Studio at Dartmouth College was founded in 1967
by composer Jon Appleton. Working with Sydney A. Alonso (Thayer School) and
Cameron Jones, Appleton created the Dartmouth Digital Synthesizer (1973-1976)
and New England Digital's Synclavier (1977), programmed in Scientific XPL.
Explore MUSLIB*** (OLD MUSLIB***:BREGMAN / LIST) or type SYNTH at READY.""",
}


def lookup_explain(args: List[str]) -> str:
    """Resolve an EXPLAIN topic query with DTSS-style prefix matching & easter egg."""
    if not args:
        return EXPLAIN_TOPICS["TOPICS"]

    tokens = [a.strip().upper() for a in args if a.strip()]
    if not tokens:
        return EXPLAIN_TOPICS["TOPICS"]

    # Authentic 1980 DTSS easter egg: EXP CAT -> ASCII cat!
    if len(tokens) == 1 and tokens[0] == "CAT":
        return CAT_EASTER_EGG

    # Exact multi-word match (e.g., "CATALOG COMMAND", "EDIT LOCATE")
    joined = " ".join(tokens)
    if joined in EXPLAIN_TOPICS:
        return EXPLAIN_TOPICS[joined]

    # Prefix match on multi-word topics (e.g., "CAT COM", "CAT CUR", "EDI LOC")
    if len(tokens) >= 2:
        t0, t1 = tokens[0], tokens[1]
        for key, text in EXPLAIN_TOPICS.items():
            parts = key.split()
            if len(parts) == 2 and parts[0].startswith(t0) and parts[1].startswith(t1):
                return text

    # Exact or prefix match on single-word topic
    t0 = tokens[0]
    if t0 in EXPLAIN_TOPICS:
        return EXPLAIN_TOPICS[t0]

    # Prefix match
    matches = [k for k in EXPLAIN_TOPICS if " " not in k and k.startswith(t0)]
    if len(matches) == 1:
        return EXPLAIN_TOPICS[matches[0]]
    if len(matches) > 1:
        return (
            f'AMBIGUOUS EXPLAIN TOPIC "{t0}". DID YOU MEAN:\n  '
            + ", ".join(sorted(matches))
        )

    # Fuzzy / consonant match (e.g., LISTPRM -> LISTPERM as shown on p. 53 of DTSS 1980!)
    def _edit_distance(a: str, b: str) -> int:
        dp = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            prev = dp[0]
            dp[0] = i
            for j, cb in enumerate(b, 1):
                cur = dp[j]
                if ca == cb:
                    dp[j] = prev
                else:
                    dp[j] = 1 + min(prev, dp[j], dp[j - 1])
                prev = cur
        return dp[-1]

    best_key: Optional[str] = None
    best_dist = 99
    for key in EXPLAIN_TOPICS:
        if " " not in key:
            d = _edit_distance(t0, key)
            if d < best_dist:
                best_dist = d
                best_key = key
    if best_key is not None and best_dist <= 2:
        return EXPLAIN_TOPICS[best_key]

    return (
        f'NO EXPLANATION AVAILABLE FOR "{joined}".\n'
        f"TYPE 'EXPLAIN TOPICS' FOR A LIST OF AVAILABLE TOPICS."
    )
