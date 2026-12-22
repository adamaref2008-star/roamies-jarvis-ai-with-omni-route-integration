import SwiftUI

struct HomeView: View {
    @EnvironmentObject var client: Client
    @Binding var tab: Int

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 14) {
                    Card {
                        HStack {
                            Circle().fill(client.online ? Color.green : Theme.warn).frame(width: 10, height: 10)
                            Text(client.online ? "Your PC is online" : "Can't reach your PC").font(.headline)
                        }
                        Text(client.status.now ?? "—").foregroundStyle(.secondary)
                        if let load = client.status.load {
                            Text("CPU \(Int(load.cpu ?? 0))% · RAM \(Int(load.ram ?? 0))%")
                                .font(.footnote).foregroundStyle(.secondary)
                        }
                    }
                    if let approval = client.status.approval, let title = approval.title {
                        Card(title: "Needs your approval") {
                            Text(title).font(.headline)
                            Text(approval.detail ?? "").foregroundStyle(.secondary)
                            HStack {
                                Button("Approve") { client.act("/api/hive/approve", ["accept": true, "title": title]) }
                                    .buttonStyle(.borderedProminent)
                                Button("Decline") { client.act("/api/hive/approve", ["accept": false, "title": title]) }
                                    .buttonStyle(.bordered)
                            }
                        }
                    }
                    Button { tab = 1 } label: {
                        VStack(spacing: 8) {
                            Image(systemName: "mic.fill").font(.system(size: 38))
                            Text("Talk to Ultron").font(.headline)
                        }
                        .frame(maxWidth: .infinity).padding(.vertical, 22)
                    }
                    .buttonStyle(.borderedProminent)
                    Button { tab = 3 } label: {
                        Label("HoloLab", systemImage: "cube.transparent").font(.headline).frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent).tint(Theme.violet).controlSize(.large)
                    if client.status.ai_driving == true {
                        Card(title: "Ultron is working") { Text(client.status.ai_goal ?? "") }
                    }
                    Button(role: .destructive) { client.act("/api/hive/stop") } label: {
                        Label("Emergency stop", systemImage: "stop.fill").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered).controlSize(.large)
                }
                .padding(16)
            }
            .background(Theme.back.ignoresSafeArea())
            .navigationTitle(client.status.persona ?? "Ultron")
        }
    }
}
