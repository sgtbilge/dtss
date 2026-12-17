import Foundation
import SwiftUI

/// Line-oriented terminal & Model 33 Teletype paper buffer supporting carriage return overprinting,
/// backspace, tabs, bell events, line wrapping, and 3,000-line scrollback history.
@MainActor
final class TerminalBuffer: ObservableObject {
    static let maxScrollbackLines = 50_000

    @Published private(set) var lines: [String] = [""]
    @Published private(set) var overprintedLines: Set<Int> = []
    @Published private(set) var cursorRow: Int = 0
    @Published private(set) var cursorCol: Int = 0
    @Published private(set) var bellPulse: Int = 0
    @Published private(set) var revision: UInt64 = 0
    private(set) var trimmedLineCount: Int = 0

    // Tracks ANSI CSI escape sequence state while streaming raw bytes
    private enum EscapeState {
        case none
        case esc
        case csi
    }
    private var escState: EscapeState = .none

    func clear() {
        lines = [""]
        overprintedLines = []
        cursorRow = 0
        cursorCol = 0
        escState = .none
        trimmedLineCount = 0
        revision &+= 1
    }

    func allText() -> String {
        lines.joined(separator: "\n")
    }

    func processCharacter(
        _ ch: Character,
        columns: Int,
        isTeletype: Bool,
        onPrint: (() -> Void)? = nil,
        onNewline: (() -> Void)? = nil,
        onBell: (() -> Void)? = nil
    ) {
        // Strip stray ANSI CSI escape sequences so raw PTY text stays crisp on retro screens
        switch escState {
        case .none:
            if ch == "\u{1B}" {
                escState = .esc
                return
            }
        case .esc:
            if ch == "[" {
                escState = .csi
            } else {
                escState = .none
            }
            return
        case .csi:
            if let ascii = ch.asciiValue, ascii >= 0x40 && ascii <= 0x7E {
                escState = .none
            }
            return
        }

        defer { revision &+= 1 }

        switch ch {
        case "\r":
            cursorCol = 0

        case "\n":
            cursorRow += 1
            cursorCol = 0
            if cursorRow >= lines.count {
                lines.append("")
            }
            trimScrollbackIfNeeded()
            onNewline?()

        case "\u{08}", "\u{7F}": // Backspace / DEL
            if cursorCol > 0 {
                cursorCol -= 1
            }

        case "\u{07}": // BEL
            bellPulse += 1
            onBell?()

        case "\t":
            let nextStop = ((cursorCol / 8) + 1) * 8
            let spaces = max(1, nextStop - cursorCol)
            for _ in 0..<spaces {
                writePrintable(" ", columns: columns, isTeletype: isTeletype)
            }
            onPrint?()

        default:
            if let scalar = ch.unicodeScalars.first, scalar.value < 0x20 {
                return
            }
            writePrintable(ch, columns: columns, isTeletype: isTeletype)
            if ch != " " {
                onPrint?()
            }
        }
    }

    private func writePrintable(_ ch: Character, columns: Int, isTeletype: Bool) {
        if cursorCol >= columns {
            cursorRow += 1
            cursorCol = 0
            if cursorRow >= lines.count {
                lines.append("")
            }
            trimScrollbackIfNeeded()
        }

        while cursorRow >= lines.count {
            lines.append("")
        }

        var rowChars = Array(lines[cursorRow])
        if cursorCol > rowChars.count {
            rowChars.append(contentsOf: repeatElement(Character(" "), count: cursorCol - rowChars.count))
        }

        if cursorCol == rowChars.count {
            rowChars.append(ch)
        } else {
            let existing = rowChars[cursorCol]
            if isTeletype && existing != " " && ch != " " && existing != ch {
                overprintedLines.insert(cursorRow)
            }
            rowChars[cursorCol] = ch
        }

        lines[cursorRow] = String(rowChars)
        cursorCol += 1
    }

    private func trimScrollbackIfNeeded() {
        guard lines.count > Self.maxScrollbackLines else { return }
        let dropCount = lines.count - Self.maxScrollbackLines
        lines.removeFirst(dropCount)
        trimmedLineCount += dropCount
        cursorRow = max(0, cursorRow - dropCount)
        if !overprintedLines.isEmpty {
            overprintedLines = Set(overprintedLines.compactMap { $0 >= dropCount ? $0 - dropCount : nil })
        }
    }
}
