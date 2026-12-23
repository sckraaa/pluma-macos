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
        LoomFunction("hints", ["query"], parameterTypes: ["string"], kind: .source, access: .app, summary: "Source: what is meant by the beginning of a word: cards of artists and albums, and tracks."),
        LoomFunction("transfers", kind: .source, access: .app, summary: "Source: moving music from other services: the services with a sign-in, the one that is being read, whether a link is being sent, and the lists on their way or here."),
        LoomFunction("startTransfer", ["event", "link"], parameterTypes: ["string", "string"], kind: .action, access: .app, summary: "Moves a playlist or an album by its link; runs on <event>(done)."),
        LoomFunction("chooseTransferFile", kind: .action, access: .app, summary: "Asks for a file with lists and moves them."),
        LoomFunction("signIn", ["service"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Moves the whole library of a service the person signs in to in the browser."),
        LoomFunction("submitQuery", ["text"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Shows the results of the query of the column's search field."),
        LoomFunction("recentSearches", kind: .source, access: .app, summary: "Source: the queries searched for lately, the last first."),
        LoomFunction("playback", kind: .source, access: .app, summary: "Source: the id of the section's track in the app's player and whether it waits, plays or is paused."),
        LoomFunction("starting", kind: .source, access: .app, summary: "Source: the key of the station whose radio is being made, or an empty string."),
        LoomFunction("profile", kind: .source, access: .app, summary: "Source: the account's avatar."),
        LoomFunction("details", kind: .source, access: .app, summary: "Source: the page this screen shows: an album, an artist, a playlist, a mix, a chart, a list of the library or the history."),
        LoomFunction("pageBar", kind: .source, access: .app, summary: "Source: the buttons of the page's navigation bar."),
        LoomFunction("ownPlaylists", kind: .source, access: .app, summary: "Source: the account's own playlists, to add tracks to."),
        LoomFunction("playlists", kind: .source, access: .app, summary: "Source: all the playlists of the library, for the column of the sections."),
        LoomFunction("chooseSection", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Shows home, library or the page of a key beside the column of the sections."),
        LoomFunction("typeQuery", ["text", "focused"], parameterTypes: ["string", "bool"], kind: .action, access: .app, summary: "Tells the results beside the column what its search field has."),
        LoomFunction("chooseQuery", ["text"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Puts a chosen query into the search field of the column."),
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
        LoomFunction("downloads", kind: .source, access: .app, summary: "Source: a record by the keys of the tracks, albums and playlists kept on this Mac: state (waiting, loading, ready or failed), share (0 to 1) and text."),
        LoomFunction("download", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Keeps an item on this Mac, or deletes the kept one."),
        LoomFunction("removeDownloads", kind: .action, access: .app, summary: "Deletes all the music kept on this Mac."),
        LoomFunction("share", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Shows the app's window Share with an item."),
        LoomFunction("back", kind: .action, access: .app, summary: "Goes back in the section's window, or closes the player."),
        LoomFunction("openPlayer", ["pane"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Shows the full player; pane is lyrics, queue or empty."),
        LoomFunction("player", kind: .source, access: .app, summary: "Source: the current item of the app's player and the state of its controls."),
        LoomFunction("clock", kind: .source, access: .app, summary: "Source: where the sound is: value (0 to 1), run (the Slider's playback record), time and left."),
        LoomFunction("queue", kind: .source, access: .app, summary: "Source: what plays next (items), or that the next one is chosen at random (random)."),
        LoomFunction("lyrics", ["id"], parameterTypes: ["string"], kind: .source, access: .app, summary: "Source: the words of a track: state (loading, ready, empty or failed), synced and lines."),
        LoomFunction("lyricsLine", kind: .source, access: .app, summary: "Source: the index of the line that is sung, or -1."),
        LoomFunction("control", ["name"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Runs a control of the player: play, next, previous, shuffle, repeat, alike, mute or close."),
        LoomFunction("seek", ["value"], parameterTypes: ["double"], kind: .action, access: .app, summary: "Rewinds the current item, 0 to 1."),
        LoomFunction("setVolume", ["value"], parameterTypes: ["double"], kind: .action, access: .app, summary: "Sets the volume, 0 to 1."),
        LoomFunction("jump", ["seconds"], parameterTypes: ["double"], kind: .action, access: .app, summary: "Rewinds the current item by some seconds, back when they are below zero."),
        LoomFunction("sing", ["line"], parameterTypes: ["int"], kind: .action, access: .app, summary: "Goes to a line of the words."),
        LoomFunction("toggleClip", kind: .action, access: .app, summary: "Plays the clip of the current track in the place of its cover once the server has it, or its sound again."),
        LoomFunction("openClip", kind: .action, access: .app, summary: "Opens the clip that plays in the app's viewer."),
        LoomFunction("queued", ["action", "key"], parameterTypes: ["string", "string"], kind: .action, access: .app, summary: "Plays or removes an item of queue."),
        LoomFunction("moveQueued", ["from", "to"], parameterTypes: ["int", "int"], kind: .action, access: .app, summary: "Moves an item of queue."),
    ])
    /// The moment a track is sent with, in the window "Share" and in the music picker.
    public static let plumaMoment = LoomLibrary(name: "plumaMoment", summary: "The moment a track of the Music section is sent with: a line that is heard while it moves.", functions: [
        LoomFunction("state", kind: .source, access: .app, summary: "Source: whether there is a track to choose a moment of (shown), whether one is chosen (on), where the line stands (value, 0 to 1), its time and the track's length."),
        LoomFunction("toggle", kind: .action, access: .app, summary: "Chooses the moment where the line stands, or sends the track whole."),
        LoomFunction("move", ["value"], parameterTypes: ["double"], kind: .action, access: .app, summary: "Moves the line, 0 to 1, and plays the track from there."),
    ])
    /// The music picker of the paperclip.
    public static let plumaMusicAttach = LoomLibrary(name: "plumaMusicAttach", summary: "The music picker of the paperclip.", functions: [
        LoomFunction("playing", kind: .source, access: .app, summary: "Source: the track that played when the picker opened, or nil."),
        LoomFunction("items", ["tab", "query"], parameterTypes: ["int", "string"], kind: .source, access: .app, summary: "Source: the tracks, playlists or albums to choose from: the recent and the saved ones, or what a query finds."),
        LoomFunction("adds", kind: .pure, access: .app, summary: "Whether the click being handled is made with Command held: it chooses the row instead of sending it."),
        LoomFunction("openMoment", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Opens the line of a track's moment (plumaMoment); an empty key closes it."),
        LoomFunction("dropMoment", ["key"], parameterTypes: ["string"], kind: .action, access: .app, summary: "Forgets the moment of a track."),
        LoomFunction("loadMore", ["tab", "query"], parameterTypes: ["int", "string"], kind: .action, access: .app, summary: "Asks for the next page of items."),
        LoomFunction("retry", ["tab", "query"], parameterTypes: ["int", "string"], kind: .action, access: .app, summary: "Asks for items again after a failure."),
        LoomFunction("send", ["keys", "comment"], parameterTypes: ["[string]", "string"], kind: .action, access: .app, summary: "Sends the items with these keys, in this order, and a comment before them."),
    ])

    /// What the app's own documents show of the section.
    public static let plumaMusicApp = LoomLibrary(name: "plumaMusicApp", summary: "What the app's own screens show of the Music section.", functions: [
        LoomFunction("listening", ["peerIds"], parameterTypes: ["[string]"], kind: .source, access: .app, summary: "Source: a record with true for each of these people who listens to music now."),
        LoomFunction("kept", kind: .source, access: .app, summary: "Source: whether Data and Storage has a line for the music kept on this Mac (shown), and its size."),
        LoomFunction("openKept", kind: .action, access: .app, summary: "Opens the music kept on this Mac."),
    ])
}
