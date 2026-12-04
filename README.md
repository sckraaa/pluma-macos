# Pluma for macOS

Builds of the official native Telegram app for macOS ([TelegramMessenger/telegram-macos](https://github.com/TelegramMessenger/telegram-macos)) for a [Pluma](https://github.com/sckraaa/pluma) server, a self-hosted Telegram-compatible server. This project is not affiliated with Telegram.

The repository holds no copy of the app's code. CI fetches the upstream commit pinned in [`upstream.env`](upstream.env), patches it with [`ci/patch.py`](ci/patch.py) and builds it. Every edit must match the upstream source exactly, so a changed upstream stops the build instead of producing a half-patched app.
