"""Pluma's edits of the app: calls (task 122 of the server repository,
docs/tasks/122-macos-port/macos-visual.md sections 9-14 and the corrections of
macos-visual-check.md).

- The call screens in the sage palette, variant A (owner, 2026-11-12): the
  1:1 call's background, the group call screens, the call bar and a chat's
  call panel. The buttons that end, decline or leave a call keep Telegram's
  red (owner, 2026-11-13).
- Call quality from the server: the app already hands phoneCall's
  custom_parameters to tgcalls (PCallSession.swift 973-984,
  OngoingCallContext.swift 397/470, tgcalls macos/Sources/
  OngoingCallThreadLocalContext.mm 1009-1030); the engine side is the core
  patch. No edit here.
- Every group call end to end (task 094, ADR 0060 of the server), the app's
  half on macOS: a key for every call, joined as oneself, no frame in clear,
  the custom engine, the state report through the macOS bridges of tgcalls
  (the core patch edits the iOS bridges, which macOS does not compile), a
  rejoin with a new key on a failure, the key's emoji in every call.
- No RTMP stream and no recording started from the app (ADR 0060 section 4).
- Screen sharing needs no edit of its own: it is the second engine of the
  call, encrypted and on the custom engine by the edits above.
"""
import re
import textwrap

from plumatree import PatchError


def _src(indent, text):
    """A block of source, dedented and indented by `indent`."""
    text = textwrap.dedent(text).strip("\n") + "\n"
    return "".join(indent + line if line.strip() else line for line in text.splitlines(True))


# --- Files --------------------------------------------------------------------
CALL_BACKGROUND = "packages/CallVideoLayer/Sources/CallBackgroundLayer.swift"
PEER_BACKDROP = "packages/PrivateCallScreen/Sources/PeerCallBackdrop.swift"
PEER_LOOM = "packages/PrivateCallScreen/Sources/Loom/call.peer.loom"
GROUP_APPEARANCE = "packages/TelegramCallsCore/Sources/TelegramCallsCore/GroupCallAppearance.swift"
_GROUP_UI = "packages/GroupCallScreenUI/Sources/GroupCallScreenUI/"
GROUP_LIBRARY = _GROUP_UI + "GroupCallLoomLibrary.swift"
GROUP_INVITATION = _GROUP_UI + "GroupCallInvitation.swift"
GROUP_LOOM = _GROUP_UI + "Loom/calls.groupcall.loom"
GROUP_LAUNCH = _GROUP_UI + "GroupCallLaunch.swift"
GROUP_SETTINGS = _GROUP_UI + "GroupCallSettingsLoomLibrary.swift"
GROUP_SCREENS = _GROUP_UI + "GroupCallScreenLoomScreens.swift"
CALL_HEADER = "packages/CallsUI/Sources/CallsUI/CallNavigationHeaderView.swift"
DISPLAY_AS = "packages/CallsUI/Sources/CallsUI/GroupCallDisplayAsController.swift"
DISPLAY_AS_LIBRARY = "packages/CallsUI/Sources/CallsUI/GroupCallDisplayAsLoomLibrary.swift"
SCREEN_CAPTURE_HOOKS = "packages/CallsUI/Sources/CallsUI/ScreenCaptureUIHooks.swift"
CHAT_PANELS = "packages/ChatUI/Sources/ChatUI/Loom/chat.header.part.panels.loom"
_CALLS_CORE = "packages/TelegramCallsCore/Sources/TelegramCallsCore/"
GROUP_CALL = _CALLS_CORE + "PresentationGroupCall.swift"
ENGINE_SELECTION = _CALLS_CORE + "GroupCallEngineSelection.swift"
CALL_CONTEXT = _CALLS_CORE + "OngoingCallContext.swift"
REJOIN_SCHEDULE = _CALLS_CORE + "PlumaE2ERejoinSchedule.swift"
_CALLS_CORE_TESTS = "packages/TelegramCallsCore/Tests/TelegramCallsCoreTests/"
ENGINE_SELECTION_TESTS = _CALLS_CORE_TESTS + "GroupCallEngineSelectionTests.swift"
REJOIN_SCHEDULE_TESTS = _CALLS_CORE_TESTS + "PlumaE2ERejoinScheduleTests.swift"
STRINGS = "Telegram-Mac/en.lproj/Localizable.strings"
# The macOS bridges of tgcalls. TelegramVoip's Package.swift compiles
# Sources/macOS/GroupCallContext.swift and excludes the iOS GroupCallContext.swift;
# the app takes TgVoipWebrtc from submodules/tgcalls (TelegramCallsCore
# Package.swift 38), whose ObjC wrapper is macos/{PublicHeaders,Sources}. The
# core patch of pluma-ios edits only the iOS twins, so these are the app's
# (decision D9 of the spec: the edits stay in this repository).
MAC_GROUP_CALL_CONTEXT = "submodules/telegram-ios/submodules/TelegramVoip/Sources/macOS/GroupCallContext.swift"
MAC_CALL_CONTEXT_HEADER = "submodules/tgcalls/macos/PublicHeaders/TgVoipWebrtc/OngoingCallThreadLocalContext.h"
MAC_CALL_CONTEXT = "submodules/tgcalls/macos/Sources/OngoingCallThreadLocalContext.mm"
# What the edits here need of the core patch (pluma-ios ci/patch.py --core).
CORE_E2E_CONTEXT = "submodules/telegram-ios/submodules/TelegramCore/Sources/State/ConferenceCallE2EContext.swift"
CORE_GROUP_CALLS = "submodules/telegram-ios/submodules/TelegramCore/Sources/TelegramEngine/Calls/GroupCalls.swift"
CORE_ENGINE_CALLS = "submodules/telegram-ios/submodules/TelegramCore/Sources/TelegramEngine/Calls/TelegramEngineCalls.swift"
CORE_TD_BINDING_HEADER = "submodules/telegram-ios/third-party/td/TdBinding/Public/TdBinding/TdBinding.h"
CORE_GROUP_INSTANCE = "submodules/tgcalls/tgcalls/group/GroupInstanceImpl.h"
CORE_NEEDS = (
    (CORE_E2E_CONTEXT, "    func plumaTakeStatus() -> [String: Any]\n"),
    (CORE_E2E_CONTEXT, "    func plumaHeight() -> Int\n"),
    (CORE_E2E_CONTEXT, "    func plumaDecryptionStalled(window: Double) -> Bool\n"),
    (CORE_E2E_CONTEXT, "    public var plumaStatusReportRequests: Signal<Void, NoError> {\n"),
    (CORE_E2E_CONTEXT, "    public func plumaTakeStatusReport() -> String? {\n"),
    (CORE_E2E_CONTEXT, "    public func reset(keyPair: TelegramKeyPair) {\n"),
    (CORE_GROUP_CALLS, "    public var isFailedEvent: Signal<Bool, NoError> {\n"),
    (CORE_TD_BINDING_HEADER, "- (NSDictionary<NSString *, id> *)plumaTakeStatus;\n"),
    (CORE_GROUP_INSTANCE, "    virtual void sendE2EStatus(std::function<std::string()> const &) {}\n"),
)


# --- Call colours (spec section 9, H1-H20) ----------------------------------------
#
# The 1:1 call's background takes Pluma's sets point for point, in upstream's
# order of states: connecting, connected, weak signal (iOS ci/patch.py
# CALL_COLORS). macOS has a fourth state, a 1:1 call that became a conference
# (stateIndex 3, packages/PrivateCallScreen/Sources/State.swift 324-327),
# drawn in Telegram's tinted-night slate; it takes the night palette's graphite
# to its outgoing sage (decision D7 of the spec). The sets are drawn by Metal
# (CallBackgroundLayer.swift 112-137), by the fallback without Metal and for
# the blob (PeerCallBackdrop.swift 8-33), and as the default state of the Loom
# screen (call.peer.loom 42-44). The tests of PrivateCallScreen compare with
# colorSets_fallback itself (PeerCallLoomBackgroundTests.swift 39-41,
# PeerCallStateTests.swift 266-267), so they follow.
CALL_SETS_TELEGRAM = (("568FD6", "626ED5", "A667D5", "7664DA"),
                      ("ACBD65", "459F8D", "53A4D1", "3E917A"),
                      ("C0508D", "F09536", "CE5081", "FC7C4C"),
                      ("18222C", "1D2935", "22303E", "263646"))
CALL_SETS_PLUMA = (("3A4A3C", "4F6E52", "2C3A2D", "5B7A5E"),
                   ("5B7A5E", "6F8F72", "4F6E52", "7FA082"),
                   ("8A5A44", "A86B4C", "7A4E3B", "B97A55"),
                   ("131513", "1B1E1B", "232623", "2C3A2D"))


def _metal_sets(sets):
    return ("        self.colorSets = [\n"
            + ",\n".join("            ColorSet(colors: [\n"
                         + ",\n".join(f"                hexToFloat(0x{c})" for c in colors)
                         + "\n            ])" for colors in sets)
            + "\n        ]\n")


def _fallback_sets(sets):
    return ("let colorSets_fallback = [\n"
            + ",\n".join("    [\n" + ",\n".join(f"        NSColor(0x{c})" for c in colors) + "\n    ]" for colors in sets)
            + "\n]\n")


_SETS_WHY = ("the call's background in Pluma's palette, variant A (owner, 2026-11-12); "
             "the fourth set, a call turned conference, in its graphite")
BACKGROUND_EDITS = (
    (CALL_BACKGROUND, _metal_sets(CALL_SETS_TELEGRAM),
     f"        // pluma: {_SETS_WHY}.\n" + _metal_sets(CALL_SETS_PLUMA), 1),
    (PEER_BACKDROP, _fallback_sets(CALL_SETS_TELEGRAM),
     f"// pluma: {_SETS_WHY}.\n" + _fallback_sets(CALL_SETS_PLUMA), 1),
    # The default state of the screen until the app sends its own. Loom has no
    # comments (none in any .loom file), so the reason is here.
    (PEER_LOOM,
     '    "backgroundColors": ["#568fd6", "#626ed5", "#a667d5", "#7664da"],\n    "avatar": "",\n    "blobColor": "#568fd6",\n',
     '    "backgroundColors": ["#3a4a3c", "#4f6e52", "#2c3a2d", "#5b7a5e"],\n    "avatar": "",\n    "blobColor": "#3a4a3c",\n', 1),
)

# The group call screens take the dark palette (GroupCallTheme,
# GroupCallAppearance.swift 49-80: darkAppearance(), which the palette area
# makes sage). What is left are literals and two theme colours of a meaning of
# their own: speaking (green) and cannot speak / recording (red), as on iOS
# (blues and purples to the connecting set and dark sage, greens to the
# connected set, reds and pinks to the weak set). The leave button keeps the
# red (GroupCallTheme.declineColor, GroupCallLoomLibrary.swift 116).
CALL_COLOR_EDITS = (
    (GROUP_APPEARANCE,
     "    public static let purple = NSColor(rgb: 0x3252ef)\n    public static let pink = NSColor(rgb: 0xef436c)\n",
     "    // pluma: the call screens' palette (owner, 2026-11-12): \"can speak\" blue to dark sage, pink to terracotta.\n"
     "    public static let purple = NSColor(rgb: 0x4f6e52)\n    public static let pink = NSColor(rgb: 0xa86b4c)\n", 1),
    (GROUP_APPEARANCE,
     "    public static var greenStatusColor: NSColor {\n        return TelegramThemeHooks.shared.darkAppearance().colors.greenUI\n",
     "    public static var greenStatusColor: NSColor {\n"
     "        return NSColor(rgb: 0x7fa082) // pluma: the call screens' speaking colour (owner, 2026-11-12)\n", 1),
    (GROUP_APPEARANCE,
     "    public static var speakLockedColor: NSColor {\n        TelegramThemeHooks.shared.darkAppearance().colors.redUI\n",
     "    public static var speakLockedColor: NSColor {\n"
     "        NSColor(rgb: 0xa86b4c) // pluma: \"cannot speak\" and recording in terracotta (owner, 2026-11-12)\n", 1),
    # Warnings and destructive actions keep the theme's red, not the
    # terracotta of "cannot speak": the scam and fake labels
    # (GroupCallLoomLibrary.swift 179-180) and the invite list's red (28).
    (GROUP_LIBRARY,
     "generateFakeIconReversed(GroupCallTheme.speakLockedColor,",
     "generateFakeIconReversed(TelegramThemeHooks.shared.darkAppearance().colors.redUI,", 1),
    (GROUP_LIBRARY,
     "generateScamIconReversed(GroupCallTheme.speakLockedColor,",
     "generateScamIconReversed(TelegramThemeHooks.shared.darkAppearance().colors.redUI,", 1),
    (GROUP_INVITATION,
     "              redColor: GroupCallTheme.speakLockedColor,\n",
     "              redColor: TelegramThemeHooks.shared.darkAppearance().colors.redUI, // pluma: destructive actions keep the red\n", 1),
    # The speak button's blob and gradient by state (calls.groupcall.loom
    # 98-99): unmuted green to the connected set, disabled blue-pink to dark
    # sage and the weak set's brown, muted blue to sage; the connecting ring
    # (782) to sage.
    (GROUP_LOOM,
     'func speakColors() = data.blobState == "unmuted" ? ["#33c659", "#0ba8a5"] : (data.blobState == "disabled" ? ["#3252ef", "#c64688"] : (data.blobState == "muted" ? ["#55b3f8", "#55adfe"] : ["surface", "surface"]))\n',
     'func speakColors() = data.blobState == "unmuted" ? ["#6f8f72", "#4f6e52"] : (data.blobState == "disabled" ? ["#4f6e52", "#8a5a44"] : (data.blobState == "muted" ? ["#5b7a5e", "#4f6e52"] : ["surface", "surface"]))\n', 1),
    (GROUP_LOOM,
     'func blobColor() = data.blobState == "unmuted" ? "#33c758" : (data.blobState == "disabled" ? "#914bad" : "#397cd8")\n',
     'func blobColor() = data.blobState == "unmuted" ? "#7fa082" : (data.blobState == "disabled" ? "#3a4a3c" : "#4f6e52")\n', 1),
    (GROUP_LOOM,
     'InfiniteProgress(nil, lineWidth: 2).color("#55adfe")',
     'InfiniteProgress(nil, lineWidth: 2).color("#4f6e52")', 1),
    # The call bar over the chat list (targetColors, CallNavigationHeaderView.swift 45-58).
    (CALL_HEADER,
     "private let blue = NSColor(rgb: 0x0078ff)\nprivate let lightBlue = NSColor(rgb: 0x59c7f8)\nprivate let green = NSColor(rgb: 0x33c659)\n",
     "// pluma: the call bar in the call screens' palette (owner, 2026-11-12).\n"
     "private let blue = NSColor(rgb: 0x4f6e52)\nprivate let lightBlue = NSColor(rgb: 0x5b7a5e)\nprivate let green = NSColor(rgb: 0x6f8f72)\n", 1),
    (CALL_HEADER,
     "private let purple =  NSColor(rgb: 0x766EE9)\nprivate let lightPurple =  NSColor(rgb: 0xF05459)\n",
     "private let purple =  NSColor(rgb: 0x3A4A3C)\nprivate let lightPurple =  NSColor(rgb: 0xA86B4C)\n", 1),
    # The timer of a scheduled call in a chat's call panel (chat.header.part.panels.loom 294).
    (CHAT_PANELS,
     '.gradient(colors: ["#ef436c", "#3252ef", "#3252ef"], stops: [0, 0.85, 1]',
     '.gradient(colors: ["#a86b4c", "#4f6e52", "#4f6e52"], stops: [0, 0.85, 1]', 1),
)

# The trees of the call screens and what a colour literal there may be.
CALL_DIRS = ("packages/PrivateCallScreen", "packages/CallsUI", "packages/GroupCallScreenUI",
             "packages/TelegramCallsCore", "packages/CallVideoLayer")
CALL_PLUMA = {c for colors in CALL_SETS_PLUMA for c in colors}
# Greys, black and white (with any alpha), and the blue-grey of the shimmer of
# the 1:1 call's status (call.peer.loom 208), which reads as a grey.
CALL_GREYS = {"000000", "111111", "121212", "FFFFFF", "748391"}
# (file, colour, literals): the green pulse of the 1:1 call's Accept
# (call.peer.loom 161; the answer button keeps its green, owner 2026-11-13).
CALL_KEPT = ((PEER_LOOM, "63DA6E", 1),)
# (file, text, count): the placeholder of the screen picker's hooks, used only
# before the app installs its own (it asserts, ScreenCaptureUIHooks.swift 31).
CALL_KEPT_NAMED = ((SCREEN_CAPTURE_HOOKS, "NSColor.blue", 1),)
CALL_HEX = re.compile(r"(?<![0-9A-Za-z_])(?:0x([0-9A-Fa-f]{6})(?![0-9A-Fa-f])|#([0-9A-Fa-f]{6})(?:[0-9A-Fa-f]{2})?(?![0-9A-Fa-f]))")
CALL_OTHER_COLOR = re.compile(r"NSColor\((?:srgbRed|red|calibratedRed|deviceRed): *[0-9.]|NSColor\(argb:"
                              r"|NSColor\.(?:blue|red|green|orange|purple|yellow|cyan|magenta|brown|system[A-Z]\w*)\b")


# --- Group calls end to end (spec section 11, J1-J10; check W3, W4, M5, M6) --
#
# What the core patch already did (pluma-ios ci/patch.py, group calls end to
# end): the end-to-end context's report, reset and checks
# (ConferenceCallE2EContext.swift), GROUPCALL_FORBIDDEN and the chain's caps
# (GroupCalls.swift), no peer to join as (TelegramEngineCalls.swift
# cachedGroupCallDisplayAsAvailablePeers returns none), TdCall's counters and
# tgcalls' report over the data channel (GroupInstanceCustomImpl). What
# follows is the app's half on macOS.

# The rejoins of the self-healing rule of ADR 0060 section 5, as the iOS client
# counts them (pluma-ios ci/patch.py, plumaRejoinAfterE2EFailure), in a type of
# its own so that the rule has unit tests.
REJOIN_SCHEDULE_SOURCE = _src("", """
    import Foundation

    // pluma: the rejoins after a failure of the end-to-end state of a group call
    // (task 094, ADR 0060 section 5 of the server), as Pluma's iOS client counts
    // them. A rejoin changes the key of everyone, and members who failed together
    // would write their joins at once: within 5 minutes the rejoins wait 0, 2 and
    // 5 s, each plus up to 1 s; a fourth failure leaves the call.
    struct PlumaE2ERejoinSchedule: Equatable {
        enum Decision: Equatable {
            case rejoin(after: Double)
            case leave
        }

        static let window: Double = 5.0 * 60.0
        static let delays: [Double] = [0.0, 2.0, 5.0]

        private(set) var rejoinTimestamps: [Double] = []

        // What a failure at `timestamp` leads to; `jitter`, in 0 ..< 1 s, spreads
        // the joins of the members.
        mutating func decide(at timestamp: Double, jitter: Double) -> Decision {
            self.rejoinTimestamps.removeAll(where: { timestamp - $0 >= PlumaE2ERejoinSchedule.window })
            if self.rejoinTimestamps.count >= PlumaE2ERejoinSchedule.delays.count {
                return .leave
            }
            return .rejoin(after: PlumaE2ERejoinSchedule.delays[self.rejoinTimestamps.count] + jitter)
        }

        // A rejoin went out at `timestamp`.
        mutating func didRejoin(at timestamp: Double) {
            self.rejoinTimestamps.append(timestamp)
        }
    }
""")
REJOIN_SCHEDULE_TESTS_SOURCE = _src("", """
    import XCTest
    @testable import TelegramCallsCore

    // pluma: the rejoins after a failure of the end-to-end state (task 094).
    final class PlumaE2ERejoinScheduleTests: XCTestCase {
        func testThreeRejoinsWaitLongerAndAFourthLeaves() {
            var schedule = PlumaE2ERejoinSchedule()
            XCTAssertEqual(schedule.decide(at: 100.0, jitter: 0.25), .rejoin(after: 0.25))
            schedule.didRejoin(at: 100.25)
            XCTAssertEqual(schedule.decide(at: 110.0, jitter: 0.5), .rejoin(after: 2.5))
            schedule.didRejoin(at: 112.5)
            XCTAssertEqual(schedule.decide(at: 120.0, jitter: 0.0), .rejoin(after: 5.0))
            schedule.didRejoin(at: 125.0)
            XCTAssertEqual(schedule.decide(at: 130.0, jitter: 0.75), .leave)
        }

        func testRejoinsOlderThanFiveMinutesAreForgotten() {
            var schedule = PlumaE2ERejoinSchedule()
            for timestamp in [0.0, 10.0, 20.0] {
                schedule.didRejoin(at: timestamp)
            }
            XCTAssertEqual(schedule.decide(at: 299.0, jitter: 0.0), .leave)
            XCTAssertEqual(schedule.decide(at: 300.0, jitter: 0.0), .rejoin(after: 5.0))
            XCTAssertEqual(schedule.rejoinTimestamps, [10.0, 20.0])
            XCTAssertEqual(schedule.decide(at: 320.0, jitter: 0.5), .rejoin(after: 0.5))
            XCTAssertEqual(schedule.rejoinTimestamps, [])
        }

        func testAFailureThatDoesNotRejoinCountsNothing() {
            var schedule = PlumaE2ERejoinSchedule()
            XCTAssertEqual(schedule.decide(at: 0.0, jitter: 0.0), .rejoin(after: 0.0))
            XCTAssertEqual(schedule.decide(at: 1.0, jitter: 0.0), .rejoin(after: 0.0))
            XCTAssertEqual(schedule.rejoinTimestamps, [])
        }
    }
""")
NEW_FILES = ((REJOIN_SCHEDULE, REJOIN_SCHEDULE_SOURCE), (REJOIN_SCHEDULE_TESTS, REJOIN_SCHEDULE_TESTS_SOURCE))

# The report, the rejoin and the leave, in PresentationGroupCallImpl before
# requestCall (PresentationGroupCall.swift 3280). macOS differs from iOS:
# genericCallContext is an OngoingGroupCallContext? (744), not an enum; the
# notice is CallsCoreHooks.alert (CallsCoreHooks.swift 28, as at 1856); and
# upstream does not react to a failure at all (it never subscribes to
# isFailedEvent), so the call would stay silent.
_GROUP_CALL_HELPERS = _src(" " * 4, """
    // pluma: the state of the end-to-end encryption goes to the SFU over the
    // call's data channel every 5 s (task 094, ADR 0060 section 5 of the server).
    // tgcalls takes the report on its thread, and only while the channel is
    // open: a report that cannot go is not made, its counters go with the next.
    private func plumaForwardE2EStatus() {
        self.plumaE2EStatusDisposable?.dispose()
        self.plumaE2EStatusDisposable = nil
        guard let e2eContext = self.e2eContext else {
            return
        }
        self.plumaE2EStatusDisposable = (e2eContext.plumaStatusReportRequests
        |> deliverOnMainQueue).start(next: { [weak self, weak e2eContext] _ in
            guard let self, let callContext = self.genericCallContext else {
                return
            }
            callContext.sendE2EStatus({
                return e2eContext?.plumaTakeStatusReport()
            })
        })
    }

    // pluma: a reason of the self-healing rule of ADR 0060 section 5 of the
    // server (a failure of the end-to-end state, a chain left behind, a write to
    // the chain the server forbids, nothing decrypted) rejoins the call with a new
    // key, as tdesktop does on a failure (PlumaE2ERejoinSchedule). tde2e refuses a
    // second call with the same key, so the context starts over with the new one.
    // One rejoin at a time; outside an established connection the join under way
    // is let finish: the next participants context sees the failure again (task 094).
    private func plumaRejoinAfterE2EFailure() {
        guard self.e2eContext != nil, !self.leaving, !self.plumaE2ERejoinScheduled, case .established = self.internalState else {
            return
        }
        switch self.plumaE2ERejoins.decide(at: CFAbsoluteTimeGetCurrent(), jitter: Double.random(in: 0.0 ..< 1.0)) {
        case .leave:
            self.plumaLeaveAfterE2EFailure()
        case let .rejoin(delay):
            self.plumaE2ERejoinScheduled = true
            Queue.mainQueue().after(delay, { [weak self] in
                guard let self else {
                    return
                }
                self.plumaE2ERejoinScheduled = false
                guard let e2eContext = self.e2eContext, !self.leaving, case .established = self.internalState else {
                    return
                }
                guard let keyPair = TelegramE2EEncryptionProviderImpl.shared.generateKeyPair() else {
                    self.plumaLeaveAfterE2EFailure()
                    return
                }
                self.plumaE2ERejoins.didRejoin(at: CFAbsoluteTimeGetCurrent())
                self.keyPair = keyPair
                e2eContext.reset(keyPair: keyPair)
                self.requestCall(movingFromBroadcastToRtc: false)
            })
        }
    }

    // pluma: the end-to-end encryption could not be restored: the call is left with a notice (task 094).
    private func plumaLeaveAfterE2EFailure() {
        CallsCoreHooks.shared.alert(self.accountContext.window, L.pluma.groupCallEncryptionFailed)
        let _ = self.leave(terminateIfPossible: false).start()
    }

""")

# The loom sites of the key's pill and overlay (calls.groupcall.loom 980-1058).
# Each becomes "a conference or a call with a key" (check W4): upstream's flow
# tests push isConference alone and still see the key; a chat's call, which
# has a key after J1 and is no conference, sends showsEncryptionKey.
GROUP_LOOM_KEY = "data.isConference || data.showsEncryptionKey"
GROUP_LOOM_KEY_SITES = tuple((old, old.replace(conference, key)) for old, conference, key in (
    ("                        if data.isConference && !showSidebar && !data.showConferenceKey {\n",
     "data.isConference", "(" + GROUP_LOOM_KEY + ")"),
    ("                            if data.isConference {\n                                ZStack(alignment: .top) {\n",
     "data.isConference", GROUP_LOOM_KEY),
    ("ParticipantsList(viewportHeight: height - (data.isConference ? 95 : 59))",
     "data.isConference", "(" + GROUP_LOOM_KEY + ")"),
    ("                    if data.isConference {\n                        Spacer().frame(height: 40)\n",
     "data.isConference", GROUP_LOOM_KEY),
    ("let extra = (data.isConference ? 40 : 0)",
     "data.isConference", "(" + GROUP_LOOM_KEY + ")"),
    ("        if data.isConference && !fullscreenVideo && !data.showConferenceKey {\n",
     "data.isConference", "(" + GROUP_LOOM_KEY + ")"),
    ("        if data.isConference && data.showConferenceKey {\n",
     "data.isConference", "(" + GROUP_LOOM_KEY + ")"),
))
# data.isConference left for the interface of a conference proper: the
# invitations (calls.groupcall.loom 91, 645-646) and the narrow video (92).
GROUP_LOOM_CONFERENCE_ONLY = 4

E2E_EDITS = (
    # J1. Every group call gets a key. Every join goes through startGroupCall
    # (GroupCallLaunch.swift 137-174; createVoiceChat creates the call first
    # and joins it, 182-224), and PresentationGroupCallImpl makes the context
    # when it has a key and the call (PresentationGroupCall.swift 984-1005).
    (GROUP_LAUNCH,
     "    let keyPair: TelegramKeyPair? = isConference ? TelegramE2EEncryptionProviderImpl.shared.generateKeyPair() : nil\n",
     "    // pluma: every group call is end-to-end (task 094, ADR 0060): a chat's call takes a key as a conference does.\n"
     "    // With no key its frames are dropped (the dead encryption context of PresentationGroupCallImpl), never sent in clear.\n"
     "    let keyPair: TelegramKeyPair? = TelegramE2EEncryptionProviderImpl.shared.generateKeyPair()\n", 1),
    # J2. Joined as oneself: the chain holds the account's key. The core's
    # empty list of peers to join as already hides the choice
    # (SelectGroupCallJoiner.swift 8-19).
    (GROUP_LAUNCH,
     "    return GroupCallContext(call: PresentationGroupCallImpl(accountContext: context, initialCall: initial,",
     "    // pluma: a group call is joined as oneself only (task 094): the chain holds the account's key, the server refuses another join_as.\n"
     "    return GroupCallContext(call: PresentationGroupCallImpl(accountContext: context, initialCall: initial,", 1),
    (GROUP_LAUNCH, "invite: joinHash, joinAsPeerId: joinAs, initialInfo: initialInfo,",
     "invite: joinHash, joinAsPeerId: context.peerId, initialInfo: initialInfo,", 1),
    # J3. The app's own conformer of the protocol the core patch extends; without
    # it TelegramCallsCore does not build (spec section 0, finding 1).
    (GROUP_CALL,
     "    public func decrypt(message: Data, userId: Int64) -> Data? {\n        return self.call.decrypt(message, userId: userId)\n    }\n}\n",
     _src(" " * 4, """
         public func decrypt(message: Data, userId: Int64) -> Data? {
             return self.call.decrypt(message, userId: userId)
         }

         // pluma: the state report and the checks of the self-healing rule (task 094).
         public func plumaTakeStatus() -> [String: Any] {
             return self.call.plumaTakeStatus()
         }

         public func plumaHeight() -> Int {
             return Int(self.call.plumaHeight())
         }

         public func plumaDecryptionStalled(window: Double) -> Bool {
             return self.call.plumaDecryptionStalled(window)
         }
     """) + "}\n", 1),
    # J4. No frame in clear: with no end-to-end context tgcalls gets a dead one,
    # as upstream does for a conference (1588-1591; the screen's, 3016-3018).
    (GROUP_CALL,
     "        } else if self.isConference {\n"
     "            // Prevent non-encrypted conference calls\n"
     "            encryptionContext = OngoingGroupCallEncryptionContextImpl(e2eCall: Atomic(value: ConferenceCallE2EContext.ContextStateHolder()), channelId: 0)\n",
     "        } else {\n"
     "            // pluma: no group call goes unencrypted (task 094); with no end-to-end context its frames are dropped.\n"
     "            encryptionContext = OngoingGroupCallEncryptionContextImpl(e2eCall: Atomic(value: ConferenceCallE2EContext.ContextStateHolder()), channelId: 0)\n", 1),
    (GROUP_CALL,
     "        } else if self.isConference {\n"
     "            encryptionContext = OngoingGroupCallEncryptionContextImpl(e2eCall: Atomic(value: ConferenceCallE2EContext.ContextStateHolder()), channelId: 1)\n",
     "        } else {\n"
     "            // pluma: no group call goes unencrypted (task 094); with no end-to-end context its frames are dropped.\n"
     "            encryptionContext = OngoingGroupCallEncryptionContextImpl(e2eCall: Atomic(value: ConferenceCallE2EContext.ContextStateHolder()), channelId: 1)\n", 1),
    # J5. The custom engine, which Pluma's SFU was built on and which carries the
    # state report; macOS picks the reference engine unless the server sends
    # ios_calls_group_custom_impl (GroupCallEngineSelection.swift 8-13). The
    # screen follows (shareUsesReferenceEngine).
    (ENGINE_SELECTION,
     "        return GroupCallEngineSelection(usesReferenceEngine: !appConfigCustomEngine)\n",
     "        // pluma: always the custom engine: it reports the state of the call's encryption to the SFU (task 094).\n"
     "        return GroupCallEngineSelection(usesReferenceEngine: false)\n", 1),
    # J6. The key that changes on a rejoin, the report, the rejoin itself.
    (GROUP_CALL, "    private let keyPair: TelegramKeyPair?\n",
     "    private var keyPair: TelegramKeyPair? // pluma: a new one for a rejoin after a failure of the end-to-end state (task 094)\n", 1),
    (GROUP_CALL, "    private var leaving = false\n",
     "    private var leaving = false\n"
     "    private var plumaIsFailedDisposable: Disposable? // pluma: task 094\n"
     "    private var plumaE2EStatusDisposable: Disposable? // pluma: task 094\n"
     "    private var plumaE2ERejoins = PlumaE2ERejoinSchedule() // pluma: task 094\n"
     "    private var plumaE2ERejoinScheduled = false // pluma: task 094\n", 1),
    (GROUP_CALL, "    deinit {\n        self.joinDisposable.dispose()\n",
     "    deinit {\n        self.joinDisposable.dispose()\n"
     "        self.plumaIsFailedDisposable?.dispose() // pluma: task 094\n"
     "        self.plumaE2EStatusDisposable?.dispose() // pluma: task 094\n", 1),
    # The block of the join is the account's own, as the context's (1740).
    (GROUP_CALL, "                        let userId = strongSelf.joinAsPeerId.id._internalGetInt64Value()\n",
     "                        let userId = strongSelf.accountContext.account.peerId.id._internalGetInt64Value() // pluma: as the end-to-end context's (task 094)\n", 1),
    # The report, once the engine is there (1670).
    (GROUP_CALL, "                self.genericCallContext = genericCallContext\n                media = .call(genericCallContext)\n",
     "                self.genericCallContext = genericCallContext\n                media = .call(genericCallContext)\n"
     "                self.plumaForwardE2EStatus() // pluma: task 094\n", 1),
    # A failure rejoins: the participants context of an established call (2059-2063;
    # the other assignment, 2461, is a scheduled call's, which never joins).
    (GROUP_CALL,
     "                self.temporaryParticipantsContext = nil\n                self.participantsContext = participantsContext\n"
     "                \n                if !self.didApplyInitialOutput {\n",
     "                self.temporaryParticipantsContext = nil\n                self.participantsContext = participantsContext\n"
     + _src(" " * 16, """
         // pluma: a failure of the end-to-end state rejoins the call with a new key (task 094, ADR 0060 section 5);
         // upstream on macOS does not react and the call stays silent.
         self.plumaIsFailedDisposable?.dispose()
         self.plumaIsFailedDisposable = (participantsContext.isFailedEvent
         |> filter { $0 }
         |> deliverOnMainQueue).start(next: { [weak self] _ in
             self?.plumaRejoinAfterE2EFailure()
         })
     """)
     + "                \n                if !self.didApplyInitialOutput {\n", 1),
    (GROUP_CALL, "    private func requestCall(movingFromBroadcastToRtc: Bool) {\n",
     _GROUP_CALL_HELPERS + "\n    private func requestCall(movingFromBroadcastToRtc: Bool) {\n", 1),
    # M6. Nobody else to join as, from the call's settings either
    # (groupcall.joinAs, GroupCallSettingsLoomLibrary.swift 174-177).
    (GROUP_CALL,
     "    public func reconnect(as peerId: PeerId) {\n        if peerId == self.joinAsPeerId {\n",
     "    public func reconnect(as peerId: PeerId) {\n"
     "        // pluma: a group call is joined as oneself only (task 094).\n"
     "        if peerId == self.joinAsPeerId || peerId != self.accountContext.account.peerId {\n", 1),
    # J7-J8. The report through the Swift bridge.
    (MAC_GROUP_CALL_CONTEXT,
     "        func addExternalAudioData(data: Data) {\n            self.context.addExternalAudioData(data)\n        }\n",
     "        func addExternalAudioData(data: Data) {\n            self.context.addExternalAudioData(data)\n        }\n\n"
     "        // pluma: task 094\n"
     "        func sendE2EStatus(_ takeStatus: @escaping () -> String?) {\n            self.context.sendE2EStatus(takeStatus)\n        }\n", 1),
    (MAC_GROUP_CALL_CONTEXT,
     "    public func addExternalAudioData(data: Data) {\n        self.impl.with { impl in\n"
     "            impl.addExternalAudioData(data: data)\n        }\n    }\n",
     "    public func addExternalAudioData(data: Data) {\n        self.impl.with { impl in\n"
     "            impl.addExternalAudioData(data: data)\n        }\n    }\n\n"
     "    // pluma: the state report of the end-to-end encryption, for the SFU over the data channel (task 094).\n"
     "    // tgcalls calls takeStatus on its thread, and only while the channel is open.\n"
     "    public func sendE2EStatus(_ takeStatus: @escaping () -> String?) {\n        self.impl.with { impl in\n"
     "            impl.sendE2EStatus(takeStatus)\n        }\n    }\n", 1),
    # J9. The report through the ObjC wrapper of GroupCallThreadLocalContext
    # (header 371-450, implementation 1532-2146); _instance is a
    # tgcalls::GroupInstanceInterface (mm 1514), whose sendE2EStatus the core
    # patch declares.
    (MAC_CALL_CONTEXT_HEADER,
     "- (void)getStats:(void (^ _Nonnull)(OngoingGroupCallStats * _Nonnull))completion;\n",
     "- (void)sendE2EStatus:(NSString * _Nullable (^ _Nonnull)(void))takeStatus; // pluma: task 094\n\n"
     "- (void)getStats:(void (^ _Nonnull)(OngoingGroupCallStats * _Nonnull))completion;\n", 1),
    (MAC_CALL_CONTEXT,
     "- (void)getStats:(void (^ _Nonnull)(OngoingGroupCallStats * _Nonnull))completion {\n",
     "// pluma: the state report of the end-to-end encryption, for the SFU (task 094).\n"
     "- (void)sendE2EStatus:(NSString * _Nullable (^ _Nonnull)(void))takeStatus {\n    if (_instance) {\n"
     "        _instance->sendE2EStatus([takeStatus]() -> std::string {\n"
     "            NSString *status = takeStatus();\n"
     "            return status != nil ? std::string(status.UTF8String ?: \"\") : std::string();\n"
     "        });\n    }\n}\n\n"
     "- (void)getStats:(void (^ _Nonnull)(OngoingGroupCallStats * _Nonnull))completion {\n", 1),
    # J10. The key's emoji in every group call: they come from the call's key
    # whenever there is a context (GroupCallLoomLibrary.swift 3421-3423), the
    # screen shows them only in a conference.
    (GROUP_LIBRARY, '            "isConference": .bool(state.isConference),\n',
     '            "isConference": .bool(state.isConference),\n'
     '            "showsEncryptionKey": .bool(state.encryptionKeyEmoji != nil), // pluma: the key of every group call (task 094)\n', 1),
    (GROUP_LIBRARY, "        let conferenceKeyTitleWidth = state.isConference && state.showConferenceKey\n",
     "        let conferenceKeyTitleWidth = (state.isConference || state.encryptionKeyEmoji != nil) && state.showConferenceKey // pluma: task 094\n", 1),
    # M5. The video area makes room for the pill as in a conference (videoContainerSize).
    (GROUP_LIBRARY, "            if state.isConference {\n                height = max(160, height - 40)\n",
     "            if state.isConference || state.encryptionKeyEmoji != nil { // pluma: the key's pill in every group call (task 094)\n"
     "                height = max(160, height - 40)\n", 1),
    (GROUP_LOOM, '    "isConference": false,\n', '    "isConference": false,\n    "showsEncryptionKey": false,\n', 1),
) + tuple((GROUP_LOOM, old, new, 1) for old, new in GROUP_LOOM_KEY_SITES)

# Upstream's tests of the engine (check W3): the reference engine by default
# and by the server's switch becomes the custom engine in every case.
ENGINE_TEST_EDITS = (
    (ENGINE_SELECTION_TESTS,
     _src(" " * 4, """
         func testDefaultIsReference() {
             XCTAssertTrue(selection(nil).usesReferenceEngine)
             XCTAssertTrue(selection(.dictionary([:])).usesReferenceEngine)
         }

         func testTheKillswitchFromTheServerSelectsCustom() {
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .number(1.0)])).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(true)])).usesReferenceEngine)
             XCTAssertTrue(selection(.dictionary(["ios_calls_group_custom_impl": .number(0.0)])).usesReferenceEngine)
             XCTAssertTrue(selection(.dictionary(["ios_calls_group_custom_impl": .bool(false)])).usesReferenceEngine)
             XCTAssertTrue(selection(.dictionary(["ios_calls_group_custom_impl": .string("1")])).usesReferenceEngine)
         }
     """),
     _src(" " * 4, """
         // pluma: every group call runs the custom engine, whatever the server's switch says: it carries
         // the state report of the call's encryption to the SFU (task 094).
         func testEveryCallUsesTheCustomEngine() {
             XCTAssertFalse(selection(nil).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary([:])).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .number(1.0)])).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(true)])).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .number(0.0)])).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(false)])).usesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .string("1")])).usesReferenceEngine)
         }
     """), 1),
    (ENGINE_SELECTION_TESTS,
     _src(" " * 4, """
         func testTheShareRunsTheMainConnectionsEngine() {
             XCTAssertTrue(selection(nil).shareUsesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(true)])).shareUsesReferenceEngine)
             XCTAssertFalse(selection(nil, isStream: true).shareUsesReferenceEngine)
         }

         func testTheBuiltEngineIsCustomUntilTheBridgeHasTheReferenceEngine() {
             XCTAssertFalse(selection(nil).buildsReferenceEngine(bridgeSupportsReferenceEngine: false))
             XCTAssertTrue(selection(nil).buildsReferenceEngine(bridgeSupportsReferenceEngine: true))
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(true)])).buildsReferenceEngine(bridgeSupportsReferenceEngine: true))
         }
     """),
     _src(" " * 4, """
         // pluma: the screen runs the custom engine too, and the reference engine is never built (task 094).
         func testTheShareRunsTheMainConnectionsEngine() {
             XCTAssertFalse(selection(nil).shareUsesReferenceEngine)
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(false)])).shareUsesReferenceEngine)
             XCTAssertFalse(selection(nil, isStream: true).shareUsesReferenceEngine)
         }

         func testTheBuiltEngineIsAlwaysCustom() {
             XCTAssertFalse(selection(nil).buildsReferenceEngine(bridgeSupportsReferenceEngine: false))
             XCTAssertFalse(selection(nil).buildsReferenceEngine(bridgeSupportsReferenceEngine: true))
             XCTAssertFalse(selection(.dictionary(["ios_calls_group_custom_impl": .bool(false)])).buildsReferenceEngine(bridgeSupportsReferenceEngine: true))
         }
     """), 1),
)


# --- RTMP streams, live stories, recording (spec section 12, K1-K5; check W2) --
#
# ADR 0060 section 4: no entry to an RTMP stream or a live story, no entry to
# start a recording; a recording that is on still shows, to be stopped. The
# Mac app cannot start a live story (StoriesUI only watches one); the setup
# screen of a stream (calls.rtmpstart, RTMPStartLoomLibrary) stays registered
# and is left with nothing that opens it, as iOS leaves the rest of the code.
_RTMP_OPEN_OLD = _src(" " * 8, """
    libraries.implementAction("calls.startRTMP") { args, call in
        guard args.count >= 2 else { return }
        let event = args[0].text
        let scheduleDate = args[1].asDouble.map { Date(timeIntervalSince1970: $0) }
        let opened = LoomScreens.open("calls.rtmpstart", context: context, state: ["peerId": .int(Int(peerId.toInt64()))], presentation: .modal, onResult: { result in
            guard result == .bool(true) else { return }
            completion(peerId, scheduleDate, true)
        }) != nil
        if !event.isEmpty {
            call.send(event, [.bool(opened)])
        }
    }
""")
_STREAM_KEY_OLD = _src(" " * 8, """
    if let peerId = call.peerId, let peer = call.peer, peer.groupAccess.isCreator {
        credentials.set(.single(nil) |> then(call.engine.calls.getGroupCallStreamCredentials(peerId: .init(peerId.toInt64()), isLiveStream: false, revokePreviousCredentials: false)
            |> map(Optional.init)
            |> `catch` { _ -> Signal<GroupCallStreamCredentials?, NoError> in .single(nil) }))
    }
""")
_RECORD_OLD = _src(" " * 8, """
    libraries.implementAction("groupcall.record") { args, _ in
        guard let on = args.first?.isTruthy else { return }
        if on {
            let title = args.count > 1 ? args[1].asString : nil
            let portrait: Bool? = args.count > 2 && args[2] != .null ? args[2].isTruthy : nil
            call.setShouldBeRecording(true, title: title, videoOrientation: portrait)
        } else {
            call.setShouldBeRecording(false, title: nil, videoOrientation: nil)
        }
    }
""")
_CREATE_CALL_OLD = ("                disposable.set(context.engine.calls.createGroupCall(peerId: peerId, title: nil, "
                    "scheduleDate: scheduleDate, isExternalStream: isStream).start(next: { info in\n")
RTMP_EDITS = (
    # K1. "Start With..." in the sheet that creates a call: without
    # cancelButton the modal has one button and never sends cancel
    # (InputDataUI LoomScreens.swift 46-60), which is what calls
    # calls.startRTMP (calls.displayas.loom 94-99).
    (DISPLAY_AS,
     '    let meta: [String: Value] = isCreator ? ["cancelButton": .string("DisplayMeAs.StartWith")] : [:]\n',
     "    // pluma: no \"Start With...\" for an RTMP stream: the server serves none (ADR 0060 section 4).\n"
     "    let meta: [String: Value] = [:]\n", 1),
    # K2. And the action answers that it opened nothing (calls.displayas.loom
    # 101-106 only resets its flag).
    (DISPLAY_AS_LIBRARY, _RTMP_OPEN_OLD,
     _src(" " * 8, """
         libraries.implementAction("calls.startRTMP") { args, call in
             // pluma: no RTMP stream (ADR 0060 section 4): the setup screen does not open and the caller hears so.
             guard args.count >= 2 else { return }
             let event = args[0].text
             if !event.isEmpty {
                 call.send(event, [.bool(false)])
             }
         }
     """), 1),
    # K6. Nor does a call this app creates ever ask for one: the sheet's
    # completion is the only caller that could pass true (GroupCallLaunch.swift 183-189).
    (GROUP_LAUNCH, _CREATE_CALL_OLD,
     "                // pluma: never an RTMP stream (ADR 0060 section 4), whatever the caller asks.\n"
     + _CREATE_CALL_OLD.replace("isExternalStream: isStream)", "isExternalStream: false)"), 1),
    # K3. No stream key in the call's settings: the rows show only with
    # credentials (calls.groupsettings.loom 125, 142, 378-386), which are now
    # never fetched; groupcall.revokeKey is behind those rows.
    (GROUP_SETTINGS, _STREAM_KEY_OLD,
     "        // pluma: no RTMP credentials (ADR 0060 section 4): the stream key rows stay hidden (calls.groupsettings.loom 378-386).\n", 1),
    # K4. No recording started: the recorder shows only while a recording is on,
    # to stop it (it gates the section, calls.groupsettings.loom 301-316) ...
    (GROUP_SETTINGS,
     '            "recordable": .bool(call.canManageCall && call.scheduleTimestamp == nil && peer != nil && state.peer != nil),\n',
     "            // pluma: the server does not record a call (ADR 0060 section 4): the recorder shows only while a recording is on, to stop it.\n"
     '            "recordable": .bool(call.canManageCall && call.recordingStartTimestamp != nil && call.scheduleTimestamp == nil && peer != nil && state.peer != nil),\n', 1),
    # ... and the action only stops one (phone.toggleGroupCallRecord is not served).
    (GROUP_SETTINGS, _RECORD_OLD,
     _src(" " * 8, """
         libraries.implementAction("groupcall.record") { args, _ in
             // pluma: the server does not record a call (ADR 0060 section 4): a recording is only stopped.
             guard args.first?.isTruthy == false else { return }
             call.setShouldBeRecording(false, title: nil, videoOrientation: nil)
         }
     """), 1),
)

# The one way into the setup screen of a stream that stays: its registration.
RTMP_SCREEN_REGISTRATION = (GROUP_SCREENS, 'LoomScreenRegistry.register("calls.rtmpstart", bundle: .module)')
# Sources the scans leave out: a lab compiled only in DEBUG, which stubs the
# sheet's actions (LoomParityLab.swift 1, 482, 491).
DEBUG_LABS = ("Telegram-Mac/app/LoomParityLab.swift",)
# Dictator's action that creates a call (LocalAgent ChatSettingsActions.swift
# 433, isExternalStream: liveStream) is served only to Dictator, which version 1
# leaves out (owner, 2026-12-09); the area of features keeps it unreachable
# (no LocalAgentActionService.start).
CREATE_CALL_UNCHECKED = ("packages/LocalAgent/Sources/LocalAgent/Areas/ChatSettingsActions.swift",)


# --- Call quality (spec section 10) ------------------------------------------------
#
# No edit. The reflectors of a call are the server's: upstream adds none of
# Telegram's to the list (iOS ci/patch.py CALL_CONNECTIONS), and the check
# stops the build if it starts to.
CALL_CONNECTIONS = (CALL_CONTEXT, "            let unfilteredConnections = [connections.primary] + connections.alternatives\n", 1)


# --- Strings (spec J11) -------------------------------------------------------------
#
# The English catalog is the fallback of every language (LocalizableExtension.swift
# 531-543: the language pack, then en.lproj); the other bundled .lproj hold only
# the plugins' strings (545-563). Translations come through the server's
# language pack (own.json has the key for iOS; the macos pack is server work).
# The catalog is UTF-16 with a byte order mark.
STRINGS_HEAD = "// pluma: group calls (task 094).\n"
STRINGS_ENTRIES = (
    ("Pluma.GroupCall.EncryptionFailed", "Couldn't restore end-to-end encryption, so you left the call. Try joining again."),
)
_UTF16_BOM = b"\xff\xfe"


def _read_utf16(tree, rel):
    data = tree.path(rel).read_bytes()
    if not data.startswith(_UTF16_BOM):
        raise PatchError(f"{rel}: not UTF-16 with a byte order mark; upstream changed it")
    return data[len(_UTF16_BOM):].decode("utf-16-le")


def _write_utf16(tree, rel, text):
    tree.path(rel).resolve().write_bytes(_UTF16_BOM + text.encode("utf-16-le"))


def _strings_block():
    return "\n" + STRINGS_HEAD + "".join(f'"{key}" = "{value}";\n' for key, value in STRINGS_ENTRIES)


# --- The module ---------------------------------------------------------------------

EDITS = BACKGROUND_EDITS + CALL_COLOR_EDITS + E2E_EDITS + ENGINE_TEST_EDITS + RTMP_EDITS


def patch(tree, c):
    for rel, s in CORE_NEEDS:
        if tree.count(rel, s) != 1:
            raise PatchError(f"{rel}: {s.strip()!r} is not there; the core patch (pluma-ios ci/patch.py --core) must run first")
    rel, s, count = CALL_CONNECTIONS
    tree.expect(rel, s, count)
    for rel, old, new, count in EDITS:
        tree.replace(rel, old, new, count)
    for rel, text in NEW_FILES:
        if tree.exists(rel):
            raise PatchError(f"{rel}: already there; upstream added a file of that name")
        tree.path(rel).write_bytes(text.encode("utf-8"))
    strings = _read_utf16(tree, STRINGS)
    for key, _ in STRINGS_ENTRIES:
        if f'"{key}" = ' in strings:
            raise PatchError(f"{STRINGS}: {key} is already there; upstream changed it")
    if not strings.endswith("\n"):
        raise PatchError(f"{STRINGS}: does not end with a line; upstream changed it")
    _write_utf16(tree, STRINGS, strings + _strings_block())


def _app_sources(tree):
    """The app's own Swift and Loom sources (packages, Telegram-Mac), tests and
    the DEBUG-only labs left out."""
    for rel in DEBUG_LABS:
        if tree.exists(rel) and not tree.read(rel).startswith("#if DEBUG\n"):
            raise PatchError(f"{rel}: no longer compiled in DEBUG only; upstream changed it")
    for top in ("packages", "Telegram-Mac"):
        for p in sorted((tree.root / top).rglob("*")):
            if not p.is_file() or p.suffix not in (".swift", ".loom"):
                continue
            rel = p.relative_to(tree.root).as_posix()
            if "/Tests/" in rel or "/.build/" in rel or rel in DEBUG_LABS:
                continue
            yield rel, p.read_text(encoding="utf-8", errors="replace")


def _verify_call_colors(tree):
    allowed = CALL_PLUMA | CALL_GREYS
    kept = {(rel, color): count for rel, color, count in CALL_KEPT}
    seen = {key: 0 for key in kept}
    for d in CALL_DIRS:
        for p in sorted((tree.root / d).rglob("*")):
            if not p.is_file() or p.suffix not in (".swift", ".loom", ".m", ".mm", ".h", ".metal"):
                continue
            rel = p.relative_to(tree.root).as_posix()
            if "/Tests/" in rel:
                continue
            text = p.read_text(encoding="utf-8")
            for m in CALL_HEX.finditer(text):
                color = (m.group(1) or m.group(2)).upper()
                if (rel, color) in seen:
                    seen[(rel, color)] += 1
                elif color not in allowed:
                    raise PatchError(f"{rel}: the call colour {m.group(0)} is not of Pluma's palette")
            named = {s: count for r, s, count in CALL_KEPT_NAMED if r == rel}
            for m in CALL_OTHER_COLOR.finditer(text):
                if m.group(0) not in named:
                    raise PatchError(f"{rel}: the call colour {m.group(0)} is not of Pluma's palette")
            for s, count in named.items():
                if text.count(s) != count:
                    raise PatchError(f"{rel}: {text.count(s)} of {s}, expected {count}; upstream changed it")
    for key, count in kept.items():
        if seen[key] != count:
            raise PatchError(f"{key[0]}: {seen[key]} literals of #{key[1]}, a colour kept on purpose, expected {count}")
    if tree.count(CALL_BACKGROUND, "        self.colorSets = [\n") != 1 or tree.count(CALL_BACKGROUND, _metal_sets(CALL_SETS_PLUMA)) != 1:
        raise PatchError(f"{CALL_BACKGROUND}: the call's background is not Pluma's four sets in their order")
    if tree.count(PEER_BACKDROP, "let colorSets_fallback = [\n") != 1 or tree.count(PEER_BACKDROP, _fallback_sets(CALL_SETS_PLUMA)) != 1:
        raise PatchError(f"{PEER_BACKDROP}: the call's background is not Pluma's four sets in their order")


def _verify_group_calls(tree):
    launch = tree.read(GROUP_LAUNCH)
    if "generateKeyPair()" not in launch or re.search(r"\?\s*TelegramE2EEncryptionProviderImpl\.shared\.generateKeyPair\(\)", launch):
        raise PatchError(f"{GROUP_LAUNCH}: a group call may go without an end-to-end key")
    if len(re.findall(r"joinAsPeerId: (?!context\.peerId,)", launch)) != 0:
        raise PatchError(f"{GROUP_LAUNCH}: a group call is joined as a peer the caller picked")
    call = tree.read(GROUP_CALL)
    for s in ("else if self.isConference {", "strongSelf.joinAsPeerId.id._internalGetInt64Value()", "private let keyPair:"):
        if s in call:
            raise PatchError(f"{GROUP_CALL}: {s!r} is still there")
    if call.count("participantsContext.isFailedEvent") != 1 or call.count("self.plumaForwardE2EStatus()") != 1:
        raise PatchError(f"{GROUP_CALL}: the failure of the end-to-end state or its report is not followed")
    if call.count("encryptionContext = OngoingGroupCallEncryptionContextImpl(") != 4:
        raise PatchError(f"{GROUP_CALL}: an encryption context of a group call is made where the patch does not know")
    selection = tree.read(ENGINE_SELECTION)
    results = re.findall(r"GroupCallEngineSelection\(usesReferenceEngine: ([^)]*)\)", selection)
    if not results or any(r != "false" for r in results):
        raise PatchError(f"{ENGINE_SELECTION}: a group call may take the reference engine ({results})")
    loom = tree.read(GROUP_LOOM)
    if len(re.findall(r"data\.isConference(?! \|\| data\.showsEncryptionKey)", loom)) != GROUP_LOOM_CONFERENCE_ONLY:
        raise PatchError(f"{GROUP_LOOM}: the key's emoji are gated on a conference where the patch does not know")
    if loom.count(GROUP_LOOM_KEY) != len(GROUP_LOOM_KEY_SITES):
        raise PatchError(f"{GROUP_LOOM}: the key's emoji do not show in every group call")
    if tree.count(MAC_CALL_CONTEXT, "_instance->sendE2EStatus(") != 1:
        raise PatchError(f"{MAC_CALL_CONTEXT}: the state report does not go through the bridge once")
    if "_internal_cachedGroupCallDisplayAsAvailablePeers(" in tree.read(CORE_ENGINE_CALLS):
        raise PatchError(f"{CORE_ENGINE_CALLS}: a group call offers peers to join as; the core patch did not run")


def _verify_rtmp(tree):
    if "cancelButton" in tree.read(DISPLAY_AS):
        raise PatchError(f"{DISPLAY_AS}: the sheet of a new call offers an RTMP stream")
    settings = tree.read(GROUP_SETTINGS)
    # One fetch of the credentials stays, in groupcall.revokeKey, which only
    # the hidden stream key rows reach (check W2).
    head = '        libraries.implementAction("groupcall.revokeKey") {'
    start = settings.find(head)
    end = settings.find("        libraries.implementAction(", start + len(head)) if start >= 0 else -1
    if (settings.count("getGroupCallStreamCredentials(") != 1 or end < 0
            or "getGroupCallStreamCredentials(" not in settings[start:end]):
        raise PatchError(f"{GROUP_SETTINGS}: the stream key is fetched outside groupcall.revokeKey")
    if settings.count("credentials.set(") != 1 or "credentials.set(" not in settings[start:end]:
        raise PatchError(f"{GROUP_SETTINGS}: the stream key rows may show")
    registration_rel, registration = RTMP_SCREEN_REGISTRATION
    for rel, text in _app_sources(tree):
        if '"calls.rtmpstart"' in text and not (rel == registration_rel and text.count('"calls.rtmpstart"') == 1
                                                 and registration in text):
            raise PatchError(f"{rel}: opens the setup of an RTMP stream")
        if "setShouldBeRecording(true" in text:
            raise PatchError(f"{rel}: starts a recording of a call, which the server does not make")
        if rel not in CREATE_CALL_UNCHECKED:
            for m in re.finditer(r"\.createGroupCall\(([^\n]*)", text):
                if "isExternalStream: false)" not in m.group(1):
                    raise PatchError(f"{rel}: creates a group call that may be an RTMP stream")


def verify(tree, c):
    for rel, old, new, count in EDITS:
        text = tree.read(rel)
        if text.count(new) != count or old in text.replace(new, ""):
            raise PatchError(f"{rel}: the calls edit {new.strip().splitlines()[0]!r} is not there")
    for rel, text in NEW_FILES:
        if not tree.exists(rel) or tree.read(rel) != text:
            raise PatchError(f"{rel}: not the file the patch wrote")
    strings = _read_utf16(tree, STRINGS)
    for key, value in STRINGS_ENTRIES:
        if strings.count(f'"{key}" = ') != 1 or f'"{key}" = "{value}";\n' not in strings:
            raise PatchError(f"{STRINGS}: {key} is not the text of group calls")
    rel, s, count = CALL_CONNECTIONS
    tree.expect(rel, s, count)
    _verify_call_colors(tree)
    _verify_group_calls(tree)
    _verify_rtmp(tree)
