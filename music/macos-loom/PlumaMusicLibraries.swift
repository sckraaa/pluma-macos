import LoomCore

// pluma: the functions the documents of the Music section call (ADR 0077 of the server repository, section 11). They are
// implemented in PlumaMusicUI, by screen; an item is named by its key: "track:1", "album:2", "artist:3", "playlist:4",
// "mix:mix_deeper", "chart:chart_cis", "station:3", "library:tracks".
extension LoomTelegramLibraries {
    public static let plumaMusic = LoomLibrary(name: "plumaMusic", summary: "The Music section: what it shows, what plays of it and what the account has saved.", functions: [
        LoomFunction("home", kind: .source, access: .app, summary: "Source: the home screen: its state (loading, ready, empty or failed), the featured cards and the shelves."),
        LoomFunction("library", kind: .source, access: .app, summary: "Source: what was added to the library last."),
        LoomFunction("search", ["query", "tab", "attempt"], parameterTypes: ["string", "int", "int"], kind: .source, access: .app, summary: "Source: the results of a query by the tab of their kind; an empty query gives none. A new attempt asks again."),
        LoomFunction("suggestions", ["query"], parameterTypes: ["string"], kind: .source, access: .app, summary: "Source: the ways to go on with a query that is being typed."),
        LoomFunction("recentSearches", kind: .source, access: .app, summary: "Source: the queries searched for lately, the last first."),
        LoomFunction("playback", kind: .source, access: .app, summary: "Source: the id of the section's track in the app's player and whether it waits, plays or is paused."),
        LoomFunction("starting", kind: .source, access: .app, summary: "Source: the key of the station whose radio is being made, or an empty string."),
        LoomFunction("profile", kind: .source, access: .app, summary: "Source: the account's avatar."),
        LoomFunction("details", kind: .source, access: .app, summary: "Source: the page this screen shows: an album, an artist, a playlist, a mix, a chart, a list of the library or the history."),
        LoomFunction("pageBar", kind: .source, access: .app, summary: "Source: the buttons of the page's navigation bar."),
        LoomFunction("ownPlaylists", kind: .source, access: .app, summary: "Source: the account's own playlists, to add tracks to."),
        LoomFunction("menu", ["key", "list"], parameterTypes: ["string", "string"], access: .app, returnType: "[any]", summary: "The items of the menu of an item; list names the list it is shown in."),
        LoomFunction("pick", ["action", "key", "list"], parameterTypes: ["string", "string", "string"], kind: .action, access: .app, summary: "Runs an action of menu on an item."),
        LoomFunction("open", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Opens the page of an item; a station begins to play."),
        LoomFunction("play", ["key", "list"], parameterTypes: ["string", "string"], kind: .action, access: .app, summary: "Plays a list from a track on; the track that plays is paused or goes on."),
        LoomFunction("playAll", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Plays an item from its beginning."),
        LoomFunction("shuffleAll", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Plays an item in a random order."),
        LoomFunction("toggleSaved", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Puts an item into the library or takes it out."),
        LoomFunction("remember", ["query"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Keeps a query among the recent ones."),
        LoomFunction("clearRecent", kind: .action, access: .app, summary: "Forgets the recent queries."),
        LoomFunction("retry", ["what"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Asks again for home, library, page or picker after a failure."),
        LoomFunction("loadMore", ["what"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Asks for the next page of search, page or picker."),
        LoomFunction("openProfile", kind: .action, access: .app, summary: "Opens the account's own profile."),
        LoomFunction("newPlaylist", kind: .action, access: .app, summary: "Shows the form of a new playlist and opens it once it is made."),
        LoomFunction("newPlaylistWithTracks", ["event"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Shows the form of a new playlist with the tracks being added; runs on <event>(true) once it is made."),
        LoomFunction("savePlaylist", ["event", "title", "about"], parameterTypes: ["string", "string", "string"], kind: .action, access: .app, summary: "Saves the form of a playlist; runs on <event>(done, field), field naming the text the server refused."),
        LoomFunction("addTo", ["event", "key"], parameterTypes: ["string", "string"], kind: .action, access: .app, summary: "Adds the tracks to a playlist; runs on <event>(done)."),
        LoomFunction("move", ["from", "to"], parameterTypes: ["int", "int"], kind: .action, access: .app, summary: "Moves a track of the page's own playlist; runs on orderFailed() when it was not saved."),
        LoomFunction("clearHistory", kind: .action, access: .app, summary: "Clears the listening history."),
    ])
}
