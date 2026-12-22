import Foundation

struct Reply: Decodable {
    var ok: Bool?
    var error: String?
    var result: String?
    var mission: String?
    var token: String?
    var device_token: String?
    var topic: String?
    var url: String?
}

/// Every field is optional on purpose: the PC may not have all of them.
struct Status: Decodable {
    struct Load: Decodable { var cpu: Double?; var ram: Double? }
    struct Approval: Decodable { var title: String?; var detail: String? }
    var persona: String?
    var now: String?
    var load: Load?
    var approval: Approval?
    var ai_driving: Bool?
    var ai_goal: String?
    var tailscale: String?
}

struct ChatMessage: Decodable, Identifiable {
    var id: Int
    var who: String
    var text: String
}
struct ChatPage: Decodable { var messages: [ChatMessage] }

struct Mission: Decodable, Identifiable {
    var id: String
    var text: String
    var status: String?
    var describe: String?
}
struct MissionList: Decodable { var missions: [Mission] }

struct HoloInfo: Decodable {
    struct State: Decodable {
        var open: Bool?
        var experience: String?
        var hands: Int?
        var problem: String?
    }
    struct Experience: Decodable, Identifiable {
        var name: String
        var category: String
        var id: String { name }
    }
    var status: State
    var experiences: [Experience]
}
