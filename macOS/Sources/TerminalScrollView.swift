import AppKit
import SwiftUI

/// Native AppKit NSScrollView + virtualized NSView terminal renderer supporting
/// 50,000-line scrollback, macOS trackpad/scrollbar scrolling, and keyboard capture.
struct TerminalScrollView: NSViewRepresentable {
    @ObservedObject var buffer: TerminalBuffer
    let theme: TerminalTheme
    let settings: CRTSettings
    let horizontalInset: CGFloat
    let verticalInset: CGFloat
    var onText: (String) -> Void
    var onBreak: () -> Void
    var onEOF: () -> Void
    var onPaste: (String) -> Void
    var onCopy: () -> Void
    var onClear: () -> Void
    var onScrolledUpChanged: (Bool) -> Void
    var focusToken: Int
    var scrollToBottomToken: Int

    func makeNSView(context: Context) -> NSScrollView {
        let scrollView = NSScrollView()
        scrollView.hasVerticalScroller = true
        scrollView.hasHorizontalScroller = false
        scrollView.autohidesScrollers = true
        scrollView.drawsBackground = false
        scrollView.contentView.drawsBackground = false
        scrollView.verticalScrollElasticity = .automatic
        scrollView.borderType = .noBorder

        let docView = TerminalDocumentNSView()
        docView.buffer = buffer
        scrollView.documentView = docView

        scrollView.contentView.postsBoundsChangedNotifications = true
        scrollView.contentView.postsFrameChangedNotifications = true
        context.coordinator.observe(scrollView: scrollView, docView: docView)

        applyState(to: scrollView, docView: docView, context: context)
        return scrollView
    }

    func updateNSView(_ scrollView: NSScrollView, context: Context) {
        guard let docView = scrollView.documentView as? TerminalDocumentNSView else { return }
        applyState(to: scrollView, docView: docView, context: context)
    }

    func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    private func applyState(
        to scrollView: NSScrollView,
        docView: TerminalDocumentNSView,
        context: Context
    ) {
        scrollView.scrollerKnobStyle = theme.isPaperMode ? .dark : .light

        docView.buffer = buffer
        docView.theme = theme
        docView.settings = settings
        docView.horizontalInset = horizontalInset
        docView.verticalInset = verticalInset
        docView.onText = onText
        docView.onBreak = onBreak
        docView.onEOF = onEOF
        docView.onPaste = onPaste
        docView.onCopy = onCopy
        docView.onClear = onClear
        docView.onScrolledUpChanged = onScrolledUpChanged

        let forceBottom = context.coordinator.lastScrollToBottomToken != scrollToBottomToken
        context.coordinator.lastScrollToBottomToken = scrollToBottomToken

        let needsSync =
            context.coordinator.lastRevision != buffer.revision
            || context.coordinator.lastFontSize != settings.fontSize
            || context.coordinator.lastTheme != theme
            || forceBottom

        if needsSync {
            context.coordinator.lastRevision = buffer.revision
            context.coordinator.lastFontSize = settings.fontSize
            context.coordinator.lastTheme = theme
            docView.syncLayoutAndScroll(forceBottom: forceBottom)
        } else if context.coordinator.lastBloom != settings.bloomIntensity {
            docView.needsDisplay = true
        }
        context.coordinator.lastBloom = settings.bloomIntensity

        if context.coordinator.lastFocusToken != focusToken {
            context.coordinator.lastFocusToken = focusToken
            DispatchQueue.main.async {
                docView.window?.makeFirstResponder(docView)
            }
        }
    }

    final class Coordinator {
        var lastRevision: UInt64 = .max
        var lastFontSize: Double = -1
        var lastTheme: TerminalTheme?
        var lastBloom: Double = -1
        var lastFocusToken: Int = -1
        var lastScrollToBottomToken: Int = 0

        private var boundsObserver: NSObjectProtocol?
        private var frameObserver: NSObjectProtocol?

        func observe(scrollView: NSScrollView, docView: TerminalDocumentNSView) {
            let clip = scrollView.contentView
            boundsObserver = NotificationCenter.default.addObserver(
                forName: NSView.boundsDidChangeNotification,
                object: clip,
                queue: .main
            ) { [weak docView] _ in
                Task { @MainActor in
                    docView?.handleClipViewBoundsChanged()
                }
            }
            frameObserver = NotificationCenter.default.addObserver(
                forName: NSView.frameDidChangeNotification,
                object: clip,
                queue: .main
            ) { [weak docView] _ in
                Task { @MainActor in
                    docView?.handleClipViewFrameChanged()
                }
            }
        }

        deinit {
            if let boundsObserver {
                NotificationCenter.default.removeObserver(boundsObserver)
            }
            if let frameObserver {
                NotificationCenter.default.removeObserver(frameObserver)
            }
        }
    }
}

final class TerminalDocumentNSView: NSView {
    weak var buffer: TerminalBuffer?
    var theme: TerminalTheme = .vt100Green {
        didSet {
            if oldValue.isPaperMode != theme.isPaperMode {
                resetBlinkTimer()
            }
        }
    }
    var settings = CRTSettings()
    var horizontalInset: CGFloat = 22
    var verticalInset: CGFloat = 18

    var onText: ((String) -> Void)?
    var onBreak: (() -> Void)?
    var onEOF: (() -> Void)?
    var onPaste: ((String) -> Void)?
    var onCopy: (() -> Void)?
    var onClear: (() -> Void)?
    var onScrolledUpChanged: ((Bool) -> Void)?

    private var isPinnedToBottom = true
    private var isProgrammaticScroll = false
    private var lastReportedScrolledUp = false
    private var lastTrimmedLineCount = 0
    private var cursorBlinkOn = true
    private var blinkTimer: Timer?

    override var isFlipped: Bool { true }
    override var acceptsFirstResponder: Bool { true }
    override var isOpaque: Bool { false }

    deinit {
        blinkTimer?.invalidate()
    }

    override func viewWillMove(toWindow newWindow: NSWindow?) {
        super.viewWillMove(toWindow: newWindow)
        if newWindow == nil {
            blinkTimer?.invalidate()
            blinkTimer = nil
        }
    }

    override func viewDidMoveToWindow() {
        super.viewDidMoveToWindow()
        resetBlinkTimer()
        DispatchQueue.main.async { [weak self] in
            guard let self, let win = self.window else { return }
            if win.firstResponder == nil || win.firstResponder === win {
                win.makeFirstResponder(self)
            }
            self.syncLayoutAndScroll(forceBottom: self.isPinnedToBottom)
        }
    }

    private func resetBlinkTimer() {
        blinkTimer?.invalidate()
        blinkTimer = nil
        guard window != nil, !theme.isPaperMode else {
            cursorBlinkOn = true
            return
        }
        blinkTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.toggleCursorBlink()
            }
        }
    }

    private func toggleCursorBlink() {
        guard window != nil, !theme.isPaperMode, let buffer else { return }
        cursorBlinkOn.toggle()
        let rowY = verticalInset + CGFloat(buffer.cursorRow) * currentLineHeight()
        setNeedsDisplay(NSRect(x: 0, y: max(0, rowY - 2), width: bounds.width, height: currentLineHeight() + 6))
    }

    private func currentFonts() -> (regular: NSFont, overprint: NSFont, lineHeight: CGFloat) {
        let size = CGFloat(settings.fontSize)
        let regular = NSFont.monospacedSystemFont(ofSize: size, weight: .medium)
        let overprint = NSFont.monospacedSystemFont(ofSize: size, weight: .heavy)
        let lh = ceil(regular.ascender - regular.descender + regular.leading) + 2.0
        return (regular, overprint, max(12.0, lh))
    }

    private func currentLineHeight() -> CGFloat {
        currentFonts().lineHeight
    }

    func syncLayoutAndScroll(forceBottom: Bool = false) {
        guard let buffer else { return }
        let lineHeight = currentLineHeight()
        let clipBounds = enclosingScrollView?.contentView.bounds ?? .zero
        let clipWidth = max(120.0, clipBounds.width)
        let clipHeight = clipBounds.height

        let contentHeight = verticalInset * 2.0 + CGFloat(max(1, buffer.lines.count)) * lineHeight + 6.0
        let targetHeight = max(clipHeight, contentHeight)

        let deltaTrim = buffer.trimmedLineCount - lastTrimmedLineCount
        lastTrimmedLineCount = buffer.trimmedLineCount

        if abs(frame.width - clipWidth) > 0.5 || abs(frame.height - targetHeight) > 0.5 {
            frame = NSRect(x: 0, y: 0, width: clipWidth, height: targetHeight)
        }

        if forceBottom || isPinnedToBottom {
            scrollToBottom()
        } else if deltaTrim > 0, let scrollView = enclosingScrollView {
            let clip = scrollView.contentView
            let maxY = max(0, bounds.height - clip.bounds.height)
            let shiftedY = min(maxY, max(0, clip.bounds.origin.y - CGFloat(deltaTrim) * lineHeight))
            isProgrammaticScroll = true
            clip.scroll(to: NSPoint(x: 0, y: shiftedY))
            scrollView.reflectScrolledClipView(clip)
            isProgrammaticScroll = false
        }

        needsDisplay = true
    }

    func handleClipViewBoundsChanged() {
        guard !isProgrammaticScroll, let scrollView = enclosingScrollView else { return }
        let clipBounds = scrollView.contentView.bounds
        let distFromBottom = bounds.height - clipBounds.maxY
        let pinned = distFromBottom <= max(currentLineHeight() * 1.25, 18.0)
        isPinnedToBottom = pinned
        reportScrolledUp(!pinned)
    }

    func handleClipViewFrameChanged() {
        guard let scrollView = enclosingScrollView else { return }
        let clip = scrollView.contentView
        let lineHeight = currentLineHeight()
        let lineCount = max(1, buffer?.lines.count ?? 1)
        let contentHeight = verticalInset * 2.0 + CGFloat(lineCount) * lineHeight + 6.0
        let targetHeight = max(clip.bounds.height, contentHeight)
        frame = NSRect(x: 0, y: 0, width: max(120.0, clip.bounds.width), height: targetHeight)
        if isPinnedToBottom {
            scrollToBottom()
        }
        needsDisplay = true
    }

    func scrollToBottom() {
        isPinnedToBottom = true
        reportScrolledUp(false)
        guard let scrollView = enclosingScrollView else { return }
        let clip = scrollView.contentView
        let targetY = max(0, bounds.height - clip.bounds.height)
        isProgrammaticScroll = true
        clip.scroll(to: NSPoint(x: 0, y: targetY))
        scrollView.reflectScrolledClipView(clip)
        isProgrammaticScroll = false
    }

    func scrollToTop() {
        guard let scrollView = enclosingScrollView else { return }
        let clip = scrollView.contentView
        isProgrammaticScroll = true
        clip.scroll(to: NSPoint(x: 0, y: 0))
        scrollView.reflectScrolledClipView(clip)
        isProgrammaticScroll = false
        let maxY = max(0, bounds.height - clip.bounds.height)
        isPinnedToBottom = maxY <= 1.0
        reportScrolledUp(!isPinnedToBottom)
    }

    func scrollByPage(direction: CGFloat) {
        guard let scrollView = enclosingScrollView else { return }
        let clip = scrollView.contentView
        let step = max(currentLineHeight(), clip.bounds.height - currentLineHeight() * 2.0)
        let maxY = max(0, bounds.height - clip.bounds.height)
        let targetY = min(maxY, max(0, clip.bounds.origin.y + direction * step))
        isProgrammaticScroll = true
        clip.scroll(to: NSPoint(x: 0, y: targetY))
        scrollView.reflectScrolledClipView(clip)
        isProgrammaticScroll = false
        let distFromBottom = bounds.height - (targetY + clip.bounds.height)
        isPinnedToBottom = distFromBottom <= max(currentLineHeight() * 1.25, 18.0)
        reportScrolledUp(!isPinnedToBottom)
    }

    private func reportScrolledUp(_ scrolledUp: Bool) {
        guard scrolledUp != lastReportedScrolledUp else { return }
        lastReportedScrolledUp = scrolledUp
        DispatchQueue.main.async { [weak self] in
            self?.onScrolledUpChanged?(scrolledUp)
        }
    }

    // MARK: - Virtualized CoreGraphics / AppKit Drawing

    override func draw(_ dirtyRect: NSRect) {
        guard let buffer, !buffer.lines.isEmpty else { return }

        let (regularFont, overprintFont, lineHeight) = currentFonts()
        let lines = buffer.lines
        let firstRow = max(0, Int(floor((dirtyRect.minY - verticalInset) / lineHeight)))
        let lastRow = min(lines.count - 1, Int(ceil((dirtyRect.maxY - verticalInset) / lineHeight)))
        guard firstRow <= lastRow else { return }

        let fgBase = NSColor(theme.foregroundColor)
        let fgColor = fgBase.withAlphaComponent(theme.isPaperMode ? 0.92 : 0.96)
        let bgColor = NSColor(theme.screenBackground)
        let paperCursorColor = NSColor(red: 0.78, green: 0.24, blue: 0.08, alpha: 1.0)

        NSGraphicsContext.saveGraphicsState()
        if !theme.isPaperMode && settings.bloomIntensity > 0.04 {
            let shadow = NSShadow()
            shadow.shadowOffset = .zero
            shadow.shadowBlurRadius = CGFloat(2.0 + settings.bloomIntensity * 5.0)
            shadow.shadowColor = fgBase.withAlphaComponent(min(0.85, settings.bloomIntensity * 0.72))
            shadow.set()
        }

        for row in firstRow...lastRow {
            let raw = lines[row]
            let renderedText = theme.isPaperMode ? raw.uppercased() : raw
            let isOverprint = theme.isPaperMode && buffer.overprintedLines.contains(row)
            let font = isOverprint ? overprintFont : regularFont
            let attrs: [NSAttributedString.Key: Any] = [
                .font: font,
                .foregroundColor: fgColor,
            ]
            let y = verticalInset + CGFloat(row) * lineHeight

            if row != buffer.cursorRow {
                if !renderedText.isEmpty {
                    (renderedText as NSString).draw(at: NSPoint(x: horizontalInset, y: y), withAttributes: attrs)
                }
                continue
            }

            let chars = Array(renderedText)
            let col = max(0, buffer.cursorCol)
            let prefix: String
            let cursorChar: String
            let suffix: String

            if col < chars.count {
                prefix = String(chars[0..<col])
                cursorChar = String(chars[col])
                suffix = col + 1 < chars.count ? String(chars[(col + 1)...]) : ""
            } else {
                let pad = String(repeating: " ", count: col - chars.count)
                prefix = renderedText + pad
                cursorChar = theme.isPaperMode ? "_" : "█"
                suffix = ""
            }

            if !prefix.isEmpty {
                (prefix as NSString).draw(at: NSPoint(x: horizontalInset, y: y), withAttributes: attrs)
            }
            let prefixWidth = prefix.isEmpty ? 0 : (prefix as NSString).size(withAttributes: attrs).width
            let cursorX = horizontalInset + prefixWidth
            let cellWidth = max(
                (cursorChar as NSString).size(withAttributes: attrs).width,
                ("M" as NSString).size(withAttributes: attrs).width
            )

            if theme.isPaperMode {
                let cAttrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: paperCursorColor]
                (cursorChar as NSString).draw(at: NSPoint(x: cursorX, y: y), withAttributes: cAttrs)
            } else if cursorBlinkOn {
                if col < chars.count {
                    fgBase.setFill()
                    NSRect(x: cursorX, y: y + 1, width: cellWidth, height: max(4, lineHeight - 3)).fill()
                    let invAttrs: [NSAttributedString.Key: Any] = [.font: font, .foregroundColor: bgColor]
                    (cursorChar as NSString).draw(at: NSPoint(x: cursorX, y: y), withAttributes: invAttrs)
                } else {
                    fgBase.setFill()
                    NSRect(x: cursorX, y: y + 1, width: cellWidth, height: max(4, lineHeight - 3)).fill()
                }
            } else if col < chars.count {
                (cursorChar as NSString).draw(at: NSPoint(x: cursorX, y: y), withAttributes: attrs)
            }

            if !suffix.isEmpty {
                let suffixX = cursorX + (cursorChar as NSString).size(withAttributes: attrs).width
                (suffix as NSString).draw(at: NSPoint(x: suffixX, y: y), withAttributes: attrs)
            }
        }

        NSGraphicsContext.restoreGraphicsState()
    }

    // MARK: - Mouse & Keyboard Input

    override func mouseDown(with event: NSEvent) {
        window?.makeFirstResponder(self)
        super.mouseDown(with: event)
    }

    override func performKeyEquivalent(with event: NSEvent) -> Bool {
        let flags = event.modifierFlags.intersection(.deviceIndependentFlagsMask)
        if flags == .command {
            if let chars = event.charactersIgnoringModifiers?.lowercased() {
                switch chars {
                case "v":
                    if let pasted = NSPasteboard.general.string(forType: .string) {
                        scrollToBottom()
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
                    scrollToBottom()
                    onBreak?()
                    return true
                default:
                    break
                }
            }
        }

        if flags.contains(.command) {
            if event.keyCode == 126 { // Cmd+Up
                scrollToTop()
                return true
            }
            if event.keyCode == 125 { // Cmd+Down
                scrollToBottom()
                return true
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

        switch event.keyCode {
        case 116: // Page Up
            scrollByPage(direction: -1)
            return
        case 121: // Page Down
            scrollByPage(direction: 1)
            return
        case 115: // Home
            scrollToTop()
            return
        case 119: // End
            scrollToBottom()
            return
        default:
            break
        }

        if flags.contains(.control), let raw = event.charactersIgnoringModifiers?.lowercased() {
            if raw == "c" {
                scrollToBottom()
                onBreak?()
                return
            }
            if raw == "d" {
                scrollToBottom()
                onEOF?()
                return
            }
            if raw == "u" {
                scrollToBottom()
                onText?("\u{15}")
                return
            }
            if raw == "w" {
                scrollToBottom()
                onText?("\u{17}")
                return
            }
        }

        switch event.keyCode {
        case 36, 76: // Return / Keypad Enter
            scrollToBottom()
            onText?("\r")
            return
        case 51: // Delete / Backspace
            scrollToBottom()
            onText?("\u{7F}")
            return
        case 48: // Tab
            scrollToBottom()
            onText?("\t")
            return
        case 53: // Escape
            scrollToBottom()
            onText?("\u{1B}")
            return
        default:
            break
        }

        if let chars = event.characters, !chars.isEmpty {
            scrollToBottom()
            onText?(chars)
        }
    }
}
