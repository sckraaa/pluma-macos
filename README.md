# Pluma for macOS

Builds of the official native Telegram app for macOS ([TelegramMessenger/telegram-macos](https://github.com/TelegramMessenger/telegram-macos)) for a [Pluma](https://github.com/sckraaa/pluma) server, a self-hosted Telegram-compatible server. This project is not affiliated with Telegram.

The repository holds no copy of the app's code. CI fetches the upstream commit pinned in [`upstream.env`](upstream.env), patches it with [`ci/patch.py`](ci/patch.py) and builds it. Every edit must match the upstream source exactly, so a changed upstream stops the build instead of producing a half-patched app.

## The Music section

The section (task 128 of the server repository, its ADR 0077) is not kept in the patch's Python; its sources are the files of [`music`](music), which [`ci/area_music.py`](ci/area_music.py) copies into the checkout, so that the app's build compiles them; a file there that does not compile fails the build of CI:

- [`music/macos`](music/macos): the Swift package `PlumaMusicUI`, copied to `packages/` and linked to the Telegram target as upstream links NewsUI. The screens are Loom documents (`Sources/PlumaMusicUI/Loom`), as upstream's are, with their fixtures (`*.mock.json`) and tests (`*.test.loom`); the Swift beside them reads the server and answers the documents. In a window of two columns the section's parts and playlists stand where the list of the chats does (`pluma.music.sidebar`), its pages where a chat does, with the player floating over them (`PlumaMusicWindow`); a window of one column shows `pluma.music.main` alone.
- `music/macos-player`: the queue of the section in the app's own player, a file of upstream's AudioPlayerCore, as the queue of a profile's music is; `music/macos-player-tests` its tests.
- `music/macos-loom`: the declarations of the functions the documents call, a file of LoomTelegram.
- `music/macos-chat`: a track, an album or a playlist in a chat (the bubble, the card, what it says in the list of the chats) and "Music" of the paperclip, files of ChatUI.
- `music/macos-share`: what the app's window "Share" sends of the section, with the moment a track begins at, a file of ShareUI.
- `music/macos-settings`: who sees what a person listens to, a file of SettingsUI.

[`ci/area_music_edits.py`](ci/area_music_edits.py) has the edits of upstream's files that let them in: the section's tab stands in the slot of News, between the chats and the settings, while the server's app config says `pluma_music` and the build declares the capability; the Contacts tab leaves the bar once, when the section comes (Settings, General puts it back); the bar over the chats and its list show the queue. [`ci/area_music_chat.py`](ci/area_music_chat.py) has those of the chats: messages with music, the paperclip, the window "Share", the line about what a person listens to, its privacy, and the bar's cover and forward button. A track of the section plays at one speed, so the bar has no speed button for it.

The texts are keys of [`music/strings.json`](music/strings.json), the table of the five clients' keys (`Pluma.Music.*` here) and texts, which go into the English strings; other languages come with the server's language pack. The table and [`ci/music.py`](ci/music.py) are the same in the repositories of the five clients (`ci/music_test.py` compares them with the checkouts `PLUMA_CLIENT_REPOS` names); `ci/music.py` checks the files and the table before and after the copy: the client speaks only to Pluma, so a URL or IP address anywhere in a file, or a host name in a string, fails the patch (Pluma's own addresses would be listed in `ALLOWED_HOSTS`, empty for now); a kind of file the check has no reader for has no place there. Its tests also fail when the name of the engine behind the section appears anywhere in this repository.

A document is checked and drawn without the app in a patched checkout: `tools/loom/loom check pluma.music.main`, `loom test pluma.music.main`, `loom shot pluma.music.main --all <dir>`.

The schema of Pluma's own constructors and the section's part of the core come with the core patch of pluma-ios, at `PLUMA_IOS_REF` of [`upstream.env`](upstream.env); [`ci/area_music_core.py`](ci/area_music_core.py) stops the build when that core does not have every line of [`music/schema/pluma_own.tl`](music/schema/pluma_own.tl), the server's file. It also makes the app and its share extension say in the params of `initConnection` what they read: `pluma_cdn`, large files over HTTPS from the server's CDN, in every build, and `pluma_music`, the section's constructors, where `PLUMA_MUSIC` of [`config/app.env`](config/app.env) lets it: `dev`, only builds for the development server, as now; `release`, every build, once the section is open to all.

## Releases

A push to `main` or a manual run builds the release of the app for the server the repository variables name; a pull request, and a run without those variables, builds the Debug app for the development server of [`config/dev`](config/dev) as before (artifact `telegram-macos-dev`). The release is Telegram's Stable build of the pinned upstream (`ci/build.sh release`: upstream's `buildbox/archive-release.sh` with the `STABLE` condition, for Apple silicon and Intel, then `buildbox/verify-build.sh`), renamed to `Pluma.app` and checked by `ci/release.py check` (identity, feed, update key, version). It leaves the job unsigned and encrypted for the owner (age), as the artifact `pluma-macos`. The job `release` then signs it ([Signing](#signing)), and for `main` hands it to the releases service of the server (`ci/publish.sh`, `POST /dl/upload` with `RELEASES_UPLOAD_TOKEN`, as Pluma Desktop's) as the platform `macos`, which this app took over from Pluma Desktop (ADR 0035 of the server repository, addendum of 2026-12-09).

A release is `<version>.<build>`, for example `13.4.0.00012`: upstream's `CFBundleShortVersionString` and the run number of the build, zero-padded to five digits. The build is also the second part of `CFBundleVersion` (`283641.12`), which Sparkle orders updates by. One release is three files:

- `Pluma-<version>.dmg`, the installer: the site's download button and `/dl/macos/latest` give it;
- `Pluma-<version>.zip`, the update archive the app's Sparkle installs, served at `/dl/macos/<version>/Pluma-<version>.zip`;
- `versions.xml`, the feed: one item for the release, with the archive's address, length and EdDSA signature, `sparkle:version` (the `CFBundleVersion`) and `sparkle:minimumSystemVersion` (the app's `LSMinimumSystemVersion`), and at its end a signature of the whole feed. The server serves the feed of the current release at `/dl/macos/versions.xml`, which the app reads (`SUFeedURL`).

`ci/package.sh update` makes the archive and the feed (`ci/release.py feed`) and signs both with Sparkle's own `sign_update`, built from the Sparkle the app embeds, which reads the private update key on its standard input. `ci/release.py verify` then checks them as the installed app will: the feed's signature in the form the app reads, the archive's signature, both against the key the app carries (`SUPublicEDKey`), the address, length and versions. `ci/publish.sh` checks once more before it uploads. `ci/release_test.py` covers the checks, the feed and its verification with a throwaway key.

The update key is Pluma's own Ed25519 key pair for this app. Its public half is `PLUMA_SPARKLE_PUBLIC_KEY` in [`config/app.env`](config/app.env), which a release build needs (the patch refuses one without it); its private half, base64 of the 32-byte seed, is the secret `PLUMA_SPARKLE_PRIVATE_KEY` of the `release` environment. A new key pair locks every installed app out of updates.

The repository variables of a release build: `PLUMA_SERVER_IPV4`, `PLUMA_SERVER_PORT`, `PLUMA_RSA_PUBLIC_KEY` (and optionally `PLUMA_SERVER_IPV6`, `PLUMA_EDGE_WS_URLS`), as `ci/configure.sh server` takes them; `PLUMA_TEAM_ID`, the Apple team that signs the app, which prefixes its App Group; `PLUMA_AGE_RECIPIENT`, the owner's age public key. The artifacts are read with the age key:

```sh
gh run download <run id> -R sckraaa/pluma-macos -n pluma-macos-release
for f in *.age; do age -d -i pluma.agekey -o "${f%.age}" "$f"; done
shasum -a 256 -c *.sha256
```

## Release notes

`release/notes.en.txt` and `release/notes.ru.txt` are what the update window and the site say about the next release. Every pull request that changes the app writes them anew, in both languages and in the words of the people who use it; while the previous text is not released yet, it is extended instead. `ci/notes.sh` checks it on every pull request. A change nobody can notice ends its last commit with `Release-notes: none`.

## Signing

The job `release` runs in the environment `release`, which holds the keys and waits for the owner's approval (*Review deployments* in the run). It decrypts the build and:

1. `ci/sign.sh` signs the app with the Developer ID Application certificate, inside out, each piece with the hardened runtime and a secure timestamp, never with `--deep`: Sparkle's `Autoupdate` and `Updater.app` and the update helper `Contents/Helpers/TelegramUpdateDelta`; then upstream's `buildbox/xpc-services.py` signs the frameworks and libraries and each XPC service with its own sandbox entitlements; then the share extension with `TelegramShare.entitlements` and the app with `Telegram-Mac.entitlements` (both written by the patch: the app without the sandbox and without restricted entitlements, so it needs no provisioning profile). The certificate's team must be the team of the app's App Group (`PLUMA_TEAM_ID`). The signature is checked with `codesign --verify --deep --strict`, `xpc-services.py verify` and `ci/release.py signatures`, which reads every Mach-O file of the app. The signed app goes into Pluma's DMG (`ci/package.sh dmg`, the window of [`brand/dmg`](brand/dmg), as Pluma Desktop's), signed with its own identifier (`chat.pluma.mac.dmg`). What the signing needs of the checkout (the entitlements, `xpc-services.py`, `sign_update`) comes from the build job in `signing-kit.tar.gz`.
2. `ci/notarize.sh` has Apple notarize the DMG with the app inside (`notarytool` with the API key), waits up to an hour, staples the ticket to the DMG and to the app, and checks both with Gatekeeper (`spctl`): notarized Developer ID code. When Apple has not answered within the hour, the job fails and names the submission; running the job again signs and submits again.
3. `ci/package.sh update` makes and signs the update archive and the feed of the stapled app ([Releases](#releases)).

Its artifact `pluma-macos-release` holds the DMG, the archive, the feed and the signed app, encrypted for the owner.

The secrets of the environment `release`:
- `PLUMA_DEVELOPER_ID_P12`, `PLUMA_DEVELOPER_ID_PASSWORD`: the Developer ID Application certificate with its key, a PKCS#12 file in base64, and its password (the same as Pluma Desktop's);
- `PLUMA_NOTARY_KEY`, `PLUMA_NOTARY_KEY_ID`, `PLUMA_NOTARY_ISSUER_ID`: an App Store Connect API team key with the access *Developer* (the `.p8` file in base64), its key id and the issuer id;
- `PLUMA_SPARKLE_PRIVATE_KEY`: the private update key ([Releases](#releases));
- `PLUMA_AGE_IDENTITY`: the age key that decrypts the build;
- `RELEASES_UPLOAD_TOKEN`: the releases service's upload token (`teamgramd/deploy/releases/put-token.sh` of the server repository sets it).

`ci/sign.sh` runs on a GitHub runner only: it puts a keychain of its own on the user's search list.
