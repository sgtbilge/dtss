import Foundation

struct ShowcaseScript: Identifiable {
    let id: String
    let title: String
    let subtitle: String
    let lines: [String]
    var isInteractive: Bool = false
    var lineDelayMs: UInt64 = 75
}

struct ShowcaseCategory: Identifiable {
    let id: String
    let title: String
    let systemImage: String
    let scripts: [ShowcaseScript]
}

extension EmulatorSystem {
    var scriptCategories: [ShowcaseCategory] {
        switch self {
        case .dtss1979:
            return Self.dtssCategories
        case .ge265:
            return Self.ge265Categories
        }
    }

    // MARK: - 1979/80 DTSS Showcase Scripts

    private static let dtssCategories: [ShowcaseCategory] = [
        ShowcaseCategory(
            id: "dtss-music",
            title: "Music & DDS Synthesis",
            systemImage: "music.note",
            scripts: [
                ShowcaseScript(
                    id: "dtss-nocturne",
                    title: "4-Voice Microtonal Nocturne (NOCTURNE)",
                    subtitle: "1-minute Bregman DDS piece + waveform & FM spectrum",
                    lines: ["SYNTH NOCTURNE", "SPECTRUM", "WAVE", "PLAY", "BYE"]
                ),
                ShowcaseScript(
                    id: "dtss-sydsing",
                    title: "Bregman DDS Study (SYDSING)",
                    subtitle: "FM/additive microtonal synthesis & WAV playback",
                    lines: ["SYNTH SYDSING", "WAVE", "SPECTRUM", "PLAY", "BYE"]
                ),
                ShowcaseScript(
                    id: "dtss-fanfare",
                    title: "DDS Brass Fanfare (FANFARE)",
                    subtitle: "Multi-voice KLANG brass synthesis & spectrum",
                    lines: ["SYNTH FANFARE", "SPECTRUM", "PLAY", "BYE"]
                ),
                ShowcaseScript(
                    id: "dtss-bells",
                    title: "Inharmonic FM Bells (BELLS)",
                    subtitle: "Chowning-style bell sidebands on Dartmouth DDS",
                    lines: ["SYNTH BELLS", "SPECTRUM", "WAVE", "PLAY", "BYE"]
                ),
                ShowcaseScript(
                    id: "dtss-micro",
                    title: "Microtonal Scale Study (MICRO)",
                    subtitle: "Sub-semitone cents tuning in SCRIPT notation",
                    lines: ["SYNTH MICRO", "WAVE", "PLAY", "BYE"]
                ),
                ShowcaseScript(
                    id: "dtss-harmonic",
                    title: "Additive Harmonic Study (HARMONIC)",
                    subtitle: "16-partial additive timbre & waveform plot",
                    lines: ["SYNTH HARMONIC", "WAVE", "PLAY", "BYE"]
                ),
                ShowcaseScript(
                    id: "dtss-sculpt",
                    title: "Live DDS Patch Sculpting (SYNCLAV)",
                    subtitle: "Interactive timbre selection, arpeggio & audio render",
                    lines: [
                        "SYNTH",
                        "TIMBRE SYNCLAV",
                        "SET TEMPO 136",
                        "PITCH C4 E4 G4 B4 C5",
                        "RHYTHM 8 8 8 8 2",
                        "WAVE",
                        "SPECTRUM",
                        "PLAY",
                        "BYE",
                    ]
                ),
                ShowcaseScript(
                    id: "dtss-ddsplay",
                    title: "DXPL Hardware Port Synth (DDSPLAY)",
                    subtitle: "Streams 2-voice FM straight via ABLE/DDS ports 50..58",
                    lines: ["/OLD DXPLIB***:DDSPLAY/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-bregman",
                    title: "Bregman Studio Demo (MUSLIB:BREGMAN)",
                    subtitle: "Auditory streaming & perceptual synthesis demo",
                    lines: ["/OLD MUSLIB***:BREGMAN/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-klangsim",
                    title: "KLANG/SING 12-Bit Wavetable (KLANGSIM)",
                    subtitle: "Cameron Jones wavetable simulation in DXPL",
                    lines: ["/OLD MUSLIB***:KLANGSIM/RUN"]
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-compilers",
            title: "Compilers & Languages",
            systemImage: "chevron.left.forwardslash.chevron.right",
            scripts: [
                ShowcaseScript(
                    id: "dtss-compilr",
                    title: "DXPL Infix Compiler & Stack VM",
                    subtitle: "Compiles infix expressions into COREWORD bytecode",
                    lines: ["/OLD DXPLIB***:COMPILR/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-fft",
                    title: "DXPL 16-Point Radix-2 FFT",
                    subtitle: "Scientific XPL FFT spectrum plot",
                    lines: ["/OLD DXPLIB***:FFT/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-fmspect",
                    title: "DXPL Bessel FM Spectrum (FMSPECT)",
                    subtitle: "Computes and plots FM sideband amplitudes",
                    lines: ["/OLD DXPLIB***:FMSPECT/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-sieve",
                    title: "DXPL Sieve of Eratosthenes",
                    subtitle: "Prime generation in Dartmouth Scientific XPL",
                    lines: ["/OLD DXPLIB***:SIEVE/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-exprcalc",
                    title: "DXPL Recursive-Descent Parser",
                    subtitle: "Expression evaluator in DXPL",
                    lines: ["/OLD DXPLIB***:EXPRCALC/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-ableio",
                    title: "DXPL ABLE Hardware I/O (ABLEIO)",
                    subtitle: "Low-level hardware port & register demonstration",
                    lines: ["/OLD DXPLIB***:ABLEIO/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-algol-primes",
                    title: "ALGOL 60 Prime Sieve (ALGOLIB:PRIMES)",
                    subtitle: "Dartmouth ALGOL 60 array & loop benchmark",
                    lines: ["/OLD ALGOLIB***:PRIMES/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-algol-integral",
                    title: "ALGOL 60 Adaptive Simpson (INTEGRAL)",
                    subtitle: "Call-by-name Jensen's Device integration",
                    lines: ["/OLD ALGOLIB***:INTEGRAL/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-algol-fact",
                    title: "ALGOL 60 Recursion (ALGOLIB:FACT)",
                    subtitle: "Recursive factorial & combinations in ALGOL 60",
                    lines: ["/OLD ALGOLIB***:FACT/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-algol-stats",
                    title: "ALGOL 60 Statistics (ALGOLIB:STATS)",
                    subtitle: "Mean, variance & histogram in ALGOL 60",
                    lines: ["/OLD ALGOLIB***:STATS/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-sbasic-qsort",
                    title: "SBASIC Quicksort (SBASIC:QUICKSORT)",
                    subtitle: "Structured Dartmouth BASIC without GOTO",
                    lines: ["/OLD SBASIC***:QUICKSORT/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-sbasic-maze",
                    title: "SBASIC Maze Generator (SBASIC:MAZE)",
                    subtitle: "Structured BASIC procedural ASCII maze",
                    lines: ["/OLD SBASIC***:MAZE/RUN"]
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-science",
            title: "Physics, Math & Chemistry",
            systemImage: "atom",
            scripts: [
                ShowcaseScript(
                    id: "dtss-orbit",
                    title: "Keplerian Two-Body Orbit (PHYSLIB:ORBIT)",
                    subtitle: "Numerical orbital mechanics & ASCII trajectory",
                    lines: ["/OLD PHYSLIB***:ORBIT/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-waves",
                    title: "Wave Interference Plot (PHYSLIB:WAVES)",
                    subtitle: "Standing & beating wave superposition",
                    lines: ["/OLD PHYSLIB***:WAVES/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-rk4",
                    title: "4th-Order Runge-Kutta ODE (RK4ODE)",
                    subtitle: "Numerical ODE solver vs exact solution",
                    lines: ["/OLD MATHLIB***:RK4ODE/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-dft",
                    title: "Discrete Fourier Transform (MATHLIB:DFT)",
                    subtitle: "Spectral decomposition in Dartmouth BASIC",
                    lines: ["/OLD MATHLIB***:DFT/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-matdemo",
                    title: "MAT Matrix Inversion & Solve (MATDEMO)",
                    subtitle: "Dartmouth BASIC native MAT linear algebra",
                    lines: ["/OLD MATHLIB***:MATDEMO/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-montepi",
                    title: "Monte Carlo Pi Estimation (MONTEPI)",
                    subtitle: "Stochastic dartboard simulation",
                    lines: ["/OLD MATHLIB***:MONTEPI/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-markov",
                    title: "Markov Chain Matrix Powers (MARKOV)",
                    subtitle: "Steady-state transition probabilities via MAT",
                    lines: ["/OLD MATHLIB***:MARKOV/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-regress",
                    title: "Least-Squares Regression (REGRESS)",
                    subtitle: "Linear & polynomial curve fitting",
                    lines: ["/OLD MATHLIB***:REGRESS/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-huckel",
                    title: "Huckel Molecular Orbitals (CHEMLIB:HUCKEL)",
                    subtitle: "Pi-electron energy levels for conjugated rings",
                    lines: ["/OLD CHEMLIB***:HUCKEL/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-molwt",
                    title: "Molecular Weight Table (CHEMLIB:MOLWT)",
                    subtitle: "Chemical formula parser & molar mass",
                    lines: ["/OLD CHEMLIB***:MOLWT/RUN"]
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-engbio",
            title: "Engineering, Bio & Earth",
            systemImage: "cpu",
            scripts: [
                ShowcaseScript(
                    id: "dtss-rlc",
                    title: "RLC Circuit Transient (ENGINLIB:RLC)",
                    subtitle: "Damped RLC resonance & frequency response",
                    lines: ["/OLD ENGINLIB***:RLC/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-heat1d",
                    title: "1D Heat Diffusion (ENGINLIB:HEAT1D)",
                    subtitle: "Finite-difference thermal rod simulation",
                    lines: ["/OLD ENGINLIB***:HEAT1D/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-beam",
                    title: "Cantilever Beam Deflection (BEAM)",
                    subtitle: "Shear, moment & bending curve",
                    lines: ["/OLD ENGINLIB***:BEAM/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-sir",
                    title: "SIR Epidemic Model (BIOLIB:SIR)",
                    subtitle: "Susceptible-Infected-Recovered dynamics",
                    lines: ["/OLD BIOLIB***:SIR/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-lotka",
                    title: "Lotka-Volterra Predator-Prey (LOTKA)",
                    subtitle: "Oscillating ecological phase populations",
                    lines: ["/OLD BIOLIB***:LOTKA/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-enzyme",
                    title: "Michaelis-Menten Kinetics (ENZYME)",
                    subtitle: "Enzyme substrate saturation curve",
                    lines: ["/OLD BIOLIB***:ENZYME/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-hardyw",
                    title: "Hardy-Weinberg Genetics (HARDYW)",
                    subtitle: "Allele frequency & selection drift",
                    lines: ["/OLD BIOLIB***:HARDYW/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-seismo",
                    title: "Seismic P/S Wave Travel (SEISMO)",
                    subtitle: "Epicenter distance & arrival-time table",
                    lines: ["/OLD GEOLIB***:SEISMO/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-grtcirc",
                    title: "Great-Circle Navigation (GRTCIRC)",
                    subtitle: "Geodesic bearing & spherical distance",
                    lines: ["/OLD GEOGLIB***:GRTCIRC/RUN"]
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-humanities",
            title: "Economics, Social & Humanities",
            systemImage: "books.vertical",
            scripts: [
                ShowcaseScript(
                    id: "dtss-islm",
                    title: "Macroeconomic IS-LM Equilibrium (ISLM)",
                    subtitle: "Fiscal & monetary policy multiplier curves",
                    lines: ["/OLD ECONLIB***:ISLM/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-cobweb",
                    title: "Cobweb Price Dynamics (COBWEB)",
                    subtitle: "Supply-demand oscillation & convergence",
                    lines: ["/OLD ECONLIB***:COBWEB/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-world",
                    title: "Limits to Growth World Model (WORLD)",
                    subtitle: "Club of Rome / Forrester system dynamics",
                    lines: ["/OLD SIMLIB***:WORLD/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-queue",
                    title: "Kiewit Terminal Queue Sim (QUEUE)",
                    subtitle: "M/M/1 queueing & response-time study",
                    lines: ["/OLD SIMLIB***:QUEUE/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-reswag",
                    title: "Rescorla-Wagner Conditioning (RESWAG)",
                    subtitle: "Associative learning curve simulation",
                    lines: ["/OLD PSYCHLIB***:RESWAG/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-sigdet",
                    title: "Signal Detection ROC (SIGDET)",
                    subtitle: "Psychophysical d' sensitivity & bias",
                    lines: ["/OLD PSYCHLIB***:SIGDET/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-stylom",
                    title: "Stylometric Word Analysis (STYLOM)",
                    subtitle: "Authorship frequency & sentence statistics",
                    lines: ["/OLD LANGLIB***:STYLOM/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-truthtbl",
                    title: "Boolean Truth Table Generator",
                    subtitle: "Propositional logic tautology checker",
                    lines: ["/OLD LANGLIB***:TRUTHTBL/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-banner",
                    title: "Teletype Block Banner (TEXTLIB:BANNER)",
                    subtitle: "Giant ASCII poster printer",
                    lines: ["/OLD TEXTLIB***:BANNER/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-kwic",
                    title: "Key-Word-In-Context Index (KWIC)",
                    subtitle: "1970s humanities concordance generator",
                    lines: ["/OLD TEXTLIB***:KWIC/RUN"]
                ),
                ShowcaseScript(
                    id: "dtss-runoff",
                    title: "DTSS RUNOFF Typesetter (RUNOFF)",
                    subtitle: "Early text justification & pagination formatter",
                    lines: ["/OLD TEXTLIB***:RUNOFF/RUN"]
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-baker-conf",
            title: "Baker Library & Conferences",
            systemImage: "building.columns",
            scripts: [
                ShowcaseScript(
                    id: "dtss-baker-ts",
                    title: "Baker 1981 Time-Sharing Search",
                    subtitle: "Query Baker Library BRS pilot & inspect MARC/long record",
                    lines: [
                        "BAKER",
                        "FIND SUBJECT TIME-SHARING",
                        "FIND TITLE SYNTHESIZER",
                        "DISPLAY LONG 1",
                        "BYE",
                    ]
                ),
                ShowcaseScript(
                    id: "dtss-baker-kem",
                    title: "Baker Kemeny & Kresge Browse",
                    subtitle: "Search author KEMENY & browse Kresge Physical Sciences",
                    lines: [
                        "BAKER",
                        "FIND AUTHOR KEMENY",
                        "DISPLAY SHORT ALL",
                        "BROWSE KRESGE",
                        "BYE",
                    ]
                ),
                ShowcaseScript(
                    id: "dtss-xcal-camelot",
                    title: "XCaliber Conference (CAMELOT)",
                    subtitle: "1980 Kiewit multi-user conference & Arthurian room",
                    lines: ["JOIN CAMELOT", "/WHO", "/SWORD", "/EXIT"]
                ),
                ShowcaseScript(
                    id: "dtss-xcal-kiewit",
                    title: "XCaliber Main Hall (KIEWIT)",
                    subtitle: "Join KIEWIT room & check online participants",
                    lines: ["JOIN KIEWIT", "/WHO", "/EXIT"]
                ),
                ShowcaseScript(
                    id: "dtss-xcal-fantasie",
                    title: "Join FANTASIE Conference",
                    subtitle: "Interactive 1980 DTSS fantasy conference room",
                    lines: ["JOIN FANTASIE"],
                    isInteractive: true
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-games",
            title: "Classic Games (Interactive)",
            systemImage: "gamecontroller",
            scripts: [
                ShowcaseScript(
                    id: "dtss-startrek",
                    title: "Super Star Trek (STARTREK***)",
                    subtitle: "Classic Klingon sector combat in Dartmouth BASIC",
                    lines: ["/OLD STARTREK***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-advent",
                    title: "Colossal Cave Adventure (ADVENT***)",
                    subtitle: "Crowther & Woods text adventure",
                    lines: ["/OLD ADVENT***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-wumpus",
                    title: "Hunt the Wumpus (WUMPUS***)",
                    subtitle: "Gregory Yob's 1973 dodecahedron cave hunt",
                    lines: ["/OLD WUMPUS***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-eliza",
                    title: "ELIZA Rogerian Therapist (ELIZA***)",
                    subtitle: "Classic pattern-matching conversationalist",
                    lines: ["/OLD ELIZA***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-oregon",
                    title: "The Oregon Trail (OREGON***)",
                    subtitle: "1970s MECC frontier survival simulation",
                    lines: ["/OLD OREGON***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-hamurabi",
                    title: "Hamurabi (HAMURABI***)",
                    subtitle: "Ancient Sumeria grain & land management",
                    lines: ["/OLD HAMURABI***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-life",
                    title: "Conway's Game of Life (LIFE***)",
                    subtitle: "Cellular automaton patterns on Teletype",
                    lines: ["/OLD LIFE***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-football",
                    title: "Dartmouth Football (FOOTBALL***)",
                    subtitle: "Play-calling gridiron simulation",
                    lines: ["/OLD FOOTBALL***/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-lunar79",
                    title: "Lunar Lander (SIMLIB:LUNAR79)",
                    subtitle: "Apollo descent fuel-burn challenge",
                    lines: ["/OLD SIMLIB***:LUNAR79/RUN"],
                    isInteractive: true
                ),
                ShowcaseScript(
                    id: "dtss-civilw",
                    title: "Civil War Strategy (CIVILW***)",
                    subtitle: "Historical battle simulator",
                    lines: ["/OLD CIVILW***/RUN"],
                    isInteractive: true
                ),
            ]
        ),
        ShowcaseCategory(
            id: "dtss-system",
            title: "System, Shell & Easter Eggs",
            systemImage: "terminal",
            scripts: [
                ShowcaseScript(
                    id: "dtss-cat",
                    title: "EXPLAIN CAT Easter Egg",
                    subtitle: "1980 DTSS manual p. 58 ASCII cat",
                    lines: ["EXPLAIN CAT"]
                ),
                ShowcaseScript(
                    id: "dtss-news",
                    title: "Kiewit System News (CCNEWS***)",
                    subtitle: "October 1979 Kiewit Computation Center bulletin",
                    lines: ["LIST CCNEWS***"]
                ),
                ShowcaseScript(
                    id: "dtss-sublibs",
                    title: "List Public Sublibraries (SUBLIBS***)",
                    subtitle: "Directory of all 18 DTSS subject sublibraries",
                    lines: ["LIST SUBLIBS***"]
                ),
                ShowcaseScript(
                    id: "dtss-catalogs",
                    title: "Browse Root & Sublibrary Catalogs",
                    subtitle: "Inspect :DLIBRARY, DXPLIB***, and MUSLIB***",
                    lines: ["CATALOG OF ***", "CATALOG OF DXPLIB***", "CATALOG OF MUSLIB***"]
                ),
                ShowcaseScript(
                    id: "dtss-edit-flow",
                    title: "Live Write, EDIT RESEQUENCE & Run",
                    subtitle: "Create a BASIC program, renumber it, list, and run",
                    lines: [
                        "NEW DEMO79",
                        "10 PRINT \"DARTMOUTH TIME-SHARING 1979\"",
                        "15 FOR I = 1 TO 6",
                        "17 PRINT I; I*I; SQR(I)",
                        "20 NEXT I",
                        "30 END",
                        "EDIT RESEQUENCE 100,10",
                        "LIST",
                        "RUN",
                    ]
                ),
                ShowcaseScript(
                    id: "dtss-calc",
                    title: "DTSS Desk Calculator (CALCULATE)",
                    subtitle: "Evaluate math expressions directly at SIMON",
                    lines: [
                        "CALCULATE 2^10 + 355/113",
                        "CALCULATE SIN(PI/4)^2 + COS(PI/4)^2",
                    ]
                ),
                ShowcaseScript(
                    id: "dtss-shared",
                    title: "Status, Users, Mail & Shared File",
                    subtitle: "Inspect session CRUs, mail, and Kemeny's *431887:HELLO",
                    lines: ["STATUS", "USERS", "MAIL", "OLD *431887:HELLO", "LIST", "RUN"]
                ),
            ]
        ),
    ]

    // MARK: - 1965 Bare-Metal GE-265 Showcase Scripts

    private static let ge265Categories: [ShowcaseCategory] = [
        ShowcaseCategory(
            id: "ge265-boot",
            title: "Sign-On & 1965 Library",
            systemImage: "power",
            scripts: [
                ShowcaseScript(
                    id: "ge265-pie",
                    title: "Sign On & Run 1965 BASIC PIE***",
                    subtitle: "Log on as 123456, load PIE***, list, and execute on GE-235",
                    lines: ["123456", "BASIC", "OLD", "PIE   ***", "LIST", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-login",
                    title: "Quick Sign-On (123456 / BASIC)",
                    subtitle: "Authenticate at USER NUMBER-- and enter BASIC",
                    lines: ["123456", "BASIC"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-libcat",
                    title: "Browse 1965 Library (LIBCAT***)",
                    subtitle: "List all 36 preserved 1965 Dartmouth programs on DSU-204",
                    lines: ["OLD", "LIBCAT***", "LIST"],
                    lineDelayMs: 110
                ),
            ]
        ),
        ShowcaseCategory(
            id: "ge265-basic",
            title: "1965 Dartmouth BASIC Rev. 1",
            systemImage: "waveform.path.ecg",
            scripts: [
                ShowcaseScript(
                    id: "ge265-sinplt",
                    title: "Sine Wave Teletype Plot (SINPLT***)",
                    subtitle: "1965 ASCII-art curve on Model 33 Teletype",
                    lines: ["SYSTEM", "BASIC", "OLD", "SINPLT***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-orbit",
                    title: "Planetary Orbit (ORBIT ***)",
                    subtitle: "1965 40-bit AAU orbital calculation",
                    lines: ["SYSTEM", "BASIC", "OLD", "ORBIT ***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-monte",
                    title: "Monte Carlo Simulation (MONTE ***)",
                    subtitle: "1965 random sampling in BASIC Rev. 1",
                    lines: ["SYSTEM", "BASIC", "OLD", "MONTE ***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-markov",
                    title: "Markov Matrix Powers (MARKOV***)",
                    subtitle: "Stochastic transition chains",
                    lines: ["SYSTEM", "BASIC", "OLD", "MARKOV***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-gauss",
                    title: "Gaussian Elimination (GAUSS ***)",
                    subtitle: "Linear system solver on GE-235",
                    lines: ["SYSTEM", "BASIC", "OLD", "GAUSS ***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-primes",
                    title: "Prime Numbers (PRIMES***)",
                    subtitle: "1965 Dartmouth BASIC prime finder",
                    lines: ["SYSTEM", "BASIC", "OLD", "PRIMES***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-newton",
                    title: "Newton-Raphson Roots (NEWTON***)",
                    subtitle: "Iterative root-finding demonstration",
                    lines: ["SYSTEM", "BASIC", "OLD", "NEWTON***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-simpsn",
                    title: "Simpson's Rule Integral (SIMPSN***)",
                    subtitle: "Numerical quadrature in 1965 BASIC",
                    lines: ["SYSTEM", "BASIC", "OLD", "SIMPSN***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-normal",
                    title: "Normal Distribution (NORMAL***)",
                    subtitle: "Bell-curve probability table",
                    lines: ["SYSTEM", "BASIC", "OLD", "NORMAL***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-mort",
                    title: "Mortgage Amortization (MORT  ***)",
                    subtitle: "1965 financial compound schedule",
                    lines: ["SYSTEM", "BASIC", "OLD", "MORT  ***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-stats",
                    title: "Descriptive Statistics (STATS ***)",
                    subtitle: "Mean & standard deviation in BASIC Rev. 1",
                    lines: ["SYSTEM", "BASIC", "OLD", "STATS ***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-quad",
                    title: "Quadratic Formula (QUAD  ***)",
                    subtitle: "Real & complex root solver",
                    lines: ["SYSTEM", "BASIC", "OLD", "QUAD  ***", "RUN"],
                    lineDelayMs: 110
                ),
            ]
        ),
        ShowcaseCategory(
            id: "ge265-algol",
            title: "1965 Dartmouth ALGOL 60",
            systemImage: "chevron.left.forwardslash.chevron.right",
            scripts: [
                ShowcaseScript(
                    id: "ge265-alghan",
                    title: "Towers of Hanoi (ALGHAN***)",
                    subtitle: "Recursive 1965 Stephen Garland ALGOL compiler",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGHAN***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-algpri",
                    title: "ALGOL Prime Sieve (ALGPRI***)",
                    subtitle: "1965 Dartmouth ALGOL prime computation",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGPRI***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-algrk4",
                    title: "ALGOL Runge-Kutta (ALGRK4***)",
                    subtitle: "4th-order ODE integration on 40-bit AAU",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGRK4***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-algmat",
                    title: "ALGOL Matrix Ops (ALGMAT***)",
                    subtitle: "2D array & matrix product in 1965 ALGOL",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGMAT***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-algint",
                    title: "ALGOL Integration (ALGINT***)",
                    subtitle: "Numerical quadrature via ALGOL procedures",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGINT***", "RUN"],
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-algnor",
                    title: "ALGOL Normal Curve (ALGNOR***)",
                    subtitle: "Gaussian integral in 1965 ALGOL",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGNOR***", "RUN"],
                    lineDelayMs: 110
                ),
            ]
        ),
        ShowcaseCategory(
            id: "ge265-games",
            title: "1965 Classic Games (Interactive)",
            systemImage: "gamecontroller",
            scripts: [
                ShowcaseScript(
                    id: "ge265-lunar",
                    title: "1965 Lunar Lander (LUNAR ***)",
                    subtitle: "Manual thrust landing on GE-235",
                    lines: ["SYSTEM", "BASIC", "OLD", "LUNAR ***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-ftball",
                    title: "1965 Dartmouth Football (FTBALL***)",
                    subtitle: "Original 1965 Teletype football game",
                    lines: ["SYSTEM", "BASIC", "OLD", "FTBALL***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-blkjck",
                    title: "1965 Blackjack (BLKJCK***)",
                    subtitle: "Teletype twenty-one against the GE-235",
                    lines: ["SYSTEM", "BASIC", "OLD", "BLKJCK***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-battle",
                    title: "1965 Battleship (BATTLE***)",
                    subtitle: "Coordinate naval combat",
                    lines: ["SYSTEM", "BASIC", "OLD", "BATTLE***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-tictac",
                    title: "1965 Tic-Tac-Toe (TICTAC***)",
                    subtitle: "Minimax Teletype opponent",
                    lines: ["SYSTEM", "BASIC", "OLD", "TICTAC***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-nim",
                    title: "1965 Game of Nim (NIM   ***)",
                    subtitle: "Classic binary-heap strategy game",
                    lines: ["SYSTEM", "BASIC", "OLD", "NIM   ***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
                ShowcaseScript(
                    id: "ge265-craps",
                    title: "1965 Dice / Craps (CRAPS ***)",
                    subtitle: "Stochastic dice simulation",
                    lines: ["SYSTEM", "BASIC", "OLD", "CRAPS ***", "RUN"],
                    isInteractive: true,
                    lineDelayMs: 110
                ),
            ]
        ),
    ]
}
