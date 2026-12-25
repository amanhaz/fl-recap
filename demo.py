"""Made-up data for --demo."""
import datetime, random

def demo(year):
    r = random.Random(7)
    days = {}
    d = datetime.date(year, 1, 1)
    while d.year == year:
        if r.random() < .25 + .3 * (d.month in (3, 7, 8, 11)) or datetime.date(year, 8, 3) <= d <= datetime.date(year, 8, 15): days[d.isoformat()] = r.randint(1, 20)
        d += datetime.timedelta(days=1)
    return dict(year=year, through=max(days), avg_hours=1.37, mid_hours=.7, quick=41,
        vst_i=[["Serum", 51], ["Vital", 30], ["Omnisphere", 14], ["Kontakt 7", 11], ["Pigments", 6]], vst_fx=[["OTT", 47], ["FabFilter Pro-Q 3", 44], ["Decapitator", 28], ["ValhallaRoom", 25], ["RC-20", 13]],
        fl_i=[["FLEX", 44], ["Sytrus", 17], ["3x Osc", 12], ["FPC", 9], ["Harmor", 5]], fl_fx=[["Fruity Limiter", 80], ["Fruity Parametric EQ 2", 74], ["Fruity Reeverb 2", 52], ["Gross Beat", 21], ["Maximus", 15]],
        makers=[["FabFilter", 49]], kinds=[["808", "sub C.wav", 11], ["Kick", "dusty kick 04.wav", 38], ["Snare", "snap layered.wav", 29], ["Clap", "wide clap.wav", 10], ["Hi-hat", "open hat bright.wav", 27]],
        bands=[[0, 89], [90, 109], [110, 124], [125, 134], [135, 149], [150, 164], [165, 999]], slots=["Morning", "Afternoon", "Evening", "Late night"],
        heat=[[9, 14, 3, 2, 4, 2, 0], [8, 31, 6, 4, 16, 9, 1], [5, 28, 8, 6, 52, 31, 6], [2, 9, 4, 5, 58, 66, 14]], tempo=dict(avg=131, avg_share=4, peaks=[[140, 33], [150, 27], [96, 20]]),
        prog=[["i VI III VII", 9, [[0, "m"], [8, ""], [3, ""], [10, ""]]], ["i iv VI v", 6, [[0, "m"], [5, "m"], [8, ""], [7, "m"]]], ["i VII VI", 4, [[0, "m"], [10, ""], [8, ""]]]], moves=[], chord_projects=38,
        bass=[["1 b6 b7", 8], ["1 b3 4", 6], ["1 5 b6", 5]], laid=71, songs=44, song_secs=151, mid_secs=143, longest_song=dict(name="glass garden v3", n=262),
        most_channels=dict(name="glass garden v3", n=74), most_synths=dict(name="night bus", n=13), most_notes=dict(name="rain on the 38", n=1904), songs_audio=[], is808=True, major=False, from_template=0,
        hours=131.5, open_hours=214.5, idle_minutes=10, days_so_far=365, streak_live=False, session_hours=160, saves=3120, projects=96, started=88, untitled=9,
        top_projects=[dict(name=n, hours=h, saves=s, days=x) for n, h, s, x in [("night bus", 14.4, 212, 14), ("glass garden v3", 11.2, 180, 9), ("untitled banger", 8.8, 121, 8), ("rain on the 38", 6.1, 90, 5), ("last one i swear", 4.7, 71, 6)]],
        gens=[["Serum", 51], ["FLEX", 44], ["Vital", 30], ["Sytrus", 17], ["3x Osc", 12]],
        fx=[["Fruity Limiter", 80], ["Fruity Parametric EQ 2", 74], ["Fruity Reeverb 2", 52], ["OTT", 47], ["Gross Beat", 21]],
        n_plugins=64, samples=[["dusty kick 04.wav", 38], ["snap layered.wav", 29], ["open hat bright.wav", 27], ["vinyl loop.wav", 14], ["sub C.wav", 11]], n_samples=812,
        keys=[["F minor", 14], ["A minor", 11], ["C# minor", 8]], bpms=[["140", 22], ["150", 17], ["128", 12]], notes=18342,
        hour=[60, 44, 25, 9, 3, 1, 0, 0, 2, 5, 9, 12, 15, 18, 22, 26, 31, 34, 38, 47, 63, 80, 92, 78], wday=[90, 84, 99, 101, 130, 160, 142],
        days=days, streak=13, streak_end=f"{year}-08-15", longest=6.5, longest_day=f"{year}-11-21")
