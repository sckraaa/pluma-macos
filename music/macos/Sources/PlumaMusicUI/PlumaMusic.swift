import AudioPlayerCore
import Cocoa
import InputDataUI
import LoomNative
import SwiftSignalKit
import TGUIKit
import TelegramContext
import TelegramCore

/// The Music section (ADR 0077 of the server repository, sections 10 and 11).
public enum PlumaMusic {
    /// Whether this account has the section: the server's app config says so and this build declares that it reads the
    /// section's constructors.
    public static func isEnabled(context: any AccountContextProtocol) -> Signal<Bool, NoError> {
        return combineLatest(context.engine.data.subscribe(TelegramEngine.EngineData.Item.Configuration.App()), context.engine.plumaMusic.isDeclared)
        |> map { appConfiguration, isDeclared -> Bool in
            return isDeclared && plumaMusicIsOn(appConfiguration: appConfiguration)
        }
        |> distinctUntilChanged
    }

    /// The same as it is known at the start, for the tabs the app opens with. The capability is not known yet then; a
    /// build that does not declare it loses the tab in a moment (`isEnabled`).
    public static func isEnabledAtStart(context: any AccountContextProtocol) -> Bool {
        return plumaMusicIsOn(appConfiguration: context.appConfiguration)
    }

    public static var title: String {
        return localizedString("Pluma.Music.Title")
    }
}

/// What the section asks the app for.
public extension AppAction where Input == APController, Output == Void {
    /// Shows a player in the bar over the chats, in place of what played before.
    static var plumaMusicShowPlayer: Self { .init("plumaMusic.showPlayer") }
}

public extension AppAction where Input == Void, Output == Signal<APController?, NoError> {
    /// The app's player, as it changes.
    static var plumaMusicPlayer: Self { .init("plumaMusic.player") }
}

public extension AppAction where Input == Void, Output == Void {
    static var plumaMusicOpenProfile: Self { .init("plumaMusic.openProfile") }
}

/// The icon of the section's tab: a note, drawn as upstream draws the icon of News.
public func plumaMusicTabIcon(_ color: NSColor) -> CGImage {
    return generateImage(NSMakeSize(48, 32), rotatedContext: { size, ctx in
        ctx.clear(CGRect(origin: CGPoint(), size: size))
        ctx.setFillColor(color.cgColor)

        let note = CGMutablePath()
        // The beam with the two stems.
        note.move(to: CGPoint(x: 19.0, y: 23.0))
        note.addLine(to: CGPoint(x: 19.0, y: 9.4))
        note.addQuadCurve(to: CGPoint(x: 21.0, y: 7.0), control: CGPoint(x: 19.0, y: 7.4))
        note.addLine(to: CGPoint(x: 32.6, y: 4.6))
        note.addQuadCurve(to: CGPoint(x: 34.5, y: 6.2), control: CGPoint(x: 34.5, y: 4.2))
        note.addLine(to: CGPoint(x: 34.5, y: 21.0))
        note.addLine(to: CGPoint(x: 31.9, y: 21.0))
        note.addLine(to: CGPoint(x: 31.9, y: 11.4))
        note.addLine(to: CGPoint(x: 21.6, y: 13.5))
        note.addLine(to: CGPoint(x: 21.6, y: 23.0))
        note.closeSubpath()
        // The heads.
        note.addEllipse(in: NSMakeRect(13.4, 20.2, 8.2, 6.8))
        note.addEllipse(in: NSMakeRect(26.3, 18.0, 8.2, 6.8))
        ctx.addPath(note)
        ctx.fillPath(using: .winding)
    })!
}
