import SwiftUI

@main
struct UltronApp: App {
    @StateObject private var client = Client()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            Group {
                if client.paired { RootView() } else { PairView() }
            }
            .environmentObject(client)
            .tint(Theme.cyan)
            .preferredColorScheme(.dark)
            .onChange(of: phase) { new in client.active = (new == .active) }
        }
    }
}

enum Theme {
    static let back = Color(red: 0.02, green: 0.03, blue: 0.07)
    static let card = Color.white.opacity(0.06)
    static let cyan = Color(red: 0.13, green: 0.82, blue: 1.0)
    static let violet = Color(red: 0.59, green: 0.47, blue: 1.0)
    static let warn = Color.orange
}

struct Card<Content: View>: View {
    var title: String = ""
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !title.isEmpty {
                Text(title.uppercased()).font(.caption.weight(.bold)).foregroundStyle(.secondary).kerning(1.5)
            }
            content
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(16)
        .background(Theme.card, in: RoundedRectangle(cornerRadius: 18))
    }
}

struct RootView: View {
    @EnvironmentObject var client: Client
    @State private var tab = 0

    var body: some View {
        TabView(selection: $tab) {
            HomeView(tab: $tab).tabItem { Label("Home", systemImage: "circle.hexagongrid") }.tag(0)
            ChatView().tabItem { Label("Chat", systemImage: "bubble.left.and.bubble.right") }.tag(1)
            RemoteView().tabItem { Label("Remote PC", systemImage: "desktopcomputer") }.tag(2)
            HoloLabView().tabItem { Label("HoloLab", systemImage: "cube.transparent") }.tag(3)
            MoreView().tabItem { Label("More", systemImage: "ellipsis.circle") }.tag(4)
        }
        .alert("Ultron", isPresented: Binding(get: { client.message != nil }, set: { if !$0 { client.message = nil } })) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(client.message ?? "")
        }
        .task { await client.watch() }
    }
}
