import SwiftUI

struct RemoteView: View {
    @EnvironmentObject var client: Client
    @State private var image: UIImage?
    @State private var typed = ""
    @State private var rightClick = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 12) {
                    screen
                    Toggle("Next tap is a right click", isOn: $rightClick)
                    HStack {
                        TextField("Type on the PC", text: $typed).textFieldStyle(.roundedBorder)
                        Button("Send") {
                            input(["action": "type", "text": typed])
                            typed = ""
                        }
                        .buttonStyle(.borderedProminent).disabled(typed.isEmpty)
                    }
                    row([("Enter", "enter"), ("Esc", "esc"), ("Tab", "tab"), ("Delete", "backspace")])
                    row([("Switch", "alt+tab"), ("Start", "win"), ("Copy", "ctrl+c"), ("Paste", "ctrl+v")])
                    HStack {
                        Button { input(["action": "scroll", "dy": -100]) } label: { Label("Up", systemImage: "arrow.up").frame(maxWidth: .infinity) }
                        Button { input(["action": "scroll", "dy": 100]) } label: { Label("Down", systemImage: "arrow.down").frame(maxWidth: .infinity) }
                    }
                    .buttonStyle(.bordered)
                    Button(role: .destructive) { client.act("/api/hive/stop") } label: {
                        Label("Emergency stop", systemImage: "stop.fill").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent)
                }
                .padding(14)
            }
            .background(Theme.back.ignoresSafeArea())
            .navigationTitle("Remote PC")
            .navigationBarTitleDisplayMode(.inline)
            .task { await stream() }
        }
    }

    @ViewBuilder private var screen: some View {
        if let image {
            Image(uiImage: image)
                .resizable()
                .aspectRatio(contentMode: .fit)
                .overlay {
                    GeometryReader { area in
                        Color.clear.contentShape(Rectangle())
                            .gesture(SpatialTapGesture().onEnded { tap in
                                input(["action": rightClick ? "right" : "tap",
                                       "x": Double(tap.location.x / area.size.width),
                                       "y": Double(tap.location.y / area.size.height)])
                                rightClick = false
                            })
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 10))
        } else {
            RoundedRectangle(cornerRadius: 10).fill(Theme.card).aspectRatio(16 / 9, contentMode: .fit)
                .overlay { ProgressView() }
        }
    }

    private func row(_ keys: [(String, String)]) -> some View {
        HStack {
            ForEach(keys, id: \.1) { label, key in
                Button { input(["action": "key", "key": key]) } label: { Text(label).frame(maxWidth: .infinity) }
            }
        }
        .buttonStyle(.bordered)
    }

    private func input(_ body: [String: Any]) {
        client.act("/api/hive/input", body, announce: false)
    }

    private func stream() async {
        while !Task.isCancelled {
            if client.active,
               let data = try? await client.data("/api/hive/screen", query: ["w": "1100"], tokenInQuery: true),
               let frame = UIImage(data: data) {
                image = frame
            }
            try? await Task.sleep(nanoseconds: 600_000_000)
        }
    }
}
