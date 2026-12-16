import AppKit
import SwiftUI

/// Transparent AppKit view layered over the terminal viewport to capture keystrokes,
/// Ctrl-C BREAK, Ctrl-D EOF, and Cmd+V paste cleanly without macOS alert beeps.
struct KeyCaptureView: NSViewRepresentable {
    var onText: (String) -> Void
    var onBreak: () -> Void
    var onEOF: () -> Void
    var onPaste: (String) -> Void
    var onCopy: () -> Void
    var onClear: () -> Void
    var focusToken: Int

    func makeNSView(context: Context) -> TerminalKeyNSView {
        let view = TerminalKeyNSView()
        applyCallbacks(to: view)
        return view
    }

    func updateNSView(_ nsView: TerminalKeyNSView, context: Context) {
        applyCallbacks(to: nsView)
        if context.coordinator.lastFocusToken != focusToken {
            context.coordinator.lastFocusToken = focusToken
            DispatchQueue.main.async {
                nsView.window?.makeFirstResponder(nsView)
            }
        }
    }

    func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    private func applyCallbacks(to view: TerminalKeyNSView) {
        view.onText = onText
        view.onBreak = onBreak
        view.onEOF = onEOF
        view.onPaste = onPaste
        view.onCopy = onCopy
        view.onClear = onClear
    }

    final class Coordinator {
        var lastFocusToken: Int = -1
    }
}

final class TerminalKeyNSView: NSView {
    var onText: ((String) -> Void)?
    var onBreak: (() -> Void)?
    var onEOF: (() -> Void)?
    var onPaste: ((String) -> Void)?
    var onCopy: (() -> Void)?
    var onClear: (() -> Void)?

    override var acceptsFirstResponder: Bool { true }
    override var isOpaque: Bool { false }

    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        DispatchQueue.main.async { [weak self] in
            guard let self, let win = self.window else { return }
            if win.firstResponder == nil || win.firstResponder === win {
                win.makeFirstResponder(self)
            }
        }
    }

    override func mouseDown(with event: NSEvent) {
        window?.makeFirstResponder(self)
        super.mouseDown(with: event)
    }

    override func scrollWheel(with event: NSEvent) {
        nextResponder?.scrollWheel(with: event)
    }

    override func performKeyEquivalent(with event: NSEvent) -> Bool {
        let flags = event.modifierFlags.intersection(.deviceIndependentFlagsMask)
        if flags == .command {
            if let chars = event.charactersIgnoringModifiers?.lowercased() {
                switch chars {
                case "v":
                    if let pasted = NSPasteboard.general.string(forType: .string) {
                        onPaste?(pasted)
                    }
                    return true
                case "c":
                    onCopy?()
                    return true
                case "k":
                    onClear?()
                    return true
                case ".":
                    onBreak?()
                    return true
                default:
                    break
                }
            }
        }
        return super.performKeyEquivalent(with: event)
    }

    override func keyDown(with event: NSEvent) {
        let flags = event.modifierFlags.intersection(.deviceIndependentFlagsMask)

        if flags.contains(.command) {
            super.keyDown(with: event)
            return
        }

        if flags.contains(.control), let raw = event.charactersIgnoringModifiers?.lowercased() {
            if raw == "c" {
                onBreak?()
                return
            }
            if raw == "d" {
                onEOF?()
                return
            }
            if raw == "u" {
                onText?("\u{15}")
                return
            }
            if raw == "w" {
                onText?("\u{17}")
                return
            }
        }

        switch event.keyCode {
        case 36, 76: // Return / Keypad Enter
            onText?("\r")
            return
        case 51: // Delete / Backspace
            onText?("\u{7F}")
            return
        case 48: // Tab
            onText?("\t")
            return
        case 53: // Escape
            onText?("\u{1B}")
            return
        default:
            break
        }

        if let chars = event.characters, !chars.isEmpty {
            onText?(chars)
        }
    }
}
