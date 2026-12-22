import Foundation
import Security
import SwiftUI

/// Everything the app says to the PC goes through here. It speaks the same
/// /api/hive protocol as the web app; nothing secret is built into the app.
@MainActor
final class Client: ObservableObject {
    @Published var paired = false
    @Published var online = false
    @Published var status = Status()
    @Published var message: String?
    @Published var server: String = UserDefaults.standard.string(forKey: "server") ?? ""
    var active = true

    private var token = ""
    private var deviceToken = Keychain.read() ?? ""

    init() { paired = !deviceToken.isEmpty && !server.isEmpty }

    struct Failure: LocalizedError {
        let errorDescription: String?
        init(_ text: String) { errorDescription = text }
    }

    static func clean(_ address: String) -> String {
        var a = address.trimmingCharacters(in: .whitespacesAndNewlines)
        if a.isEmpty { return "" }
        if !a.contains("://") { a = "http://" + a }
        guard var parts = URLComponents(string: a), parts.host != nil else { return "" }
        if parts.port == nil { parts.port = 8000 }
        parts.path = ""
        parts.query = nil
        return parts.string ?? ""
    }

    func url(_ path: String, _ query: [String: String] = [:]) throws -> URL {
        guard var parts = URLComponents(string: server + path) else { throw Failure("That PC address isn't valid.") }
        if !query.isEmpty { parts.queryItems = query.map { URLQueryItem(name: $0.key, value: $0.value) } }
        guard let u = parts.url else { throw Failure("That PC address isn't valid.") }
        return u
    }

    private func send(_ path: String, query: [String: String] = [:], body: [String: Any]? = nil) async throws -> (Data, Int) {
        var request = URLRequest(url: try url(path, query))
        request.timeoutInterval = 20
        request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        if let body {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
        }
        let (data, response) = try await URLSession.shared.data(for: request)
        return (data, (response as? HTTPURLResponse)?.statusCode ?? 0)
    }

    /// A signed request; reconnects once if the PC restarted.
    func data(_ path: String, query: [String: String] = [:], body: [String: Any]? = nil, tokenInQuery: Bool = false) async throws -> Data {
        func attempt() async throws -> (Data, Int) {
            var q = query
            if tokenInQuery { q["token"] = token }
            return try await send(path, query: q, body: body)
        }
        var (data, code) = try await attempt()
        if code == 401 {
            try await resume()
            (data, code) = try await attempt()
        }
        if code >= 400 {
            let reply = try? JSONDecoder().decode(Reply.self, from: data)
            throw Failure(reply?.error ?? reply?.result ?? "The PC answered with an error (\(code)).")
        }
        return data
    }

    func get<T: Decodable>(_ path: String, _ type: T.Type, query: [String: String] = [:]) async throws -> T {
        try JSONDecoder().decode(T.self, from: try await data(path, query: query))
    }

    @discardableResult
    func post(_ path: String, _ body: [String: Any] = [:]) async throws -> Reply {
        try JSONDecoder().decode(Reply.self, from: try await data(path, body: body))
    }

    /// For buttons: do it, and show what the PC said.
    func act(_ path: String, _ body: [String: Any] = [:], announce: Bool = true) {
        Task {
            do {
                let reply = try await post(path, body)
                if announce, let text = reply.result ?? reply.error ?? reply.mission { message = text }
            } catch {
                message = error.localizedDescription
            }
        }
    }

    func pair(address: String, key: String) async throws {
        let cleaned = Client.clean(address)
        if cleaned.isEmpty { throw Failure("Type the PC's address, for example 192.168.1.20") }
        server = cleaned
        let (data, _) = try await send("/api/hive/pair", body: ["pin": key.uppercased(), "name": "Ultron for iPhone"])
        let reply = try JSONDecoder().decode(Reply.self, from: data)
        guard reply.ok == true, let access = reply.token, let device = reply.device_token else {
            throw Failure(reply.error ?? "The PC refused to pair.")
        }
        token = access
        deviceToken = device
        Keychain.save(device)
        UserDefaults.standard.set(server, forKey: "server")
        paired = true
    }

    private func resume() async throws {
        let (data, code) = try await send("/api/hive/resume", body: ["device_token": deviceToken])
        if code == 401 {
            forget()
            throw Failure("This phone is no longer paired. Pair it again.")
        }
        guard let access = (try JSONDecoder().decode(Reply.self, from: data)).token else {
            throw Failure("The PC didn't let this phone back in.")
        }
        token = access
    }

    func forget() {
        Keychain.delete()
        deviceToken = ""
        token = ""
        paired = false
        online = false
    }

    /// Keeps the status fresh while the app is on screen.
    func watch() async {
        while !Task.isCancelled && paired {
            if active {
                do {
                    status = try await get("/api/hive/status", Status.self)
                    online = true
                } catch {
                    online = false
                }
            }
            try? await Task.sleep(nanoseconds: 4_000_000_000)
        }
    }
}

enum Keychain {
    private static let base: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.marklviii.ultron",
        kSecAttrAccount as String: "device-token",
    ]

    static func save(_ value: String) {
        delete()
        var item = base
        item[kSecValueData as String] = Data(value.utf8)
        item[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        SecItemAdd(item as CFDictionary, nil)
    }

    static func read() -> String? {
        var query = base
        query[kSecReturnData as String] = true
        var out: AnyObject?
        guard SecItemCopyMatching(query as CFDictionary, &out) == errSecSuccess, let data = out as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    static func delete() { SecItemDelete(base as CFDictionary) }
}
