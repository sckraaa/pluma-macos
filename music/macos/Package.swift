// swift-tools-version:5.9

// The Music section of Pluma (ADR 0077 of the server repository): its screens,
// its player and its library. ci/area_music.py copies this package, music/macos
// of pluma-macos, to packages/PlumaMusicUI and links it to the Telegram target,
// so that the app's build compiles it.
import PackageDescription

let package = Package(
    name: "PlumaMusicUI",
    platforms: [.macOS(.v10_13)],
    products: [
        .library(name: "PlumaMusicUI", targets: ["PlumaMusicUI"]),
    ],
    targets: [
        .target(
            name: "PlumaMusicUI",
            path: "Sources/PlumaMusicUI"),
    ]
)
