import AVFoundation
import Foundation

/// Synthesizes authentic Model 33 ASR Teletype mechanical sounds (typebox impact,
/// carriage return ratchet, brass margin bell) and CRT terminal clicks/beeps using AVAudioEngine.
final class RetroAudioEngine {
    private let sampleRate: Double = 44_100
    private let format: AVAudioFormat
    private let engine = AVAudioEngine()
    private var players: [AVAudioPlayerNode] = []
    private var playerCursor = 0
    private var isStarted = false

    private var ttyStrikeBuffers: [AVAudioPCMBuffer] = []
    private var ttyCarriageBuffer: AVAudioPCMBuffer?
    private var ttyBellBuffer: AVAudioPCMBuffer?
    private var crtClickBuffer: AVAudioPCMBuffer?
    private var crtBeepBuffer: AVAudioPCMBuffer?

    init() {
        self.format = AVAudioFormat(standardFormatWithSampleRate: sampleRate, channels: 1)!
        setupGraph()
        synthesizeAllBuffers()
    }

    deinit {
        engine.stop()
    }

    private func setupGraph() {
        for _ in 0..<4 {
            let node = AVAudioPlayerNode()
            engine.attach(node)
            engine.connect(node, to: engine.mainMixerNode, format: format)
            players.append(node)
        }
        engine.mainMixerNode.outputVolume = 0.72
    }

    private func startIfNeeded() {
        guard !isStarted else { return }
        do {
            try engine.start()
            isStarted = true
        } catch {
            // Gracefully stay silent if audio device is unavailable
            isStarted = false
        }
    }

    private func synthesizeAllBuffers() {
        // Three subtle pitch-shifted variants of a Model 33 typecylinder hammer strike
        ttyStrikeBuffers = [
            makeTTYStrikeBuffer(baseHz: 1180, duration: 0.024, amp: 0.22),
            makeTTYStrikeBuffer(baseHz: 1320, duration: 0.022, amp: 0.20),
            makeTTYStrikeBuffer(baseHz: 1060, duration: 0.026, amp: 0.24),
        ].compactMap { $0 }

        ttyCarriageBuffer = makeTTYCarriageReturnBuffer()
        ttyBellBuffer = makeTTYBellBuffer()
        crtClickBuffer = makeCRTClickBuffer()
        crtBeepBuffer = makeCRTBeepBuffer()
    }

    private func makeBuffer(duration: Double, fill: (Int, Double) -> Float) -> AVAudioPCMBuffer? {
        let count = max(1, Int(sampleRate * duration))
        guard let buf = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(count)),
              let ch = buf.floatChannelData?[0] else {
            return nil
        }
        buf.frameLength = AVAudioFrameCount(count)
        for i in 0..<count {
            let t = Double(i) / sampleRate
            ch[i] = fill(i, t)
        }
        return buf
    }

    private func makeTTYStrikeBuffer(baseHz: Double, duration: Double, amp: Double) -> AVAudioPCMBuffer? {
        var state: UInt32 = UInt32(baseHz * 17)
        return makeBuffer(duration: duration) { _, t in
            state = state &* 1664525 &+ 1013904223
            let noise = Double(Int32(bitPattern: state)) / Double(Int32.max)
            let thud = sin(2.0 * .pi * 210.0 * t) * exp(-t * 220.0)
            let ping = sin(2.0 * .pi * baseHz * t) * exp(-t * 280.0)
            let crack = noise * exp(-t * 520.0)
            return Float((0.45 * thud + 0.35 * ping + 0.55 * crack) * amp)
        }
    }

    private func makeTTYCarriageReturnBuffer() -> AVAudioPCMBuffer? {
        var state: UInt32 = 0x51A7BEEF
        return makeBuffer(duration: 0.135) { _, t in
            state = state &* 1664525 &+ 1013904223
            let noise = Double(Int32(bitPattern: state)) / Double(Int32.max)
            // Initial mechanical slide + ratchet + spring stop thud at 95ms
            let slide = noise * 0.12 * exp(-t * 22.0) * (0.6 + 0.4 * sin(2.0 * .pi * 78.0 * t))
            let dt = max(0.0, t - 0.088)
            let stopEnv = t >= 0.088 ? exp(-dt * 110.0) : 0.0
            let stopThump = sin(2.0 * .pi * 155.0 * dt) * stopEnv * 0.28
            let springPing = sin(2.0 * .pi * 640.0 * dt) * stopEnv * 0.09
            return Float(slide + stopThump + springPing)
        }
    }

    private func makeTTYBellBuffer() -> AVAudioPCMBuffer? {
        return makeBuffer(duration: 0.46) { _, t in
            let env = exp(-t * 8.5)
            let strike = t < 0.004 ? sin(2.0 * .pi * 4200.0 * t) * 0.2 : 0.0
            let p1 = sin(2.0 * .pi * 2180.0 * t) * 0.55
            let p2 = sin(2.0 * .pi * 4390.0 * t) * 0.28
            let p3 = sin(2.0 * .pi * 6720.0 * t) * 0.12
            return Float(((p1 + p2 + p3) * env * 0.24) + strike)
        }
    }

    private func makeCRTClickBuffer() -> AVAudioPCMBuffer? {
        var state: UInt32 = 0x12345678
        return makeBuffer(duration: 0.011) { _, t in
            state = state &* 1664525 &+ 1013904223
            let noise = Double(Int32(bitPattern: state)) / Double(Int32.max)
            let tone = sin(2.0 * .pi * 1850.0 * t)
            return Float((0.5 * tone + 0.5 * noise) * exp(-t * 480.0) * 0.14)
        }
    }

    private func makeCRTBeepBuffer() -> AVAudioPCMBuffer? {
        return makeBuffer(duration: 0.11) { _, t in
            let fadeIn = min(1.0, t / 0.005)
            let fadeOut = min(1.0, max(0.0, (0.11 - t) / 0.02))
            let tone = sin(2.0 * .pi * 880.0 * t) + 0.18 * sin(2.0 * .pi * 2640.0 * t)
            return Float(tone * fadeIn * fadeOut * 0.14)
        }
    }

    private func trigger(_ buffer: AVAudioPCMBuffer?) {
        guard let buffer = buffer, !players.isEmpty else { return }
        startIfNeeded()
        guard isStarted else { return }
        let node = players[playerCursor % players.count]
        playerCursor += 1
        if !node.isPlaying {
            node.play()
        }
        node.scheduleBuffer(buffer, at: nil, options: .interrupts, completionHandler: nil)
    }

    func playPrintChar(isTeletype: Bool) {
        if isTeletype {
            guard !ttyStrikeBuffers.isEmpty else { return }
            let buf = ttyStrikeBuffers[playerCursor % ttyStrikeBuffers.count]
            trigger(buf)
        } else {
            trigger(crtClickBuffer)
        }
    }

    func playCarriageReturn(isTeletype: Bool) {
        if isTeletype {
            trigger(ttyCarriageBuffer)
        }
    }

    func playBell(isTeletype: Bool) {
        trigger(isTeletype ? ttyBellBuffer : crtBeepBuffer)
    }

    func playKeyClick(isTeletype: Bool) {
        trigger(isTeletype ? ttyStrikeBuffers.first : crtClickBuffer)
    }
}
