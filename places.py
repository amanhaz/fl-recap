"""Where FL Studio and its files live, on this computer rather than on a typical one."""
import glob, os, sys

def reg(key, name):
    if sys.platform != "win32": return None
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k: return os.path.expandvars(winreg.QueryValueEx(k, name)[0])
    except OSError: return None

FROZEN = getattr(sys, "frozen", False)   # running as the downloadable app rather than with Python

def assets(): return sys._MEIPASS if FROZEN else os.path.dirname(os.path.abspath(__file__))

def data_folder():
    """Where recaps are kept: beside the code, or in the computer's app data folder for the app."""
    if not FROZEN: return os.path.join(assets(), "output")
    base = os.environ.get("LOCALAPPDATA") if sys.platform == "win32" else os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    return os.path.join(base or os.path.expanduser("~"), "FL Recap")

HOME = os.path.expanduser("~")
FL = r"Software\Image-Line\Shared\Paths"

def documents(): return reg(r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders", "Personal") or os.path.join(HOME, "Documents")

def user_data():
    """FL's own folder of presets, templates and projects. It can be moved in FL's settings."""
    if os.environ.get("FL_RECAP_DATA"): return os.environ["FL_RECAP_DATA"]   # Docker
    for d in (reg(FL, "Shared data"), os.path.join(documents(), "Image-Line")):
        if d and os.path.isdir(d): return os.path.join(d, "FL Studio")
    return os.path.join(documents(), "Image-Line", "FL Studio")

def project_folders():
    """A first guess for the setup page: where FL saves new projects, then the home folder."""
    if os.environ.get("FL_RECAP_FOLDERS"): return os.environ["FL_RECAP_FOLDERS"].split(os.pathsep)   # Docker
    found = []
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Image-Line") as k:
                names = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
        except OSError: names = []
        found = [reg(rf"Software\Image-Line\{n}\General\FruityLoopsMainForm", "NewProjectFolder") for n in names if n.startswith("FL Studio")]
    out = [HOME]
    for d in found + [documents(), user_data()]:
        if d and os.path.isdir(d) and not any(inside(d, r) for r in out): out.append(os.path.normpath(d))
    return out

def inside(path, folder):
    p, f = (os.path.normcase(os.path.abspath(x)) for x in (path, folder))
    return p == f or p.startswith(f.rstrip(os.sep) + os.sep)

def template_files():
    dirs = [os.path.join(user_data(), "Projects", "Templates")]
    for v in ("ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(v): dirs += glob.glob(os.path.join(os.environ[v], "Image-Line", "FL Studio*", "Data", "Templates"))
    dirs += glob.glob("/Applications/FL Studio*.app/Contents/Resources/FL/Data/Templates")
    return [f for d in dirs for f in glob.glob(os.path.join(glob.escape(d), "**", "*.flp"), recursive=True) if os.sep + "Backup" + os.sep not in f]
