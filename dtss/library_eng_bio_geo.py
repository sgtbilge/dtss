"""Clean-room Dartmouth Thayer Engineering (ENGINLIB***), Biology/Medical
(BIOLIB***), and Earth Sciences (GEOLIB***) programs for the 1979/1980 DTSS emulator.

NOTE: All programs in this module are modern clean-room reconstructions and
demonstrations written for this emulator. They are NOT preserved historical
DTSS archival artifacts.
"""

from __future__ import annotations

# ----------------------------------------------------------------------
# ENGINLIB*** — Thayer School of Engineering
# ----------------------------------------------------------------------

ENG_RLC_SRC = """100 'NAME: ENGINLIB***:RLC
110 'BY: Thayer School of Engineering
120 'DESCRIPTION: Series RLC resonance & AC Bode magnitude/phase response
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "THAYER SCHOOL OF ENGINEERING -- SERIES RLC AC RESPONSE"
140 LET PI = 3.14159265
150 LET R = 10
160 LET L = 0.025
170 LET C = 1E-5
180 LET F0 = 1 / (2 * PI * SQR(L * C))
190 LET Q = (1 / R) * SQR(L / C)
200 PRINT "R ="; R; "OHM   L ="; L * 1000; "MH   C ="; C * 1E6; "UF"
210 PRINT "RESONANT FREQ F0 ="; INT(F0 * 100 + 0.5) / 100; "HZ   Q ="; INT(Q * 100 + 0.5) / 100
220 PRINT
230 PRINT "FREQ(HZ)"; TAB(14); "|Z|(OHM)"; TAB(28); "PHASE(DEG)"
240 FOR F = 100 TO 600 STEP 50
250 LET W = 2 * PI * F
260 LET XN = W * L - 1 / (W * C)
270 LET Z = SQR(R * R + XN * XN)
280 LET PH = ATN(XN / R) * 180 / PI
290 PRINT F; TAB(14); INT(Z * 100 + 0.5) / 100; TAB(28); INT(PH * 100 + 0.5) / 100
300 NEXT F
310 END
"""

ENG_BEAM_SRC = """100 'NAME: ENGINLIB***:BEAM
110 'BY: Thayer School of Engineering
120 'DESCRIPTION: Simply-supported beam shear, bending moment & deflection
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "THAYER ENGINEERING -- SIMPLY-SUPPORTED BEAM (L=10 M, W=2 KN/M)"
140 LET L = 10
150 LET W = 2
160 LET EI = 1000
170 PRINT "X(M)"; TAB(10); "SHEAR(KN)"; TAB(22); "MOMENT(KN*M)"; TAB(38); "DEFL(MM)"
180 FOR X = 0 TO 10 STEP 1
190 LET SH = W * (L / 2 - X)
200 LET BM = 0.5 * W * X * (L - X)
210 LET Y = (W * X / (24 * EI)) * (L ^ 3 - 2 * L * X * X + X ^ 3)
220 LET YMM = Y * 1000
230 PRINT X; TAB(10); INT(SH * 100 + 0.5) / 100; TAB(22); INT(BM * 100 + 0.5) / 100; TAB(38); INT(YMM * 100 + 0.5) / 100
240 NEXT X
250 END
"""

ENG_HEAT_SRC = """100 'NAME: ENGINLIB***:HEAT1D
110 'BY: Thayer School of Engineering
120 'DESCRIPTION: 1D explicit finite-difference heat conduction along a rod
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "THAYER ENGINEERING -- 1D FINITE-DIFFERENCE HEAT CONDUCTION"
140 PRINT "BOUNDARIES: U(0)=100 C, U(10)=0 C, FOURIER R=0.25"
150 DIM U(11), V(11)
160 LET U(0) = 100
170 LET U(10) = 0
180 FOR I = 1 TO 9
190 LET U(I) = 0
200 NEXT I
210 LET R = 0.25
220 FOR STEP = 1 TO 80
230 LET V(0) = 100
240 LET V(10) = 0
250 FOR I = 1 TO 9
260 LET V(I) = U(I) + R * (U(I + 1) - 2 * U(I) + U(I - 1))
270 NEXT I
280 FOR I = 0 TO 10
290 LET U(I) = V(I)
300 NEXT I
310 IF STEP = 20 OR STEP = 40 OR STEP = 80 THEN 330
320 GOTO 390
330 PRINT "STEP"; STEP; ": ";
340 FOR I = 0 TO 10 STEP 2
350 PRINT INT(U(I) * 10 + 0.5) / 10; " ";
360 NEXT I
370 PRINT
390 NEXT STEP
400 END
"""

ENG_FLUID_SRC = """100 'NAME: ENGINLIB***:PIPEFLOW
110 'BY: Thayer Engineering (honoring Graham B. Wallis's fluid mechanics work)
120 'DESCRIPTION: Pipe Reynolds number, flow regime, Darcy f & pressure drop
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "THAYER ENGINEERING -- PIPE FLOW & REYNOLDS NUMBER ANALYZER"
140 PRINT "1 = WATER DEMO (D=0.05M, L=20M, V=2.0 M/S)   2 = CUSTOM   0 = EXIT"
150 PRINT "CHOICE";
160 INPUT C
170 IF C = 0 THEN 400
180 IF C = 1 THEN 220
190 IF C = 2 THEN 240
200 GOTO 150
220 LET D = 0.05
222 LET L = 20
224 LET V = 2.0
226 LET RHO = 998
228 LET MU = 0.001
229 GOTO 260
240 PRINT "DIAM(M), LENGTH(M), VEL(M/S), RHO(KG/M3), MU(PA*S)";
242 INPUT D, L, V, RHO, MU
260 LET RE = RHO * V * D / MU
270 IF RE < 2300 THEN 290
280 LET REG$ = "TURBULENT (BLASIUS)"
282 LET F = 0.3164 / (RE ^ 0.25)
284 GOTO 300
290 LET REG$ = "LAMINAR (POISEUILLE)"
292 LET F = 64 / RE
300 LET DP = F * (L / D) * 0.5 * RHO * V * V
310 PRINT
320 PRINT "REYNOLDS NUMBER = "; INT(RE + 0.5); "  REGIME: "; REG$
330 PRINT "DARCY FRICTION F = "; INT(F * 10000 + 0.5) / 10000; "  PRESSURE DROP = "; INT(DP + 0.5); " PA"
340 PRINT
350 GOTO 150
400 END
"""


# ----------------------------------------------------------------------
# BIOLIB*** — Biology & Dartmouth Medical School
# ----------------------------------------------------------------------

BIO_LOTKA_SRC = """100 'NAME: BIOLIB***:LOTKA
110 'BY: Dartmouth Biology Department
120 'DESCRIPTION: Lotka-Volterra predator-prey population dynamics
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH BIOLOGY -- LOTKA-VOLTERRA PREDATOR-PREY MODEL"
140 LET A = 0.8
150 LET B = 0.04
160 LET G = 0.6
170 LET D = 0.02
180 LET X = 40
190 LET Y = 15
200 LET DT = 0.05
210 PRINT "TIME"; TAB(10); "PREY(X)"; TAB(22); "PREDATOR(Y)"; TAB(36); "X PLOT"
220 FOR K = 0 TO 200
230 IF K - INT(K / 20) * 20 <> 0 THEN 270
240 LET BARS = INT(X / 2 + 0.5)
242 LET L$ = ""
244 FOR J = 1 TO BARS
246 LET L$ = L$ & "*"
248 NEXT J
250 PRINT INT(K * DT * 10 + 0.5) / 10; TAB(10); INT(X * 10 + 0.5) / 10; TAB(22); INT(Y * 10 + 0.5) / 10; TAB(36); L$
270 LET X1 = X + (A * X - B * X * Y) * DT * 0.5
280 LET Y1 = Y + (D * X * Y - G * Y) * DT * 0.5
290 LET X = X + (A * X1 - B * X1 * Y1) * DT
300 LET Y = Y + (D * X1 * Y1 - G * Y1) * DT
310 NEXT K
320 END
"""

BIO_GENET_SRC = """100 'NAME: BIOLIB***:HARDYW
110 'BY: Dartmouth Biology Department
120 'DESCRIPTION: Hardy-Weinberg equilibrium & natural selection dynamics
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH BIOLOGY -- HARDY-WEINBERG & SELECTION (W_AA=1, W_Aa=1, W_aa=0.7)"
140 LET P = 0.6
150 PRINT "GEN"; TAB(8); "P(A)"; TAB(18); "Q(a)"; TAB(28); "FREQ(AA)"; TAB(38); "FREQ(Aa)"; TAB(48); "FREQ(aa)"
160 FOR GEN = 0 TO 10
170 LET Q = 1 - P
180 LET G1 = P * P
190 LET G2 = 2 * P * Q
200 LET G3 = Q * Q
210 PRINT GEN; TAB(8); INT(P * 1000 + 0.5) / 1000; TAB(18); INT(Q * 1000 + 0.5) / 1000; TAB(28); INT(G1 * 1000 + 0.5) / 1000; TAB(38); INT(G2 * 1000 + 0.5) / 1000; TAB(48); INT(G3 * 1000 + 0.5) / 1000
220 LET WBAR = G1 * 1.0 + G2 * 1.0 + G3 * 0.7
230 LET P = (G1 * 1.0 + 0.5 * G2 * 1.0) / WBAR
240 NEXT GEN
250 END
"""

BIO_ENZYME_SRC = """100 'NAME: BIOLIB***:ENZYME
110 'BY: Dartmouth Biology / Biochemistry
120 'DESCRIPTION: Michaelis-Menten enzyme kinetics & Lineweaver-Burk table
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH BIOCHEMISTRY -- MICHAELIS-MENTEN ENZYME KINETICS"
140 LET VM = 120
150 LET KM = 2.5
160 PRINT "VMAX ="; VM; "UMOL/MIN   KM ="; KM; "MM"
170 PRINT "[S](MM)"; TAB(12); "V0"; TAB(24); "1/[S]"; TAB(38); "1/V0"
180 FOR I = 1 TO 6
190 READ S
200 LET V0 = VM * S / (KM + S)
210 PRINT S; TAB(12); INT(V0 * 100 + 0.5) / 100; TAB(24); INT((1 / S) * 1000 + 0.5) / 1000; TAB(38); INT((1 / V0) * 10000 + 0.5) / 10000
220 NEXT I
230 DATA 0.5, 1.0, 2.5, 5.0, 10.0, 25.0
240 END
"""

BIO_PHARM_SRC = """100 'NAME: BIOLIB***:PHARMK
110 'BY: Dartmouth Medical School Pharmacology Lab
120 'DESCRIPTION: 1-compartment multi-dose pharmacokinetic accumulation
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH MEDICAL SCHOOL -- 1-COMPARTMENT MULTI-DOSE PHARMACOKINETICS"
140 LET DOSE = 500
150 LET VD = 25
160 LET KE = 0.12
170 LET TAU = 6
180 LET C0 = DOSE / VD
190 LET R = EXP(-KE * TAU)
200 PRINT "DOSE = 500 MG, VD = 25 L, KE = 0.12 /HR, INTERVAL = 6 HR"
210 PRINT "DOSE #"; TAB(12); "C_MAX (MG/L)"; TAB(28); "C_MIN (MG/L)"
220 LET CMIN = 0
230 FOR N = 1 TO 6
240 LET CMAX = CMIN + C0
250 LET CMIN = CMAX * R
260 PRINT N; TAB(12); INT(CMAX * 100 + 0.5) / 100; TAB(28); INT(CMIN * 100 + 0.5) / 100
270 NEXT N
280 PRINT "STEADY-STATE CMAX_SS ="; INT((C0 / (1 - R)) * 100 + 0.5) / 100; "MG/L"
290 END
"""

BIO_SIR_SRC = """100 'NAME: BIOLIB***:SIR
110 'BY: Dartmouth Biology & Medical School Epidemiology
120 'DESCRIPTION: Kermack-McKendrick SIR epidemic model
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH MEDICAL / BIOLOGY -- SIR EPIDEMIC MODEL (N=1000, R0=3.5)"
140 LET N = 1000
150 LET S = 990
160 LET I = 10
170 LET R = 0
180 LET BETA = 0.35
190 LET GAM = 0.10
200 LET DT = 0.25
210 PRINT "DAY"; TAB(10); "SUSCEPT"; TAB(22); "INFECTED"; TAB(34); "RECOVERED"
220 FOR K = 0 TO 160
230 IF K - INT(K / 20) * 20 <> 0 THEN 260
240 PRINT INT(K * DT + 0.5); TAB(10); INT(S + 0.5); TAB(22); INT(I + 0.5); TAB(34); INT(R + 0.5)
260 LET DS = -BETA * S * I / N
270 LET DI = BETA * S * I / N - GAM * I
280 LET DR = GAM * I
290 LET S = S + DS * DT
300 LET I = I + DI * DT
310 LET R = R + DR * DT
320 NEXT K
330 END
"""


# ----------------------------------------------------------------------
# GEOLIB*** — Earth Sciences / Geology
# ----------------------------------------------------------------------

GEO_RADDATE_SRC = """100 'NAME: GEOLIB***:RADDATE
110 'BY: Dartmouth Earth Sciences Department
120 'DESCRIPTION: Radiometric age dating (C-14, K-Ar, and Rb-Sr isochron)
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH EARTH SCIENCES -- RADIOMETRIC AGE DATING"
140 PRINT "1 = C-14 (T1/2=5730 YR)   2 = K-40/AR-40   3 = RB-87/SR-87   0 = EXIT"
150 PRINT "CHOICE";
160 INPUT C
170 IF C = 0 THEN 400
180 IF C = 1 THEN 220
190 IF C = 2 THEN 260
200 IF C = 3 THEN 300
210 GOTO 150
220 PRINT "FRACTION REMAINING N/N0 (E.G. 0.25)";
222 INPUT F
224 LET T = -(5730 / LOG(2)) * LOG(F)
226 PRINT "CARBON-14 AGE = "; INT(T + 0.5); " YEARS BP"
228 GOTO 150
260 PRINT "DAUGHTER/PARENT RATIO 40AR/40K (E.G. 0.10)";
262 INPUT DP
264 LET LAM = LOG(2) / 1.25E9
266 LET T = (1 / LAM) * LOG(1 + DP / 0.1048)
268 PRINT "K-AR AGE = "; INT((T / 1E6) * 100 + 0.5) / 100; " MILLION YEARS"
269 GOTO 150
300 PRINT "RB-SR ISOCHRON SLOPE M (E.G. 0.015)";
302 INPUT SL
304 LET T = LOG(1 + SL) / 1.42E-11
306 PRINT "RB-SR ISOCHRON AGE = "; INT((T / 1E6) * 100 + 0.5) / 100; " MILLION YEARS"
308 GOTO 150
400 END
"""

GEO_SEISM_SRC = """100 'NAME: GEOLIB***:SEISMO
110 'BY: Dartmouth Earth Sciences Department
120 'DESCRIPTION: Seismic P/S travel-time epicentral distance calculator
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH EARTH SCIENCES -- SEISMIC P/S EPICENTRAL DISTANCE"
140 LET VP = 6.2
150 LET VS = 3.55
160 LET K = (VP * VS) / (VP - VS)
170 PRINT "CRUSTAL VP = 6.20 KM/S, VS = 3.55 KM/S"
180 PRINT "STATION"; TAB(14); "TS - TP (S)"; TAB(30); "DISTANCE (KM)"
190 FOR I = 1 TO 3
200 READ S$, DT
210 LET DIST = K * DT
220 PRINT S$; TAB(14); DT; TAB(30); INT(DIST * 10 + 0.5) / 10
230 NEXT I
240 DATA "HANOVER-NH", 12.4, "BURLINGTON-VT", 21.8, "PORTLAND-ME", 35.0
250 END
"""

GEO_DIP_SRC = """100 'NAME: GEOLIB***:STRIKE
110 'BY: Dartmouth Earth Sciences (Stretch Field Geology)
120 'DESCRIPTION: Structural geology three-point strike & dip calculator
125 'NOTE: Modern clean-room reconstruction (not a preserved historical artifact).
130 PRINT "DARTMOUTH EARTH SCIENCES -- 3-POINT STRIKE & DIP PROBLEM"
140 LET X1 = 0
141 LET Y1 = 0
142 LET Z1 = 100
143 LET X2 = 100
144 LET Y2 = 0
145 LET Z2 = 150
146 LET X3 = 0
147 LET Y3 = 100
148 LET Z3 = 180
150 LET UX = X2 - X1
151 LET UY = Y2 - Y1
152 LET UZ = Z2 - Z1
153 LET VX = X3 - X1
154 LET VY = Y3 - Y1
155 LET VZ = Z3 - Z1
160 LET NX = UY * VZ - UZ * VY
161 LET NY = UZ * VX - UX * VZ
162 LET NZ = UX * VY - UY * VX
170 IF NZ < 0 THEN LET NX = -NX
171 IF NZ < 0 THEN LET NY = -NY
172 IF NZ < 0 THEN LET NZ = -NZ
180 LET NH = SQR(NX * NX + NY * NY)
190 LET PI = 3.14159265
200 LET DIP = ATN(NH / NZ) * 180 / PI
210 LET DAZ = ATN(NX / NY) * 180 / PI
220 IF NY < 0 THEN LET DAZ = DAZ + 180
230 IF DAZ < 0 THEN LET DAZ = DAZ + 360
240 LET STRIKE = DAZ - 90
250 IF STRIKE < 0 THEN LET STRIKE = STRIKE + 360
260 PRINT "STRIKE AZIMUTH = "; INT(STRIKE * 10 + 0.5) / 10; " DEG   DIP = "; INT(DIP * 10 + 0.5) / 10; " DEG"
270 END
"""
