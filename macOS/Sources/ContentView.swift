import AppKit
import SwiftUI

struct ContentView: View {
    @ObservedObject var session: PTYSession
    @Binding var selectedSystem: EmulatorSystem
    @Binding var selectedTheme: TerminalTheme
    @Binding var selectedBaud: BaudRate
    @Binding var settings: CRTSettings
    @Binding var tabAutocomplete: Bool

    @State private var showCRTInspector = false
    @State private var bellLEDActive = false
    @State private var focusToken = 0

    var body: some View {
        VStack(spacing: 12) {
            topNameplateHeader

            // Recessed monitor / Teletype bezel well
            ZStack {
                RoundedRectangle(cornerRadius: selectedTheme.isPaperMode ? 16 : 28, style: .continuous)
                    .fill(selectedTheme.innerBezelColor)
                    .shadow(color: .black.opacity(0.6), radius: 10, x: 0, y: 4)

                TerminalDisplayView(
                    buffer: session.buffer,
                    theme: selectedTheme,
                    settings: settings,
                    onText: { text in
                        session.sendString(text, withKeyClick: true)
                    },
                    onBreak: {
                        session.sendBreak()
                    },
                    onEOF: {
                        session.sendEOF()
                    },
                    onPaste: { pasted in
                        session.pasteText(pasted)
                    },
                    onCopy: {
                        copyTranscript()
                    },
                    onClear: {
                        session.buffer.clear()
                    },
                    focusToken: focusToken
                )
                .padding(selectedTheme.isPaperMode ? 10 : 14)
            }

            bottomHardwareDeck
        }
        .padding(16)
        .background(
            LinearGradient(
                colors: [
                    selectedTheme.outerChassisColor.opacity(1.0),
                    selectedTheme.outerChassisColor.opacity(0.86),
                ],
                startPoint: .top,
                endPoint: .bottom
            )
        )
        .onAppear {
            if !session.isRunning {
                session.start(
                    system: selectedSystem,
                    theme: selectedTheme,
                    baud: selectedBaud,
                    settings: settings,
                    tabAutocomplete: tabAutocomplete
                )
                focusToken += 1
            }
        }
        .onChange(of: selectedSystem) { _, newSys in
            session.start(
                system: newSys,
                theme: selectedTheme,
                baud: selectedBaud,
                settings: settings,
                tabAutocomplete: tabAutocomplete
            )
            focusToken += 1
        }
        .onChange(of: selectedTheme) { _, newTheme in
            session.theme = newTheme
            session.updateTerminalSize(columns: newTheme.columns)
            focusToken += 1
        }
        .onChange(of: selectedBaud) { _, newBaud in
            session.baudRate = newBaud
            focusToken += 1
        }
        .onChange(of: settings.soundEnabled) { _, _ in
            session.settings = settings
        }
        .onChange(of: settings.autoDemoLogin) { _, _ in
            session.settings = settings
        }
        .onChange(of: tabAutocomplete) { _, enabled in
            session.setAutocompleteEnabled(enabled)
        }
        .onChange(of: session.buffer.bellPulse) { _, _ in
            bellLEDActive = true
            Task { @MainActor in
                try? await Task.sleep(nanoseconds: 380_000_000)
                bellLEDActive = false
            }
        }
    }

    // MARK: - Top Hardware Nameplate & LEDs

    private var topNameplateHeader: some View {
        HStack(spacing: 14) {
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 8) {
                    Text("KIEWIT COMPUTATION CENTER — DARTMOUTH COLLEGE")
                        .font(.system(size: 11, weight: .bold, design: .monospaced))
                        .tracking(1.1)
                        .foregroundStyle(Color.white.opacity(0.90))

                    Text(selectedTheme.shortHardwareTag)
                        .font(.system(size: 9.5, weight: .semibold, design: .monospaced))
                        .padding(.horizontal, 7)
                        .padding(.vertical, 2)
                        .background(Color.black.opacity(0.38))
                        .foregroundStyle(selectedTheme.ledAccentColor.opacity(0.92))
                        .clipShape(RoundedRectangle(cornerRadius: 4, style: .continuous))
                }

                Text("\(selectedSystem.badgeText)  •  \(session.statusMessage)")
                    .font(.system(size: 10, weight: .medium, design: .monospaced))
                    .foregroundStyle(Color.white.opacity(0.62))
            }

            Spacer()

            HStack(spacing: 10) {
                HardwareLED(label: "PWR", active: true, color: Color(red: 0.95, green: 0.25, blue: 0.20))
                HardwareLED(label: "ONL", active: session.isRunning, color: selectedTheme.ledAccentColor)
                HardwareLED(label: "TX", active: session.txActive, color: Color.yellow)
                HardwareLED(label: "RX", active: session.rxActive, color: Color(red: 0.30, green: 0.95, blue: 0.45))
                HardwareLED(label: "BEL", active: bellLEDActive, color: Color.orange)
            }
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(Color.black.opacity(0.35))
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 8, style: .continuous)
                    .strokeBorder(Color.white.opacity(0.08), lineWidth: 1)
            )
        }
        .padding(.horizontal, 4)
    }

    // MARK: - Bottom Hardware Control Deck

    private var bottomHardwareDeck: some View {
        HStack(alignment: .bottom, spacing: 14) {
            deckGroup(title: "SYSTEM") {
                Picker("SYSTEM", selection: $selectedSystem) {
                    ForEach(EmulatorSystem.allCases) { sys in
                        Text(sys.displayName).tag(sys)
                    }
                }
                .labelsHidden()
                .pickerStyle(.segmented)
                .fixedSize()
                .help(selectedSystem.subtitle)
            }

            deckGroup(title: "TERMINAL") {
                Picker("TERMINAL", selection: $selectedTheme) {
                    ForEach(TerminalTheme.allCases) { theme in
                        Text(theme.displayName).tag(theme)
                    }
                }
                .labelsHidden()
                .pickerStyle(.menu)
                .frame(width: 142)
            }

            deckGroup(title: "BAUD") {
                Picker("BAUD", selection: $selectedBaud) {
                    ForEach(BaudRate.allCases) { baud in
                        Text(baud.shortLabel).tag(baud)
                    }
                }
                .labelsHidden()
                .pickerStyle(.segmented)
                .fixedSize()
                .help(selectedBaud.descriptionLabel)
            }

            Spacer(minLength: 12)

            deckGroup(title: "CONTROLS") {
                HStack(spacing: 8) {
                    // Showcase Scripts
                    Menu {
                        ForEach(selectedSystem.scriptCategories) { category in
                            Menu {
                                ForEach(category.scripts) { script in
                                    Button {
                                        session.runScript(script)
                                        focusToken += 1
                                    } label: {
                                        Text(
                                            script.isInteractive
                                                ? "\(script.title) [Interactive] — \(script.subtitle)"
                                                : "\(script.title) — \(script.subtitle)"
                                        )
                                    }
                                }
                            } label: {
                                Label(category.title, systemImage: category.systemImage)
                            }
                        }
                    } label: {
                        Label("Scripts", systemImage: "scroll")
                    }
                    .menuStyle(.borderlessButton)
                    .fixedSize()
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(Color.black.opacity(0.32))
                    .foregroundStyle(Color.white.opacity(0.92))
                    .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))
                    .help("Run curated showcase scripts & interactive demos")

                    // Sound Toggle
                    Button {
                        settings.soundEnabled.toggle()
                        focusToken += 1
                    } label: {
                        Image(systemName: settings.soundEnabled ? "speaker.wave.2.fill" : "speaker.slash.fill")
                            .frame(width: 20, height: 14)
                    }
                    .buttonStyle(.bordered)
                    .tint(settings.soundEnabled ? selectedTheme.ledAccentColor : .gray)
                    .help("Toggle Teletype & Terminal Sound")

                    // CRT / Display Inspector
                    Button {
                        showCRTInspector.toggle()
                    } label: {
                        Label("CRT", systemImage: "slider.horizontal.3")
                    }
                    .buttonStyle(.bordered)
                    .fixedSize()
                    .popover(isPresented: $showCRTInspector, arrowEdge: .top) {
                        crtSettingsPopover
                    }

                    // BREAK (Ctrl-C)
                    Button {
                        session.sendBreak()
                        focusToken += 1
                    } label: {
                        Text("BREAK")
                            .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                    }
                    .buttonStyle(.borderedProminent)
                    .fixedSize()
                    .tint(Color(red: 0.78, green: 0.22, blue: 0.18))
                    .help("Send BREAK / STOP (Ctrl-C)")

                    // RESET Session
                    Button {
                        session.start(
                            system: selectedSystem,
                            theme: selectedTheme,
                            baud: selectedBaud,
                            settings: settings,
                            tabAutocomplete: tabAutocomplete
                        )
                        focusToken += 1
                    } label: {
                        Label("Reset", systemImage: "arrow.counterclockwise")
                    }
                    .buttonStyle(.bordered)
                    .fixedSize()
                    .help("Restart current emulator session")
                }
            }
        }
        .controlSize(.small)
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .background(Color.black.opacity(0.28))
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 10, style: .continuous)
                .strokeBorder(Color.white.opacity(0.08), lineWidth: 1)
        )
    }

    private func deckGroup<Content: View>(title: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title)
                .font(.system(size: 8.5, weight: .bold, design: .monospaced))
                .tracking(1.1)
                .foregroundStyle(Color.white.opacity(0.55))
            content()
        }
    }

    // MARK: - CRT & Preferences Popover

    private var crtSettingsPopover: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("CRT & TELETYPE CALIBRATION")
                .font(.system(size: 11, weight: .bold, design: .monospaced))

            sliderRow(title: "Scanlines", value: $settings.scanlineIntensity, range: 0.0...1.0)
            sliderRow(title: "Glass Curvature", value: $settings.curvature, range: 0.0...0.35)
            sliderRow(title: "Phosphor Bloom", value: $settings.bloomIntensity, range: 0.0...0.85)
            sliderRow(title: "Edge Vignette", value: $settings.vignetteIntensity, range: 0.0...1.0)
            sliderRow(title: "60 Hz Flicker", value: $settings.flickerIntensity, range: 0.0...0.40)

            HStack {
                Text("Type Size")
                    .font(.caption)
                    .frame(width: 95, alignment: .leading)
                Slider(value: $settings.fontSize, in: 11...22, step: 0.5)
                Text("\(Int(settings.fontSize))pt")
                    .font(.system(size: 11, design: .monospaced))
                    .frame(width: 34, alignment: .trailing)
            }

            Divider()

            Toggle("Auto-Login DTSS Demo (123456/STU)", isOn: $settings.autoDemoLogin)
                .font(.caption)

            Toggle("Tab Autocomplete", isOn: $tabAutocomplete)
                .font(.caption)

            HStack {
                Button("Copy Transcript") {
                    copyTranscript()
                }
                Button("Clear Screen") {
                    session.buffer.clear()
                }
                Spacer()
                Button("Defaults") {
                    settings = CRTSettings()
                }
            }
            .controlSize(.small)
        }
        .padding(16)
        .frame(width: 310)
    }

    private func sliderRow(title: String, value: Binding<Double>, range: ClosedRange<Double>) -> some View {
        HStack {
            Text(title)
                .font(.caption)
                .frame(width: 95, alignment: .leading)
            Slider(value: value, in: range)
        }
    }

    private func copyTranscript() {
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.setString(session.buffer.allText(), forType: .string)
    }
}

private struct HardwareLED: View {
    let label: String
    let active: Bool
    let color: Color

    var body: some View {
        VStack(spacing: 3) {
            ZStack {
                Circle()
                    .fill(Color.black.opacity(0.65))
                    .frame(width: 12, height: 12)

                Circle()
                    .fill(
                        active
                            ? AnyShapeStyle(
                                RadialGradient(
                                    colors: [Color.white.opacity(0.85), color],
                                    center: .center,
                                    startRadius: 0.5,
                                    endRadius: 5.5
                                )
                            )
                            : AnyShapeStyle(color.opacity(0.12))
                    )
                    .frame(width: 10, height: 10)
                    .shadow(color: active ? color.opacity(0.95) : .clear, radius: 5)
                    .shadow(color: active ? color.opacity(0.75) : .clear, radius: 2)
            }
            .animation(.easeOut(duration: 0.07), value: active)

            Text(label)
                .font(.system(size: 8.5, weight: .bold, design: .monospaced))
                .foregroundStyle(Color.white.opacity(active ? 0.95 : 0.40))
        }
    }
}
