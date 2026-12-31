<img src="docs/logo.png" width="96" alt="FL Recap logo">

# FL Recap

Your year in FL Studio, like the one you get for the music you listen to, but for the music you make.

![Slides from a recap made with demo data](docs/demo.png)

## Get it

**Windows:** [download FL-Recap.exe](https://github.com/amanhaz/fl-recap/releases/latest/download/FL-Recap.exe) and open it.

**Mac:** [download FL-Recap-Mac.zip](https://github.com/amanhaz/fl-recap/releases/latest/download/FL-Recap-Mac.zip), unzip it and open FL Recap. It needs an Apple chip (M1 or newer). On an Intel Mac, [run the code yourself](#run-the-code-yourself).

Pick your project folders, press "Make my recap", and it opens in your browser. There's nothing else to install, and FL Studio doesn't need to be open.

> The app isn't signed, so your computer may warn you the first time. On Windows, choose "More info", then "Run anyway". On a Mac, go to System Settings, Privacy & Security, and choose "Open Anyway". If you'd rather not, [run the code yourself](#run-the-code-yourself).

## What you get

- Your year as a step sequencer you can play
- Hours of making music, month by month
- Your top 10 projects, VSTs, stock plugins and samples
- Your tempos, keys, chords and basslines, with sound
- Your busiest hour, longest streak and most ridiculous channel rack
- Your own exported songs playing in the background
- A picture to share
- A QR code to watch it on your phone

## On your phone

Press "View on your phone" on the first or last slide, make the link and scan the code. It can take up to a minute. It works on any network. Keep the recap open on your computer while you watch.

This makes a temporary `https` link with [Cloudflare's free tunnels](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/). The first time, FL Recap downloads Cloudflare's tunnel program (20 to 60 MB) and checks that it's the real one. You don't need an account.

If Cloudflare is busy, the link comes from [localtunnel](https://theboroer.github.io/localtunnel-www/) instead. It shows a warning page first and asks for a password, which FL Recap shows under the code.

It isn't available in Docker or with `--folder`.

## Privacy

Your projects are only read, never changed. Your recap stays on your computer unless you press "View on your phone" and make a link. Then anyone with the link can open that recap and its songs, and they pass through Cloudflare's or localtunnel's servers. With localtunnel, the stretch between your computer and its server isn't encrypted, and the password is your computer's public internet address.

The link has a random key and stops working shortly after you close the recap on your computer. The code is all here if you want to check.

## Run the code yourself

You need [Python 3.9 or newer](https://www.python.org/downloads/) and nothing else. Download this project and double-click `FL Recap.bat`, or run `python3 recap.py`.

| Option | What it does |
| --- | --- |
| `--folder D:\Music` | Search this folder. Repeat it for more folders |
| `--year 2025` | Recap another year |
| `--demo` | Show a recap with made-up data |

<details>
<summary>Docker</summary>

1. Copy `.env.example` to `.env` and set `PROJECTS` to your projects folder. Set `FL_DATA` too if you can: it lets the recap name Waves plugins and leave out what your own templates load.
2. Run `docker compose up --build`
3. Open http://localhost:8080 and press "Make my recap"

For more folders, add a line for each under `volumes` in `docker-compose.yml`. Folders are mounted read-only and the page can only be reached from your own computer. On Windows, reading projects through Docker is slower than running it directly.

</details>

<details>
<summary>How the numbers work</summary>

- **Hours** are time spent working, not time FL was open. A project file has no record of mouse or keyboard activity, and FL's own timer keeps running while you're away and sometimes jumps. FL autosaves while you change things, though, so the recap adds up the time between saves and stops counting when a gap gets too long. How long is too long is worked out from your own saves, between 10 and 60 minutes. FL deletes old autosaves, so for hours from before the first save that still exists, it uses the share of open time you spent working everywhere else. Treat the total as a good estimate.
- **Days, streaks and busiest hour** come from when files were saved, including autosaves in `Backup` folders. Keeping backups makes these more accurate.
- **Copies** of the same save in several folders count once. Versions of a song, like "song v2" or "song final", count as one project. A new song made from an old project counts as its own, and only gets the hours added after the copy. If the old project isn't in your folders any more, some of those hours can't be known and are left out.
- **Plugins and samples** are counted once per project, from its latest save. The recap works out which template a project started from, FL's or your own, and doesn't count what the template loaded. Bounces and recordings aren't counted as samples.
- **Tempo** is never averaged into one number, because someone who works at 100 and 150 would look like they make 125 BPM house. You see your real peaks instead. Projects you worked on for under 20 minutes are left out, so FL's default tempo doesn't win. The tempo ranges adjust to the ones you use.
- **Song length** is where the last clip in the playlist ends, ignoring automation. Only projects of a minute or more count as songs.
- **Key** is a guess from the notes in your piano roll. Patterns that aren't in the playlist are left out, unless the ones that are have too few notes to tell. Keys like C major and A minor use the same notes, so they're shown together.
- **Chord progressions** come from everything playing together in each half bar of your playlist: chords, melody and bass, but not drums or audio. At least three different notes have to sound at once, so a melody or a riff over a bass note doesn't count as chords. The recap shows the loop of three or more chords that fills most of the song. Sevenths and other extra notes are left out, and the same loop started on a different chord counts as the same progression. They're written in major or minor, whichever you use more.
- **Basslines** come from channels or samples with 808, sub or bass in the name, and need at least three different notes. The numbers are steps from your song's home note, so they depend on the key guess.

</details>

<details>
<summary>Change it or build it</summary>

Every pattern and lookup table is in `rules.py`: how samples are sorted into kicks, snares and 808s, which channels count as bass, name clean-up and time limits. Change them if you name things differently.

Run the tests with `python test_recap.py`. To build the app, run `pip install pyinstaller pillow`, then `python make_app.py`. Pushing a tag like `v1.0.0` makes GitHub build the Windows and Mac apps and add them to a release.

</details>

The recap includes the Barlow font, under the SIL Open Font License (`FONT-LICENSE.txt`).

Not affiliated with Image-Line. FL Studio is their trademark.
