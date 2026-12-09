"""Pluma's edits of the app: visual (task 122 of the server repository,
docs/tasks/122-macos-port/macos-visual.md and its check).

The colours of Pluma on the Mac, as on iOS and Desktop:
- the palette "graphite and sage" (task 017) in the built-in themes: Day
  Classic and the tinted night, the defaults, in full; Day and Night by their
  accent and identity colours (PALETTE_BLOCKS);
- the text on Night's light sage is the palette's #131513 (SAGE_TEXT_EDITS);
- Telegram's blue in the static colours that do not read a theme
  (STATIC_EDITS);
- the default chat background: Pluma's sage gradient under Telegram's
  pattern, as Pluma Desktop draws it (WALLPAPER_EDITS);
- people's identity colours: blue becomes sage, cyan a teal, with colours of
  their own in dark themes (IDENTITY_EDITS);
- the verified badge in the palette's accent (no edit; verify_verified_badge);
- Premium's gradient in sage shades by hue (PREMIUM_EDITS, PREMIUM_RECOLOR);
- Telegram's blue outside the themes: editors, Instant View, QR, the ring of
  an unseen story, file icons (BLUE_EDITS).
The call screens and group calls are another area's (area_calls).

Every edit names the upstream text it replaces and how often it occurs, so a
changed upstream stops the build; verify() proves each edit is in place and
that no Telegram blue of this list is left outside the known exceptions.
"""
import re

from plumatree import PatchError

COLOR_PALETTE = "packages/ColorPalette/Sources/ColorPalette/ColorPalette.swift"
PALETTE_TESTS = "packages/ColorPalette/Tests/ColorPaletteTests/MonochromePaletteTests.swift"
PLUMA_PALETTE_TESTS = "packages/ColorPalette/Tests/ColorPaletteTests/PlumaPaletteTests.swift"
COLORS = "packages/Colors/Sources/Colors/Colors.swift"
TG_COLOR = "packages/LoomNative/Sources/LoomNative/Graphics/TGColor.swift"
LOOM_CONTEXT = "Telegram-Mac/packages-integration/hooks/LoomUIContextExtensions.swift"
PRESENTATION_THEME = "packages/TelegramTheme/Sources/TelegramTheme/TelegramPresentationTheme.swift"
WALLPAPER_IMAGES = "packages/TelegramMediaUtils/Sources/TelegramMediaUtils/WallpaperImages.swift"
WALLPAPER_PICKER = "packages/WallpaperUI/Sources/WallpaperUI/WallpaperPickerLoomLibrary.swift"
GIFT_MESSAGE = "packages/StarsUI/Sources/StarsUI/Loom/stars.gift.add_message.loom"
PEER_NAMES = "packages/ColorPalette/Sources/ColorPalette/PeerNamesColor.swift"
PEER_COLOR_EXT = "packages/TelegramUtils/Sources/TelegramUtils/PeerColorExtensions.swift"
CORE_TYPE_EXT = "packages/TelegramTheme/Sources/TelegramTheme/CoreTypeExtensions.swift"
APPEARANCE = "packages/TelegramTheme/Sources/TelegramTheme/Appearance.swift"
GRADIENT_DRAWING = "packages/TelegramTheme/Sources/TelegramTheme/GradientDrawing.swift"
PREMIUM_LOOM = "packages/PremiumUI/Sources/PremiumUI/Loom/"
PREMIUM_VALUES = "packages/PremiumUI/Sources/PremiumUI/PremiumBoardingValues.swift"
PREMIUM_DOUBLE = "packages/PremiumUI/Sources/PremiumUI/PremiumBoardingDoubleItem.swift"
PREMIUM_EXTRA = "packages/PremiumUI/Sources/PremiumUI/PremiumBoardingExtraFeatures.swift"
PREMIUM_STAR = "packages/SceneEffects/Sources/PremiumStarSceneView.swift"
PREMIUM_LOCK_SITES = ("packages/SettingsUI/Sources/SettingsUI/Loom/settings.appearance.loom",
                      "packages/WidgetUI/Sources/WidgetUI/Loom/widget.appicon.loom")
INSTANT_THEME = "packages/InstantPageUI/Sources/InstantPageUI/InstantPageTheme.swift"
INSTANT_ARTICLE = "packages/InstantPageUI/Sources/InstantPageUI/Loom/instantPage.article.loom"
FILE_ICON = "packages/TelegramMediaUtils/Sources/TelegramMediaUtils/FileExtensionThumbnail.swift"
QR_LOOM = "packages/QrStudioUI/Sources/QrStudioUI/Loom/qr.studio.loom"
QR_LOOK = "packages/QrStudioUI/Sources/QrStudioUI/QrStudioLook.swift"
CRASH_LOOM = "packages/CrashRecoveryUI/Sources/CrashRecoveryUI/Loom/recovery.window.loom"
IMAGE_CANVAS = "packages/ImageCanvasUI/Sources/ImageCanvasUI/Loom/media.image_canvas.loom"


# --- The palette "graphite and sage" -----------------------------------------
#
# Every themed colour of the app comes from ColorPalette.swift: the Loom UI
# maps its tokens from the palette (LoomUIContextExtensions.swift:99-125) and
# the group call screens take nightAccentPalette (StoryViewerLoomLibrary.swift:
# 48-56). A fresh install takes Day Classic and the tinted night
# (ThemeSettings.swift:1203-1207, AutoNightThemePreferences.swift:49), so these
# two take the whole palette of Pluma Desktop (brand/palette-day.txt,
# palette-night.txt) and iOS (PALETTE_EDITS); Day and Night keep their own greys
# and take the accent family and identity colours; the monochrome palettes have
# no blue and System follows the accent of macOS.
#
# The accent picker keeps the bare palette when the chosen swatch is
# basicAccent without message colours (ThemeSettings.swift:1110-1112) and
# derives the rest otherwise (ColorPalette.swift:1620-1700), so each palette's
# first swatch is its basicAccent and Day Classic's carries no bubbles.
#
# The field names repeat across palettes, so each table applies inside the
# literal of one palette only: from its head to the first "\n)\n" after it.
PALETTE_TAIL = "\n)\n"
DAY_CLASSIC_HEAD = "\npublic let dayClassicPalette = ColorPalette("
TINTED_NIGHT_HEAD = "\npublic let nightAccentPalette = ColorPalette("
DAY_HEAD = "\npublic let whitePalette = ColorPalette("
NIGHT_HEAD = "\npublic let darkPalette = ColorPalette("

DAY_CLASSIC_EDITS = (
    ("accentList: [PaletteAccentColor(NSColor(0x2481cc), [NSColor(0xdcf8c6), NSColor(0xdcf8c6)]),",
     "accentList: [PaletteAccentColor(NSColor(0x5b7a5e)),", 1),
    ("basicAccent: NSColor(0x2481cc)", "basicAccent: NSColor(0x5b7a5e)", 1),
    ("link: NSColor(0x2481cc)", "link: NSColor(0x4f6e52)", 1),
    ("accent: NSColor(0x2481cc)", "accent: NSColor(0x5b7a5e)", 1),
    ("accentSelect: NSColor(0x4c91c7)", "accentSelect: NSColor(0x5b7a5e)", 1),
    ("accentIcon: NSColor(0x2481cc)", "accentIcon: NSColor(0x5b7a5e)", 1),
    ("badge: NSColor(0x4ba3e2)", "badge: NSColor(0x5b7a5e)", 1),
    ("selectTextBubble_incoming: NSColor(0xCCDDEA)", "selectTextBubble_incoming: NSColor(0xd5e1d4)", 1),
    ("selectTextBubble_outgoing: NSColor(0xCCDDEA)", "selectTextBubble_outgoing: NSColor(0xc5d4c4)", 1),
    ("bubbleBackground_incoming: NSColor(0xffffff)", "bubbleBackground_incoming: NSColor(0xf1f2f0)", 1),
    # iOS's gradient of the outgoing bubble; Day's upstream value is already
    # an array of two colours, so the shape is supported.
    ("bubbleBackground_outgoing: [NSColor(0xEEFFDE)],",
     "bubbleBackground_outgoing: [NSColor(0xe3eae2), NSColor(0xd5e1d4)],", 1),
    ("bubbleBorder_incoming: NSColor(0x86A9C9,0.5)", "bubbleBorder_incoming: NSColor(0x9aa29a,0.5)", 1),
    ("bubbleBorder_outgoing: NSColor(0x86A9C9,0.5)", "bubbleBorder_outgoing: NSColor(0x9aa29a,0.5)", 1),
    ("grayTextBubble_outgoing: NSColor(0x008c09,0.8)", "grayTextBubble_outgoing: NSColor(0x5b7a5e)", 1),
    ("grayIconBubble_outgoing: NSColor(0x008c09,0.8)", "grayIconBubble_outgoing: NSColor(0x5b7a5e)", 1),
    ("accentIconBubble_outgoing: NSColor(0x008c09,0.8)", "accentIconBubble_outgoing: NSColor(0x5b7a5e)", 1),
    ("linkBubble_incoming: NSColor(0x2481cc)", "linkBubble_incoming: NSColor(0x4f6e52)", 1),
    ("linkBubble_outgoing: NSColor(0x004bad)", "linkBubble_outgoing: NSColor(0x4f6e52)", 1),
    ("textBubble_outgoing: NSColor(0x000000)", "textBubble_outgoing: NSColor(0x1f2e20)", 1),
    ("selectMessageBubble: NSColor(0xEDF4F9)", "selectMessageBubble: NSColor(0xe3eae2)", 1),
    ("fileActivityBackground: NSColor(0x4ba3e2)", "fileActivityBackground: NSColor(0x5b7a5e)", 1),
    ("fileActivityBackgroundBubble_incoming: NSColor(0x3ca7fe)",
     "fileActivityBackgroundBubble_incoming: NSColor(0x5b7a5e)", 1),
    ("fileActivityBackgroundBubble_outgoing: NSColor(0x00a700)",
     "fileActivityBackgroundBubble_outgoing: NSColor(0x5b7a5e)", 1),
    ("waveformForeground: NSColor(0x4ba3e2)", "waveformForeground: NSColor(0x5b7a5e)", 1),
    ("waveformBackgroundBubble_incoming: NSColor(0x3ca7fe,0.6)", "waveformBackgroundBubble_incoming: NSColor(0xb5c7b4)", 1),
    ("waveformBackgroundBubble_outgoing: NSColor(0x00a700,0.6)", "waveformBackgroundBubble_outgoing: NSColor(0xb5c7b4)", 1),
    ("waveformForegroundBubble_incoming: NSColor(0x3ca7fe)", "waveformForegroundBubble_incoming: NSColor(0x5b7a5e)", 1),
    ("waveformForegroundBubble_outgoing: NSColor(0x00a700)", "waveformForegroundBubble_outgoing: NSColor(0x5b7a5e)", 1),
    ("webPreviewActivity: NSColor(0x2481cc)", "webPreviewActivity: NSColor(0x5b7a5e)", 1),
    ("webPreviewActivityBubble_incoming: NSColor(0x2481cc)", "webPreviewActivityBubble_incoming: NSColor(0x5b7a5e)", 1),
    ("webPreviewActivityBubble_outgoing: NSColor(0x00a700)", "webPreviewActivityBubble_outgoing: NSColor(0x5b7a5e)", 1),
    ("chatReplyTitle: NSColor(0x2481cc)", "chatReplyTitle: NSColor(0x4f6e52)", 1),
    ("chatReplyTitleBubble_incoming: NSColor(0x2481cc)", "chatReplyTitleBubble_incoming: NSColor(0x4f6e52)", 1),
    ("chatReplyTitleBubble_outgoing: NSColor(0x00a700)", "chatReplyTitleBubble_outgoing: NSColor(0x4f6e52)", 1),
    ("chatReplyTextDisabledBubble_outgoing: NSColor(0x008c09,0.8)",
     "chatReplyTextDisabledBubble_outgoing: NSColor(0x5b7a5e)", 1),
    # The legacy seven name colours (peerName(_:), TelegramChatColorsItems.swift:
    # 16-26: the admin log and the mention list) have two blues and no pink:
    # light blue takes the sage name colour, blue a darker sage.
    ("groupPeerNameCyan: NSColor(0x00c1a6)", "groupPeerNameCyan: NSColor(0x1f8a80)", 1),
    ("groupPeerNameLightBlue: NSColor(0x3ca5ec)", "groupPeerNameLightBlue: NSColor(0x4f6e52)", 1),
    ("groupPeerNameBlue: NSColor(0x3d72ed)", "groupPeerNameBlue: NSColor(0x3f5e42)", 1),
    ("peerAvatarCyanTop: NSColor(0x53edd6)", "peerAvatarCyanTop: NSColor(0x5bcbc4)", 1),
    ("peerAvatarCyanBottom: NSColor(0x28c9b7)", "peerAvatarCyanBottom: NSColor(0x2c9c98)", 1),
    ("peerAvatarBlueTop: NSColor(0x72d5fd)", "peerAvatarBlueTop: NSColor(0x7fa082)", 1),
    ("peerAvatarBlueBottom: NSColor(0x2a9ef1)", "peerAvatarBlueBottom: NSColor(0x5b7a5e)", 1),
    ("bubbleBackgroundHighlight_incoming: NSColor(0xd9f4ff)", "bubbleBackgroundHighlight_incoming: NSColor(0xe3eae2)", 1),
    ("bubbleBackgroundHighlight_outgoing: NSColor(0xc8ffa6)", "bubbleBackgroundHighlight_outgoing: NSColor(0xc5d4c4)", 1),
    ("revealAction_neutral1_background: NSColor(0x4892f2)", "revealAction_neutral1_background: NSColor(0x6f8f72)", 1),
    ("revealAction_accent_background: NSColor(0x2481cc)", "revealAction_accent_background: NSColor(0x5b7a5e)", 1),
    ("focusAnimationColor: NSColor(0x68A8E2)", "focusAnimationColor: NSColor(0x9dbb9f)", 1),
    ("premium: NSColor(0x6B93FF)", "premium: NSColor(0x6f8f72)", 1),
)

# The tinted night: Telegram's blue-greys become Pluma Desktop's night greys
# "with a trace of sage at the same lightness" (palette-night.txt). The
# selected row is #7FA082: its text is the colour on the accent, the palette's
# #131513 on #9DBB9F (SAGE_TEXT_EDITS), which Desktop's #2C3A2D would not carry.
TINTED_NIGHT_EDITS = (
    ("accentList: [PaletteAccentColor(NSColor(0x2ea6ff)),", "accentList: [PaletteAccentColor(NSColor(0x9dbb9f)),", 1),
    ("basicAccent: NSColor(0x2ea6ff)", "basicAccent: NSColor(0x9dbb9f)", 1),
    ("background: NSColor(0x18222d)", "background: NSColor(0x131513)", 1),
    ("text: NSColor(0xffffff)", "text: NSColor(0xe8ece8)", 1),
    ("grayText: NSColor(0xb1c3d5)", "grayText: NSColor(0x9aa29a)", 1),
    ("link: NSColor(0x62bcf9)", "link: NSColor(0xb2ceb4)", 1),
    ("accent: NSColor(0x2ea6ff)", "accent: NSColor(0x9dbb9f)", 1),
    ("grayTransparent: NSColor(0x2f313d, 0.5)", "grayTransparent: NSColor(0x2f322f, 0.5)", 1),
    ("grayUI: NSColor(0x18222d)", "grayUI: NSColor(0x131513)", 1),
    ("darkGrayText: NSColor(0xb1c3d5)", "darkGrayText: NSColor(0x9aa29a)", 1),
    ("accentSelect: NSColor(0x3B6BA5)", "accentSelect: NSColor(0x7fa082)", 1),
    ("selectText: NSColor(0x3D6EA3)", "selectText: NSColor(0x3d5240)", 1),
    ("border: NSColor(0x213040)", "border: NSColor(0x222622)", 1),
    ("grayBackground: NSColor(0x213040)", "grayBackground: NSColor(0x252925)", 1),
    ("grayForeground: NSColor(0x213040)", "grayForeground: NSColor(0x252925)", 1),
    ("grayIcon: NSColor(0xb1c3d5)", "grayIcon: NSColor(0x9aa29a)", 1),
    ("accentIcon: NSColor(0x2ea6ff)", "accentIcon: NSColor(0x9dbb9f)", 1),
    ("badgeMuted: NSColor(0xb1c3d5)", "badgeMuted: NSColor(0x7c847c)", 1),
    ("badge: NSColor(0x2ea6ff)", "badge: NSColor(0x9dbb9f)", 1),
    ("selectMessage: NSColor(0x0F161E)", "selectMessage: NSColor(0x0f110f)", 1),
    ("monospacedPre: NSColor(0x2ea6ff)", "monospacedPre: NSColor(0xb2ceb4)", 1),
    ("monospacedCode: NSColor(0x2ea6ff)", "monospacedCode: NSColor(0xb2ceb4)", 1),
    ("monospacedPreBubble_incoming: NSColor(0xffffff)", "monospacedPreBubble_incoming: NSColor(0xe8ece8)", 1),
    ("monospacedPreBubble_outgoing: NSColor(0xffffff)", "monospacedPreBubble_outgoing: NSColor(0xe8ece8)", 1),
    ("monospacedCodeBubble_incoming: NSColor(0xffffff)", "monospacedCodeBubble_incoming: NSColor(0xe8ece8)", 1),
    ("monospacedCodeBubble_outgoing: NSColor(0xffffff)", "monospacedCodeBubble_outgoing: NSColor(0xe8ece8)", 1),
    ("selectTextBubble_incoming: NSColor(0x3e6b9b)", "selectTextBubble_incoming: NSColor(0x3d5240)", 1),
    ("selectTextBubble_outgoing: NSColor(0x375D8A)", "selectTextBubble_outgoing: NSColor(0x3d5240)", 1),
    ("bubbleBackground_incoming: NSColor(0x1E2C3B)", "bubbleBackground_incoming: NSColor(0x232623)", 1),
    ("bubbleBackground_outgoing: [NSColor(0x416EAD), NSColor(0x3864A0)],", "bubbleBackground_outgoing: [NSColor(0x2c3a2d)],", 1),
    ("bubbleBorder_incoming: NSColor(0x293848)", "bubbleBorder_incoming: NSColor(0x2d312d)", 1),
    ("bubbleBorder_outgoing: NSColor(0x3B6BA5)", "bubbleBorder_outgoing: NSColor(0x36473a)", 1),
    ("grayTextBubble_incoming: NSColor(0xb1c3d5)", "grayTextBubble_incoming: NSColor(0x9aa29a)", 1),
    ("grayTextBubble_outgoing: NSColor(0xEFFAFF, 0.8)", "grayTextBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("grayIconBubble_incoming: NSColor(0xb1c3d5)", "grayIconBubble_incoming: NSColor(0x9aa29a)", 1),
    ("grayIconBubble_outgoing: NSColor(0xb1c3d5)", "grayIconBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("accentIconBubble_incoming: NSColor(0xb1c3d5)", "accentIconBubble_incoming: NSColor(0x9aa29a)", 1),
    ("accentIconBubble_outgoing: NSColor(0xEFFAFF, 0.8)", "accentIconBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("linkBubble_incoming: NSColor(0x62bcf9)", "linkBubble_incoming: NSColor(0xb2ceb4)", 1),
    ("linkBubble_outgoing: NSColor(0xffffff)", "linkBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("textBubble_incoming: NSColor(0xffffff)", "textBubble_incoming: NSColor(0xe8ece8)", 1),
    ("textBubble_outgoing: NSColor(0xffffff)", "textBubble_outgoing: NSColor(0xe8ece8)", 1),
    ("selectMessageBubble: NSColor(0x1E2C3B)", "selectMessageBubble: NSColor(0x232623)", 1),
    ("fileActivityBackground: NSColor(0x2ea6ff, 0.8)", "fileActivityBackground: NSColor(0x9dbb9f, 0.8)", 1),
    ("fileActivityForeground: NSColor(0xffffff)", "fileActivityForeground: NSColor(0x131513)", 1),
    ("fileActivityBackgroundBubble_incoming: NSColor(0xb1c3d5)", "fileActivityBackgroundBubble_incoming: NSColor(0x9dbb9f)", 1),
    ("fileActivityBackgroundBubble_outgoing: NSColor(0xffffff)", "fileActivityBackgroundBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("fileActivityForegroundBubble_incoming: NSColor(0x1E2C3B)", "fileActivityForegroundBubble_incoming: NSColor(0x232623)", 1),
    ("fileActivityForegroundBubble_outgoing: NSColor(0x3B6BA5)", "fileActivityForegroundBubble_outgoing: NSColor(0x2c3a2d)", 1),
    ("waveformBackground: NSColor(0xb1c3d5, 0.7)", "waveformBackground: NSColor(0x9aa29a, 0.7)", 1),
    ("waveformForeground: NSColor(0x2ea6ff, 0.8)", "waveformForeground: NSColor(0x9dbb9f, 0.8)", 1),
    ("waveformBackgroundBubble_incoming: NSColor(0xb1c3d5)", "waveformBackgroundBubble_incoming: NSColor(0x3d453d)", 1),
    ("waveformBackgroundBubble_outgoing: NSColor(0xb1c3d5)", "waveformBackgroundBubble_outgoing: NSColor(0x5c735e)", 1),
    ("waveformForegroundBubble_incoming: NSColor(0xffffff)", "waveformForegroundBubble_incoming: NSColor(0x9dbb9f)", 1),
    ("waveformForegroundBubble_outgoing: NSColor(0xffffff)", "waveformForegroundBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("webPreviewActivity: NSColor(0x62bcf9)", "webPreviewActivity: NSColor(0xb2ceb4)", 1),
    ("webPreviewActivityBubble_incoming: NSColor(0xffffff)", "webPreviewActivityBubble_incoming: NSColor(0x9dbb9f)", 1),
    ("webPreviewActivityBubble_outgoing: NSColor(0xffffff)", "webPreviewActivityBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("chatReplyTitle: NSColor(0x62bcf9)", "chatReplyTitle: NSColor(0xb2ceb4)", 1),
    ("chatReplyTextEnabled: NSColor(0xffffff)", "chatReplyTextEnabled: NSColor(0xe8ece8)", 1),
    ("chatReplyTextDisabled: NSColor(0xb1c3d5)", "chatReplyTextDisabled: NSColor(0x9aa29a)", 1),
    ("chatReplyTitleBubble_incoming: NSColor(0xffffff)", "chatReplyTitleBubble_incoming: NSColor(0x9dbb9f)", 1),
    ("chatReplyTitleBubble_outgoing: NSColor(0xffffff)", "chatReplyTitleBubble_outgoing: NSColor(0xb2ceb4)", 1),
    ("chatReplyTextEnabledBubble_incoming: NSColor(0xffffff)", "chatReplyTextEnabledBubble_incoming: NSColor(0xe8ece8)", 1),
    ("chatReplyTextEnabledBubble_outgoing: NSColor(0xffffff)", "chatReplyTextEnabledBubble_outgoing: NSColor(0xe8ece8)", 1),
    ("chatReplyTextDisabledBubble_incoming: NSColor(0xb1c3d5)", "chatReplyTextDisabledBubble_incoming: NSColor(0x9aa29a)", 1),
    ("chatReplyTextDisabledBubble_outgoing: NSColor(0xb1c3d5)", "chatReplyTextDisabledBubble_outgoing: NSColor(0x9aa29a)", 1),
    ("groupPeerNameCyan: NSColor(0x45e8d1)", "groupPeerNameCyan: NSColor(0x53ccc6)", 1),
    ("groupPeerNameLightBlue: NSColor(0x7ac9ff)", "groupPeerNameLightBlue: NSColor(0x9dbb9f)", 1),
    ("groupPeerNameBlue: NSColor(0x7aa2ff)", "groupPeerNameBlue: NSColor(0xb2ceb4)", 1),
    # The same avatar teal and sage in every theme, as on iOS.
    ("peerAvatarCyanTop: NSColor(0x8bffee)", "peerAvatarCyanTop: NSColor(0x5bcbc4)", 1),
    ("peerAvatarCyanBottom: NSColor(0x6af1e2)", "peerAvatarCyanBottom: NSColor(0x2c9c98)", 1),
    ("peerAvatarBlueTop: NSColor(0x9de3ff)", "peerAvatarBlueTop: NSColor(0x7fa082)", 1),
    ("peerAvatarBlueBottom: NSColor(0x6cc2ff)", "peerAvatarBlueBottom: NSColor(0x5b7a5e)", 1),
    ("bubbleBackgroundHighlight_incoming: NSColor(0x283848)", "bubbleBackgroundHighlight_incoming: NSColor(0x2b302b)", 1),
    ("bubbleBackgroundHighlight_outgoing: NSColor(0x5280AA)", "bubbleBackgroundHighlight_outgoing: NSColor(0x36473a)", 1),
    ("chatDateActive: NSColor(0x18222d)", "chatDateActive: NSColor(0x131513)", 1),
    ("chatDateText: NSColor(0xb1c3d5)", "chatDateText: NSColor(0x9aa29a)", 1),
    ("revealAction_neutral1_background: NSColor(0x007cd6)", "revealAction_neutral1_background: NSColor(0x4f6e52)", 1),
    ("revealAction_accent_background: NSColor(0x007cd6)", "revealAction_accent_background: NSColor(0x4f6e52)", 1),
    ("revealAction_inactive_background: NSColor(0x26384c)", "revealAction_inactive_background: NSColor(0x2f342f)", 1),
    ("chatBackground: NSColor(0x18222d)", "chatBackground: NSColor(0x131513)", 1),
    ("listBackground: NSColor(0x101820)", "listBackground: NSColor(0x0f110f)", 1),
    ("listGrayText: NSColor(0xb1c3d5)", "listGrayText: NSColor(0x9aa29a)", 1),
    ("grayHighlight: NSColor(0x18222d).darker(amount: 0.08),", "grayHighlight: NSColor(0x131513).darker(amount: 0.08),", 1),
    ("focusAnimationColor: NSColor(0x68A8E2)", "focusAnimationColor: NSColor(0x9dbb9f)", 1),
    ("premium: NSColor(0x6B93FF)", "premium: NSColor(0x6f8f72)", 1),
)

# Day: Telegram's blues by value, its greys stay.
DAY_EDITS = (
    ("NSColor(0x2481cc)", "NSColor(0x5b7a5e)", 11),
    ("NSColor(0x4ba3e2)", "NSColor(0x5b7a5e)", 5),
    ("NSColor(0x4c91c7)", "NSColor(0x4f6e52)", 2),
    ("NSColor(0xCCDDEA)", "NSColor(0xd5e1d4)", 1),
    ("NSColor(0x6DA8D6)", "NSColor(0x7fa082)", 1),
    ("[NSColor(0x5097CB), NSColor(0x4889BF)]", "[NSColor(0x6f8f72), NSColor(0x5b7a5e)]", 1),
    ("NSColor(0x4D93C9)", "NSColor(0x5b7a5e)", 1),
    ("NSColor(0xEDF4F9, 0.6)", "NSColor(0xe3eae2, 0.6)", 1),
    ("NSColor(0x5080B0)", "NSColor(0x4f6e52)", 1),
    ("NSColor(0x4892f2)", "NSColor(0x6f8f72)", 1),
    ("NSColor(0x68A8E2)", "NSColor(0x9dbb9f)", 1),
    ("NSColor(0x6B93FF)", "NSColor(0x6f8f72)", 1),
    ("NSColor(0x00c1a6)", "NSColor(0x1f8a80)", 1),
    ("NSColor(0x3ca5ec)", "NSColor(0x4f6e52)", 1),
    ("NSColor(0x3d72ed)", "NSColor(0x3f5e42)", 1),
    ("NSColor(0x53edd6)", "NSColor(0x5bcbc4)", 1),
    ("NSColor(0x28c9b7)", "NSColor(0x2c9c98)", 1),
    ("NSColor(0x72d5fd)", "NSColor(0x7fa082)", 1),
    ("NSColor(0x2a9ef1)", "NSColor(0x5b7a5e)", 1),
)

# Night: the accent family in the night sage; its purple-greys stay.
NIGHT_EDITS = (
    ("NSColor(0x0088FF)", "NSColor(0x9dbb9f)", 13),
    ("accentSelect: NSColor(0x1A6CC0)", "accentSelect: NSColor(0x7fa082)", 1),
    ("bubbleBorder_outgoing: NSColor(0x1A6CC0)", "bubbleBorder_outgoing: NSColor(0x36473a)", 1),
    ("fileActivityForegroundBubble_outgoing: NSColor(0x1A6CC0)", "fileActivityForegroundBubble_outgoing: NSColor(0x2c3a2d)", 1),
    ("[NSColor(0x1A6EC2), NSColor(0x155DB0)]", "[NSColor(0x2c3a2d)]", 1),
    ("NSColor(0x9BBDD8)", "NSColor(0xb2ceb4)", 5),
    ("NSColor(0x4DA6FF)", "NSColor(0xb2ceb4)", 1),
    ("NSColor(0x45e8d1)", "NSColor(0x53ccc6)", 1),
    ("NSColor(0x7ac9ff)", "NSColor(0x9dbb9f)", 1),
    ("NSColor(0x7aa2ff)", "NSColor(0xb2ceb4)", 1),
    ("NSColor(0x53edd6)", "NSColor(0x5bcbc4)", 1),
    ("NSColor(0x28c9b7)", "NSColor(0x2c9c98)", 1),
    ("NSColor(0x72d5fd)", "NSColor(0x7fa082)", 1),
    ("NSColor(0x2a9ef1)", "NSColor(0x5b7a5e)", 1),
    ("NSColor(0x68A8E2)", "NSColor(0x9dbb9f)", 1),
    ("NSColor(0x6B93FF)", "NSColor(0x6f8f72)", 1),
    # The highlight of an outgoing bubble and the accent swipe action, as in
    # the tinted night.
    ("bubbleBackgroundHighlight_outgoing : NSColor(0x2A5A90)", "bubbleBackgroundHighlight_outgoing : NSColor(0x36473a)", 1),
    ("revealAction_accent_background: NSColor(0x1A5CA0)", "revealAction_accent_background: NSColor(0x4f6e52)", 1),
)

# (name, head, edits).
PALETTE_BLOCKS = (
    ("Day Classic", DAY_CLASSIC_HEAD, DAY_CLASSIC_EDITS),
    ("the tinted night", TINTED_NIGHT_HEAD, TINTED_NIGHT_EDITS),
    ("Day", DAY_HEAD, DAY_EDITS),
    ("Night", NIGHT_HEAD, NIGHT_EDITS),
)
PALETTE_HEADER_OLD = "\npublic let whitePalette = ColorPalette("
PALETTE_HEADER = ("\n// pluma: the palette \"graphite and sage\" of task 017 in the built-in themes; Day Classic and the\n"
                  "// tinted night (the defaults) in full, Day and Night by their accent.\n"
                  "public let whitePalette = ColorPalette(")
# System (systemPalette, ColorPalette.swift:3013-3155) takes its accent family
# from macOS (MojavePalette overrides accent, link and the bubbles' colours) and
# stays; its focus ring and Premium colour are fixed, as in the other palettes,
# and become the palette's.
SYSTEM_EDITS = (
    (COLOR_PALETTE,
     "                            focusAnimationColor: NSColor(0x68A8E2),\n"
     "                            premium: NSColor(0x6B93FF),\n"
     "                            vibrant: NSColor(0x808080, 0.1)\n",
     "                            focusAnimationColor: NSColor(0x9dbb9f),\n"
     "                            premium: NSColor(0x6f8f72),\n"
     "                            vibrant: NSColor(0x808080, 0.1)\n", 1),
)
# Telegram's blues of the four palettes; none may be left in their literals
# but in the swatches after the first, Telegram's other accents, which stay
# selectable.
PALETTE_BLUES = ("2481cc", "2ea6ff", "0088ff", "4ba3e2", "4c91c7", "3ca7fe", "62bcf9", "68a8e2", "6b93ff", "72d5fd",
                 "2a9ef1", "53edd6", "28c9b7", "9de3ff", "6cc2ff", "8bffee", "6af1e2", "2a5a90", "1a5ca0")
FIRST_SWATCH = re.compile(r"accentList: \[PaletteAccentColor\(NSColor\((0x[0-9a-fA-F]{6})\)(\)|, \[[^\]]*\]\))")
BASIC_ACCENT = re.compile(r"basicAccent: NSColor\((0x[0-9a-fA-F]{6})\)")


# --- Text on Night's sage ------------------------------------------------------
#
# The colour on a fill (onFillColor, ColorPalette.swift:897-903) gives the text
# of a selected row (underSelectedColor, 869-874) and the check of the verified
# badge (Appearance.swift:1311-1313). By APCA #9DBB9F gives white (45.5 on
# white, just above the threshold of 45, and not stable across colour spaces);
# Pluma's iOS app puts the palette's #131513 on it (NIGHT_SAGE_TEXT). NSColor.rgb
# reads deviceRGB components (Colors.swift:438-448) and NSColor(0x9dbb9f) is made
# in deviceRGB (Colors.swift:57-61), so the comparison is exact.
SAGE_TEXT_EDITS = (
    (COLOR_PALETTE,
     "        let onBlack = abs(apcaContrast(text: black, background: fill))\n"
     "        return onWhite < 45 && onBlack > onWhite + 15 ? black : white\n",
     "        let onBlack = abs(apcaContrast(text: black, background: fill))\n"
     "        // pluma: the palette's #131513 on Night's sage #9DBB9F, as its text, not white or black (task 017).\n"
     "        if fill.rgb == 0x9dbb9f {\n"
     "            return NSColor(0x131513)\n"
     "        }\n"
     "        return onWhite < 45 && onBlack > onWhite + 15 ? black : white\n", 1),
    # The upstream test of the text on the accent (MonochromePaletteTests.swift:
    # 89-91) expects white in the four palettes; Pluma's night palettes carry
    # #131513.
    (PALETTE_TESTS,
     "        for palette in [whitePalette, dayClassicPalette, nightAccentPalette, darkPalette] {\n"
     "            XCTAssertEqual(palette.underSelectedColor.argb, 0xffffffff, palette.name)\n"
     "        }\n",
     "        for palette in [whitePalette, dayClassicPalette] {\n"
     "            XCTAssertEqual(palette.underSelectedColor.argb, 0xffffffff, palette.name)\n"
     "        }\n"
     "        // pluma: Night's sage carries the palette's #131513 (task 017).\n"
     "        for palette in [nightAccentPalette, darkPalette] {\n"
     "            XCTAssertEqual(palette.underSelectedColor.argb, 0xff131513, palette.name)\n"
     "        }\n", 1),
    # Loom's text on an accent badge (community.view.loom, community.edit.loom,
    # calendar.modal.loom) goes by lightness: white on #9DBB9F (0.70). The
    # entry ends its line in the dictionary literal (LoomUIContextExtensions
    # .swift:106).
    (LOOM_CONTEXT,
     '"badgeOnAccent": colors.accent.lightness > 0.8 ? .black : .white,\n',
     '"badgeOnAccent": colors.accent.rgb == 0x9dbb9f ? NSColor(0x131513) : (colors.accent.lightness > 0.8 ? .black : .white), '
     "// pluma: the palette's #131513 on Night's sage (task 017)\n", 1),
)

# Pluma's tests of the palettes, beside upstream's in the same test target.
PLUMA_PALETTE_TESTS_TEXT = """import XCTest
import AppKit
@testable import ColorPalette

// pluma: the palette "graphite and sage" of task 017 in the built-in themes.
final class PlumaPaletteTests: XCTestCase {
    func testTheDefaultThemesAreSage() {
        XCTAssertEqual(dayClassicPalette.basicAccent.argb, 0xff5b7a5e)
        XCTAssertEqual(dayClassicPalette.accent.argb, 0xff5b7a5e)
        XCTAssertEqual(dayClassicPalette.link.argb, 0xff4f6e52)
        XCTAssertEqual(dayClassicPalette.textBubble_outgoing.argb, 0xff1f2e20)
        XCTAssertEqual(nightAccentPalette.basicAccent.argb, 0xff9dbb9f)
        XCTAssertEqual(nightAccentPalette.accent.argb, 0xff9dbb9f)
        XCTAssertEqual(nightAccentPalette.link.argb, 0xffb2ceb4)
        XCTAssertEqual(nightAccentPalette.background.argb, 0xff131513)
        XCTAssertEqual(whitePalette.basicAccent.argb, 0xff5b7a5e)
        XCTAssertEqual(darkPalette.basicAccent.argb, 0xff9dbb9f)
    }

    func testTheFirstSwatchIsTheBarePalette() {
        for palette in [dayClassicPalette, nightAccentPalette, whitePalette, darkPalette] {
            XCTAssertEqual(palette.accentList.first?.accent.argb, palette.basicAccent.argb, palette.name)
        }
        XCTAssertNil(dayClassicPalette.accentList.first?.messages)
    }

    func testTheIdentityColoursAreTealAndSage() {
        for palette in [dayClassicPalette, nightAccentPalette, whitePalette, darkPalette] {
            XCTAssertEqual(palette.peerColors(4).top.argb, 0xff5bcbc4, palette.name)
            XCTAssertEqual(palette.peerColors(4).bottom.argb, 0xff2c9c98, palette.name)
            XCTAssertEqual(palette.peerColors(5).top.argb, 0xff7fa082, palette.name)
            XCTAssertEqual(palette.peerColors(5).bottom.argb, 0xff5b7a5e, palette.name)
        }
        XCTAssertEqual(PeerNameColors.defaultSingleColors[4]?.main.argb, 0xff1f8a80)
        XCTAssertEqual(PeerNameColors.defaultSingleColors[5]?.main.argb, 0xff4f6e52)
        XCTAssertEqual(PeerNameColors.defaultValue.darkColors[4]?.main.argb, 0xff53ccc6)
        XCTAssertEqual(PeerNameColors.defaultValue.darkColors[5]?.main.argb, 0xff9dbb9f)
    }

    func testTheTextOnTheSage() {
        XCTAssertEqual(nightAccentPalette.onFillColor(NSColor(0x9dbb9f)).argb, 0xff131513)
        XCTAssertEqual(nightAccentPalette.underSelectedColor.argb, 0xff131513)
        XCTAssertEqual(darkPalette.underSelectedColor.argb, 0xff131513)
        XCTAssertEqual(dayClassicPalette.onFillColor(NSColor(0x5b7a5e)).argb, 0xffffffff)
        XCTAssertEqual(dayClassicPalette.underSelectedColor.argb, 0xffffffff)
    }
}
"""


# --- Telegram's blue in the static colours -------------------------------------
#
# NSColor.link, .accent, .accentSelect and .blueFill (and .badge, which returns
# .blueFill) are fixed colours for code that does not read the palette and for
# the time before a theme exists: the default theme of LoomNative
# (PresentationTheme.swift:24), the input's default quote colour
# (ChatInputTextView.swift:1987), the Instant View's link fallback
# (InstantPageV2View.swift:1384). Two copies: Colors.swift:274-279, 310-313,
# 352-356 and TGColor.swift:192-197, 228-231, 270-273. The static .accentIcon
# (0x0f8fe4) has no caller and stays.
STATIC_COLOR_EDITS = (
    ("    static var link:NSColor {\n        return .colorFromRGB(rgbValue: 0x2481cc)\n",
     "    static var link:NSColor {\n        return .colorFromRGB(rgbValue: 0x4f6e52) // pluma: the palette's links (task 017)\n", 1),
    ("    static var accent:NSColor {\n        return .colorFromRGB(rgbValue: 0x2481cc)\n",
     "    static var accent:NSColor {\n        return .colorFromRGB(rgbValue: 0x5b7a5e) // pluma: sage (task 017)\n", 1),
    ("            return colorFromRGB(rgbValue: 0x4c91c7)\n",
     "            return colorFromRGB(rgbValue: 0x5b7a5e) // pluma: sage (task 017)\n", 1),
    ("            return colorFromRGB(rgbValue: 0x4ba3e2)\n",
     "            return colorFromRGB(rgbValue: 0x5b7a5e) // pluma: sage (task 017)\n", 1),
)
STATIC_EDITS = tuple((rel, old, new, count) for rel in (COLORS, TG_COLOR) for old, new, count in STATIC_COLOR_EDITS)


# --- The default chat background ----------------------------------------------
#
# The built-in wallpaper is a pattern bundled with the app
# (WallpaperImages.swift:22-34) over Telegram's four-point green gradient
# (TelegramPresentationTheme.swift:370-372). As Pluma Desktop (UI_POLISH_EDITS),
# the pattern stays over the gradient of Pluma's Web K in the same points. The
# .builtin wallpaper is stored without colours (AccountContext.swift:1324-1327),
# so no saved wallpaper needs a migration. It shows in bubble mode only
# (TelegramPresentationTheme.swift:554-569); a fresh install shows the
# palette's chatBackground.
WALLPAPER_SWIFT_OLD = "colors: [0xdbddbb, 0x6ba587, 0xd5d88d, 0x88b884].map { .init(argb: $0) }"
WALLPAPER_SWIFT = "colors: [0xd5ddd3, 0x8fa992, 0xc9d4c5, 0xa3b8a4].map { .init(argb: $0) }"
WALLPAPER_EDITS = (
    (PRESENTATION_THEME, WALLPAPER_SWIFT_OLD, WALLPAPER_SWIFT, 1),
    # The thumbnail of the built-in wallpaper (WallpaperImages.swift:58).
    (WALLPAPER_IMAGES, WALLPAPER_SWIFT_OLD, WALLPAPER_SWIFT, 1),
    # Its tile in the picker (WallpaperPickerLoomLibrary.swift:72-73).
    (WALLPAPER_PICKER,
     '                return ["#dbddbb", "#6ba587", "#d5d88d", "#88b884"]\n',
     '                return ["#d5ddd3", "#8fa992", "#c9d4c5", "#a3b8a4"] // pluma: Pluma\'s default wallpaper (task 118)\n', 1),
    # The preview of a gift's message (stars.gift.add_message.loom:62).
    (GIFT_MESSAGE,
     '    Wallpaper(colors: ["#dbddbb", "#6ba587", "#d5d88d", "#88b884"]).fillWidth().fillHeight()\n',
     '    Wallpaper(colors: ["#d5ddd3", "#8fa992", "#c9d4c5", "#a3b8a4"]).fillWidth().fillHeight()\n', 1),
)


# --- People's identity colours ------------------------------------------------
#
# Of Telegram's seven colours (0 red, 1 orange, 2 violet, 3 green, 4 cyan,
# 5 blue, 6 pink, by id % 7), blue becomes the palette's sage and cyan a teal;
# the other five stay (the owner's rule; iOS IDENTITY_COLOURS, Desktop
# IDENTITY_COLORS). The letter avatars come from the palettes (peerAvatar*,
# above). The name colours come from PeerNameColors.defaultSingleColors while
# the server lists none (PeerNamesColor.swift:46-72) and from the core's map
# for colours listed without values (ManagedPeerColorUpdates.swift, patched by
# the core mode). The app never asked for the dark name colour
# (PeerColorExtensions.swift:20-23, CoreTypeExtensions.swift:23, whose dark
# defaults to false), so dark themes showed the light ones; Telegram's blue
# reads on #18222D, Pluma's #4F6E52 does not on #131513.
IDENTITY_EDITS = (
    (PEER_NAMES,
     "            4: Colors(main: NSColor(rgb: 0x309eba)),\n"
     "            5: Colors(main: NSColor(rgb: 0x368ad1)),\n",
     "            4: Colors(main: NSColor(rgb: 0x1f8a80)), // pluma: teal\n"
     "            5: Colors(main: NSColor(rgb: 0x4f6e52)), // pluma: sage\n", 1),
    (PEER_NAMES,
     "            colors: defaultSingleColors,\n            darkColors: [:],\n",
     "            colors: defaultSingleColors,\n"
     "            // pluma: Pluma's cyan and blue have colours of their own in dark themes.\n"
     "            darkColors: [\n"
     "                4: Colors(main: NSColor(rgb: 0x53ccc6)),\n"
     "                5: Colors(main: NSColor(rgb: 0x9dbb9f))\n"
     "            ],\n", 1),
    (PEER_COLOR_EXT,
     "        case let .preset(value):\n            return colors.get(value)\n",
     "        case let .preset(value):\n"
     "            return colors.get(value, dark: isDark) // pluma: dark themes take the dark name colours (task 017)\n", 1),
    # Most callers take get(_:) without dark: (ChatCompactChrome.swift:422,
    # ChatPresentationUtils.swift:395, ChatInputView.swift:1051, StoryInput.swift:
    # 135 and others; none passes it). `theme` is public (AppearanceGlobal.swift:30).
    (CORE_TYPE_EXT,
     "    func get(_ color: PeerNameColor, dark: Bool = false) -> Colors {\n",
     "    // pluma: dark themes take the dark name colours, as Telegram's iOS app does (task 017).\n"
     "    func get(_ color: PeerNameColor, dark: Bool = theme.colors.isDark) -> Colors {\n", 1),
    # The fallback for a colour the app has none for (iOS NAME_FALLBACK).
    (CORE_TYPE_EXT,
     "            return PeerNameColors.defaultSingleColors[5]!\n",
     "            // pluma: dark themes take blue's dark colour (Pluma's sage has one).\n"
     "            return dark ? (PeerNameColors.defaultValue.darkColors[5] ?? PeerNameColors.defaultSingleColors[5]!) "
     ": PeerNameColors.defaultSingleColors[5]!\n", 1),
)
# Telegram's seven name colours with Pluma's 4 and 5.
IDENTITY_NAMES = (0xcc5049, 0xd67722, 0x955cdb, 0x40a920, 0x1f8a80, 0x4f6e52, 0xc7508b)


# --- The verified badge -------------------------------------------------------
#
# The rosette is drawn from the palette (Appearance.swift:580-631, 999-1000,
# 1311-1314): the accent with the colour on it, and the selected row's colours.
# With the palettes above it is sage with a white check in the light themes and
# #9DBB9F with #131513 in the night ones, as iOS task 080. An upstream colour of
# its own must stop the build.
VERIFIED_CALLS = (
    "verifyDialog: { generateDialogVerify(background: palette.onFillColor(palette.basicAccent), "
    "foreground: palette.basicAccent, reversed: true) },",
    "verifyDialogActive: { generateDialogVerify(background: selectedRowVerifiedCheck, "
    "foreground: selectedRowVerifiedStar, reversed: true) },",
    "verify_dialog_left: { generateDialogVerifyLeft(background: palette.onFillColor(palette.basicAccent), "
    "foreground: palette.basicAccent, reversed: true) },",
    "verify_dialog_active_left: { generateDialogVerifyLeft(background: selectedRowVerifiedCheck, "
    "foreground: selectedRowVerifiedStar, reversed: true) },",
)
VERIFIED_COLOURS = (
    "    let selectedRowVerifiedStar = palette.hasSubtleListSelection ? palette.listSelectionText : "
    "palette.underSelectedColor\n",
    "    let selectedRowVerifiedCheck = palette.hasSubtleListSelection ? "
    "palette.onFillColor(palette.listSelectionText) : palette.accentIcon\n",
)
VERIFIED_DEFINITIONS = (
    "func generateDialogVerify(background: NSColor, foreground: NSColor, reversed: Bool = false) -> CGImage {\n",
    "func generateDialogVerifyLeft(background: NSColor, foreground: NSColor, reversed: Bool = false) -> CGImage {\n",
)


# --- Premium's gradient ---------------------------------------------------------
#
# The owner's decision of 2026-11-21 (task 118; iOS PREMIUM_SHADES): each of
# Telegram's Premium colours becomes a sage shade by its hue, so every gradient
# and list of perks keeps its order:
#   reds, oranges, yellows  #3A4A3C     pinks, crimsons   #4F6E52
#   violets, purples        #5B7A5E     blues             #6F8F72
#   cyans, greens           #7FA082
# Telegram Stars keep their gold. The star's textures (Resources/premium) are
# pictures and stay, as on iOS. PremiumBadgeImages.swift:23 has the lock's
# gradient in a branch no caller takes (every generatePremium passes color:).
PREMIUM_GRADIENT_OLD = '["#6B93FF", "#976FFF", "#E46ACE"]'
PREMIUM_GRADIENT = '["#6F8F72", "#5B7A5E", "#4F6E52"]'
PREMIUM_GRADIENT_LOWER_OLD = '.gradient(colors: ["#6b93ff", "#976fff", "#e46ace"], angle: 0)'
PREMIUM_GRADIENT_LOWER = '.gradient(colors: ["#6f8f72", "#5b7a5e", "#4f6e52"], angle: 0)'
PREMIUM_LOCK_OLD = '.gradient(colors: ["#F977CC", "#1391FF"], start: [0, 0], end: [1, 1])'
PREMIUM_LOCK = '.gradient(colors: ["#4F6E52", "#6F8F72"], start: [0, 0], end: [1, 1])'
_ENTERTAINMENT_LOOM = "packages/EntertainmentUI/Sources/EntertainmentUI/Loom/"
PREMIUM_EDITS = (
    # The one constant behind the Loom tokens premiumAccent, premiumViolet,
    # premiumGradientStart/End (LoomUIContextExtensions.swift:101, 111-113) and
    # every Swift caller of premiumGradient.
    (GRADIENT_DRAWING,
     "public let premiumGradient = [NSColor(rgb: 0x6B93FF), NSColor(rgb: 0x976FFF), NSColor(rgb: 0xE46ACE)]\n",
     "public let premiumGradient = [NSColor(rgb: 0x6F8F72), NSColor(rgb: 0x5B7A5E), NSColor(rgb: 0x4F6E52)] "
     "// pluma: Premium in the palette (task 118)\n", 1),
    # The boost badge (Appearance.swift:81).
    (APPEARANCE,
     "        let colors: [CGColor] = [NSColor(rgb: 0x9076FF).cgColor, NSColor(rgb: 0xB86DEA).cgColor]\n",
     "        let colors: [CGColor] = [NSColor(rgb: 0x5B7A5E).cgColor, NSColor(rgb: 0x5B7A5E).cgColor] "
     "// pluma: the boosts in the palette (task 118)\n", 1),
    (PREMIUM_LOOM + "premium.boarding.loom", PREMIUM_GRADIENT_OLD, PREMIUM_GRADIENT, 1),
    (PREMIUM_LOOM + "premium.limit.loom", PREMIUM_GRADIENT_OLD, PREMIUM_GRADIENT, 2),
    (PREMIUM_LOOM + "premium.features.loom", PREMIUM_GRADIENT_OLD, PREMIUM_GRADIENT, 2),
    # The slideshow's dot.
    (PREMIUM_LOOM + "premium.features.loom", 'on: "#976FFF",', 'on: "#5B7A5E",', 1),
    (PREMIUM_LOOM + "premium.privacy_upsell.loom", '.background("#6B93FF")', '.background("#6F8F72")', 1),
    ("packages/StarsUI/Sources/StarsUI/Loom/stars.giftsabout.loom", PREMIUM_GRADIENT_OLD, PREMIUM_GRADIENT, 1),
    ("packages/ChannelSettingsUI/Sources/ChannelSettingsUI/Loom/channel.visibility.loom",
     '    let gradient = ["#6B93FF", "#976FFF", "#E46ACE"]\n', '    let gradient = ["#6F8F72", "#5B7A5E", "#4F6E52"]\n', 1),
    ("packages/InactiveChannelsUI/Sources/InactiveChannelsUI/Loom/channel.inactive.loom",
     '    let gradient = ["#6B93FF", "#976FFF", "#E46ACE"]\n', '    let gradient = ["#6F8F72", "#5B7A5E", "#4F6E52"]\n', 1),
    ("packages/AvatarEditorUI/Sources/AvatarEditorUI/Loom/avatar.constructor.loom",
     PREMIUM_GRADIENT_LOWER_OLD, PREMIUM_GRADIENT_LOWER, 1),
    (_ENTERTAINMENT_LOOM + "entertainment.panel.loom", PREMIUM_GRADIENT_LOWER_OLD, PREMIUM_GRADIENT_LOWER, 1),
    (_ENTERTAINMENT_LOOM + "entertainment.emojies.loom", PREMIUM_GRADIENT_LOWER_OLD, PREMIUM_GRADIENT_LOWER, 1),
    (_ENTERTAINMENT_LOOM + "stickers.set.loom", PREMIUM_GRADIENT_LOWER_OLD, PREMIUM_GRADIENT_LOWER, 1),
    ("packages/BoostUI/Sources/BoostUI/Loom/boosts.overview.loom",
     '.gradient(colors: ["#9076ff", "#bc6de8"]', '.gradient(colors: ["#5b7a5e", "#5b7a5e"]', 1),
    # The lock on Premium's app icons and themes (settings.appearance.loom:219,
    # widget.appicon.loom:17), pink to blue: shown only when locked, which
    # Premium for everyone (ADR 0041) leaves rare, but Premium's colours.
    (PREMIUM_LOCK_SITES[0], PREMIUM_LOCK_OLD, PREMIUM_LOCK, 1),
    (PREMIUM_LOCK_SITES[1], PREMIUM_LOCK_OLD, PREMIUM_LOCK, 1),
    # The business perks written in fractions (PremiumBoardingValues.swift:
    # 323-336): #007AFF, #AC64F3, #EF6922, #E95D44, #F2822A, #E79519, #676BFF.
    (PREMIUM_VALUES, "NSColor(red: 0, green: 0.478, blue: 1, alpha: 1)", "NSColor(rgb: 0x6F8F72)", 1),
    (PREMIUM_VALUES, "NSColor(red: 0.675, green: 0.392, blue: 0.953, alpha: 1)", "NSColor(rgb: 0x5B7A5E)", 1),
    (PREMIUM_VALUES, "NSColor(red: 0.937, green: 0.412, blue: 0.133, alpha: 1)", "NSColor(rgb: 0x3A4A3C)", 1),
    (PREMIUM_VALUES, "NSColor(red: 0.914, green: 0.365, blue: 0.267, alpha: 1)", "NSColor(rgb: 0x3A4A3C)", 1),
    (PREMIUM_VALUES, "NSColor(red: 0.949, green: 0.51, blue: 0.165, alpha: 1)", "NSColor(rgb: 0x3A4A3C)", 1),
    (PREMIUM_VALUES, "NSColor(red: 0.906, green: 0.584, blue: 0.098, alpha: 1)", "NSColor(rgb: 0x3A4A3C)", 1),
    (PREMIUM_VALUES, "NSColor(red: 0.404, green: 0.42, blue: 1, alpha: 1)", "NSColor(rgb: 0x6F8F72)", 1),
    # The icon of high-quality media among the extra perks
    # (PremiumBoardingExtraFeatures.swift:162).
    (PREMIUM_EXTRA, ".precomposed(NSColor(0x9A64EE))", ".precomposed(NSColor(0x5B7A5E))", 1),
    # The star's sparkles: the scene (Resources/premium/star2.scn) colours them
    # purple and the tap's explosion spreads their hue
    # (PremiumStarSceneView.swift:177, 266-268); iOS PREMIUM_EDITS.
    (PREMIUM_STAR,
     "        self.sceneView.scene = scene\n        self.sceneView.delegate = self\n",
     "        self.sceneView.scene = scene\n        self.sceneView.delegate = self\n"
     "        // pluma: the sparkles in the palette from the first frame, not the scene's purple, and without a spread\n"
     "        // of hue that would take them out of it (task 118).\n"
     "        if let particleSystem = scene.rootNode.childNode(withName: \"particles\", recursively: false)?"
     ".particleSystems?.first {\n"
     "            particleSystem.particleColor = NSColor(rgb: 0x5b7a5e)\n"
     "            particleSystem.particleColorVariation = SCNVector4(0.0, 0.03, 0.035, 0.0)\n"
     "        }\n", 1),
    (PREMIUM_STAR,
     "            particleSystem?.particleColorVariation = SCNVector4(0.15, 0.2, 0.35, 0.3)\n",
     "            particleSystem?.particleColorVariation = SCNVector4(0.0, 0.03, 0.035, 0.0) "
     "// pluma: no spread of hue (task 118)\n", 1),
)

# The colours of iOS PREMIUM_SHADES that the Mac has, and the Mac's own
# (d6593e, e54837, 7861ff, 4e8aea, 4397ea, 51c736, 5ed429, 5a78ff, 5ba0ff,
# 9377ff, cf579a, db5887, db496f) placed by the same rule of hue.
PREMIUM_SHADES = (
    ("3A4A3C", ("ef6922", "d6593e", "e95a2c", "e74e33", "e54837", "e3433c", "e95d44", "f2822a")),
    ("4F6E52", ("db374b", "cb3e6d", "bc4395", "c456ae", "cf579a", "db5887", "db496f")),
    ("5B7A5E", ("ab4ac4", "9b4fed", "7861ff", "8958ff", "9377ff", "ac64f3")),
    ("6F8F72", ("676bff", "4e8aea", "5b79ff", "4492ff", "4397ea", "429bd5", "5a78ff", "5ba0ff", "798aff")),
    ("7FA082", ("41a6a5", "3eb26d", "3dbd4a", "51c736", "5ed429")),
)
PREMIUM_PLUMA = {telegram: pluma for pluma, colors in PREMIUM_SHADES for telegram in colors}
# (file, ((Telegram's colour as upstream writes it, its literals there), ...)):
# every 0x literal of these colours in these files is a perk's.
PREMIUM_RECOLOR = (
    # gradient(_:) of the perks (PremiumBoardingValues.swift:296-321) and the
    # last of businessGradient (335).
    (PREMIUM_VALUES, (
        ("ef6922", 1), ("D6593E", 1), ("e95a2c", 1), ("e74e33", 1), ("e54837", 1), ("e3433c", 1),
        ("db374b", 1), ("cb3e6d", 1), ("bc4395", 1),
        ("ab4ac4", 1), ("9b4fed", 1), ("7861ff", 1), ("8958ff", 1),
        ("676bff", 1), ("4e8aea", 1), ("5b79ff", 1), ("4492ff", 1), ("4397ea", 1), ("429bd5", 1), ("5a78ff", 1),
        ("41a6a5", 1), ("3eb26d", 1), ("3dbd4a", 1), ("51c736", 1), ("5ed429", 1))),
    # The limits' colours (PremiumBoardingDoubleItem.swift:98-120).
    (PREMIUM_DOUBLE, (
        ("5ba0ff", 1), ("798aff", 1), ("9377ff", 1), ("ac64f3", 1), ("c456ae", 1), ("cf579a", 1), ("db5887", 1),
        ("db496f", 1), ("e95d44", 1), ("f2822a", 1))),
)
HEX_LITERAL = re.compile(r"\b0x([0-9A-Fa-f]{6})\b")
# Premium's Telegram colours written otherwise: none may be left in the files
# of PREMIUM_EDITS and PREMIUM_RECOLOR.
PREMIUM_TELEGRAM = ("6b93ff", "976fff", "e46ace", "9076ff", "b86dea", "bc6de8", "9a64ee", "f977cc", "1391ff")


# --- Telegram's blue outside the themes ---------------------------------------
#
# iOS APP_COLOR_EDITS and Desktop task 118: defaults of Loom screens, the
# Done of the media editors, the Instant View's themes, the QR screen, the
# crash-recovery window, the ring of an unseen story, the icon of a file.
STORY_RING_OLD = ("NSColor(rgb: 0x34C76F)", "NSColor(rgb: 0x3DA1FD)")
STORY_RING = ("NSColor(rgb: 0x9dbb9f)", "NSColor(rgb: 0x4f6e52)")
# (file, literals of each colour of the ring there).
STORY_RING_SITES = (
    ("packages/AvatarUI/Sources/AvatarUI/AvatarStoryIndicatorComponent.swift", 2),
    ("packages/ChatUI/Sources/ChatUI/ChatHeaderTitlePartsLoom.swift", 2),
    ("packages/ChatUI/Sources/ChatUI/ChatCompactStoryMentionItem.swift", 1),
    ("packages/PeerInfoUI/Sources/PeerInfoUI/PeerInfoHeadRingLoomLibrary.swift", 1),
)
BLUE_EDITS = (
    # The Loom framework's own defaults: the ring of an unseen story
    # (LoomUI/StoryRing.swift:5, as STORY_RING_SITES in the app) and the
    # accent of its light and dark themes (LoomUI/Theme.swift:97, 105), which
    # screens without a theme of the app's palette draw with.
    ("packages/Loom/Sources/LoomUI/StoryRing.swift",
     "    static let basicColors: [CGColor] = [LoomTheme.rgb(0x34C76F), LoomTheme.rgb(0x3DA1FD)]\n",
     "    static let basicColors: [CGColor] = [LoomTheme.rgb(0x9DBB9F), LoomTheme.rgb(0x4F6E52)] // pluma: sage (task 118)\n", 1),
    ("packages/Loom/Sources/LoomUI/Theme.swift", '"accent": rgb(0x2481cc), "accentText": rgb(0xffffff),',
     '"accent": rgb(0x5b7a5e), "accentText": rgb(0xffffff),', 1),
    ("packages/Loom/Sources/LoomUI/Theme.swift", '"accent": rgb(0x3e88f7), "accentText": rgb(0xffffff),',
     '"accent": rgb(0x9dbb9f), "accentText": rgb(0xffffff),', 1),
    # Default states of Loom screens, which the Swift side sets from the theme
    # (stars.gift.add_message.loom:35, qr.studio.loom:26,
    # instantPage.article.loom:26-28).
    (GIFT_MESSAGE, '        "sendColor": "#2481cc",\n', '        "sendColor": "#5b7a5e",\n', 1),
    (QR_LOOM, '    "panelAccent": "#2481cc",\n', '    "panelAccent": "#5b7a5e",\n', 1),
    (INSTANT_ARTICLE, '    "linkColor": "#007ee5",\n', '    "linkColor": "#4f6e52",\n', 1),
    (INSTANT_ARTICLE, '    "codeHeaderBg": "#007ee533",\n', '    "codeHeaderBg": "#4f6e5233",\n', 1),
    # The ink of a QR theme without colours (QrStudioLook.swift:79-83; iOS's
    # ChatQrCodeScreen default).
    (QR_LOOK, "            return QrStudioColor(rgb: 0x3E88F7).ink\n",
     "            return QrStudioColor(rgb: 0x5B7A5E).ink // pluma: sage (task 118)\n", 1),
    # The glow of the crash-recovery window (recovery.window.loom:1).
    (CRASH_LOOM, 'state glow = ["#2481cc33", "#2481cc00"]\n', 'state glow = ["#5b7a5e33", "#5b7a5e00"]\n', 1),
    # The link span of the save modal (SaveModalLoomLibrary.swift:26).
    ("packages/GalleryUI/Sources/GalleryUI/SaveModalLoomLibrary.swift",
     '                        span["color"] = .string("#2481cc")\n',
     '                        span["color"] = .string("#4f6e52") // pluma: the palette\'s links (task 017)\n', 1),
    # Done of the dark editors in the night sage, as iOS's media editor
    # (avatar.editimage.loom:282, imagecanvas.editcontrols.loom:81, the pill
    # and check of media.image_canvas.loom:385, 610, stories.creation.loom:1258).
    ("packages/AvatarEditorUI/Sources/AvatarEditorUI/Loom/avatar.editimage.loom",
     '                        .color("#2ea6ff")\n', '                        .color("#9dbb9f")\n', 1),
    ("packages/ImageCanvasUI/Sources/ImageCanvasUI/Loom/imagecanvas.editcontrols.loom",
     'color: "#2ea6ff", width: 75, height: 40)', 'color: "#9dbb9f", width: 75, height: 40)', 1),
    (IMAGE_CANVAS, '"#3e88f7"', '"#9dbb9f"', 2),
    ("packages/StoriesUI/Sources/StoriesUI/Loom/stories.creation.loom",
     'radius: 18.0, enabled: true, tint: "#0a84ff",', 'radius: 18.0, enabled: true, tint: "#9dbb9f",', 1),
    # The Instant View's themes (InstantPageTheme.swift:151, 236-244, 302-343;
    # iOS _INSTANT_PAGE_LIGHT and its dark themes).
    (INSTANT_THEME, "    linkColor: NSColor(rgb: 0x007ee5),\n", "    linkColor: NSColor(rgb: 0x4f6e52),\n", 1),
    (INSTANT_THEME, "    linkHighlightColor: NSColor(rgb: 0x007ee5, alpha: 0.07),\n",
     "    linkHighlightColor: NSColor(rgb: 0x4f6e52, alpha: 0.07),\n", 1),
    (INSTANT_THEME, "    panelAccentColor: NSColor(rgb: 0x007ee5),\n", "    panelAccentColor: NSColor(rgb: 0x5b7a5e),\n", 1),
    (INSTANT_THEME, "    linkColor: NSColor(rgb: 0x5ac8fa),\n", "    linkColor: NSColor(rgb: 0xb2ceb4),\n", 2),
    (INSTANT_THEME, "    linkHighlightColor: NSColor(rgb: 0x5ac8fa, alpha: 0.13),\n",
     "    linkHighlightColor: NSColor(rgb: 0xb2ceb4, alpha: 0.13),\n", 1),
    (INSTANT_THEME, "    linkHighlightColor: NSColor(rgb: 0x5ac8fa, alpha: 0.2),\n",
     "    linkHighlightColor: NSColor(rgb: 0xb2ceb4, alpha: 0.2),\n", 1),
    (INSTANT_THEME, "    panelAccentColor: NSColor(rgb: 0x54b9f8),\n", "    panelAccentColor: NSColor(rgb: 0x9dbb9f),\n", 1),
    (INSTANT_THEME, "    panelAccentColor: NSColor(rgb: 0x50b6f3),\n", "    panelAccentColor: NSColor(rgb: 0x9dbb9f),\n", 1),
    (INSTANT_THEME, "checkboxFill: NSColor = NSColor(rgb: 0x007aff),", "checkboxFill: NSColor = NSColor(rgb: 0x5b7a5e),", 1),
    # The "hidden" fact of the Hidden Space widget's intro
    # (widget.hiddenspace.loom:36); Hidden Space ships in version 1.
    ("packages/WidgetUI/Sources/WidgetUI/Loom/widget.hiddenspace.loom", 'tint: "#007AFF",', 'tint: "#5B7A5E",', 1),
    # A story in the channel's statistics: the ring below, upstream's order
    # (channel.statistics.loom).
    ("packages/StatisticsUI/Sources/StatisticsUI/Loom/channel.statistics.loom",
     '["#3da1fd", "#34c76f"]', '["#4f6e52", "#9dbb9f"]', 1),
    # The icon of a file of no known extension (FileExtensionThumbnail.swift:12,
    # its only use at 96; iOS _FILE_ICON_BLUE).
    (FILE_ICON, "private let blueColors: (UInt32, UInt32) = (0x60b0e8, 0x4597d1)\n",
     "private let blueColors: (UInt32, UInt32) = (0x9dbb9f, 0x5b7a5e) "
     "// pluma: sage, as Telegram's blue file icon on iOS (task 118)\n", 1),
) + tuple(
    # The ring of an unseen story (AvatarStoryIndicatorComponent.swift:178,
    # 503-504; ChatHeaderTitlePartsLoom.swift:407, 420;
    # ChatCompactStoryMentionItem.swift:57; PeerInfoHeadRingLoomLibrary.swift:14):
    # iOS storyUnseenColors outside the themes (_STORY_UNSEEN), one ring in light
    # and dark as upstream's. The close friends' green and the live red stay.
    (rel, old, new, count) for rel, count in STORY_RING_SITES for old, new in zip(STORY_RING_OLD, STORY_RING)
)

# Upstream's tests of the ring take its colours from the code they test; they
# follow the edit (ChatHeaderTitlePartsLoomTests.swift:169,
# PeerInfoHeadRingLoomTests.swift:60).
STORY_RING_TEST_EDITS = (
    ("packages/ChatUI/Tests/ChatUITests/ChatHeaderTitlePartsLoomTests.swift",
     "[NSColor(rgb: 0x34C76F).loomSRGBHex, NSColor(rgb: 0x3DA1FD).loomSRGBHex]",
     "[NSColor(rgb: 0x9dbb9f).loomSRGBHex, NSColor(rgb: 0x4f6e52).loomSRGBHex]", 1),
    ("packages/PeerInfoUI/Tests/PeerInfoUITests/PeerInfoHeadRingLoomTests.swift",
     'XCTAssertEqual(record["colors"], .list([.string("#34c76fff"), .string("#3da1fdff")]))\n',
     'XCTAssertEqual(record["colors"], .list([.string("#9dbb9fff"), .string("#4f6e52ff")])) '
     "// pluma: the ring in the palette (task 118)\n", 1),
)

# Telegram's blues that may not be left in the app's sources, and where they
# stay, with how often (iOS TELEGRAM_BLUES): colours the user picks for
# drawing, and features that are not reachable in version 1 (the on-device
# helper's studio, the wallet). #if DEBUG files are skipped as a whole once
# checked to be so; chart and storage categories use other blues.
SOURCE_BLUES = ("2481cc", "2ea6ff", "4ba3e2", "4c91c7", "3ca7fe", "68a8e2", "62bcf9", "007ee5", "3e88f7", "0a84ff",
                "3da1fd", "34c76f", "dbddbb", "60b0e8", "6b93ff", "976fff", "e46ace")
SOURCE_ROOTS = ("packages", "Telegram-Mac", "TelegramShare")
SOURCE_SUFFIXES = (".swift", ".loom", ".m", ".mm", ".h", ".c", ".cpp")
DEBUG_ONLY = ("packages/ChatUI/Sources/ChatUI/ChatReadingMotionLab.swift", "Telegram-Mac/app/LoomParityLab.swift")
BLUE_KEPT = {
    # System's base values (ColorPalette.swift:3028-3093): MojavePalette takes
    # accent, link and the bubbles' accents from macOS; basicAccent and badge
    # stay upstream's in that theme (decision D4 of the spec). And a palette
    # upstream keeps in a comment (3157).
    (COLOR_PALETTE, "2ea6ff"): 10,
    (COLOR_PALETTE, "4ba3e2"): 1,
    # Drawing colours the user picks (EditImageCanvasModel.swift:129,
    # media.image_canvas.loom:51, StoryCreationRendering.swift:68).
    ("packages/ImageCanvasUI/Sources/ImageCanvasUI/EditImageCanvasModel.swift", "0a84ff"): 1,
    ("packages/ImageCanvasUI/Sources/ImageCanvasUI/Loom/media.image_canvas.loom", "0a84ff"): 1,
    ("packages/StoriesUI/Sources/StoriesUI/StoryCreationRendering.swift", "0a84ff"): 1,
    # The studio of the on-device helper (Dictator), left out of version 1.
    ("packages/AssistantStudio/Sources/AssistantStudio/StudioLoomScreen.swift", "2481cc"): 3,
    ("packages/AssistantStudio/Sources/AssistantStudio/StudioLoomScreen.swift", "2ea6ff"): 3,
    # The wallet, not offered (wallet_available is off on Pluma).
    ("packages/WalletUI/Sources/WalletUI/WalletCollectibleDetailsLoomLibrary.swift", "2481cc"): 1,
    # The Loom framework's own tools, which no screen of the app shows: the
    # examples of its language reference (DocCatalog.swift 733-857, hex
    # strings in parameter summaries), the demo gallery (no target of the
    # app links LoomGalleryDemos) and the syntax colours of its source
    # editor (LoomTools/Editor/EditorTheme.swift).
    ("packages/Loom/Sources/LoomCompiler/DocCatalog.swift", "2481cc"): 1,
    ("packages/Loom/Sources/LoomCompiler/DocCatalog.swift", "3e88f7"): 3,
    ("packages/Loom/Sources/LoomGalleryDemos/GalleryCharts.swift", "3e88f7"): 6,
    ("packages/Loom/Sources/LoomGalleryDemos/GalleryPages.swift", "2481cc"): 1,
    ("packages/Loom/Sources/LoomTools/Editor/EditorTheme.swift", "2481cc"): 7,
    ("packages/Loom/Sources/LoomTools/Editor/EditorTheme.swift", "2ea6ff"): 6,
    ("packages/Loom/Sources/LoomTools/Editor/EditorTheme.swift", "4c91c7"): 2,
    # The named colour "blue" of Loom's dark theme (Theme.swift:107) is
    # Apple's systemBlue, which screens ask for by name, not the accent.
    ("packages/Loom/Sources/LoomUI/Theme.swift", "0a84ff"): 1,
}


# --- Helpers ---------------------------------------------------------------------

def _block_span(text, rel, head):
    if text.count(head) != 1:
        raise PatchError(f"{rel}: {text.count(head)} occurrences of {head.strip()!r}, expected 1; upstream changed it")
    start = text.index(head)
    end = text.find(PALETTE_TAIL, start + len(head))
    if end < 0:
        raise PatchError(f"{rel}: no end of the literal {head.strip()!r}; upstream changed it")
    return start, end


def _replace_in_block(tree, rel, head, edits):
    """Applies (old, new, count) edits inside one palette literal, each count
    taken in the literal as the edits before it left it."""
    text = tree.read(rel)
    start, end = _block_span(text, rel, head)
    block = text[start:end]
    for old, new, count in edits:
        found = block.count(old)
        if found != count:
            raise PatchError(f"{rel}: {found} occurrences of {old!r} in {head.strip()!r}, expected {count}; "
                             "upstream changed it")
        block = block.replace(old, new)
    tree.write(rel, text[:start] + block + text[end:])


def _premium_shade(color):
    pluma = PREMIUM_PLUMA[color.lower()]
    return pluma.upper() if color.isupper() else pluma.lower()


def _recolor(tree, rel, colors):
    """Replaces every 0x literal of a Premium colour of Telegram's in rel by its
    shade, checking how many of each there are."""
    text = tree.read(rel)
    expected = dict(colors)
    found = {}

    def recolor(m):
        color = m.group(1)
        if color.lower() not in PREMIUM_PLUMA:
            return m.group(0)
        found[color] = found.get(color, 0) + 1
        return "0x" + _premium_shade(color)

    new = HEX_LITERAL.sub(recolor, text)
    if found != expected:
        raise PatchError(f"{rel}: Premium's colours {sorted(found.items())}, expected {sorted(expected.items())}; "
                         "upstream changed them")
    tree.write(rel, new)


def _source_files(tree):
    """The app's own sources: no tests, no symbolic links (each file once)."""
    for root in SOURCE_ROOTS:
        base = tree.path(root)
        if not base.is_dir():
            raise PatchError(f"{root}: missing; not a full checkout of the app")
        for p in sorted(base.rglob("*")):
            if p.is_symlink() or not p.is_file() or p.suffix not in SOURCE_SUFFIXES:
                continue
            rel = p.relative_to(tree.root).as_posix()
            if any(part == "Tests" or part.endswith("Tests") for part in rel.split("/")[:-1]):
                continue
            yield rel


def _all_edits():
    return (SYSTEM_EDITS + SAGE_TEXT_EDITS + STATIC_EDITS + WALLPAPER_EDITS + IDENTITY_EDITS + PREMIUM_EDITS + BLUE_EDITS
            + STORY_RING_TEST_EDITS)


# --- Patch -----------------------------------------------------------------------

def patch(tree, c):
    for _, head, edits in PALETTE_BLOCKS:
        _replace_in_block(tree, COLOR_PALETTE, head, edits)
    tree.replace(COLOR_PALETTE, PALETTE_HEADER_OLD, PALETTE_HEADER, 1)
    for rel, old, new, count in _all_edits():
        tree.replace(rel, old, new, count)
    for rel, colors in PREMIUM_RECOLOR:
        _recolor(tree, rel, colors)
    if tree.exists(PLUMA_PALETTE_TESTS):
        raise PatchError(f"{PLUMA_PALETTE_TESTS}: already there; upstream has a file of that name")
    tree.write(PLUMA_PALETTE_TESTS, PLUMA_PALETTE_TESTS_TEXT)


# --- Verify ----------------------------------------------------------------------

def verify_edits(tree):
    """Each edit's text is where the patch put it, as often as it put it, and
    the upstream text it replaced is gone unless the replacement keeps it."""
    expected = {}
    for rel, old, new, count in _all_edits():
        expected[(rel, new)] = expected.get((rel, new), 0) + count
    for rel, old, new, count in _all_edits():
        if old not in new and tree.count(rel, old) != 0:
            raise PatchError(f"{rel}: upstream's {old.strip()[:70]!r} is back")
    recolored = {rel for rel, _ in PREMIUM_RECOLOR}
    for (rel, new), count in expected.items():
        # The recolouring of a perk list may write the same shade again.
        found = tree.count(rel, new)
        if found < count if rel in recolored else found != count:
            raise PatchError(f"{rel}: {found} occurrences of {new.strip()[:70]!r}, expected {count}")


def verify_palettes(tree):
    text = tree.read(COLOR_PALETTE)
    if text.count(PALETTE_HEADER) != 1:
        raise PatchError(f"{COLOR_PALETTE}: the palette's header is not before Day")
    for name, head, edits in PALETTE_BLOCKS:
        start, end = _block_span(text, COLOR_PALETTE, head)
        block = text[start:end]
        # Several edits may write the same value, so the upstream text of each
        # must be gone as well: a value left by another edit hides a lost one.
        expected = {}
        for old, new, count in edits:
            expected[new] = expected.get(new, 0) + count
            if old in block:
                raise PatchError(f"{COLOR_PALETTE}: upstream's {old!r} is back in {name}")
        for new, count in expected.items():
            if block.count(new) < count:
                raise PatchError(f"{COLOR_PALETTE}: {name} has fewer than {count} of {new!r}")
        swatch = FIRST_SWATCH.search(block)
        basic = BASIC_ACCENT.search(block)
        if not swatch or not basic or swatch.group(1).lower() != basic.group(1).lower():
            raise PatchError(f"{COLOR_PALETTE}: the first swatch of {name} is not its basicAccent")
        if name in ("Day Classic", "the tinted night") and swatch.group(2) != ")":
            raise PatchError(f"{COLOR_PALETTE}: the first swatch of {name} has message colours of its own")
        # Telegram's other accents stay selectable: the accent list is checked
        # by its first swatch only.
        fields = [line for line in block.lower().split("\n") if "accentlist:" not in line]
        for blue in PALETTE_BLUES:
            if any(blue in line for line in fields) or blue in swatch.group(0).lower():
                raise PatchError(f"{COLOR_PALETTE}: Telegram's blue {blue} is still in {name}")


def verify_identity(tree):
    names = tree.read(PEER_NAMES)
    found = re.search(r"public static var defaultSingleColors: \[Int32: Colors\] \{\n        return \[\n(.*?)\n        \]\n",
                      names, re.S)
    if not found:
        raise PatchError(f"{PEER_NAMES}: no table of the seven name colours; upstream changed it")
    table = re.findall(r"(\d): Colors\(main: NSColor\(rgb: 0x([0-9a-f]{6})\)\)", found.group(1))
    if [(int(i), int(v, 16)) for i, v in table] != list(enumerate(IDENTITY_NAMES)):
        raise PatchError(f"{PEER_NAMES}: the seven name colours are not Telegram's with Pluma's cyan and blue")
    if not re.search(r"darkColors: \[\n\s+4: Colors\(main: NSColor\(rgb: 0x53ccc6\)\),\n"
                     r"\s+5: Colors\(main: NSColor\(rgb: 0x9dbb9f\)\)\n\s+\],", names):
        raise PatchError(f"{PEER_NAMES}: Pluma's cyan and blue have no dark colours")
    ext = tree.read(CORE_TYPE_EXT)
    if ("dark: Bool = theme.colors.isDark" not in ext
            or re.search(r"\n\s+return PeerNameColors\.defaultSingleColors\[5\]!\n", ext)):
        raise PatchError(f"{CORE_TYPE_EXT}: dark themes do not take the dark name colours")
    colors = tree.read(PEER_COLOR_EXT)
    if "colors.get(value, dark: isDark)" not in colors or "colors.get(value)\n" in colors:
        raise PatchError(f"{PEER_COLOR_EXT}: dark themes do not take the dark name colours")


def verify_verified_badge(tree):
    text = tree.read(APPEARANCE)
    for s in VERIFIED_CALLS + VERIFIED_COLOURS + VERIFIED_DEFINITIONS:
        if text.count(s) != 1:
            raise PatchError(f"{APPEARANCE}: {s.strip()[:70]!r} is not there once; the verified badge may not "
                             "take the palette's colours")
    uses = len(re.findall(r"\bgenerateDialogVerify(?:Left)?\(", text))
    if uses != len(VERIFIED_CALLS) + len(VERIFIED_DEFINITIONS):
        raise PatchError(f"{APPEARANCE}: {uses} uses of generateDialogVerify, expected "
                         f"{len(VERIFIED_CALLS) + len(VERIFIED_DEFINITIONS)}; a badge with colours of its own")
    if "        if fill.rgb == 0x9dbb9f {\n            return NSColor(0x131513)\n" not in tree.read(COLOR_PALETTE):
        raise PatchError(f"{COLOR_PALETTE}: the check of the badge on Night's sage is not #131513")


def verify_premium(tree):
    for rel, colors in PREMIUM_RECOLOR:
        text = tree.read(rel)
        left = sorted({m.lower() for m in HEX_LITERAL.findall(text)} & set(PREMIUM_PLUMA))
        if left:
            raise PatchError(f"{rel}: Premium's colour 0x{left[0]} of Telegram's is still there")
        shades = {}
        for color, count in colors:
            shades[_premium_shade(color)] = shades.get(_premium_shade(color), 0) + count
        for shade, count in shades.items():
            if len(re.findall(rf"\b0x{shade}\b", text)) < count:
                raise PatchError(f"{rel}: fewer than {count} literals of 0x{shade}, Pluma's shade of Premium's colours")
    if "NSColor(red:" in tree.read(PREMIUM_VALUES):
        raise PatchError(f"{PREMIUM_VALUES}: a perk's colour in fractions is Telegram's")
    for rel in sorted({rel for rel, _, _, _ in PREMIUM_EDITS} | {rel for rel, _ in PREMIUM_RECOLOR}):
        text = tree.read(rel).lower()
        for color in PREMIUM_TELEGRAM:
            if color in text:
                raise PatchError(f"{rel}: Premium's colour {color} of Telegram's is still there")


def verify_blues(tree):
    """No Telegram blue of SOURCE_BLUES in the app's sources but the kept ones."""
    for rel in DEBUG_ONLY:
        text = tree.read(rel)
        if not text.startswith("#if DEBUG\n") or not text.rstrip().endswith("#endif"):
            raise PatchError(f"{rel}: no longer #if DEBUG as a whole; its colours would ship")
    found = {}
    for rel in _source_files(tree):
        if rel in DEBUG_ONLY:
            continue
        text = tree.read(rel).lower()
        for blue in SOURCE_BLUES:
            n = text.count(blue)
            if n:
                found[(rel, blue)] = n
    if found != BLUE_KEPT:
        extra = sorted(set(found.items()) - set(BLUE_KEPT.items()))
        gone = sorted(set(BLUE_KEPT.items()) - set(found.items()))
        raise PatchError(f"Telegram's colours in the sources: {extra[:6]} not expected; {gone[:6]} expected, not found")


def verify_tests(tree):
    if not tree.exists(PLUMA_PALETTE_TESTS) or tree.read(PLUMA_PALETTE_TESTS) != PLUMA_PALETTE_TESTS_TEXT:
        raise PatchError(f"{PLUMA_PALETTE_TESTS}: not Pluma's tests of the palette")


def verify(tree, c):
    verify_edits(tree)
    verify_palettes(tree)
    verify_identity(tree)
    verify_verified_badge(tree)
    verify_premium(tree)
    verify_blues(tree)
    verify_tests(tree)
