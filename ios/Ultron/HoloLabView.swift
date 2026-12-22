import SwiftUI

struct HoloLabView: View {
    @EnvironmentObject var client: Client
    @State private var info: HoloInfo?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 14) {
                    Card(title: "HoloLab on your PC") {
                        Text(state).foregroundStyle(.secondary)
                        HStack {
                            Button { control("open") } label: { Label("Open", systemImage: "play.fill").frame(maxWidth: .infinity) }
                                .buttonStyle(.borderedProminent)
                            Button { control("close") } label: { Label("Close", systemImage: "stop.fill").frame(maxWidth: .infinity) }
                                .buttonStyle(.bordered)
                        }
                        HStack {
                            Menu("Glow") {
                                Button("On") { control("glow", "on") }
                                Button("Off") { control("glow", "off") }
                            }
                            .buttonStyle(.bordered)
                            Menu("Hand gestures") {
                                Button("On") { control("gestures", "on") }
                                Button("Off") { control("gestures", "off") }
                            }
                            .buttonStyle(.bordered)
                        }
                        Text("Stand in front of the PC's camera to use your hands.")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                    ForEach(categories, id: \.self) { category in
                        Card(title: category) {
                            LazyVGrid(columns: [GridItem(.adaptive(minimum: 140))], spacing: 8) {
                                ForEach(info?.experiences.filter { $0.category == category } ?? []) { x in
                                    Button { control("open", x.name) } label: {
                                        Text(x.name).lineLimit(1).frame(maxWidth: .infinity)
                                    }
                                    .buttonStyle(.bordered)
                                }
                            }
                        }
                    }
                }
                .padding(14)
            }
            .background(Theme.back.ignoresSafeArea())
            .navigationTitle("HoloLab")
            .task { await poll() }
        }
    }

    private var state: String {
        guard let s = info?.status else { return "Checking…" }
        if s.open != true { return "Closed." }
        let problem = (s.problem ?? "").isEmpty ? "" : " · \(s.problem ?? "")"
        return "Open: \(s.experience ?? "") · hands seen: \(s.hands ?? 0)\(problem)"
    }

    private var categories: [String] {
        var seen: [String] = []
        for x in info?.experiences ?? [] where !seen.contains(x.category) { seen.append(x.category) }
        return seen
    }

    private func control(_ action: String, _ value: String = "") {
        client.act("/api/hive/holo", ["action": action, "value": value])
    }

    private func poll() async {
        while !Task.isCancelled {
            if client.active, let fresh = try? await client.get("/api/hive/holo", HoloInfo.self) { info = fresh }
            try? await Task.sleep(nanoseconds: 2_500_000_000)
        }
    }
}
