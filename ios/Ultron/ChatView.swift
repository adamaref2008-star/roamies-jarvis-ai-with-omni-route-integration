import AVFoundation
import Speech
import SwiftUI

struct ChatView: View {
    @EnvironmentObject var client: Client
    @StateObject private var voice = Voice()
    @State private var messages: [ChatMessage] = []
    @State private var draft = ""
    @AppStorage("speakReplies") private var speakReplies = true

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(spacing: 10) {
                            ForEach(messages) { m in bubble(m).id(m.id) }
                        }
                        .padding(14)
                    }
                    .onChange(of: messages.count) { _ in
                        if let last = messages.last { withAnimation { proxy.scrollTo(last.id, anchor: .bottom) } }
                    }
                }
                HStack(spacing: 10) {
                    Button { voice.toggle { heard in draft = heard } } label: {
                        Image(systemName: voice.listening ? "stop.circle.fill" : "mic.circle.fill").font(.system(size: 34))
                    }
                    .tint(voice.listening ? Theme.warn : Theme.cyan)
                    TextField(voice.listening ? "Listening…" : "Message Ultron", text: $draft, axis: .vertical)
                        .textFieldStyle(.roundedBorder).lineLimit(1...4)
                    Button { send() } label: { Image(systemName: "arrow.up.circle.fill").font(.system(size: 34)) }
                        .disabled(draft.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                .padding(12)
            }
            .background(Theme.back.ignoresSafeArea())
            .navigationTitle("Chat")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                Button { speakReplies.toggle() } label: {
                    Image(systemName: speakReplies ? "speaker.wave.2.fill" : "speaker.slash.fill")
                }
            }
            .task { await poll() }
            .onDisappear { voice.stop() }
        }
    }

    private func bubble(_ m: ChatMessage) -> some View {
        let mine = m.who == "me"
        return HStack {
            if mine { Spacer(minLength: 40) }
            Text(m.text)
                .textSelection(.enabled)
                .padding(12)
                .background(mine ? Theme.cyan.opacity(0.25) : Theme.card, in: RoundedRectangle(cornerRadius: 16))
            if !mine { Spacer(minLength: 40) }
        }
    }

    private func send() {
        let text = draft.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty { return }
        voice.stop()
        draft = ""
        client.act("/api/hive/chat", ["text": text], announce: false)
    }

    private func poll() async {
        var first = messages.isEmpty
        while !Task.isCancelled {
            if client.active,
               let page = try? await client.get("/api/hive/chat", ChatPage.self,
                                                query: ["after": String(messages.last?.id ?? 0)]) {
                messages += page.messages.filter { new in !messages.contains { $0.id == new.id } }
                if !first, speakReplies, let reply = page.messages.last(where: { $0.who != "me" }) {
                    voice.say(reply.text)
                }
                first = false
            }
            try? await Task.sleep(nanoseconds: 1_500_000_000)
        }
    }
}

/// Push-to-talk speech recognition and spoken replies.
@MainActor
final class Voice: ObservableObject {
    @Published var listening = false
    private let engine = AVAudioEngine()
    private let speaker = AVSpeechSynthesizer()
    private let recognizer = SFSpeechRecognizer()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?

    func say(_ text: String) {
        speaker.stopSpeaking(at: .immediate)
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .spokenAudio)
        try? AVAudioSession.sharedInstance().setActive(true)
        speaker.speak(AVSpeechUtterance(string: text))
    }

    func toggle(_ heard: @escaping (String) -> Void) {
        if listening { stop(); return }
        speaker.stopSpeaking(at: .immediate)
        SFSpeechRecognizer.requestAuthorization { [weak self] status in
            guard status == .authorized else { return }
            AVAudioSession.sharedInstance().requestRecordPermission { granted in
                guard granted else { return }
                Task { @MainActor in self?.start(heard) }
            }
        }
    }

    private func start(_ heard: @escaping (String) -> Void) {
        guard let recognizer, recognizer.isAvailable else { return }
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.record, mode: .measurement, options: .duckOthers)
        try? session.setActive(true, options: .notifyOthersOnDeactivation)
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        self.request = request
        let input = engine.inputNode
        let format = input.outputFormat(forBus: 0)
        guard format.sampleRate > 0 else { return }
        input.removeTap(onBus: 0)
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in request.append(buffer) }
        engine.prepare()
        do { try engine.start() } catch { return }
        listening = true
        task = recognizer.recognitionTask(with: request) { [weak self] result, error in
            Task { @MainActor in
                if let result { heard(result.bestTranscription.formattedString) }
                if error != nil || result?.isFinal == true { self?.stop() }
            }
        }
    }

    func stop() {
        guard listening else { return }
        listening = false
        engine.stop()
        engine.inputNode.removeTap(onBus: 0)
        request?.endAudio()
        task?.cancel()
        task = nil
        request = nil
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}
