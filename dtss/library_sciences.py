"""Clean-room Dartmouth Physics/Astronomy (PHYSLIB***), Chemistry (CHEMLIB***),
and Mathematics (MATHLIB***) programs for the 1979/1980 DTSS emulator.

NOTE: All programs in this module are modern clean-room reconstructions and
demonstrations written for this emulator (inspired by NSF Project COEXIST,
Kemeny & Snell, Kreider, Wegner, Spencer, and Ditchfield). They are NOT
preserved historical DTSS archival artifacts.
"""

from __future__ import annotations

# ----------------------------------------------------------------------
# PHYSLIB*** — Physics & Astronomy (Project COEXIST & Astrophysics)
# ----------------------------------------------------------------------

PHYS_SCHROD_SRC = """100 'NAME: PHYSLIB***:SCHROD
110 'BY: Project COEXIST Physics Lab (after John R. Merrill)
120 'DESCRIPTION: 1D quantum particle-in-a-box energy & wavefunction plotter
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PHYSICS -- 1D QUANTUM WELL (PROJECT COEXIST)"
140 PRINT "BOX WIDTH L = 1.0 NM (ELECTRON MASS)"
150 LET PI = 3.14159265
160 LET E1 = 0.37603
170 PRINT "QUANTUM NUMBER N (1..5, OR 0 TO EXIT)";
180 INPUT N
190 IF N <= 0 THEN 400
200 IF N > 5 THEN 170
210 LET EN = E1 * N * N
220 PRINT
230 PRINT "STATE N ="; N; "   ENERGY E_N ="; INT(EN * 1000 + 0.5) / 1000; " EV"
240 PRINT "X/L"; TAB(10); "PSI(X)"; TAB(24); "PROB |PSI|^2"; TAB(40); "PLOT"
250 FOR I = 0 TO 20
260 LET X = I / 20
270 LET PSI = SQR(2) * SIN(N * PI * X)
280 LET PR = PSI * PSI
290 LET BARS = INT(PR * 14 + 0.5)
300 LET L$ = ""
310 FOR K = 1 TO BARS
320 LET L$ = L$ & "#"
330 NEXT K
340 PRINT INT(X * 100 + 0.5) / 100; TAB(10); INT(PSI * 1000 + 0.5) / 1000; TAB(24); INT(PR * 1000 + 0.5) / 1000; TAB(40); L$
350 NEXT I
360 PRINT
370 GOTO 170
400 END
"""

PHYS_WAVES_SRC = """100 'NAME: PHYSLIB***:WAVES
110 'BY: Project COEXIST Wave Lab (after Elisha Huggins & John Merrill)
120 'DESCRIPTION: Two-slit diffraction & interference intensity pattern
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PHYSICS -- TWO-SLIT WAVE INTERFERENCE (COEXIST)"
140 PRINT "SLIT SEPARATION D = 4*LAMBDA, SLIT WIDTH A = 1*LAMBDA"
150 PRINT "ANGLE(DEG)"; TAB(14); "INTENSITY"; TAB(28); "FRINGE PROFILE"
160 LET PI = 3.14159265
170 FOR DEG = -20 TO 20 STEP 2
180 LET TH = DEG * PI / 180
190 LET S = SIN(TH)
200 LET BETA = PI * 1.0 * S
210 IF ABS(BETA) < 1E-6 THEN LET ENV = 1 ELSE LET ENV = (SIN(BETA) / BETA) ^ 2
220 LET DELTA = PI * 4.0 * S
230 LET INTEN = ENV * (COS(DELTA) ^ 2)
240 LET BARS = INT(INTEN * 36 + 0.5)
250 LET L$ = ""
260 FOR K = 1 TO BARS
270 LET L$ = L$ & "*"
280 NEXT K
290 PRINT DEG; TAB(14); INT(INTEN * 1000 + 0.5) / 1000; TAB(28); L$
300 NEXT DEG
310 END
"""

PHYS_ORBIT_SRC = """100 'NAME: PHYSLIB***:ORBIT
110 'BY: Dartmouth Physics & Astronomy Department
120 'DESCRIPTION: Symplectic Euler-Cromer Keplerian orbit integrator (AU/YR)
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH PHYSICS -- KEPLERIAN ORBIT INTEGRATOR (E = 0.4, A = 1.0 AU)"
140 LET PI = 3.14159265
150 LET MU = 4 * PI * PI
160 LET X = 0.6
170 LET Y = 0
180 LET VX = 0
190 LET VY = SQR(MU * 1.4 / 0.6)
200 LET DT = 0.002
210 PRINT "TIME(YR)"; TAB(12); "R(AU)"; TAB(24); "SPEED(AU/Y)"; TAB(38); "SPEC. ENERGY"
220 FOR STEP = 0 TO 500
230 IF STEP - INT(STEP / 50) * 50 <> 0 THEN 280
240 LET R = SQR(X * X + Y * Y)
250 LET V = SQR(VX * VX + VY * VY)
260 LET E = 0.5 * V * V - MU / R
270 PRINT INT(STEP * DT * 1000 + 0.5) / 1000; TAB(12); INT(R * 1000 + 0.5) / 1000; TAB(24); INT(V * 1000 + 0.5) / 1000; TAB(38); INT(E * 1000 + 0.5) / 1000
280 LET R3 = (X * X + Y * Y) ^ 1.5
290 LET VX = VX - MU * X / R3 * DT
300 LET VY = VY - MU * Y / R3 * DT
310 LET X = X + VX * DT
320 LET Y = Y + VY * DT
330 NEXT STEP
340 END
"""

PHYS_WHDWARF_SRC = """100 'NAME: PHYSLIB***:WHDWARF
110 'BY: Dartmouth Physics & Astronomy (honoring Gary Wegner's white-dwarf studies)
120 'DESCRIPTION: White-dwarf gravitational redshift, log(g), and Wien peak
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH ASTRONOMY -- WHITE DWARF ASTROPHYSICS CALCULATOR"
140 PRINT "1 = 40 ERIDANI B (O2 ERI B)   2 = SIRIUS B   3 = CUSTOM   0 = EXIT"
150 PRINT "CHOICE";
160 INPUT C
170 IF C = 0 THEN 400
180 IF C = 1 THEN 240
190 IF C = 2 THEN 260
200 IF C = 3 THEN 280
210 GOTO 150
240 LET N$ = "40 ERIDANI B (O2 ERI B)"
242 LET M = 0.501
244 LET R = 0.0136
246 LET TE = 16500
248 GOTO 300
260 LET N$ = "SIRIUS B"
262 LET M = 1.018
264 LET R = 0.0080
266 LET TE = 25000
268 GOTO 300
280 LET N$ = "CUSTOM WHITE DWARF"
282 PRINT "MASS (SOLAR), RADIUS (SOLAR), TEFF (K)";
284 INPUT M, R, TE
300 LET VG = 0.6365 * M / R
310 LET G = 27420 * M / (R * R)
320 LET LOGG = LOG10(G)
330 LET LMAX = 2.8978E7 / TE
340 PRINT
350 PRINT "STAR: "; N$
360 PRINT "  MASS = "; M; " MSUN   RADIUS = "; R; " RSUN   TEFF = "; TE; " K"
370 PRINT "  GRAVITATIONAL REDSHIFT V_G = "; INT(VG * 100 + 0.5) / 100; " KM/S"
380 PRINT "  SURFACE GRAVITY LOG10(G)   = "; INT(LOGG * 100 + 0.5) / 100; " (CGS)"
385 PRINT "  WIEN PEAK WAVELENGTH       = "; INT(LMAX + 0.5); " ANGSTROMS"
390 PRINT
395 GOTO 150
400 END
"""


# ----------------------------------------------------------------------
# CHEMLIB*** — Dartmouth Chemistry (Organic, Physical & Theoretical)
# ----------------------------------------------------------------------

CHEM_TITRATE_SRC = """100 'NAME: CHEMLIB***:TITRATE
110 'BY: Dartmouth Chemistry Physical/Analytical Lab
120 'DESCRIPTION: Weak acid / strong base titration curve & ASCII pH plot
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH CHEMISTRY -- WEAK ACID / STRONG BASE TITRATION"
140 PRINT "1 = ACETIC ACID DEMO (25 ML 0.10M, PKA=4.76)   2 = CUSTOM   0 = EXIT"
150 PRINT "CHOICE";
160 INPUT C
170 IF C = 0 THEN 450
180 IF C = 1 THEN 220
190 IF C = 2 THEN 250
200 GOTO 150
220 LET VA = 25
222 LET CA = 0.10
224 LET CB = 0.10
226 LET PKA = 4.76
228 GOTO 270
250 PRINT "ACID VOL(ML), ACID M, BASE M, PKA";
252 INPUT VA, CA, CB, PKA
270 LET VEQ = VA * CA / CB
280 PRINT
290 PRINT "EQUIVALENCE VOLUME = "; INT(VEQ * 100 + 0.5) / 100; " ML"
300 PRINT "VOL(ML)"; TAB(12); "PH"; TAB(22); "PH PROFILE (0..14)"
310 LET KA = 10 ^ (-PKA)
320 FOR VB = 0 TO VEQ * 1.5 STEP VEQ / 10
330 IF VB < 1E-6 THEN 350
340 IF VB < VEQ - 1E-4 THEN 360
342 IF ABS(VB - VEQ) <= 1E-4 THEN 370
344 GOTO 380
350 LET H = (-KA + SQR(KA * KA + 4 * KA * CA)) / 2
352 LET PH = -LOG10(H)
354 GOTO 390
360 LET PH = PKA + LOG10(VB / (VEQ - VB))
362 GOTO 390
370 LET KB = 1E-14 / KA
372 LET CS = (VA * CA) / (VA + VB)
374 LET OH = SQR(KB * CS)
376 LET PH = 14 + LOG10(OH)
378 GOTO 390
380 LET OH = (VB * CB - VA * CA) / (VA + VB)
382 LET PH = 14 + LOG10(OH)
390 LET COLS = INT(PH * 2 + 0.5)
392 LET L$ = ""
394 FOR K = 1 TO COLS
396 LET L$ = L$ & "-"
398 NEXT K
400 PRINT INT(VB * 100 + 0.5) / 100; TAB(12); INT(PH * 100 + 0.5) / 100; TAB(22); L$ & "*"
410 NEXT VB
420 PRINT
430 GOTO 150
450 END
"""

CHEM_KINETICS_SRC = """100 'NAME: CHEMLIB***:KINETICS
110 'BY: Dartmouth Chemistry (honoring Thomas A. Spencer's catalysis studies)
120 'DESCRIPTION: First-order / pseudo-first-order reaction kinetics & t1/2
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH CHEMISTRY -- ORGANIC REACTION KINETICS & HALF-LIFE"
140 PRINT "1 = AMINE-CATALYZED ELIMINATION DEMO (K=0.085 /MIN)   2 = CUSTOM   0 = EXIT"
150 PRINT "CHOICE";
160 INPUT C
170 IF C = 0 THEN 380
180 IF C = 1 THEN 220
190 IF C = 2 THEN 240
200 GOTO 150
220 LET K = 0.085
222 LET A0 = 1.0
224 GOTO 260
240 PRINT "RATE CONSTANT K (/MIN) AND INITIAL [A]0 (M)";
242 INPUT K, A0
260 LET THALF = LOG(2) / K
270 PRINT
280 PRINT "RATE CONSTANT K = "; K; " /MIN   HALF-LIFE T1/2 = "; INT(THALF * 100 + 0.5) / 100; " MIN"
290 PRINT "TIME(MIN)"; TAB(14); "[A](M)"; TAB(26); "CONCENTRATION DECAY"
300 LET TMAX = THALF * 4
310 FOR I = 0 TO 10
320 LET T = TMAX * I / 10
330 LET A = A0 * EXP(-K * T)
340 LET BARS = INT((A / A0) * 30 + 0.5)
342 LET L$ = ""
344 FOR J = 1 TO BARS
346 LET L$ = L$ & "#"
348 NEXT J
350 PRINT INT(T * 100 + 0.5) / 100; TAB(14); INT(A * 1000 + 0.5) / 1000; TAB(26); L$
360 NEXT I
370 PRINT
375 GOTO 150
380 END
"""

CHEM_HUCKEL_SRC = """100 'NAME: CHEMLIB***:HUCKEL
110 'BY: Dartmouth Chemistry (honoring Robert Ditchfield's MO research)
120 'DESCRIPTION: Huckel MO pi-energies & benzene adjacency check via MAT ops
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH CHEMISTRY -- HUCKEL MOLECULAR ORBITAL (HMO) CALCULATOR"
140 DIM A(6,6), V(6,1), HV(6,1)
150 MAT A = ZER(6,6)
160 FOR I = 1 TO 6
170 LET NXT = I + 1
180 IF NXT > 6 THEN LET NXT = 1
190 LET A(I, NXT) = 1
200 LET A(NXT, I) = 1
210 NEXT I
220 PRINT "BENZENE PI-TOPOLOGY MATRIX (C6H6):"
230 MAT PRINT A;
240 MAT V = CON(6,1)
250 MAT HV = A * V
260 PRINT "CHECK A * V_SYM (ALL 2.0 => E = ALPHA + 2*BETA):"
270 MAT PRINT HV;
280 LET PI = 3.14159265
290 PRINT "CONJUGATED SYSTEM SUMMARY (E_K = ALPHA + X_K * BETA):"
300 PRINT "SYSTEM"; TAB(18); "PI ENERGY (BETA)"; TAB(38); "RESONANCE ENERGY"
310 PRINT "ETHYLENE (N=2)"; TAB(18); "2.000"; TAB(38); "0.000 BETA"
320 LET EB4 = 2 * (2 * COS(PI / 5) + 2 * COS(2 * PI / 5))
330 PRINT "1,3-BUTADIENE"; TAB(18); INT(EB4 * 1000 + 0.5) / 1000; TAB(38); INT((EB4 - 4) * 1000 + 0.5) / 1000; " BETA"
340 LET EB6 = 2 * (2 + 1 + 1)
350 PRINT "BENZENE (C6H6)"; TAB(18); INT(EB6 * 1000 + 0.5) / 1000; TAB(38); INT((EB6 - 6) * 1000 + 0.5) / 1000; " BETA"
360 END
"""

CHEM_MOLWT_SRC = """100 'NAME: CHEMLIB***:MOLWT
110 'BY: Dartmouth Chemistry Department
120 'DESCRIPTION: Molecular formula parser & molar mass / % composition
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH CHEMISTRY -- MOLECULAR WEIGHT & COMPOSITION"
140 PRINT "SUPPORTED: H C N O S P F CL BR NA K CA FE (BLANK OR STOP TO EXIT)"
150 DIM E$(13), W(13), CNT(13)
160 FOR I = 1 TO 13
170 READ E$(I), W(I)
180 NEXT I
190 DATA "H", 1.008, "C", 12.011, "N", 14.007, "O", 15.999
192 DATA "S", 32.06, "P", 30.974, "F", 18.998, "CL", 35.45
194 DATA "BR", 79.904, "NA", 22.990, "K", 39.098, "CA", 40.078, "FE", 55.845
200 PRINT "FORMULA (E.G. H2O, C6H6, C27H46O)";
210 LINPUT F$
220 LET F$ = UCASE$(F$)
230 IF F$ = "" OR F$ = "STOP" THEN 500
240 FOR I = 1 TO 13
250 LET CNT(I) = 0
260 NEXT I
270 LET P = 1
280 LET L = LEN(F$)
290 IF P > L THEN 410
300 LET C1$ = SEG$(F$, P, P)
310 IF C1$ <> " " THEN 320
312 LET P = P + 1
314 GOTO 290
320 LET SYM$ = C1$
330 LET P = P + 1
340 IF P <= L THEN 345
341 GOTO 356
345 LET C2$ = SEG$(F$, P, P)
347 IF C2$ >= "A" AND C2$ <= "Z" THEN 350
348 GOTO 356
350 LET TRY$ = SYM$ & C2$
351 FOR K = 1 TO 13
352 IF E$(K) <> TRY$ THEN 355
353 LET SYM$ = TRY$
354 LET P = P + 1
355 NEXT K
356 LET QTY = 0
360 IF P > L THEN 380
362 LET D$ = SEG$(F$, P, P)
364 IF D$ < "0" OR D$ > "9" THEN 380
366 LET QTY = QTY * 10 + (ASC(D$) - 48)
368 LET P = P + 1
370 GOTO 360
380 IF QTY = 0 THEN LET QTY = 1
382 LET FOUND = 0
384 FOR K = 1 TO 13
385 IF E$(K) <> SYM$ THEN 388
386 LET CNT(K) = CNT(K) + QTY
387 LET FOUND = 1
388 NEXT K
390 IF FOUND = 0 THEN 392
391 GOTO 290
392 PRINT "UNKNOWN ELEMENT: "; SYM$
393 GOTO 200
410 LET TOT = 0
415 FOR K = 1 TO 13
420 LET TOT = TOT + CNT(K) * W(K)
425 NEXT K
430 PRINT "MOLAR MASS OF "; F$; " = "; INT(TOT * 1000 + 0.5) / 1000; " G/MOL"
440 FOR K = 1 TO 13
445 IF CNT(K) > 0 THEN PRINT "  "; E$(K); " X"; CNT(K); TAB(18); INT((CNT(K) * W(K) / TOT) * 10000 + 0.5) / 100; "%"
450 NEXT K
460 PRINT
470 GOTO 200
500 END
"""


# ----------------------------------------------------------------------
# MATHLIB*** — Expanded Dartmouth Mathematics (Kemeny, Snell, Kreider)
# ----------------------------------------------------------------------

MATH_MARKOV_SRC = """100 'NAME: MATHLIB***:MARKOV
110 'BY: Dartmouth Mathematics (after Kemeny & Snell, Finite Markov Chains)
120 'DESCRIPTION: Land of Oz weather transition matrix via MAT multiplication
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH MATHEMATICS -- KEMENY & SNELL FINITE MARKOV CHAIN"
140 PRINT "STATES: 1=RAIN, 2=NICE, 3=SNOW (LAND OF OZ WEATHER)"
150 DIM P(3,3), P2(3,3), P4(3,3), P8(3,3)
160 MAT READ P(3,3)
170 DATA 0.5, 0.25, 0.25
180 DATA 0.5, 0.00, 0.50
190 DATA 0.25, 0.25, 0.50
200 PRINT "TRANSITION MATRIX P^1:"
210 MAT PRINT P;
220 MAT P2 = P * P
230 MAT P4 = P2 * P2
240 MAT P8 = P4 * P4
250 PRINT "8-STEP TRANSITION MATRIX P^8 (CONVERGED STATIONARY DISTRIBUTION):"
260 MAT PRINT P8;
270 PRINT "EXACT STATIONARY VECTOR: W = (0.400, 0.200, 0.400)"
280 END
"""

MATH_RK4ODE_SRC = """100 'NAME: MATHLIB***:RK4ODE
110 'BY: Dartmouth Mathematics (honoring Donald L. Kreider's linear analysis)
120 'DESCRIPTION: 4th-order Runge-Kutta solver for y' = -y + cos(x), y(0)=1
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH MATHEMATICS -- RK4 ODE SOLVER: Y' = -Y + COS(X), Y(0)=1"
140 DEF FNF(X, Y) = -Y + COS(X)
150 LET X = 0
160 LET Y = 1
170 LET H = 0.25
180 PRINT "X"; TAB(10); "RK4 Y"; TAB(24); "EXACT Y"; TAB(38); "ERROR"
190 FOR I = 0 TO 8
200 LET EX = 0.5 * (COS(X) + SIN(X) + EXP(-X))
210 PRINT INT(X * 100 + 0.5) / 100; TAB(10); INT(Y * 1E6 + 0.5) / 1E6; TAB(24); INT(EX * 1E6 + 0.5) / 1E6; TAB(38); INT(ABS(Y - EX) * 1E7 + 0.5) / 1E7
220 LET K1 = FNF(X, Y)
230 LET K2 = FNF(X + 0.5 * H, Y + 0.5 * H * K1)
240 LET K3 = FNF(X + 0.5 * H, Y + 0.5 * H * K2)
250 LET K4 = FNF(X + H, Y + H * K3)
260 LET Y = Y + (H / 6) * (K1 + 2 * K2 + 2 * K3 + K4)
270 LET X = X + H
280 NEXT I
290 END
"""

MATH_MONTEPI_SRC = """100 'NAME: MATHLIB***:MONTEPI
110 'BY: Dartmouth Mathematics (after J. Laurie Snell & John G. Kemeny)
120 'DESCRIPTION: Seeded Monte Carlo pi estimate & Gambler's Ruin absorption
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH MATHEMATICS -- MONTE CARLO PI & GAMBLER'S RUIN LAB"
140 LET S = 12345
150 LET IN = 0
160 LET N = 2000
170 FOR I = 1 TO N
180 LET S = S * 1103515245 + 12345
182 LET S = S - INT(S / 2147483648) * 2147483648
184 LET X = S / 2147483648
190 LET S = S * 1103515245 + 12345
192 LET S = S - INT(S / 2147483648) * 2147483648
194 LET Y = S / 2147483648
200 IF X * X + Y * Y <= 1 THEN LET IN = IN + 1
210 NEXT I
220 LET PIEST = 4 * IN / N
230 PRINT "UNIT CIRCLE MONTE CARLO (N ="; N; "):  PI ESTIMATE = "; INT(PIEST * 10000 + 0.5) / 10000
240 LET P = 0.45
250 LET Q = 1 - P
260 LET R = Q / P
270 LET PWIN = (1 - R ^ 3) / (1 - R ^ 6)
280 PRINT "GAMBLER'S RUIN (P=0.45, START=$3, GOAL=$6): WIN PROB = "; INT(PWIN * 10000 + 0.5) / 10000
290 END
"""
