# FL Recap

Your year in FL Studio, read from your own project files.

![Demo recap](docs/demo.png)

It shows the days you made music as a step sequencer you can play, then:

- total hours, and the average and typical time per project
- a bar graph of your total hours each month, and your main project in each
- your top 10 projects, VSTs, FL plugins and samples, including your top kick, snare, clap, hat and 808
- how long your songs run, and which project had the most channels, instruments and notes
- your tempos, compared across morning, afternoon, evening and late night
- your keys, chord progressions and 808 patterns, which you can listen to
- your busiest hour and longest streak

Your own songs play in the background if there are exports with the same name in the project folders. The last slide saves a picture you can share.

## Run it

1. Install [Python 3.9 or newer](https://www.python.org/downloads/) if you don't have it. There is nothing else to install.
2. Download this project (Code, then Download ZIP) and unzip it.
3. On Windows, double-click `FL Recap.bat`. Anywhere else, run `python3 recap.py`.

A page opens in your browser and asks where your projects are. Add as many folders as you like, pick a year and press "Make my recap". Your folders are remembered for next time.

You can also skip the page:

| Option | What it does |
| --- | --- |
| `--folder D:\Music` | Search this folder. Repeat it for more folders |
| `--year 2025` | Recap another year |
| `--demo` | Show a recap with made-up data |
| `--no-open` | Don't open the browser |

It only reads the project files. FL Studio doesn't have to be open or even installed, and missing plugins don't matter. Files it can't read are skipped.

## Docker

If you'd rather not install Python:

1. Copy `.env.example` to `.env` and set `PROJECTS` to your projects folder. Set `FL_DATA` too if you can: it lets the recap name Waves plugins and leave out what your own templates load.
2. Run `docker compose up --build`
3. Open http://localhost:8080 and press "Make my recap"

For more folders, add a line for each under `volumes` in `docker-compose.yml`. Folders are mounted read-only and the page can only be reached from your own computer. On Windows, reading projects through Docker is slower than running it directly.

## Privacy

Everything stays on your computer. Your projects are only read, never changed, and nothing is uploaded. The recap page and its cache are saved in `output/`, which git ignores. They contain your project names and file paths, so look before you share them.

## How the numbers work

- **Hours** are time spent working, not time FL was open. A project file has no record of mouse or keyboard activity, and FL's own timer keeps running while you're away and sometimes jumps. FL autosaves while you change things, though, so the recap adds up the time between saves and stops counting when a gap gets too long. How long is too long is worked out from your own saves, between 10 and 60 minutes. FL deletes old autosaves, so for hours from before the first save that still exists, it uses the share of open time you spent working everywhere else. Treat the total as a good estimate.
- **Days, streaks and busiest hour** come from when files were saved, including autosaves in `Backup` folders. Keeping backups makes these more accurate.
- **Copies** of the same save in several folders count once. Versions of a song made with "Save as" count as one project.
- **Plugins and samples** are counted once per project, from its latest save. The recap works out which template a project started from, FL's or your own, and doesn't count what the template loaded. Bounces and recordings aren't counted as samples.
- **Tempo** is never averaged into one number, because someone who works at 100 and 150 would look like they make 125 BPM house. You see your real peaks instead. Projects you worked on for under 20 minutes are left out, so FL's default tempo doesn't win. The tempo ranges adjust to the ones you use.
- **Song length** is where the last clip in the playlist ends, ignoring automation. Only projects of a minute or more count as songs.
- **Key** is a guess from the notes in your piano roll.
- **Chord progressions** are found in the piano roll, so chords inside audio loops aren't seen. The same loop started on a different chord counts as the same progression. They're written in major or minor, whichever you use more.
- **808 patterns** come from channels or samples with 808 in the name. If you hardly use 808s you get your basslines instead.

## Make it yours

Every pattern and lookup table is in `rules.py`: how samples are sorted into kicks, snares and 808s, which channels count as bass, chord shapes, name clean-up and time limits. Change them if you name things differently. There is no AI in it and it never goes online.

Tested on Windows with projects from FL Studio 20, 21, 25 and 26. It should run on a Mac but hasn't been tried there.

## Tests

```
python test_recap.py
```

Not affiliated with Image-Line. FL Studio is their trademark.
