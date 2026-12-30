# Nadi

Lyrics that move with your music, on Windows. Nadi follows whatever plays on the PC, in any browser or in a music app that reports to Windows, finds timed lyrics and turns them into a lyric video. No browser extension is needed.

![Widget](docs/widget.png)

![Cinema](docs/cinema.png)

## Three views

- **Widget**: a small card with the lyrics and player controls.
- **Desktop**: only the words, on your wallpaper and below your windows. Clicks go through them. Right-click the Nadi icon near the clock to move them or go back. With more than one screen they go to the screen you use: the one with the active window, or where you click the wallpaper. Each screen keeps its own place for them. Turn this off with *Follow the screen I use*.
- **Cinema**: a full screen lyric video. `Esc` leaves it.

There are 44 styles and 18 ways for the words to move. *Auto* picks what suits the song. *Visualizer* and *Animation* have their own buttons at the bottom. Eleven styles have a whole world of their own, such as a rainy window, a garden in batik or armour over fire, in which drums, bass, guitar and piano each have a form; on the wallpaper they keep the simple visualizer. Animation has five levels, Lowest, Low, Medium, Hard and Hardcore, for how much the words and the picture move. On Auto it goes up and down with the song, and the button shows the level of this moment. Keys: `Space` play or pause, `S` style, `V` visualizer, `A` animation, `B` instruments, `K` knobs, `F` cinema, arrows jump 5 seconds.

## Impact and knobs

Nadi hears the kick, the snare and the moment the band comes in. In heavy songs the picture jumps, shakes and sends out rings on every hit; calm songs stay calm. The song itself decides that, not only what its artist is known for: a soft song of a metal band gets a soft look and gentle moves, and slow, sad lyrics keep slow rock from being hammered. After a change of song a small ring turns at the top right while Nadi listens, for 5 to 12 seconds; it closes when the song is known. *Visualizer knobs* has Impact, Bass, Mid, Treble, Sensitivity and Speed. All are on Auto until you turn them, and they change the picture only, never the sound.

## Screams and solos

The words of the lyrics count too: a song about missing somebody gets handwriting or a page of a diary, a love song gets a letter, and lo-fi gets soft letters on film. `engine/feeling.py` has the words, in Malay, Indonesian and English. Ten of the styles bring letters of their own, in `web/fonts`.

When a song is paused for five seconds, or its player goes on but nothing is heard for six, the lyrics fall apart into lights and the stage becomes a screen saver with the time and now and then a line of a song. They come back with the music.

Nadi knows where in the lyrics a song is by the words themselves. It also finds when each word of a line is sung, so that the colour moves with the voice: at once in lines that come back, and in every line the next time the song plays. The times are kept in `Words` in the data folder. A small speech model (Whisper base) runs on the PC and says which line fits the last seconds of singing, so a long opening scene or another version of the song does not matter. It takes a few lines of clear singing; until then, and in the browser, Nadi goes by the voice alone. `python tests/words.py` tries it with speech.

Nadi also hears when a voice holds a long scream or note, and when an instrument plays a solo. A held word comes to the front alone, and its letters stretch for as long as the voice lasts. In a solo a light flies in front of the camera: it rises and falls with the notes, and a note that is held opens it up. Every solo looks different: the light flies as a comet, raises columns, draws mountains by a lake or a constellation, turns as a double helix, runs in a circle or jumps over the levels of the sound. Nadi picks one by chance, and changes it when a solo is long. In a sad or soft song the word only grows; it trembles and shakes the picture when the level of the animation is Medium or higher. *Animation: Lowest* turns the scream off, *Visualizer: Off* the solo.

## When nothing plays

A paused line goes out of focus and keeps breathing until you play again. When a song ends, its last words or its title fall apart into lights that stay in the colours of that song, and the title of the next song is made of them again. After a minute and a half Nadi shows a line of a song that you played before, from the lyric files on your PC. After ten minutes the stage gets dark and slow. On the desktop only one small light stays. *Animation: Lowest* fades instead.

## Instruments

Above the words stands the band: a bass on the left, the drums in the middle, and a guitar or a piano on the right. Each one comes when Nadi hears it and goes when it rests. Kick, snare and cymbals light up when they are hit, and the strings and keys show the note that is played. This is apart from the visualizer: turn it on or off with *Instruments* or `B`.

Nadi hears the finished mix, not each instrument alone, so it guesses. In tests with ten songs drums, bass and guitar came in at the right moment. Snares are often missed behind a wall of guitars, a synthesizer can pass for a guitar, and a clean guitar and a piano are sometimes mixed up. Other instruments, such as violins, are not told apart.

## Timing of the lyrics

Nadi listens for the voice and moves the lyrics when they are half a second or more off. The first time this takes about one to two minutes of a song; after that the song starts right. It only does so when it is sure: in a test with ten songs it was sure for five, and left the others as they were. − and + always win. Click the time between them for Auto.

Lyrics still off? Press *Sync* (or L) while someone sings, or just after. The Windows app then goes back through the sound of the last seconds, up to 24, compares it with every line of the lyrics, and moves them to the right place. If it recognises no words, it listens for up to 25 seconds more and then says so. In a browser, Sync starts the slower listening again.

Nadi also looks for lyrics by the name of the song alone: labels such as *(Official Video)* do not count, and in the Windows app a video with another length than the record, or a live recording, gets the lyrics of the record, matched to the voice.

A music video is often longer than the song: a story before the music, or a scene in the middle. Nadi then listens for where the song is, and shows no lyrics before it knows: usually after the first lines, and the next time from the start. In tests with five such videos the lyrics came in at the right place, one of them with a doubt of a second. A line leaves the screen when its words are done and the voice is gone. In dense music a guitar can pass for a voice, so a line stays four seconds at most.

## One video, many songs

For a compilation or a full album on YouTube, Nadi reads the song list in the description of the video and treats every song as its own: title, lyrics, style and the − and + shift. This needs a list with times, such as `05:39 Song - Artist`. Without one, Nadi shows the visualizer.

## Install

Download `NadiSetup.exe` from the [latest release](https://github.com/hafieyz96/nadi/releases/latest) and run it. It installs for you only, without administrator rights. It is not signed, so Windows can show "Windows protected your PC": choose *More info*, then *Run anyway*. Remove it in Settings > Apps.

It works with any browser. It was tested with Chrome and Edge on 64-bit Windows 11.

Nadi draws its own window with WebView2, a Windows component that is part of Windows 11 and of most Windows 10 PCs. You do not need to use Edge.

## What it sends

The artist and title of the song go to [LRCLIB](https://lrclib.net), and to NetEase Cloud Music when LRCLIB has no timed lyrics. The artist goes to [MusicBrainz](https://musicbrainz.org) to choose a style. For a video of ten minutes or more whose title speaks of music, the title and channel go to YouTube to find its song list, and the names in that list are looked up like any other song. Turn this off with *Find lyrics online*. Nadi listens to how loud the PC is in 24 ranges of notes and in the middle of the stereo picture, to the pitch of the leading tone, and to the hits and notes of the instruments, and saves no sound.

Browser videos whose title has no artist are looked up only when something says that they are music. Films and series, on Netflix and the like or as a video of 40 minutes or more that does not speak of music, are never looked up, and Nadi does not show their names.

## Your own lyrics

Right-click the icon near the clock, choose *Folder for my own lyrics*, and put files there named `Artist - Title.lrc` or `Artist - Title.srt`.

## Limits

- Windows does not tell which video plays, so Nadi has to find a spoken intro or a scene by listening. When it is wrong, use − and +.
- A player must tell Windows the length and position of the song. Chrome and Edge do. Firefox and other browsers have the same feature, but they were not tested with Nadi.

## Build

Needs Windows 11 and Python 3.12. The C# compiler is part of Windows.

```powershell
python -m venv build\venv
build\venv\Scripts\pip install -r requirements.txt
Invoke-WebRequest https://www.nuget.org/api/v2/package/Microsoft.Web.WebView2/1.0.4402.50 -OutFile build\wv2.zip
Expand-Archive build\wv2.zip build\nuget\wv2
.\build.ps1
```

`dist\NadiSetup.exe` is the installer. Tests: `build\venv\Scripts\python tests\check.py`

| Part | What it does |
|---|---|
| `host/Nadi.cs` | The window, the tray icon, and what Windows plays |
| `host/Spectrum.cs` | Listens to the sound of the PC for the visualizer |
| `host/Band.cs` | Hears the drums, the bass and the guitar in the mix |
| `engine/` | Finds lyrics, times the words, chooses style and motion |
| `web/app.html` | Draws everything |
| `web/worlds.js` | The worlds of the last eleven styles, on the graphics card |

## Microsoft Store

`store/pack.ps1` packs the built program as `dist\Nadi.msix`. The Store signs it, so Windows shows no warning when people install it from there. `store/identity.json` holds the name and publisher that Partner Center gives. GitHub Actions builds both the installer and the package for every pull request, and installs and starts the package to check it. To release, publish a pre-release on GitHub with a new tag such as `v1.2.0`: Actions builds and tests that version, adds the installer, and makes it the latest release.

## Website

`site/` holds the website, meant for `nadi.newra.app`. It is plain HTML, CSS and JavaScript: put the folder on any web host with HTTPS. It asks GitHub for the newest release, so its version and download link follow by themselves.

The picture on the page is Nadi itself: `python build_site.py` (needs PyYAML) makes `site/stage.html` from `web/app.html` and `engine/Styles.txt`. Run it after a change to either. `site/music.js` makes the song, `site/site.js` tells the picture what plays, and `site/stage.js` receives it.

Cloudflare serves it from the Worker `nadi`; `wrangler.jsonc` holds the settings. With this repository connected to that Worker (Workers Builds), every push to `main` puts the site live.

To see it on your PC: `python -m http.server -d site`, then open `http://localhost:8000`.

## Live view and browser extension

`nadi.newra.app/live` is Nadi in a browser tab, for Chrome and Edge 137 or newer on a computer. It is the same program, not a copy: `build_site.py` puts `web/app.html` on the page and the Python engine in `site/app/engine.zip`, which runs in the browser with [Pyodide](https://pyodide.org) (`site/app/python/`). `web/live.py` replaces what a browser does in another way, and `web/ear.js` is `Spectrum.cs` and `Band.cs` in JavaScript.

A web page cannot see what another tab plays, so the extension in `extension/` tells it: click its icon in the tab with the music. Without it, visitors can share the sound of a tab and get the visualizer without lyrics.

| Part of the extension | What it does |
|---|---|
| `background.js` | Joins the other parts, and asks NetEase and YouTube, which do not answer web pages |
| `player.js` | In the music tab: title, time and buttons of the player |
| `listen.js` | Hears the music tab and sends 46 numbers per report, never the sound |
| `bridge.js` | In the live view: passes messages to the page |

To try it before it is in the Chrome Web Store: open `chrome://extensions`, turn on *Developer mode*, choose *Load unpacked* and pick the folder `extension`. When it is in the store, put its address in `STORE` in `site/app/live.js`.

## Licence

[MIT](LICENSE). The installer also holds Python, Pillow, PyYAML, NumPy, ONNX Runtime, Whisper base, ten fonts, the PyInstaller loader and the WebView2 SDK; their licences are in its `licenses` folder. Lyrics belong to their owners and are not part of this project.
