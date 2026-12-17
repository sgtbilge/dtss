import Darwin
import Foundation
import SwiftUI

/// Spawns `dtss.py` or `ge265.py` inside a real POSIX pseudoterminal (`forkpty`),
/// streams UTF-8 output through optional 110/300 baud Teletype pacing, and drives LEDs & audio.
@MainActor
final class PTYSession: ObservableObject {
    @Published var isRunning = false
    @Published var txActive = false
    @Published var rxActive = false
    @Published var statusMessage = "READY"
    @Published private(set) var currentSystem: EmulatorSystem = .dtss1979
    @Published var baudRate: BaudRate = .instant {
        didSet {
            restartDrainTimer()
        }
    }

    let buffer = TerminalBuffer()
    let audio = RetroAudioEngine()

    var theme: TerminalTheme = .vt100Green
    var settings = CRTSettings()

    private var masterFD: Int32 = -1
    private var childPID: pid_t = -1
    private var readSource: DispatchSourceRead?
    private var drainTimer: Timer?
    private var pasteTask: Task<Void, Never>?
    private var txResetTask: Task<Void, Never>?
    private var rxResetTask: Task<Void, Never>?

    private var utf8Decoder = UTF8()
    private var pendingBytes: [UInt8] = []
    private var pendingChars: [Character] = []
    private var pendingIdx = 0

    func start(
        system: EmulatorSystem,
        theme: TerminalTheme,
        baud: BaudRate,
        settings: CRTSettings,
        tabAutocomplete: Bool = false
    ) {
        stop()

        self.currentSystem = system
        self.theme = theme
        self.settings = settings
        self.baudRate = baud
        buffer.clear()

        guard let emulatorRoot = locateEmulatorRoot() else {
            appendSystemNotice("ERROR: Could not locate dtss.py / ge265.py emulator bundle.")
            statusMessage = "EMULATOR FILES MISSING"
            return
        }

        guard let pythonPath = locatePythonExecutable() else {
            appendSystemNotice("ERROR: Python 3 executable not found in /opt/homebrew/bin, /usr/local/bin, or /usr/bin.")
            statusMessage = "PYTHON 3 NOT FOUND"
            return
        }

        let dtssDataDir = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".dtss")
        try? FileManager.default.createDirectory(at: dtssDataDir, withIntermediateDirectories: true)

        var args = [pythonPath, "-u"]
        switch system {
        case .dtss1979:
            let script = emulatorRoot.appendingPathComponent("dtss.py").path
            args.append(script)
            args.append(contentsOf: ["--baud", "0"])
            if settings.autoDemoLogin {
                args.append("--demo")
            }
            if theme.isPaperMode {
                args.append("--model33")
            }
            if tabAutocomplete {
                args.append("--autocomplete")
            }
        case .ge265:
            let script = emulatorRoot.appendingPathComponent("ge265.py").path
            let diskPath = dtssDataDir.appendingPathComponent("ge265_dsu204.json").path
            args.append(script)
            args.append(contentsOf: ["--baud", "0", "--disk", diskPath])
            if tabAutocomplete {
                args.append("--autocomplete")
            }
        }

        var env = ProcessInfo.processInfo.environment
        let existingPath = env["PATH"] ?? "/usr/bin:/bin"
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/Library/Frameworks/Python.framework/Versions/Current/bin:\(existingPath)"
        env["TERM"] = "dumb"
        env["PYTHONUNBUFFERED"] = "1"
        env["LC_ALL"] = "en_US.UTF-8"
        env["LANG"] = "en_US.UTF-8"
        env["PYTHONPATH"] = emulatorRoot.path

        var argvC = args.map { strdup($0) }
        argvC.append(nil)
        var envpC = env.map { strdup("\($0.key)=\($0.value)") }
        envpC.append(nil)

        defer {
            for p in argvC where p != nil { free(p) }
            for p in envpC where p != nil { free(p) }
        }

        var master: Int32 = -1
        var ws = winsize(
            ws_row: 24,
            ws_col: UInt16(theme.columns),
            ws_xpixel: 0,
            ws_ypixel: 0
        )

        let pid = forkpty(&master, nil, nil, &ws)
        if pid < 0 {
            appendSystemNotice("ERROR: forkpty() failed with errno \(errno).")
            statusMessage = "PTY ERROR"
            return
        }

        if pid == 0 {
            // Child process: switch into emulator root and exec python3
            chdir(emulatorRoot.path)
            execve(pythonPath, &argvC, &envpC)
            _exit(127)
        }

        // Parent process
        self.masterFD = master
        self.childPID = pid
        self.isRunning = true
        self.statusMessage = system == .dtss1979 ? "CONNECTED TO KIEWIT DTSS" : "GE-265 ONLINE"

        // Set non-blocking mode on master PTY descriptor
        let flags = fcntl(master, F_GETFL)
        if flags >= 0 {
            _ = fcntl(master, F_SETFL, flags | O_NONBLOCK)
        }

        let source = DispatchSource.makeReadSource(fileDescriptor: master, queue: DispatchQueue.global(qos: .userInteractive))
        source.setEventHandler { [weak self] in
            var chunk = [UInt8](repeating: 0, count: 4096)
            while true {
                let n = Darwin.read(master, &chunk, chunk.count)
                if n > 0 {
                    let data = Data(chunk.prefix(Int(n)))
                    Task { @MainActor [weak self] in
                        self?.handleIncomingData(data)
                    }
                } else if n == 0 {
                    Task { @MainActor [weak self] in
                        self?.handleChildEOF()
                    }
                    break
                } else {
                    if errno == EAGAIN || errno == EWOULDBLOCK {
                        break
                    }
                    Task { @MainActor [weak self] in
                        self?.handleChildEOF()
                    }
                    break
                }
            }
        }
        source.resume()
        self.readSource = source
        restartDrainTimer()
    }

    func stop() {
        pasteTask?.cancel()
        pasteTask = nil

        txResetTask?.cancel()
        txResetTask = nil
        rxResetTask?.cancel()
        rxResetTask = nil

        drainTimer?.invalidate()
        drainTimer = nil

        if let src = readSource {
            src.cancel()
            readSource = nil
        }

        if masterFD >= 0 {
            Darwin.close(masterFD)
            masterFD = -1
        }

        if childPID > 0 {
            kill(childPID, SIGHUP)
            var status: Int32 = 0
            let waited = waitpid(childPID, &status, WNOHANG)
            if waited == 0 {
                kill(childPID, SIGTERM)
                waitpid(childPID, &status, WNOHANG)
            }
            childPID = -1
        }

        pendingBytes.removeAll(keepingCapacity: false)
        pendingChars.removeAll(keepingCapacity: false)
        pendingIdx = 0
        isRunning = false
        rxActive = false
        txActive = false
    }

    func updateTerminalSize(columns: Int) {
        guard masterFD >= 0 else { return }
        var ws = winsize(ws_row: 24, ws_col: UInt16(max(40, columns)), ws_xpixel: 0, ws_ypixel: 0)
        _ = ioctl(masterFD, TIOCSWINSZ, &ws)
    }

    func setAutocompleteEnabled(_ enabled: Bool) {
        guard childPID > 0 else { return }
        kill(childPID, enabled ? SIGUSR1 : SIGUSR2)
    }

    func sendString(_ text: String, withKeyClick: Bool = false) {
        guard let data = text.data(using: .utf8) else { return }
        sendData(data)
        if withKeyClick && settings.soundEnabled && !text.isEmpty {
            audio.playKeyClick(isTeletype: theme.isPaperMode)
        }
    }

    func sendBreak() {
        guard masterFD >= 0 else { return }
        pendingChars.removeAll(keepingCapacity: false)
        pendingIdx = 0
        sendData(Data([0x03]))
        if settings.soundEnabled {
            audio.playBell(isTeletype: theme.isPaperMode)
        }
    }

    func sendEOF() {
        guard masterFD >= 0 else { return }
        sendData(Data([0x04]))
    }

    func runScript(_ script: ShowcaseScript) {
        pasteText(script.lines.joined(separator: "\n") + "\n", lineDelayMs: script.lineDelayMs)
    }

    func pasteText(_ text: String, lineDelayMs: UInt64 = 55) {
        let normalized = text
            .replacingOccurrences(of: "\r\n", with: "\n")
            .replacingOccurrences(of: "\r", with: "\n")
        let lines = normalized.components(separatedBy: "\n")
        let delayNs = lineDelayMs * 1_000_000
        pasteTask?.cancel()
        pasteTask = Task { @MainActor [weak self] in
            guard let self else { return }
            for (idx, line) in lines.enumerated() {
                if Task.isCancelled { return }
                let isLast = (idx == lines.count - 1)
                if !isLast {
                    self.sendString(line + "\r")
                    try? await Task.sleep(nanoseconds: delayNs)
                } else if !line.isEmpty {
                    self.sendString(line)
                }
            }
        }
    }

    private func sendData(_ data: Data) {
        guard masterFD >= 0, isRunning else { return }
        pulseTX()
        data.withUnsafeBytes { rawBuf in
            guard let base = rawBuf.baseAddress else { return }
            var offset = 0
            while offset < data.count {
                let written = Darwin.write(masterFD, base.advanced(by: offset), data.count - offset)
                if written > 0 {
                    offset += written
                } else if errno == EAGAIN || errno == EWOULDBLOCK {
                    usleep(1000)
                } else {
                    break
                }
            }
        }
    }

    private func handleIncomingData(_ data: Data) {
        pulseRX()
        pendingBytes.append(contentsOf: data)
        var iter = pendingBytes.makeIterator()
        var decoded: [Character] = []

        decodingLoop: while true {
            switch utf8Decoder.decode(&iter) {
            case .scalarValue(let scalar):
                decoded.append(Character(scalar))
            case .emptyInput:
                pendingBytes.removeAll(keepingCapacity: true)
                break decodingLoop
            case .error:
                decoded.append("\u{FFFD}")
                utf8Decoder = UTF8()
                if pendingBytes.isEmpty {
                    break decodingLoop
                }
            }
        }

        if decoded.isEmpty { return }
        if baudRate == .instant && pendingIdx >= pendingChars.count {
            emitCharacters(decoded, playPerCharSound: false)
        } else {
            pendingChars.append(contentsOf: decoded)
        }
    }

    private func handleChildEOF() {
        flushAllPendingNow()
        if isRunning {
            isRunning = false
            statusMessage = "DISCONNECTED (PRESS RESET)"
        }
        if let src = readSource {
            src.cancel()
            readSource = nil
        }
        if masterFD >= 0 {
            Darwin.close(masterFD)
            masterFD = -1
        }
        if childPID > 0 {
            var status: Int32 = 0
            waitpid(childPID, &status, WNOHANG)
            childPID = -1
        }
    }

    private func restartDrainTimer() {
        drainTimer?.invalidate()
        drainTimer = nil

        if baudRate == .instant {
            flushAllPendingNow()
            return
        }

        let interval = baudRate.charInterval
        drainTimer = Timer.scheduledTimer(withTimeInterval: interval, repeats: true) { [weak self] _ in
            Task { @MainActor [weak self] in
                self?.drainOnePacedCharacter()
            }
        }
    }

    private func drainOnePacedCharacter() {
        guard pendingIdx < pendingChars.count else {
            if pendingIdx > 0 {
                pendingChars.removeAll(keepingCapacity: true)
                pendingIdx = 0
            }
            return
        }
        let ch = pendingChars[pendingIdx]
        pendingIdx += 1
        if pendingIdx >= pendingChars.count {
            pendingChars.removeAll(keepingCapacity: true)
            pendingIdx = 0
        }
        pulseRX()
        emitCharacters([ch], playPerCharSound: true)
    }

    private func flushAllPendingNow() {
        guard pendingIdx < pendingChars.count else { return }
        let rem = Array(pendingChars[pendingIdx...])
        pendingChars.removeAll(keepingCapacity: false)
        pendingIdx = 0
        emitCharacters(rem, playPerCharSound: false)
    }

    private func emitCharacters(_ chars: [Character], playPerCharSound: Bool) {
        let cols = theme.columns
        let isTTY = theme.isPaperMode
        let soundOn = settings.soundEnabled

        for ch in chars {
            buffer.processCharacter(
                ch,
                columns: cols,
                isTeletype: isTTY,
                onPrint: playPerCharSound && soundOn ? { [weak self] in
                    self?.audio.playPrintChar(isTeletype: isTTY)
                } : nil,
                onNewline: playPerCharSound && soundOn ? { [weak self] in
                    self?.audio.playCarriageReturn(isTeletype: isTTY)
                } : nil,
                onBell: soundOn ? { [weak self] in
                    self?.audio.playBell(isTeletype: isTTY)
                } : nil
            )
        }
    }

    private func appendSystemNotice(_ msg: String) {
        for ch in msg + "\r\n" {
            buffer.processCharacter(ch, columns: theme.columns, isTeletype: theme.isPaperMode)
        }
    }

    private func pulseTX() {
        txResetTask?.cancel()
        txActive = true
        txResetTask = Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 160_000_000)
            guard !Task.isCancelled else { return }
            self?.txActive = false
        }
    }

    private func pulseRX() {
        rxResetTask?.cancel()
        rxActive = true
        rxResetTask = Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 160_000_000)
            guard !Task.isCancelled else { return }
            self?.rxActive = false
        }
    }

    private func locateEmulatorRoot() -> URL? {
        let fm = FileManager.default
        if let resURL = Bundle.main.resourceURL?.appendingPathComponent("Emulator") {
            let probe = resURL.appendingPathComponent("dtss.py").path
            if fm.fileExists(atPath: probe) {
                return resURL
            }
        }
        // Fallback for running straight out of Xcode / dev workspace
        var dir = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
        for _ in 0..<6 {
            if fm.fileExists(atPath: dir.appendingPathComponent("dtss.py").path) &&
               fm.fileExists(atPath: dir.appendingPathComponent("ge265.py").path) {
                return dir
            }
            dir.deleteLastPathComponent()
        }
        let bundleParent = Bundle.main.bundleURL.deletingLastPathComponent()
        var bdir = bundleParent
        for _ in 0..<7 {
            if fm.fileExists(atPath: bdir.appendingPathComponent("dtss.py").path) &&
               fm.fileExists(atPath: bdir.appendingPathComponent("ge265.py").path) {
                return bdir
            }
            bdir.deleteLastPathComponent()
        }
        return nil
    }

    private func locatePythonExecutable() -> String? {
        let candidates = [
            "/opt/homebrew/bin/python3",
            "/usr/local/bin/python3",
            "/Library/Frameworks/Python.framework/Versions/Current/bin/python3",
            "/usr/bin/python3",
        ]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            return path
        }
        return nil
    }
}
