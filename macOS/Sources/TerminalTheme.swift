import SwiftUI

enum EmulatorSystem: String, CaseIterable, Identifiable {
    case dtss1979 = "dtss"
    case ge265 = "ge265"

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .dtss1979: return "1979/80 DTSS"
        case .ge265: return "1965 GE-265"
        }
    }

    var badgeText: String {
        switch self {
        case .dtss1979: return "DTSS RELEASE 79/80 • LINE 110"
        case .ge265: return "GE-265 BARE-METAL • DATANET-30 + GE-235"
        }
    }

    var subtitle: String {
        switch self {
        case .dtss1979: return "SIMON • BASIC / SBASIC • ALGOL 60 • DXPL / XPL • DDS SYNTH • BAKER"
        case .ge265: return "Original 1965 D30Exec, Dartmouth BASIC Rev. 1 & Dartmouth ALGOL 60"
        }
    }

    var tourActions: [TourAction] {
        switch self {
        case .dtss1979:
            return [
                TourAction(
                    title: "Bregman DDS Synth Study (SYDSING)",
                    subtitle: "FM/additive microtonal synthesis & WAV playback",
                    lines: ["SYNTH SYDSING", "WAVE", "SPECTRUM", "PLAY", "BYE"]
                ),
                TourAction(
                    title: "DXPL 16-Point Radix-2 FFT",
                    subtitle: "Scientific XPL FFT spectrum plot",
                    lines: ["/OLD DXPLIB***:FFT/RUN"]
                ),
                TourAction(
                    title: "DXPL Hardware Port Synthesizer (DDSPLAY)",
                    subtitle: "Streams 2-voice FM straight via ABLE/DDS ports 50..58",
                    lines: ["/OLD DXPLIB***:DDSPLAY/RUN"]
                ),
                TourAction(
                    title: "DXPL Infix Compiler & Stack VM",
                    subtitle: "Compiles infix expressions into COREWORD bytecode",
                    lines: ["/OLD DXPLIB***:COMPILR/RUN"]
                ),
                TourAction(
                    title: "1981 Baker Library Catalog (BAKER)",
                    subtitle: "Search 1981 subject & title holdings",
                    lines: ["BAKER", "FIND SUBJECT TIME-SHARING", "FIND TITLE SYNTHESIZER", "DISPLAY LONG 1", "BYE"]
                ),
                TourAction(
                    title: "XCaliber Conference (JOIN CAMELOT)",
                    subtitle: "1980 Kiewit multi-user conference & Arthurian room",
                    lines: ["JOIN CAMELOT", "/WHO", "/SWORD", "/EXIT"]
                ),
                TourAction(
                    title: "EXPLAIN CAT Easter Egg",
                    subtitle: "1980 DTSS manual p. 58 ASCII cat",
                    lines: ["EXPLAIN CAT"]
                ),
            ]
        case .ge265:
            return [
                TourAction(
                    title: "Log On & Run 1965 BASIC PIE***",
                    subtitle: "Original 1965 Dartmouth BASIC Rev. 1",
                    lines: ["123456", "BASIC", "OLD", "PIE   ***", "LIST", "RUN"]
                ),
                TourAction(
                    title: "Browse 1965 GE-265 Library (LIBCAT***)",
                    subtitle: "36 preserved 1965 Dartmouth programs",
                    lines: ["OLD", "LIBCAT***", "LIST"]
                ),
                TourAction(
                    title: "1965 Dartmouth ALGOL (ALGHAN***)",
                    subtitle: "1965 Dartmouth ALGOL compiler on GE-235 CPU",
                    lines: ["SYSTEM", "ALGOL", "OLD", "ALGHAN***", "RUN"]
                ),
                TourAction(
                    title: "1965 Sine Wave Teletype Plot (SINPLT***)",
                    subtitle: "Ascii-art Teletype plot on GE-235",
                    lines: ["SYSTEM", "BASIC", "OLD", "SINPLT***", "RUN"]
                ),
            ]
        }
    }
}

struct TourAction: Identifiable {
    let id = UUID()
    let title: String
    let subtitle: String
    let lines: [String]
}

enum BaudRate: Int, CaseIterable, Identifiable {
    case instant = 0
    case baud300 = 300
    case baud110 = 110

    var id: Int { rawValue }

    var shortLabel: String {
        switch self {
        case .instant: return "INSTANT"
        case .baud300: return "300"
        case .baud110: return "110"
        }
    }

    var descriptionLabel: String {
        switch self {
        case .instant: return "INSTANT"
        case .baud300: return "300 BAUD (TERMINET)"
        case .baud110: return "110 BAUD (TTY 33)"
        }
    }

    /// Delay between drained characters in seconds (0 = burst).
    var charInterval: TimeInterval {
        switch self {
        case .instant: return 0
        case .baud300: return 1.0 / 30.0
        case .baud110: return 1.0 / 10.0
        }
    }
}

enum TerminalTheme: String, CaseIterable, Identifiable {
    case vt100Green = "vt100"
    case amberCRT = "amber"
    case tektronix4010 = "tektronix"
    case mainframeWhite = "p4white"
    case model33Teletype = "tty33"

    var id: String { rawValue }

    var displayName: String {
        switch self {
        case .vt100Green: return "VT100 Green"
        case .amberCRT: return "P3 Amber"
        case .tektronix4010: return "Tektronix 4010"
        case .mainframeWhite: return "IBM P4 White"
        case .model33Teletype: return "Model 33 TTY"
        }
    }

    var shortHardwareTag: String {
        switch self {
        case .vt100Green: return "DEC VT100 • P31 PHOSPHOR"
        case .amberCRT: return "TERMINET CRT • P3 AMBER"
        case .tektronix4010: return "TEKTRONIX 4010 • STORAGE"
        case .mainframeWhite: return "GE TERMINET • P4 WHITE"
        case .model33Teletype: return "TELETYPE CORP. MODEL 33 ASR"
        }
    }

    var isPaperMode: Bool {
        self == .model33Teletype
    }

    var columns: Int {
        isPaperMode ? 72 : 80
    }

    var foregroundColor: Color {
        switch self {
        case .vt100Green: return Color(red: 0.28, green: 1.0, blue: 0.45)
        case .amberCRT: return Color(red: 1.0, green: 0.72, blue: 0.16)
        case .tektronix4010: return Color(red: 0.35, green: 1.0, blue: 0.85)
        case .mainframeWhite: return Color(red: 0.88, green: 0.94, blue: 1.0)
        case .model33Teletype: return Color(red: 0.13, green: 0.11, blue: 0.09)
        }
    }

    var screenBackground: Color {
        switch self {
        case .vt100Green: return Color(red: 0.015, green: 0.055, blue: 0.025)
        case .amberCRT: return Color(red: 0.065, green: 0.032, blue: 0.008)
        case .tektronix4010: return Color(red: 0.012, green: 0.075, blue: 0.060)
        case .mainframeWhite: return Color(red: 0.035, green: 0.045, blue: 0.068)
        case .model33Teletype: return Color(red: 0.945, green: 0.918, blue: 0.835)
        }
    }

    var outerChassisColor: Color {
        switch self {
        case .vt100Green: return Color(red: 0.18, green: 0.185, blue: 0.172)
        case .amberCRT: return Color(red: 0.17, green: 0.145, blue: 0.125)
        case .tektronix4010: return Color(red: 0.12, green: 0.18, blue: 0.19)
        case .mainframeWhite: return Color(red: 0.15, green: 0.16, blue: 0.175)
        case .model33Teletype: return Color(red: 0.35, green: 0.335, blue: 0.305)
        }
    }

    var innerBezelColor: Color {
        switch self {
        case .vt100Green: return Color(red: 0.09, green: 0.095, blue: 0.088)
        case .amberCRT: return Color(red: 0.095, green: 0.080, blue: 0.070)
        case .tektronix4010: return Color(red: 0.07, green: 0.10, blue: 0.11)
        case .mainframeWhite: return Color(red: 0.08, green: 0.088, blue: 0.10)
        case .model33Teletype: return Color(red: 0.22, green: 0.21, blue: 0.19)
        }
    }

    var ledAccentColor: Color {
        switch self {
        case .vt100Green: return Color(red: 0.28, green: 0.98, blue: 0.45)
        case .amberCRT: return Color(red: 1.0, green: 0.68, blue: 0.15)
        case .tektronix4010: return Color(red: 0.35, green: 0.98, blue: 0.85)
        case .mainframeWhite: return Color(red: 0.72, green: 0.88, blue: 1.0)
        case .model33Teletype: return Color(red: 0.95, green: 0.45, blue: 0.18)
        }
    }

    var phosphorTintSIMD: SIMD4<Float> {
        switch self {
        case .vt100Green: return SIMD4<Float>(0.85, 1.06, 0.88, 1.0)
        case .amberCRT: return SIMD4<Float>(1.08, 0.95, 0.72, 1.0)
        case .tektronix4010: return SIMD4<Float>(0.82, 1.06, 1.02, 1.0)
        case .mainframeWhite: return SIMD4<Float>(0.94, 0.98, 1.06, 1.0)
        case .model33Teletype: return SIMD4<Float>(1.0, 1.0, 1.0, 1.0)
        }
    }
}

struct CRTSettings {
    var scanlineIntensity: Double = 0.38
    var curvature: Double = 0.14
    var bloomIntensity: Double = 0.35
    var vignetteIntensity: Double = 0.36
    var flickerIntensity: Double = 0.08
    var fontSize: Double = 14.5
    var soundEnabled: Bool = true
    var autoDemoLogin: Bool = true
}
