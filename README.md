# FL Recap

Your year in FL Studio, read from your own project files.

![Demo recap](docs/demo.png)

It shows the days you made music as a step sequencer you can play, plus your hours, top projects, instruments, effects, samples, busiest hour, longest streak, tempo and key. The last slide saves a picture you can share.

## Run it

You need [Python 3.9 or newer](https://www.python.org/downloads/). There is nothing else to install.

```
git clone https://github.com/amanhaz/fl-recap
cd fl-recap
python recap.py
```

It searches your home folder for `.flp` files saved this year, then opens the recap in your browser.

| Option | What it does |
| --- | --- |
| `--year 2025` | Recap another year |
| `--folder D:\Music` | Search here instead of your home folder. Repeat it for more folders |
| `--demo` | Show a recap with made-up data |
| `--no-open` | Create the page without opening it |

## Privacy

Everything stays on your computer. Your projects are only read, never changed, and nothing is uploaded. The recap page and its cache are saved in `output/`, which git ignores. They contain your project names and file paths, so look before you share them.

## How the numbers work

- **Hours** come from the timer FL Studio keeps inside each project. It counts time the project was open, including when you were away. A project's timer is ignored if it claims more than 16 hours for each day you saved it.
- **Days, streaks and busiest hour** come from when files were saved, including autosaves in `Backup` folders. Keeping backups makes these more accurate.
- **Copies** of the same save in several folders count once. Versions of a song made with "Save as" count as one project.
- **Plugins and samples** are counted once per project, from its latest save. Anything in your default template will rank high.
- **Key** is a guess from the notes in your piano roll.
- The "Basic 808" samples from FL Studio's default template are left out.

Tested on Windows with projects from FL Studio 20, 21, 25 and 26. It should run on a Mac but hasn't been tried there.

## Tests

```
python test_recap.py
```

Not affiliated with Image-Line. FL Studio is their trademark.
