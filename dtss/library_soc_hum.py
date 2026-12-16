"""Clean-room Dartmouth Social Sciences / Project IMPRESS (SOCLIB***),
Economics & Tuck Business (ECONLIB***), Psychology (PSYCHLIB***),
Classics / Languages / Philosophy (LANGLIB***), and Geography (GEOGLIB***)
programs for the 1979/1980 DTSS emulator.

NOTE: All programs in this module are modern clean-room reconstructions and
demonstrations written for this emulator. They are NOT preserved historical
DTSS archival artifacts.
"""

from __future__ import annotations

# ----------------------------------------------------------------------
# SOCLIB*** — Sociology, Government & Project IMPRESS
# ----------------------------------------------------------------------

SOC_IMPRESS_SRC = """100 'NAME: SOCLIB***:IMPRESS
110 'BY: Project IMPRESS (after Edmund D. Meyers Jr. & James A. Davis)
120 'DESCRIPTION: Interactive social-science survey frequency & crosstab analyzer
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "PROJECT IMPRESS -- DARTMOUTH SOCIAL SCIENCE SURVEY ANALYZER"
140 PRINT "DATASET: NEW ENGLAND VOTER STUDY (N = 20)"
150 DIM R$(20), P$(20), V$(20)
160 FOR I = 1 TO 20
170 READ R$(I), P$(I), V$(I)
180 NEXT I
190 DATA "NORTH", "DEM", "YES", "NORTH", "DEM", "YES", "NORTH", "REP", "NO", "NORTH", "IND", "YES"
192 DATA "NORTH", "DEM", "YES", "NORTH", "REP", "NO", "SOUTH", "REP", "NO", "SOUTH", "REP", "NO"
194 DATA "SOUTH", "DEM", "YES", "SOUTH", "REP", "NO", "SOUTH", "IND", "NO", "SOUTH", "DEM", "YES"
196 DATA "WEST", "IND", "YES", "WEST", "DEM", "YES", "WEST", "REP", "NO", "WEST", "REP", "NO"
198 DATA "WEST", "DEM", "YES", "WEST", "IND", "NO", "NORTH", "REP", "YES", "SOUTH", "DEM", "NO"
200 PRINT "1 = PARTY FREQUENCY TABLE   2 = CROSSTAB (PARTY X VOTE) & CHI2   0 = EXIT"
210 PRINT "IMPRESS COMMAND";
220 INPUT C
230 IF C = 0 THEN 500
240 IF C = 1 THEN 280
250 IF C = 2 THEN 360
260 GOTO 210
280 LET ND = 0
282 LET NR = 0
284 LET NI = 0
286 FOR I = 1 TO 20
288 IF P$(I) = "DEM" THEN LET ND = ND + 1
290 IF P$(I) = "REP" THEN LET NR = NR + 1
292 IF P$(I) = "IND" THEN LET NI = NI + 1
294 NEXT I
296 PRINT
298 PRINT "VARIABLE: PARTY   N = 20"
300 PRINT "  DEM: "; ND; " ("; ND * 5; "%)"
302 PRINT "  REP: "; NR; " ("; NR * 5; "%)"
304 PRINT "  IND: "; NI; " ("; NI * 5; "%)"
306 PRINT
308 GOTO 210
360 LET A = 0
362 LET B = 0
364 LET C1 = 0
366 LET D1 = 0
368 FOR I = 1 TO 20
370 IF P$(I) = "DEM" AND V$(I) = "YES" THEN LET A = A + 1
372 IF P$(I) = "DEM" AND V$(I) = "NO" THEN LET B = B + 1
374 IF P$(I) = "REP" AND V$(I) = "YES" THEN LET C1 = C1 + 1
376 IF P$(I) = "REP" AND V$(I) = "NO" THEN LET D1 = D1 + 1
378 NEXT I
380 LET NT = A + B + C1 + D1
382 LET DEN = (A + B) * (C1 + D1) * (A + C1) * (B + D1)
384 LET CHI2 = (NT * ((A * D1 - B * C1) ^ 2)) / DEN
386 PRINT
388 PRINT "CROSSTAB: PARTY (DEM/REP) BY VOTE (YES/NO)  N ="; NT
390 PRINT "        YES    NO    TOTAL"
392 PRINT "  DEM   "; A; TAB(15); B; TAB(21); A + B
394 PRINT "  REP   "; C1; TAB(15); D1; TAB(21); C1 + D1
396 PRINT "PEARSON CHI-SQUARE = "; INT(CHI2 * 1000 + 0.5) / 1000; " (DF = 1)"
398 PRINT
400 GOTO 210
500 END
"""

SOC_CHI2_SRC = """100 'NAME: SOCLIB***:CHISQ
110 'BY: Dartmouth Sociology Department
120 'DESCRIPTION: 2x2 contingency table chi-square test & Cramer's V
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH SOCIOLOGY -- 2X2 CHI-SQUARE & CRAMER'S V"
140 LET A = 42
150 LET B = 18
160 LET C = 24
170 LET D = 36
180 LET N = A + B + C + D
190 LET CHI2 = N * ((A * D - B * C) ^ 2) / ((A + B) * (C + D) * (A + C) * (B + D))
200 LET V = SQR(CHI2 / N)
210 PRINT "TABLE: ("; A; ","; B; ") / ("; C; ","; D; ")   N ="; N
220 PRINT "CHI-SQUARE = "; INT(CHI2 * 1000 + 0.5) / 1000; " (DF = 1)"
230 PRINT "CRAMER'S V = "; INT(V * 1000 + 0.5) / 1000
240 END
"""


# ----------------------------------------------------------------------
# ECONLIB*** — Economics & Tuck School of Business
# ----------------------------------------------------------------------

ECON_LEONTIEF_SRC = """100 'NAME: ECONLIB***:LEONTIEF
110 'BY: Dartmouth Economics Department
120 'DESCRIPTION: 3-sector Leontief input-output model via MAT INV
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH ECONOMICS -- 3-SECTOR LEONTIEF INPUT-OUTPUT MODEL"
140 DIM A(3,3), ID(3,3), L(3,3), LI(3,3), D(3,1), X(3,1)
150 MAT READ A(3,3)
160 DATA 0.20, 0.15, 0.10
170 DATA 0.10, 0.25, 0.15
180 DATA 0.05, 0.10, 0.20
190 MAT READ D(3,1)
200 DATA 100, 200, 150
210 MAT ID = IDN(3,3)
220 MAT L = ID - A
230 MAT LI = INV(L)
240 MAT X = LI * D
250 PRINT "FINAL DEMAND VECTOR D = (100, 200, 150)"
260 PRINT "REQUIRED TOTAL OUTPUT X = INV(I - A) * D:"
270 MAT PRINT X;
280 END
"""

ECON_ISLM_SRC = """100 'NAME: ECONLIB***:ISLM
110 'BY: Dartmouth Economics Department
120 'DESCRIPTION: Keynesian IS-LM macroeconomic equilibrium solver
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH ECONOMICS -- KEYNESIAN IS-LM EQUILIBRIUM"
140 PRINT "IS: C=100+0.75Y, I=250-1500R, G=200  |  LM: M/P=400, L=0.20Y-1000R"
150 LET A1 = 0.25
152 LET B1 = 1500
154 LET C1 = 550
160 LET A2 = 0.20
162 LET B2 = -1000
164 LET C2 = 400
170 LET D0 = A1 * B2 - A2 * B1
180 LET YEQ = (C1 * B2 - C2 * B1) / D0
190 LET REQ = (A1 * C2 - A2 * C1) / D0
200 LET MULT = 1 / (1 - 0.75)
210 PRINT "EQUILIBRIUM INCOME Y*        = "; INT(YEQ * 100 + 0.5) / 100
220 PRINT "EQUILIBRIUM INTEREST RATE R* = "; INT(REQ * 10000 + 0.5) / 100; "%"
230 PRINT "SPENDING MULTIPLIER K        = "; MULT
240 END
"""

ECON_NPV_SRC = """100 'NAME: ECONLIB***:NPVIRR
110 'BY: Tuck School of Business Finance
120 'DESCRIPTION: Capital budgeting NPV and IRR (via bisection)
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "TUCK SCHOOL OF BUSINESS -- CAPITAL BUDGETING NPV & IRR"
140 DIM CF(4)
150 FOR I = 0 TO 4
160 READ CF(I)
170 NEXT I
180 DATA -1000, 350, 400, 450, 300
190 LET R = 0.10
200 LET NPV = 0
210 FOR I = 0 TO 4
220 LET NPV = NPV + CF(I) / ((1 + R) ^ I)
230 NEXT I
240 LET LO = 0.0
242 LET HI = 1.0
250 FOR IT = 1 TO 30
252 LET MID = 0.5 * (LO + HI)
254 LET V = 0
256 FOR I = 0 TO 4
258 LET V = V + CF(I) / ((1 + MID) ^ I)
260 NEXT I
262 IF V > 0 THEN LET LO = MID
264 IF V <= 0 THEN LET HI = MID
266 NEXT IT
270 LET IRR = 0.5 * (LO + HI)
280 PRINT "CASH FLOWS: (-1000, 350, 400, 450, 300)"
290 PRINT "NPV AT 10% = $"; INT(NPV * 100 + 0.5) / 100
300 PRINT "INTERNAL RATE OF RETURN (IRR) = "; INT(IRR * 10000 + 0.5) / 100; "%"
310 END
"""

ECON_COBWEB_SRC = """100 'NAME: ECONLIB***:COBWEB
110 'BY: Dartmouth Economics Department
120 'DESCRIPTION: Supply-and-demand Cobweb price dynamics simulator
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH ECONOMICS -- COBWEB PRICE DYNAMICS"
140 PRINT "QD = 100 - 2*P(T),   QS = -20 + 1.2*P(T-1),   P* = 37.50"
150 LET P = 20
160 PRINT "PERIOD"; TAB(10); "PRICE P(T)"; TAB(24); "QUANTITY Q"
170 FOR T = 0 TO 8
180 LET Q = 100 - 2 * P
190 PRINT T; TAB(10); INT(P * 100 + 0.5) / 100; TAB(24); INT(Q * 100 + 0.5) / 100
200 LET QS = -20 + 1.2 * P
210 LET P = (100 - QS) / 2
220 NEXT T
230 END
"""


# ----------------------------------------------------------------------
# PSYCHLIB*** — Dartmouth Psychology Department
# ----------------------------------------------------------------------

PSYCH_SDT_SRC = """100 'NAME: PSYCHLIB***:SIGDET
110 'BY: Dartmouth Psychology Department
120 'DESCRIPTION: Signal Detection Theory d-prime & likelihood criterion beta
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PSYCHOLOGY -- SIGNAL DETECTION THEORY (D' & BETA)"
140 LET H = 0.84
150 LET FA = 0.16
160 LET PR = H
170 GOSUB 300
180 LET ZH = ZV
190 LET PR = FA
200 GOSUB 300
210 LET ZFA = ZV
220 LET DP = ZH - ZFA
230 LET BETA = EXP(-0.5 * (ZH * ZH - ZFA * ZFA))
240 PRINT "HIT RATE ="; H; "  FALSE ALARM ="; FA
250 PRINT "Z(HIT) ="; INT(ZH * 1000 + 0.5) / 1000; "  Z(FA) ="; INT(ZFA * 1000 + 0.5) / 1000
260 PRINT "SENSITIVITY D' ="; INT(DP * 1000 + 0.5) / 1000; "  CRITERION BETA ="; INT(BETA * 1000 + 0.5) / 1000
270 GOTO 400
300 REM INVERSE NORMAL APPROXIMATION FOR PROBABILITY PR
305 LET SG = 1
310 LET P1 = PR
315 IF P1 < 0.5 THEN 325
320 LET P1 = 1 - P1
322 GOTO 330
325 LET SG = -1
330 LET T = SQR(-2 * LOG(P1))
335 LET ZV = T - (2.515517 + 0.802853 * T + 0.010328 * T * T) / (1 + 1.432788 * T + 0.189269 * T * T + 0.001308 * T * T * T)
340 LET ZV = SG * ZV
345 RETURN
400 END
"""

PSYCH_RESWAG_SRC = """100 'NAME: PSYCHLIB***:RESWAG
110 'BY: Dartmouth Psychology Department
120 'DESCRIPTION: Rescorla-Wagner associative learning & extinction curve
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PSYCHOLOGY -- RESCORLA-WAGNER LEARNING CURVE"
140 PRINT "TRIALS 1..10 ACQUISITION (LAMBDA=1.0), 11..18 EXTINCTION (LAMBDA=0.0)"
150 LET V = 0
160 LET AB = 0.25
170 PRINT "TRIAL"; TAB(10); "PHASE"; TAB(22); "STRENGTH V"; TAB(36); "CURVE"
180 FOR TR = 1 TO 18
190 LET LAM = 1.0
200 LET PH$ = "ACQUISITION"
210 IF TR > 10 THEN LET LAM = 0.0
220 IF TR > 10 THEN LET PH$ = "EXTINCTION"
230 LET V = V + AB * (LAM - V)
240 LET BARS = INT(V * 24 + 0.5)
242 LET L$ = ""
244 FOR J = 1 TO BARS
246 LET L$ = L$ & "#"
248 NEXT J
250 PRINT TR; TAB(10); PH$; TAB(22); INT(V * 1000 + 0.5) / 1000; TAB(36); L$
260 NEXT TR
270 END
"""

PSYCH_FECHNER_SRC = """100 'NAME: PSYCHLIB***:PSYCHOPH
110 'BY: Dartmouth Psychology (honoring John C. Baird's psychophysics work)
120 'DESCRIPTION: Weber-Fechner log law vs. Stevens power-law scaling
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PSYCHOLOGY -- WEBER-FECHNER VS. STEVENS POWER LAW"
140 PRINT "INTENSITY"; TAB(14); "FECHNER LN(I)"; TAB(30); "BRIGHT(N=0.33)"; TAB(46); "SHOCK(N=3.5)"
150 FOR I = 1 TO 10 STEP 2
160 LET FECH = LOG(I)
170 LET BRIT = I ^ 0.33
180 LET SHOK = (I ^ 3.5) / 100
190 PRINT I; TAB(14); INT(FECH * 1000 + 0.5) / 1000; TAB(30); INT(BRIT * 1000 + 0.5) / 1000; TAB(46); INT(SHOK * 1000 + 0.5) / 1000
200 NEXT I
210 END
"""


# ----------------------------------------------------------------------
# LANGLIB*** — Classics (Calculi), Languages (Rassias), Philosophy
# ----------------------------------------------------------------------

LANG_LATIN_SRC = """100 'NAME: LANGLIB***:LATIN
110 'BY: Dartmouth Classics (after Stephen V. F. Waite's Calculi)
120 'DESCRIPTION: Latin 1st declension & 1st conjugation morphology drill
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH CLASSICS (CALCULI) -- LATIN MORPHOLOGY DRILL"
140 PRINT "1 = PUELLA (1ST DECLENSION) & AMO (1ST CONJUGATION) TABLE"
150 PRINT "2 = MORPHOLOGY QUIZ   0 = EXIT"
160 PRINT "CHOICE";
170 INPUT C
180 IF C = 0 THEN 400
190 IF C = 1 THEN 230
200 IF C = 2 THEN 300
210 GOTO 160
230 PRINT
232 PRINT "CASE"; TAB(16); "SINGULAR"; TAB(30); "PLURAL"
234 RESTORE
236 FOR I = 1 TO 5
238 READ CS$, SG$, PL$
240 PRINT CS$; TAB(16); SG$; TAB(30); PL$
242 NEXT I
244 PRINT
246 GOTO 160
300 LET SC = 0
302 RESTORE
304 FOR I = 1 TO 3
306 READ CS$, SG$, PL$
308 PRINT "WHAT IS THE "; CS$; " SINGULAR OF PUELLA?"
310 INPUT A$
312 IF UCASE$(A$) = SG$ THEN 320
314 PRINT "  EXPECTED "; SG$
316 GOTO 324
320 PRINT "  CORRECT!"
322 LET SC = SC + 1
324 NEXT I
326 PRINT "SCORE: "; SC; " OUT OF 3."
328 GOTO 160
340 DATA "NOMINATIVE", "PUELLA", "PUELLAE"
342 DATA "GENITIVE", "PUELLAE", "PUELLARUM"
344 DATA "DATIVE", "PUELLAE", "PUELLIS"
346 DATA "ACCUSATIVE", "PUELLAM", "PUELLAS"
348 DATA "ABLATIVE", "PUELLA", "PUELLIS"
400 END
"""

LANG_FRENCH_SRC = """100 'NAME: LANGLIB***:RASSIAS
110 'BY: Dartmouth Romance Languages (honoring John Rassias's method)
120 'DESCRIPTION: French -ER verb conjugation table & rapid drill
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH FRENCH (RASSIAS METHOD) -- PARLER PRESENT TENSE"
140 PRINT "1 = CONJUGATION TABLE   2 = RAPID DRILL   0 = EXIT"
150 PRINT "CHOICE";
160 INPUT C
170 IF C = 0 THEN 400
180 IF C = 1 THEN 220
190 IF C = 2 THEN 290
200 GOTO 150
220 PRINT
222 RESTORE
224 FOR I = 1 TO 6
226 READ PR$, FM$
228 PRINT PR$; TAB(16); FM$
230 NEXT I
232 PRINT
234 GOTO 150
290 LET SC = 0
292 RESTORE
294 FOR I = 1 TO 3
296 READ PR$, FM$
298 PRINT PR$; " + PARLER = ?"
300 INPUT A$
302 IF UCASE$(A$) = FM$ THEN 310
304 PRINT "  NON -- "; FM$
306 GOTO 314
310 PRINT "  TRES BIEN!"
312 LET SC = SC + 1
314 NEXT I
316 PRINT "SCORE: "; SC; " OUT OF 3."
318 GOTO 150
340 DATA "JE", "PARLE", "TU", "PARLES", "IL/ELLE", "PARLE"
342 DATA "NOUS", "PARLONS", "VOUS", "PARLEZ", "ILS/ELLES", "PARLENT"
400 END
"""

LANG_TRUTH_SRC = """100 'NAME: LANGLIB***:TRUTHTBL
110 'BY: Dartmouth Philosophy Department
120 'DESCRIPTION: Propositional logic truth table & Modus Ponens tautology check
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PHILOSOPHY -- PROPOSITIONAL LOGIC TRUTH TABLE"
140 PRINT "P"; TAB(6); "Q"; TAB(12); "P&Q"; TAB(19); "P|Q"; TAB(26); "P->Q"; TAB(34); "((P->Q)&P)->Q"
150 LET TAUT = 1
160 FOR P = 1 TO 0 STEP -1
170 FOR Q = 1 TO 0 STEP -1
180 LET CND = P * Q
190 LET DIS = 0
200 IF P = 1 OR Q = 1 THEN LET DIS = 1
210 LET IMP = 1
220 IF P = 1 AND Q = 0 THEN LET IMP = 0
230 LET MP = 1
240 IF (IMP = 1 AND P = 1) AND Q = 0 THEN LET MP = 0
250 IF MP = 0 THEN LET TAUT = 0
260 PRINT P; TAB(6); Q; TAB(12); CND; TAB(19); DIS; TAB(26); IMP; TAB(34); MP
270 NEXT Q
280 NEXT P
290 IF TAUT = 1 THEN PRINT "MODUS PONENS VERIFIED AS TAUTOLOGY."
300 END
"""

LANG_STYLOM_SRC = """100 'NAME: LANGLIB***:STYLOM
110 'BY: Dartmouth Humanities Computing (after Calculi)
120 'DESCRIPTION: Text stylometry, word count & mean word-length analyzer
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH HUMANITIES COMPUTING -- STYLOMETRY ANALYZER"
140 LET NW = 0
142 LET NC = 0
144 LET MAXW = 0
150 FOR S = 1 TO 2
160 READ T$
170 PRINT "TEXT"; S; ": "; T$
180 LET L = LEN(T$)
190 LET WL = 0
200 FOR P = 1 TO L
210 LET CH$ = SEG$(T$, P, P)
220 IF CH$ >= "A" AND CH$ <= "Z" THEN 250
230 IF WL > 0 THEN LET NW = NW + 1
232 IF WL > MAXW THEN LET MAXW = WL
234 LET WL = 0
236 GOTO 260
250 LET WL = WL + 1
252 LET NC = NC + 1
260 NEXT P
262 IF WL > 0 THEN LET NW = NW + 1
264 IF WL > MAXW THEN LET MAXW = WL
270 NEXT S
280 PRINT "TOTAL WORDS ="; NW; "  TOTAL LETTERS ="; NC
290 PRINT "MEAN WORD LENGTH ="; INT((NC / NW) * 100 + 0.5) / 100; "  LONGEST WORD ="; MAXW
300 DATA "ARMA VIRUMQUE CANO TROIAE QUI PRIMUS AB ORIS"
310 DATA "COMPUTING AT DARTMOUTH SERVED BOTH SCIENCE AND CLASSICS"
320 END
"""


# ----------------------------------------------------------------------
# GEOGLIB*** — Dartmouth Geography Department
# ----------------------------------------------------------------------

GEOG_GRTCIRC_SRC = """100 'NAME: GEOGLIB***:GRTCIRC
110 'BY: Dartmouth Geography (honoring Robert E. Huke)
120 'DESCRIPTION: Great-circle haversine distance & bearing from Hanover, NH
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH GEOGRAPHY -- GREAT-CIRCLE DISTANCE FROM HANOVER, NH"
140 LET PI = 3.14159265
150 LET RAD = PI / 180
160 LET LA1 = 43.7022 * RAD
170 LET LO1 = -72.2896 * RAD
180 PRINT "ORIGIN: HANOVER, NH (43.7022 N, 72.2896 W)"
190 PRINT "DESTINATION"; TAB(18); "DIST (KM)"; TAB(32); "DIST (MI)"; TAB(46); "BEARING (DEG)"
200 FOR I = 1 TO 4
210 READ N$, LA2D, LO2D
220 LET LA2 = LA2D * RAD
230 LET LO2 = LO2D * RAD
240 LET DLA = LA2 - LA1
250 LET DLO = LO2 - LO1
260 LET A = SIN(DLA / 2) ^ 2 + COS(LA1) * COS(LA2) * (SIN(DLO / 2) ^ 2)
270 LET C = 2 * ATN(SQR(A) / SQR(1 - A))
280 LET KM = 6371 * C
290 LET MI = KM * 0.621371
300 LET Y = SIN(DLO) * COS(LA2)
310 LET X = COS(LA1) * SIN(LA2) - SIN(LA1) * COS(LA2) * COS(DLO)
320 LET BR = ATN(Y / X) / RAD
330 IF X < 0 THEN LET BR = BR + 180
340 IF BR < 0 THEN LET BR = BR + 360
350 PRINT N$; TAB(18); INT(KM + 0.5); TAB(32); INT(MI + 0.5); TAB(46); INT(BR * 10 + 0.5) / 10
360 NEXT I
370 DATA "BOSTON, MA", 42.3601, -71.0589
372 DATA "LONDON, UK", 51.5074, -0.1278
374 DATA "TOKYO, JP", 35.6762, 139.6503
376 DATA "MANILA, PH", 14.5995, 120.9842
380 END
"""

GEOG_GRAVITY_SRC = """100 'NAME: GEOGLIB***:GRAVITY
110 'BY: Dartmouth Geography Department
120 'DESCRIPTION: Spatial gravity interaction model from Hanover, NH
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH GEOGRAPHY -- SPATIAL GRAVITY MODEL (HANOVER POP=9000)"
140 LET PH = 9000
150 PRINT "TOWN"; TAB(18); "POP"; TAB(28); "DIST(KM)"; TAB(40); "GRAVITY INDEX"
160 FOR I = 1 TO 4
170 READ T$, PT, DK
180 LET G = (PH * PT) / (DK * DK)
190 PRINT T$; TAB(18); PT; TAB(28); DK; TAB(40); INT(G + 0.5)
200 NEXT I
210 DATA "LEBANON, NH", 11100, 8
212 DATA "WHITE RIVER, VT", 2300, 7
214 DATA "CONCORD, NH", 30400, 95
216 DATA "BOSTON, MA", 563000, 200
220 END
"""
