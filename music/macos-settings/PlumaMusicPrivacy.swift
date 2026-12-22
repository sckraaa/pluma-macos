import LoomNative
import TelegramCore

// pluma: "What I'm listening to" among the privacy settings (ADR 0077 of the server repository, section 9): a key of its
// own, apart from "music in the profile". The server gives none to a build that does not declare the section.
extension AccountPrivacySettings {
    /// The setting's place for the screens that take one; without the server's word it is the server's default.
    var plumaListeningSettings: SelectivePrivacySettings {
        get { return plumaListening ?? .enableEveryone(disableFor: [:]) }
        set { plumaListening = newValue }
    }
}

enum PlumaMusicPrivacy {
    static var title: String { return localizedString("Pluma.Music.ListeningPrivacy") }
    static var header: String { return localizedString("Pluma.Music.ListeningPrivacyWho").uppercased() }
    static var info: String { return localizedString("Pluma.Music.ListeningPrivacyText") }
}
