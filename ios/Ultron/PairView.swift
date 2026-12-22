import AVFoundation
import SwiftUI

struct PairView: View {
    @EnvironmentObject var client: Client
    @State private var address = ""
    @State private var key = ""
    @State private var error = ""
    @State private var busy = false
    @State private var scanning = false

    var body: some View {
        ScrollView {
            VStack(spacing: 18) {
                Image(systemName: "circle.hexagongrid.fill").font(.system(size: 64)).foregroundStyle(Theme.cyan)
                Text("ULTRON").font(.largeTitle.weight(.black)).kerning(6)
                Text("On your PC press Remote Control, then scan the code or type what it shows.")
                    .multilineTextAlignment(.center).foregroundStyle(.secondary)
                Button { scanning = true } label: {
                    Label("Scan the code", systemImage: "qrcode.viewfinder").frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent).controlSize(.large)
                Card(title: "Or type it") {
                    TextField("PC address, e.g. 192.168.1.20", text: $address)
                        .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                        .textFieldStyle(.roundedBorder)
                    TextField("Pairing key", text: $key)
                        .textInputAutocapitalization(.characters).autocorrectionDisabled()
                        .textFieldStyle(.roundedBorder)
                    Button(busy ? "Connecting…" : "Connect") { connect() }
                        .buttonStyle(.bordered).disabled(busy || address.isEmpty || key.isEmpty)
                }
                if !error.isEmpty { Text(error).foregroundStyle(Theme.warn) }
            }
            .padding(24)
        }
        .background(Theme.back.ignoresSafeArea())
        .sheet(isPresented: $scanning) {
            ScannerView { text in
                scanning = false
                read(text)
            }
            .ignoresSafeArea()
        }
    }

    /// The PC's code is an address like http://192.168.1.20:8000/hive?pin=ABCD1234
    private func read(_ text: String) {
        guard let parts = URLComponents(string: text), let host = parts.host,
              let found = parts.queryItems?.first(where: { $0.name == "pin" || $0.name == "key" })?.value else {
            error = "That isn't Ultron's pairing code."
            return
        }
        address = "\(parts.scheme ?? "http")://\(host):\(parts.port ?? 8000)"
        key = found
        connect()
    }

    private func connect() {
        busy = true
        error = ""
        Task {
            do { try await client.pair(address: address, key: key) }
            catch { self.error = error.localizedDescription }
            busy = false
        }
    }
}

struct ScannerView: UIViewControllerRepresentable {
    var found: (String) -> Void
    func makeUIViewController(context: Context) -> Scanner { Scanner(found: found) }
    func updateUIViewController(_ controller: Scanner, context: Context) {}

    final class Scanner: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
        private let found: (String) -> Void
        private let session = AVCaptureSession()
        private var done = false

        init(found: @escaping (String) -> Void) {
            self.found = found
            super.init(nibName: nil, bundle: nil)
        }
        required init?(coder: NSCoder) { fatalError("not used") }

        override func viewDidLoad() {
            super.viewDidLoad()
            view.backgroundColor = .black
            guard let camera = AVCaptureDevice.default(for: .video),
                  let input = try? AVCaptureDeviceInput(device: camera), session.canAddInput(input) else { return }
            session.addInput(input)
            let output = AVCaptureMetadataOutput()
            guard session.canAddOutput(output) else { return }
            session.addOutput(output)
            output.setMetadataObjectsDelegate(self, queue: .main)
            output.metadataObjectTypes = [.qr]
            let preview = AVCaptureVideoPreviewLayer(session: session)
            preview.videoGravity = .resizeAspectFill
            preview.frame = UIScreen.main.bounds
            view.layer.addSublayer(preview)
            DispatchQueue.global(qos: .userInitiated).async { [session] in session.startRunning() }
        }

        override func viewWillDisappear(_ animated: Bool) {
            super.viewWillDisappear(animated)
            session.stopRunning()
        }

        func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject],
                            from connection: AVCaptureConnection) {
            guard !done, let code = objects.first as? AVMetadataMachineReadableCodeObject,
                  let text = code.stringValue else { return }
            done = true
            found(text)
        }
    }
}
