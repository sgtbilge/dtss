"""Curated DTSS Public Sublibraries for DXPL (DXPLIB***) and
the Bregman Electronic Music Studio / Dartmouth Digital Synthesizer (MUSLIB***).

NOTE: All programs, scores, and reference notes in this module are modern
clean-room reconstructions/demonstrations written for this emulator from
published historical descriptions. They are NOT preserved historical DTSS,
Bregman Studio, or New England Digital software artifacts.
"""

from __future__ import annotations

# ----------------------------------------------------------------------
# DXPLIB*** — Dartmouth DXPL / XPL / Scientific XPL Programs
# ----------------------------------------------------------------------

DXPL_HELLO_SRC = """100 /* NAME: DXPLIB***:HELLO  (SYSTEM DXPL) */
110 /* DESCRIPTION: Introduction to Dartmouth DXPL (LITERALLY, OUTPUT, ||, DO) */
115 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
120 DECLARE TRUE LITERALLY '1', FALSE LITERALLY '0';
130 DECLARE GREETING CHARACTER INITIAL('WELCOME TO DARTMOUTH DXPL (XPL)');
140 DECLARE I FIXED, ACCUM FIXED;
150
160 OUTPUT = GREETING;
170 OUTPUT = 'COMPILER: DTSS XPL / SCIENTIFIC XPL (SYSTEM CODE 14 OCTAL)';
180 ACCUM = 0;
190 DO I = 1 TO 6;
200    ACCUM = ACCUM + I * I;
210    OUTPUT = 'I = ' || I || '   I^2 = ' || (I * I) || '   SUM = ' || ACCUM;
220 END;
230 IF ACCUM = 91 & TRUE THEN
240    OUTPUT = 'CHECK PASSED: SUM OF SQUARES(1..6) = ' || ACCUM;
250 EOF
"""

DXPL_SIEVE_SRC = """100 /* NAME: DXPLIB***:SIEVE  (SYSTEM DXPL) */
110 /* DESCRIPTION: Sieve of Eratosthenes using XPL BIT(1) array & PROCEDURE */
115 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
120 DECLARE LIMIT LITERALLY '60', TRUE LITERALLY '1', FALSE LITERALLY '0';
130 DECLARE IS_PRIME(LIMIT) BIT(1);
140 DECLARE N FIXED, K FIXED, COUNT FIXED;
150
160 PRINT_PRIMES: PROCEDURE(MAX_N);
170    DECLARE MAX_N FIXED, LINE CHARACTER, P FIXED, FOUND FIXED;
180    LINE = 'PRIMES <= ' || MAX_N || ':';
190    FOUND = 0;
200    DO P = 2 TO MAX_N;
210       IF IS_PRIME(P) THEN DO;
220          LINE = LINE || ' ' || P;
230          FOUND = FOUND + 1;
240       END;
250    END;
260    OUTPUT = LINE;
270    OUTPUT = 'TOTAL PRIMES FOUND = ' || FOUND;
280 END PRINT_PRIMES;
290
300 DO N = 2 TO LIMIT;
310    IS_PRIME(N) = TRUE;
320 END;
330
340 DO N = 2 TO LIMIT;
350    IF IS_PRIME(N) THEN DO;
360       K = N * N;
370       DO WHILE K <= LIMIT;
380          IS_PRIME(K) = FALSE;
390          K = K + N;
400       END;
410    END;
420 END;
430
440 CALL PRINT_PRIMES(LIMIT);
450 EOF
"""

DXPL_EXPRCALC_SRC = """100 /* NAME: DXPLIB***:EXPRCALC  (SYSTEM DXPL) */
110 /* DESCRIPTION: Recursive-descent arithmetic expression parser in DXPL */
115 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
120 DECLARE SRC CHARACTER, POS FIXED, SLEN FIXED;
125 DECLARE TRUE_FLAG LITERALLY '1';
130
140 SKIP_WS: PROCEDURE;
150    DO WHILE POS < SLEN;
160       IF BYTE(SRC, POS) ~= 32 THEN RETURN;
170       POS = POS + 1;
180    END;
190 END SKIP_WS;
200
210 PARSE_EXPR: PROCEDURE FIXED RECURSIVE;
220    DECLARE VAL FIXED, OP FIXED, RHS FIXED, CODE FIXED;
230    VAL = PARSE_TERM;
240    DO WHILE TRUE_FLAG;
250       CALL SKIP_WS;
260       IF POS >= SLEN THEN RETURN VAL;
270       OP = BYTE(SRC, POS);
280       IF OP = 43 THEN CODE = 0;
290       ELSE IF OP = 45 THEN CODE = 1;
300       ELSE RETURN VAL;
310       POS = POS + 1;
320       RHS = PARSE_TERM;
330       DO CASE CODE;
340          VAL = VAL + RHS;
350          VAL = VAL - RHS;
360       END;
370    END;
380 END PARSE_EXPR;
390
400 PARSE_TERM: PROCEDURE FIXED RECURSIVE;
410    DECLARE VAL FIXED, OP FIXED, RHS FIXED, CODE FIXED;
420    VAL = PARSE_FACTOR;
430    DO WHILE TRUE_FLAG;
440       CALL SKIP_WS;
450       IF POS >= SLEN THEN RETURN VAL;
460       OP = BYTE(SRC, POS);
470       IF OP = 42 THEN CODE = 0;
480       ELSE IF OP = 47 THEN CODE = 1;
490       ELSE RETURN VAL;
500       POS = POS + 1;
510       RHS = PARSE_FACTOR;
520       DO CASE CODE;
530          VAL = VAL * RHS;
540          VAL = VAL / RHS;
550       END;
560    END;
570 END PARSE_TERM;
580
590 PARSE_FACTOR: PROCEDURE FIXED RECURSIVE;
600    DECLARE CH FIXED, ACC FIXED;
610    CALL SKIP_WS;
620    IF POS >= SLEN THEN RETURN 0;
630    CH = BYTE(SRC, POS);
640    IF CH = 40 THEN DO; /* '(' */
650       POS = POS + 1;
660       ACC = PARSE_EXPR;
670       CALL SKIP_WS;
680       IF POS < SLEN & BYTE(SRC, POS) = 41 THEN POS = POS + 1;
690       RETURN ACC;
700    END;
710    ACC = 0;
720    DO WHILE POS < SLEN;
730       CH = BYTE(SRC, POS);
740       IF CH < 48 | CH > 57 THEN RETURN ACC;
750       ACC = ACC * 10 + (CH - 48);
760       POS = POS + 1;
770    END;
780    RETURN ACC;
790 END PARSE_FACTOR;
800
810 EVAL_LINE: PROCEDURE(E);
820    DECLARE E CHARACTER, ANS FIXED;
830    SRC = E;
840    POS = 0;
850    SLEN = LENGTH(SRC);
860    ANS = PARSE_EXPR;
870    OUTPUT = '  ' || SUBSTR(SRC, 0) || '  =>  ' || ANS;
880 END EVAL_LINE;
890
900 OUTPUT = 'DXPL RECURSIVE-DESCENT EXPRESSION EVALUATOR';
920 CALL EVAL_LINE('3 + 4 * (2 + 5)');
930 CALL EVAL_LINE('(100 - 25) / 3 + 7');
940 CALL EVAL_LINE('2 * (3 + 4 * (5 - 1))');
950 EOF
"""

DXPL_FMSPECT_SRC = """100 /* NAME: DXPLIB***:FMSPECT  (SYSTEM DXPL / SCIENTIFIC XPL) */
110 /* DESCRIPTION: Scientific XPL FM synthesis waveform & timbre table */
115 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
120 DECLARE TWO_PI LITERALLY '6.2831853';
130 DECLARE PHASE FLOATING, CARRIER FLOATING, MODULATOR FLOATING;
140 DECLARE FM_INDEX FLOATING, AMP FLOATING;
150 DECLARE I FIXED, BARS FIXED, K FIXED, LINE CHARACTER;
160
170 CARRIER = 1.0;
180 MODULATOR = 2.0;
190 FM_INDEX = 2.2;
200
210 OUTPUT = 'SCIENTIFIC XPL -- FM TIMBRE WAVEFORM (C:M = 1:2, I = 2.2)';
220 PRINT 'STEP', 'PHASE', 'SAMPLE';
230 DO I = 0 TO 15;
240    PHASE = FLOATING(I) / 16.0;
250    AMP = SIN(TWO_PI * CARRIER * PHASE + FM_INDEX * SIN(TWO_PI * MODULATOR * PHASE));
260    BARS = INT((AMP + 1.0) * 14.0 + 0.5);
270    LINE = '';
280    DO K = 1 TO BARS;
290       LINE = LINE || ' ';
300    END;
310    LINE = LINE || '*';
320    OUTPUT = SUBSTR('0' || I, LENGTH('0' || I) - 2, 2) || '  ' || LINE;
330 END;
340 EOF
"""

DXPL_ABLEIO_SRC = """100 /* NAME: DXPLIB***:ABLEIO  (SYSTEM DXPL / SCIENTIFIC XPL) */
110 /* DESCRIPTION: NED ABLE 16-bit virtual I/O port & DDS phase accumulator */
115 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
120 DECLARE STATUS_PORT LITERALLY '0', VOICE_PORT LITERALLY '1';
130 DECLARE FREQ_PORT LITERALLY '2', INDEX_PORT LITERALLY '3';
140 DECLARE FREQ_HZ(3) FIXED DATA(262, 330, 392, 523);
150 DECLARE I FIXED, PHASE FIXED, INC FIXED, STATUS FIXED;
160
170 OUTPUT = 'NED ABLE / DDS VIRTUAL I/O PORT MONITOR';
180 STATUS = READ(STATUS_PORT);
190 OUTPUT = 'ABLE CONSOLE STATUS PORT(0) = ' || STATUS;
200 DO I = 0 TO 3;
210    WRITE(VOICE_PORT) = I + 1;
220    WRITE(FREQ_PORT) = FREQ_HZ(I);
230    WRITE(INDEX_PORT) = (I + 1) * 2;
240    INC = SHL(FREQ_HZ(I), 4);
250    PHASE = SHR(INC * 3, 2) & "(3)377";
260    OUTPUT = 'VOICE ' || READ(VOICE_PORT) || '  FREQ=' || READ(FREQ_PORT)
270       || ' HZ  IDX=' || READ(INDEX_PORT) || '  ACC=' || OCTAL(PHASE) || ' (OCT)';
280 END;
290 EOF
"""

DXPL_FFT_SRC = """100 /* NAME: DXPLIB***:FFT  (SYSTEM DXPL / SCIENTIFIC XPL) */
110 /* DESCRIPTION: 16-point Radix-2 Cooley-Tukey FFT in Scientific XPL */
115 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
120 DECLARE N LITERALLY '16', TWO_PI LITERALLY '6.283185307179586';
130 DECLARE RE(15) FLOATING, IM(15) FLOATING;
140 DECLARE I FIXED, J FIXED, K FIXED, M FIXED, HALF_M FIXED, STAGE FIXED;
150 DECLARE BITPOS FIXED, IDX1 FIXED, IDX2 FIXED, BARS FIXED;
160 DECLARE THETA FLOATING, WMR FLOATING, WMI FLOATING, WR FLOATING, WI FLOATING;
170 DECLARE TR FLOATING, TI FLOATING, TMP_W FLOATING, MAG FLOATING, ARG FLOATING;
180 DECLARE BAR CHARACTER, LBL CHARACTER;
190
200 OUTPUT = 'SCIENTIFIC XPL -- 16-POINT RADIX-2 COOLEY-TUKEY FFT';
210 OUTPUT = 'SIGNAL: X(N) = SIN(2*PI*1*N/16) + 0.5*SIN(2*PI*3*N/16)';
220 DO I = 0 TO 15;
230    ARG = TWO_PI * FLOATING(I) / FLOATING(N);
240    RE(I) = SIN(ARG) + 0.5 * SIN(3.0 * ARG);
250    IM(I) = 0.0;
260 END;
270
280 /* Bit-reversal permutation using SHL/SHR/& */
290 DO I = 0 TO 15;
300    J = 0;
310    DO BITPOS = 0 TO 3;
320       IF (SHR(I, BITPOS) & 1) ~= 0 THEN
330          J = J | SHL(1, 3 - BITPOS);
340    END;
350    IF I < J THEN DO;
360       TR = RE(I); RE(I) = RE(J); RE(J) = TR;
370       TI = IM(I); IM(I) = IM(J); IM(J) = TI;
380    END;
390 END;
400
410 /* Cooley-Tukey butterfly stages */
420 DO STAGE = 1 TO 4;
430    M = SHL(1, STAGE);
440    HALF_M = SHR(M, 1);
450    THETA = -TWO_PI / FLOATING(M);
460    WMR = COS(THETA);
470    WMI = SIN(THETA);
480    DO K = 0 TO 15 BY M;
490       WR = 1.0;
500       WI = 0.0;
510       DO J = 0 TO HALF_M - 1;
520          IDX1 = K + J;
530          IDX2 = IDX1 + HALF_M;
540          TR = WR * RE(IDX2) - WI * IM(IDX2);
550          TI = WR * IM(IDX2) + WI * RE(IDX2);
560          RE(IDX2) = RE(IDX1) - TR;
570          IM(IDX2) = IM(IDX1) - TI;
580          RE(IDX1) = RE(IDX1) + TR;
590          IM(IDX1) = IM(IDX1) + TI;
600          TMP_W = WR;
610          WR = WR * WMR - WI * WMI;
620          WI = TMP_W * WMI + WI * WMR;
630       END;
640    END;
650 END;
660
670 OUTPUT = 'BIN  AMP     SPECTRUM';
680 DO K = 0 TO 7;
690    MAG = SQRT(RE(K) * RE(K) + IM(K) * IM(K)) / 8.0;
700    BARS = INT(MAG * 24.0 + 0.5);
710    BAR = '';
720    DO I = 1 TO BARS;
730       BAR = BAR || '*';
740    END;
750    LBL = SUBSTR('0' || K, LENGTH('0' || K) - 2, 2);
760    MAG = FLOATING(INT(MAG * 100.0 + 0.5)) / 100.0;
770    OUTPUT = LBL || '   ' || MAG || '     ' || BAR;
780 END;
790 OUTPUT = 'FFT PEAKS AT BIN 1 (1.00) AND BIN 3 (0.50).';
800 EOF
"""

DXPL_COMPILR_SRC = """100 /* NAME: DXPLIB***:COMPILR  (SYSTEM DXPL) */
110 /* DESCRIPTION: Infix-to-bytecode compiler, disassembler & stack VM in DXPL */
120 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
130 DECLARE TRUE_FLAG LITERALLY '1';
140 DECLARE OP_HALT LITERALLY '0', OP_PUSH LITERALLY '1', OP_ADD LITERALLY '2';
150 DECLARE OP_SUB LITERALLY '3', OP_MUL LITERALLY '4', OP_DIV LITERALLY '5';
160 DECLARE SRC CHARACTER, POS FIXED, SLEN FIXED, CODE_LEN FIXED;
170 DECLARE STACK(31) FIXED;
180
190 EMIT1: PROCEDURE(OP);
200    DECLARE OP FIXED;
210    COREWORD(CODE_LEN) = OP;
220    CODE_LEN = CODE_LEN + 1;
230 END EMIT1;
240
250 EMIT2: PROCEDURE(OP, ARG);
260    DECLARE OP FIXED, ARG FIXED;
270    COREWORD(CODE_LEN) = OP;
280    COREWORD(CODE_LEN + 1) = ARG;
290    CODE_LEN = CODE_LEN + 2;
300 END EMIT2;
310
320 SKIP_WS: PROCEDURE;
330    DO WHILE POS < SLEN;
340       IF BYTE(SRC, POS) ~= 32 THEN RETURN;
350       POS = POS + 1;
360    END;
370 END SKIP_WS;
380
390 COMPILE_FACTOR: PROCEDURE RECURSIVE;
400    DECLARE CH FIXED, NUM FIXED;
410    CALL SKIP_WS;
420    IF POS >= SLEN THEN DO;
430       CALL EMIT2(OP_PUSH, 0);
440       RETURN;
450    END;
460    CH = BYTE(SRC, POS);
470    IF CH = 40 THEN DO;
480       POS = POS + 1;
490       CALL COMPILE_EXPR;
500       CALL SKIP_WS;
510       IF POS < SLEN & BYTE(SRC, POS) = 41 THEN POS = POS + 1;
520       RETURN;
530    END;
540    NUM = 0;
550    DO WHILE POS < SLEN;
560       CH = BYTE(SRC, POS);
570       IF CH < 48 | CH > 57 THEN DO;
580          CALL EMIT2(OP_PUSH, NUM);
590          RETURN;
600       END;
610       NUM = NUM * 10 + (CH - 48);
620       POS = POS + 1;
630    END;
640    CALL EMIT2(OP_PUSH, NUM);
650 END COMPILE_FACTOR;
660
670 COMPILE_TERM: PROCEDURE RECURSIVE;
680    DECLARE OP FIXED, CODE FIXED;
690    CALL COMPILE_FACTOR;
700    DO WHILE TRUE_FLAG;
710       CALL SKIP_WS;
720       IF POS >= SLEN THEN RETURN;
730       OP = BYTE(SRC, POS);
740       IF OP = 42 THEN CODE = OP_MUL;
750       ELSE IF OP = 47 THEN CODE = OP_DIV;
760       ELSE RETURN;
770       POS = POS + 1;
780       CALL COMPILE_FACTOR;
790       CALL EMIT1(CODE);
800    END;
810 END COMPILE_TERM;
820
830 COMPILE_EXPR: PROCEDURE RECURSIVE;
840    DECLARE OP FIXED, CODE FIXED;
850    CALL COMPILE_TERM;
860    DO WHILE TRUE_FLAG;
870       CALL SKIP_WS;
880       IF POS >= SLEN THEN RETURN;
890       OP = BYTE(SRC, POS);
900       IF OP = 43 THEN CODE = OP_ADD;
910       ELSE IF OP = 45 THEN CODE = OP_SUB;
920       ELSE RETURN;
930       POS = POS + 1;
940       CALL COMPILE_TERM;
950       CALL EMIT1(CODE);
960    END;
970 END COMPILE_EXPR;
980
990 COMPILE_AND_RUN: PROCEDURE(EXPR_TEXT);
1000    DECLARE EXPR_TEXT CHARACTER;
1010    DECLARE IP FIXED, SP FIXED, RUNNING FIXED, OP FIXED;
1020    SRC = EXPR_TEXT;
1030    POS = 0;
1040    SLEN = LENGTH(SRC);
1050    CODE_LEN = 0;
1060    CALL COMPILE_EXPR;
1070    CALL EMIT1(OP_HALT);
1080
1090    OUTPUT = 'SOURCE: ' || EXPR_TEXT;
1100    OUTPUT = 'BYTECODE DISASSEMBLY (' || CODE_LEN || ' COREWORDS):';
1110    IP = 0;
1120    DO WHILE IP < CODE_LEN;
1130       OP = COREWORD(IP);
1140       DO CASE OP;
1150          DO; OUTPUT = '  ' || IP || ': HALT'; IP = IP + 1; END;
1160          DO; OUTPUT = '  ' || IP || ': PUSH ' || COREWORD(IP + 1); IP = IP + 2; END;
1170          DO; OUTPUT = '  ' || IP || ': ADD'; IP = IP + 1; END;
1180          DO; OUTPUT = '  ' || IP || ': SUB'; IP = IP + 1; END;
1190          DO; OUTPUT = '  ' || IP || ': MUL'; IP = IP + 1; END;
1200          DO; OUTPUT = '  ' || IP || ': DIV'; IP = IP + 1; END;
1210       END;
1220    END;
1230
1240    SP = 0;
1250    IP = 0;
1260    RUNNING = 1;
1270    DO WHILE RUNNING;
1280       OP = COREWORD(IP);
1290       DO CASE OP;
1300          DO; RUNNING = 0; END;
1310          DO; STACK(SP) = COREWORD(IP + 1); SP = SP + 1; IP = IP + 2; END;
1320          DO; SP = SP - 1; STACK(SP - 1) = STACK(SP - 1) + STACK(SP); IP = IP + 1; END;
1330          DO; SP = SP - 1; STACK(SP - 1) = STACK(SP - 1) - STACK(SP); IP = IP + 1; END;
1340          DO; SP = SP - 1; STACK(SP - 1) = STACK(SP - 1) * STACK(SP); IP = IP + 1; END;
1350          DO; SP = SP - 1; STACK(SP - 1) = STACK(SP - 1) / STACK(SP); IP = IP + 1; END;
1360       END;
1370    END;
1380    OUTPUT = 'VM RESULT = ' || STACK(0);
1390    OUTPUT = '';
1400 END COMPILE_AND_RUN;
1410
1420 OUTPUT = 'DXPL MINI-COMPILER, BYTECODE DISASSEMBLER & STACK VM';
1430 CALL COMPILE_AND_RUN('(3 + 5) * 4 - 6 / 2');
1440 CALL COMPILE_AND_RUN('2 * (10 + 4) - 8 / 2');
1450 EOF
"""

DXPL_DDSPLAY_SRC = """100 /* NAME: DXPLIB***:DDSPLAY  (SYSTEM DXPL / SCIENTIFIC XPL) */
110 /* DESCRIPTION: Direct ABLE/DDS hardware port audio synthesizer in XPL */
120 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
130 DECLARE P_VOICE LITERALLY '50', P_FREQ LITERALLY '51', P_DUR LITERALLY '52';
140 DECLARE P_TIMBRE LITERALLY '53', P_INDEX LITERALLY '54', P_MOD LITERALLY '55';
150 DECLARE P_GATE LITERALLY '56', P_RENDER LITERALLY '58';
160 DECLARE MEL_HZ(5) FIXED DATA(262, 330, 392, 523, 392, 523);
170 DECLARE MEL_MS(5) FIXED DATA(220, 220, 220, 360, 220, 500);
180 DECLARE BASS_HZ(2) FIXED DATA(131, 196, 262);
190 DECLARE BASS_MS(2) FIXED DATA(660, 580, 500);
200 DECLARE I FIXED;
210
220 OUTPUT = 'DXPLIB***:DDSPLAY -- DIRECT ABLE/DDS HARDWARE PORT SYNTHESIZER';
230 WRITE(P_GATE) = 0; /* Clear note and DAC buffers */
240
250 /* Voice 1: KLANG FM melody */
260 WRITE(P_VOICE) = 1;
270 WRITE(P_TIMBRE) = 0; /* KLANG */
280 WRITE(P_INDEX) = 28; /* 2.8 */
290 WRITE(P_MOD) = 200;  /* 2.00 */
300 DO I = 0 TO 5;
310    WRITE(P_FREQ) = MEL_HZ(I);
320    WRITE(P_DUR) = MEL_MS(I);
330    WRITE(P_GATE) = 1;
340 END;
350
360 /* Voice 2: BELL accompaniment */
370 WRITE(P_VOICE) = 2;
380 WRITE(P_TIMBRE) = 3; /* BELL */
390 WRITE(P_INDEX) = 38; /* 3.8 */
400 WRITE(P_MOD) = 141;  /* 1.41 */
410 DO I = 0 TO 2;
420    WRITE(P_FREQ) = BASS_HZ(I);
430    WRITE(P_DUR) = BASS_MS(I);
440    WRITE(P_GATE) = 1;
450 END;
460
470 WRITE(P_RENDER) = 1; /* Synthesize DXPL_OUT.wav and play on TTY */
480 OUTPUT = 'SAMPLES RENDERED = ' || READ(P_RENDER);
490 EOF
"""

DXPL_SCRGEN_SRC = """100 /* NAME: DXPLIB***:SCRGEN  (SYSTEM DXPL) */
110 /* DESCRIPTION: Writes a two-voice SCRIPT score to DTSS file XPLSCORE */
120 /* NOTE: Modern clean-room demonstration (not a preserved historical artifact). */
130 DECLARE LINE CHARACTER;
140
150 OUTPUT = 'DXPLIB***:SCRGEN -- GENERATING SCRIPT SCORE FILE "XPLSCORE"...';
160 CALL OPEN(1, 'XPLSCORE', 'W');
170 OUTPUT(1) = '* NOTE: Clean-room demonstration generated by DXPLIB***:SCRGEN.';
180 OUTPUT(1) = 'TITLE DXPL ALGORITHMIC ETUDE';
190 OUTPUT(1) = 'COMPOSER DXPLIB:SCRGEN';
200 OUTPUT(1) = 'TEMPO 128';
210 OUTPUT(1) = 'VOICE 1';
220 OUTPUT(1) = 'TIMBRE KLANG';
230 OUTPUT(1) = 'PITCH:  C4    E4-14C G4+2C B4    C5';
240 OUTPUT(1) = 'RHYTHM: 8     8      8     8     2';
250 OUTPUT(1) = 'VOICE 2';
260 OUTPUT(1) = 'TIMBRE SING';
270 OUTPUT(1) = 'PITCH:  C3    G3     E3    G3    C3';
280 OUTPUT(1) = 'RHYTHM: 4     8      8     4     2';
290 CALL CLOSE(1);
300
310 OUTPUT = 'VERIFYING SAVED CATALOG FILE XPLSCORE:';
320 CALL OPEN(2, 'XPLSCORE', 'R');
330 DO WHILE MORE(2);
340    LINE = INPUT(2);
350    OUTPUT = '  ' || LINE;
360 END;
370 CALL CLOSE(2);
380 OUTPUT = 'DONE. RUN "SYNTH", THEN "LOAD XPLSCORE" AND "PLAY".';
390 EOF
"""


# ----------------------------------------------------------------------
# MUSLIB*** — Bregman Electronic Music Studio & DDS Library
# ----------------------------------------------------------------------

MUSLIB_BREGMAN_TEXT = """DARTMOUTH ELECTRONIC MUSIC STUDIO (BREGMAN STUDIO) & THE DDS
================================================================

1. HISTORY AT DARTMOUTH COLLEGE (1967-1980)
   - 1967: Composer Jon Appleton founded Dartmouth's electronic music
     studio (later named the Bregman Electronic Music Studio in honor of
     Gerald Bregman '54, with support from President John G. Kemeny).
   - 1972-1975: Jon Appleton (Music), Sydney A. Alonso (Thayer School of
     Engineering), and undergraduate programmer Cameron Jones developed
     the Dartmouth Digital Synthesizer (DDS), funded in part by an Alfred
     P. Sloan Foundation grant for Computer-Assisted Instruction (CAI).
   - 1976: Smithsonian Folkways released "The Dartmouth Digital
     Synthesizer" (FTS 33442), featuring Jon Appleton's "Georganna's
     Farewell", Lars-Gunnar Bodin's "Bilder", Russell Pinkston's
     "Emergence", and William Brunson's "Tapestry I".
   - 1976-1978: Alonso and Jones founded New England Digital (NED) in
     Norwich, Vermont, building the 16-bit ABLE processor, Scientific
     XPL (DXPL-family) compiler, and the commercial Synclavier.
   - 1978: Folkways released Appleton's "Music for Synclavier and Other
     Digital Systems" (FTS 33445), including "The Sydsing Camklang"
     (named for SYDney, SING, CAMeron, and KLANG).

2. SYNTHESIS LANGUAGES & TOOLS IN THIS DTSS INSTALLATION
   Type SYNTH (or SCRIPT, DDS, MUSIC) at SIMON's READY prompt to launch
   the interactive Dartmouth Digital Synthesizer:
     - KLANG    2-operator Frequency Modulation (FM) synthesis
     - SING     16-partial additive harmonic synthesis
     - WIND     Soft-attack FM with breath modulation
     - SCRIPT   Cameron Jones's alphanumeric PITCH/RHYTHM score language
                supporting microtonal cent offsets (e.g. C4+25C, A4-33C)

3. MUSLIB*** PROGRAMS & SCORES
   OLD MUSLIB***:BREGMAN     This historical reference note (DATA)
   OLD MUSLIB***:EARTRAIN    Sloan CAI interval & ratio ear-training tutor
   OLD MUSLIB***:FMCHART     FM sideband & microtonal tuning calculator
   OLD MUSLIB***:KLANGSIM    Cameron Jones KLANG/SING DXPL wavetable demo
   OLD MUSLIB***:SCRIPT      Two-voice SCRIPT score (load via LOAD MUSLIB***:SCRIPT)
   OLD MUSLIB***:SYDSING     Microtonal study inspired by The Sydsing Camklang

NOTE: The programs, SCRIPT scores, and synthesis engine in MUSLIB*** and
SYNTH are modern clean-room reconstructions modeled after published accounts,
NOT recovered historical Dartmouth, Bregman Studio, or NED software artifacts.
"""

MUSLIB_EARTRAIN_SRC = """100 'NAME: MUSLIB***:EARTRAIN
110 'BY: Bregman Electronic Music Studio (Sloan Foundation CAI Study)
120 'DESCRIPTION: Interactive musical interval & just-intonation ratio trainer
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH BREGMAN STUDIO -- CAI EAR-TRAINING & RATIO TUTOR"
140 PRINT "1 = JUST INTONATION RATIO TABLE"
150 PRINT "2 = INTERVAL IDENTIFICATION QUIZ"
160 PRINT "0 = EXIT"
170 PRINT "CHOICE";
180 INPUT C
190 IF C = 0 THEN 500
200 IF C = 1 THEN 240
210 IF C = 2 THEN 330
220 GOTO 170
240 PRINT
250 PRINT "INTERVAL"; TAB(22); "RATIO"; TAB(34); "CENTS (JUST)"; TAB(50); "12-TET HZ (C4=261.63)"
260 RESTORE
270 FOR I = 1 TO 6
280 READ N$, R$, CJ, HZ
290 PRINT N$; TAB(22); R$; TAB(34); CJ; TAB(50); HZ
300 NEXT I
310 PRINT
320 GOTO 170
330 PRINT
340 LET S = 0
350 RESTORE
360 FOR I = 1 TO 6
370 READ N$, R$, CJ, HZ
380 IF I > 3 THEN 430
390 PRINT "QUESTION "; I; ": WHICH INTERVAL HAS FREQUENCY RATIO "; R$; " ("; CJ; " CENTS)?"
400 INPUT A$
410 IF UCASE$(A$) = N$ THEN 420
415 PRINT "  CLOSE -- EXPECTED "; N$
418 GOTO 430
420 PRINT "  CORRECT!"
425 LET S = S + 1
430 NEXT I
440 PRINT "SCORE: "; S; " OUT OF 3."
450 PRINT
460 GOTO 170
470 DATA "UNISON", "1:1", 0, 261.63
475 DATA "MAJOR THIRD", "5:4", 386.3, 329.63
480 DATA "PERFECT FOURTH", "4:3", 498.0, 349.23
485 DATA "PERFECT FIFTH", "3:2", 702.0, 392.00
490 DATA "MAJOR SIXTH", "5:3", 884.4, 440.00
495 DATA "OCTAVE", "2:1", 1200.0, 523.25
500 PRINT "GOODBYE FROM BREGMAN STUDIO CAI."
510 END
"""

MUSLIB_FMCHART_SRC = """100 'NAME: MUSLIB***:FMCHART
110 'BY: Bregman Electronic Music Studio / DDS Timbre Lab
120 'DESCRIPTION: FM sideband & Appleton microtonal cent frequency calculator
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH DIGITAL SYNTHESIZER -- FM & MICROTONAL CALCULATOR"
140 PRINT "ENTER CARRIER HZ (OR 0 TO EXIT)";
150 INPUT FC
160 IF FC <= 0 THEN 400
170 PRINT "ENTER MODULATOR RATIO (E.G. 2.0 OR 1.414) AND CENTS OFFSET";
180 INPUT MR, CT
190 LET F1 = FC * (2 ^ (CT / 1200))
200 LET FM = F1 * MR
210 PRINT
220 PRINT "SHIFTED CARRIER: "; F1; " HZ   MODULATOR: "; FM; " HZ"
230 PRINT "ORDER K"; TAB(14); "LOWER |FC-K*FM|"; TAB(36); "UPPER FC+K*FM"
240 FOR K = 0 TO 4
250 LET LO = ABS(F1 - K * FM)
260 LET HI = F1 + K * FM
270 PRINT K; TAB(14); INT(LO * 100 + 0.5) / 100; TAB(36); INT(HI * 100 + 0.5) / 100
280 NEXT K
290 PRINT
300 GOTO 140
400 END
"""

MUSLIB_KLANGSIM_SRC = """100 /* NAME: MUSLIB***:KLANGSIM  (SYSTEM DXPL) */
110 /* BY: Bregman Studio / after Cameron Jones's KLANG & SING routines */
120 /* DESCRIPTION: Generates 12-bit DDS additive/FM wavetable & ADSR envelope */
125 /* NOTE: Modern clean-room reconstruction (not a preserved historical artifact). */
130 DECLARE SAMPLES LITERALLY '16', TWO_PI LITERALLY '6.2831853';
140 DECLARE TABLE(15) FIXED, I FIXED, ENV FIXED, K FIXED;
150 DECLARE PHASE FLOATING, VAL FLOATING, LINE CHARACTER;
160
170 OUTPUT = 'KLANGSIM -- CAMERON JONES DDS 12-BIT WAVETABLE & ADSR (DXPL)';
180 OUTPUT = 'PARTIALS: H1=1.00, H2=0.50, H3=0.25  (SING ADDITIVE MODE)';
190 DO I = 0 TO 15;
200    PHASE = FLOATING(I) / 16.0;
210    VAL = SIN(TWO_PI * PHASE) + 0.5 * SIN(2.0 * TWO_PI * PHASE)
220        + 0.25 * SIN(3.0 * TWO_PI * PHASE);
230    TABLE(I) = INT((VAL / 1.75) * 2047.0);
240    ENV = 2047;
250    IF I < 3 THEN ENV = (I + 1) * 680;
260    ELSE IF I > 11 THEN ENV = (16 - I) * 450;
270    LINE = '';
280    DO K = 1 TO INT(((VAL / 1.75) + 1.0) * 12.0 + 0.5);
290       LINE = LINE || ' ';
300    END;
310    OUTPUT = 'IDX=' || SUBSTR('0' || I, LENGTH('0' || I) - 2, 2)
320       || '  DAC12=' || TABLE(I) || '  ENV=' || ENV || '  ' || LINE || '*';
330 END;
340 EOF
"""

MUSLIB_SCRIPT_TEXT = """* NAME: MUSLIB***:SCRIPT
* Cameron Jones SCRIPT alphanumeric notation (load with: SYNTH -> LOAD MUSLIB***:SCRIPT)
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE HANOVER CHORALE STUDY
COMPOSER BREGMAN ELECTRONIC MUSIC STUDIO
TEMPO 112
VOICE 1
TIMBRE KLANG
PITCH:  C4    E4    G4    A4    G4    F4    E4    D4    C4
RHYTHM: 4     4     4     4     2     4     4     4     2
VOICE 2
TIMBRE SING
PITCH:  C3    C3    E3    F3    E3    D3    C3    G2    C3
RHYTHM: 4     4     4     4     2     4     4     4     2
"""

MUSLIB_SYDSING_TEXT = """* NAME: MUSLIB***:SYDSING
* Bregman Studio / DDS Etude inspired by Jon Appleton's "The Sydsing Camklang" (1976)
* NOTE: Clean-room reconstruction (not a preserved historical artifact).
TITLE SYDSING STUDY (BREGMAN STUDIO 1976)
COMPOSER BREGMAN STUDIO / AFTER JON APPLETON
TEMPO 116
VOICE 1
TIMBRE KLANG
PITCH:  C4    D4+20C E4-14C G4     A4+25C G4     E4-14C C4
RHYTHM: 8     8      8      4      8      8      4      2
VOICE 2
TIMBRE SING
PITCH:  C3    R      G3     C3     F3+12C R      G3     C3
RHYTHM: 4     8      8      4      4      8      8      2
"""

from dtss.music import BUILTIN_STUDIES as _DDS_BUILTIN_STUDIES

MUSLIB_NOCTURNE_TEXT = (
    "* NAME: MUSLIB***:NOCTURNE\n"
    + _DDS_BUILTIN_STUDIES["NOCTURNE"]
)
