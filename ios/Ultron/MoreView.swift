import SwiftUI

struct MoreView: View {
    var body: some View {
        NavigationStack {
            List {
                NavigationLink { MissionsView() } label: { Label("Missions", systemImage: "checklist") }
                NavigationLink { SettingsView() } label: { Label("Settings", systemImage: "gearshape") }
            }
            .navigationTitle("More")
        }
    }
}

struct MissionsView: View {
    @EnvironmentObject var client: Client
    @State private var missions: [Mission] = []
    @State private var text = ""

    var body: some View {
        List {
            Section("New mission") {
                TextField("What should Ultron do?", text: $text, axis: .vertical)
                Button("Add mission") {
                    client.act("/api/hive/missions", ["text": text, "when": ["type": "now"]])
                    text = ""
                }
                .disabled(text.count < 4)
            }
            Section("Missions") {
                if missions.isEmpty { Text("None yet.").foregroundStyle(.secondary) }
                ForEach(missions.reversed()) { m in
                    VStack(alignment: .leading, spacing: 4) {
                        Text(m.text)
                        Text(m.describe ?? m.status ?? "").font(.footnote).foregroundStyle(.secondary)
                    }
                    .swipeActions {
                        if ["queued", "running", "waiting"].contains(m.status ?? "") {
                            Button("Cancel", role: .destructive) { client.act("/api/hive/missions", ["cancel": m.id]) }
                        }
                    }
                }
            }
        }
        .navigationTitle("Missions")
        .task {
            while !Task.isCancelled {
                if let list = try? await client.get("/api/hive/missions", MissionList.self) { missions = list.missions }
                try? await Task.sleep(nanoseconds: 3_000_000_000)
            }
        }
    }
}

struct SettingsView: View {
    @EnvironmentObject var client: Client
    @AppStorage("speakReplies") private var speakReplies = true
    @State private var notifyURL = ""
    @State private var confirmForget = false

    var body: some View {
        List {
            Section("Your PC") {
                Text(client.server).textSelection(.enabled)
                if let ip = client.status.tailscale, !ip.isEmpty {
                    Text("Away from home: \(ip) (Tailscale)").font(.footnote).foregroundStyle(.secondary)
                }
                Button("Lock the PC") { client.act("/api/hive/lock") }
            }
            Section("Voice") { Toggle("Speak replies", isOn: $speakReplies) }
            Section("Notifications") {
                Button("Set up notifications") {
                    Task {
                        do { notifyURL = (try await client.post("/api/hive/notify")).url ?? "" }
                        catch { client.message = error.localizedDescription }
                    }
                }
                if !notifyURL.isEmpty {
                    Text("Install the free ntfy app and subscribe to:\n\(notifyURL)")
                        .font(.footnote).textSelection(.enabled)
                }
            }
            Section {
                Button("Forget this PC", role: .destructive) { confirmForget = true }
            }
        }
        .navigationTitle("Settings")
        .confirmationDialog("Forget this PC?", isPresented: $confirmForget, titleVisibility: .visible) {
            Button("Forget", role: .destructive) { client.forget() }
        }
    }
}
