"""Arsenal Patch: put the clothing, weapons and equipment of a server's mods into the arsenal.

Arsenals only show items that an entity catalog lists, and many mods ship items without one.
This tool finds those items with Arma Reforger Tools (Workbench, run in the background) and writes
a small addon whose catalog override lists them. Nothing runs in the game: the server just loads
the addon.

Steps (the GUI, gui.py, does the same):
  1. pick a session from the game's console.log: the mods the game loaded when you joined the server
  2. make a generator project that depends on exactly those mods, with the generator plugin in it
  3. run Workbench headless with the plugin: it lists items no catalog has, and what catalogs have
  4. write the patch addon, plus REPORT.md, COMPARE.md and compare.csv in the work folder

Usage:
  python arsenal_patch.py --list-sessions
  python arsenal_patch.py [--session N] [--out DIR] [--title T] [--id ID]
  python arsenal_patch.py --rebuild          (apply excludes.txt and overrides.txt again without running Workbench)
No packages needed beyond the Python 3.8+ standard library. Windows only (Workbench is).
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from collections import defaultdict

PLUGIN_FILE = "ArsenalPatch_CatalogGenerator.c"
PLUGIN_CLASS = "ArsenalPatch_CatalogGenerator"
ITEMS_TSV = "ArsenalPatch_items.tsv"
BEFORE_TSV = "ArsenalPatch_before.tsv"

# Overrides are matched by GUID: this must be the vanilla file's GUID.
CATALOG_GUID = "5F7EC52FC40A03E2"
CATALOG_PATH = "Configs/EntityCatalog/US/InventoryItems_EntityCatalog_US.conf"
VANILLA_GUID = "58D0FB3206B6F859"
PLATFORMS = ["XBOX_ONE", "XBOX_SERIES", "PS4", "PS5", "HEADLESS"]
MAIN_TYPES = ["HEADWEAR", "TORSO", "LEGS", "FOOTWEAR", "HANDWEAR", "VEST_AND_WAIST", "BACKPACK",
              "RIFLE", "SNIPER_RIFLE", "MACHINE_GUN", "PISTOL", "ROCKET_LAUNCHER"]
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------------------------------------------
# Environment
# ------------------------------------------------------------------------------------------------
def documents_dir():
    """The real Documents folder (it is often moved, e.g. into OneDrive)."""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        value = os.path.expandvars(winreg.QueryValueEx(key, "Personal")[0])
        if os.path.isdir(value):
            return value
    except OSError:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def steam_libraries():
    roots = []
    try:
        import winreg
        for hive, path, name in [(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
                                 (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")]:
            try:
                roots.append(os.path.normpath(winreg.QueryValueEx(winreg.OpenKey(hive, path), name)[0]))
            except OSError:
                pass
    except ImportError:
        pass
    roots.append(r"C:\Program Files (x86)\Steam")

    libs = []
    for root in roots:
        vdf = os.path.join(root, "steamapps", "libraryfolders.vdf")
        if os.path.isfile(vdf):
            for p in re.findall(r'"path"\s+"([^"]+)"', open(vdf, encoding="utf8", errors="replace").read()):
                libs.append(os.path.normpath(p.replace("\\\\", "\\")))
        libs.append(root)
    out = []
    for lib in libs:
        if lib not in out and os.path.isdir(lib):
            out.append(lib)
    return out


# Paths a user can set by hand (GUI fields, CLI options, settings.json). Everything else follows from them.
USER_PATHS = ["workbench", "game_addons", "game_logs", "wb_profile"]
SETTINGS_FILE = os.path.join(HERE, "settings.json")


def apply_paths(env, overrides):
    """Sets the user paths, then the ones that follow from them."""
    for key in USER_PATHS:
        if overrides.get(key):
            env[key] = os.path.normpath(os.path.expandvars(overrides[key].strip().strip('"')))
    if env.get("wb_profile"):
        wb_root = os.path.dirname(env["wb_profile"])
        env["wb_logs"] = os.path.join(wb_root, "logs")
        env["work_dir"] = os.path.join(wb_root, "ArsenalPatch")
    return env


def detect_environment(overrides=None):
    """Every path the tool needs. Found automatically, unless set in overrides (or settings.json).
    Values may be None when not found: check_environment() says what is wrong."""
    docs = documents_dir()
    env = {
        "documents": docs,
        "game_logs": os.path.join(docs, "My Games", "ArmaReforger", "logs"),
        "wb_profile": os.path.join(docs, "My Games", "ArmaReforgerWorkbench", "profile"),
        "game_addons": None,
        "workbench": None,
    }
    for lib in steam_libraries():
        common = os.path.join(lib, "steamapps", "common")
        game = os.path.join(common, "Arma Reforger", "addons")
        if not env["game_addons"] and os.path.isfile(os.path.join(game, "data", "ArmaReforger.gproj")):
            env["game_addons"] = game
        for exe in ["ArmaReforgerWorkbenchSteamDiag.exe", "ArmaReforgerWorkbenchSteam.exe"]:
            wb = os.path.join(common, "Arma Reforger Tools", "Workbench", exe)
            if not env["workbench"] and os.path.isfile(wb):
                env["workbench"] = wb
    if overrides is None:
        overrides = load_settings()
    return apply_paths(env, overrides)


def check_environment(env):
    """[(key, ok, message)] for every user path, so a wrong one is named before anything runs."""
    out = []
    wb = env.get("workbench") or ""
    ok = os.path.isfile(wb) and os.path.basename(wb).lower().startswith("armareforgerworkbench")
    out.append(("workbench", ok, "OK" if ok else "Pick ArmaReforgerWorkbenchSteamDiag.exe (Arma Reforger Tools\\Workbench)"))

    game = env.get("game_addons") or ""
    ok = os.path.isfile(os.path.join(game, "data", "ArmaReforger.gproj"))
    out.append(("game_addons", ok, "OK" if ok else "Pick the 'addons' folder inside the Arma Reforger game folder"))

    logs = env.get("game_logs") or ""
    count = len(glob.glob(os.path.join(logs, "logs_*", "console.log")))
    ok = count > 0
    out.append(("game_logs", ok, f"OK ({count} game sessions)" if ok else
                "No game logs here. Start the game once, or pick My Games\\ArmaReforger\\logs"))

    prof = env.get("wb_profile") or ""
    ok = os.path.isdir(prof) or os.path.isdir(os.path.dirname(prof))
    out.append(("wb_profile", ok, "OK" if ok else
                "Start Arma Reforger Tools once, or pick My Games\\ArmaReforgerWorkbench\\profile"))

    for key in ("game_addons", "wb_profile"):
        if "," in (env.get(key) or ""):
            out.append((key, False, "A comma in this path breaks Workbench's -addonsDir. Move the folder."))
    return out


def load_settings():
    """Kept next to the tool, so it is found before any other path is known."""
    try:
        return json.load(open(SETTINGS_FILE, encoding="utf8"))
    except (OSError, ValueError):
        return {}


def save_settings(settings):
    json.dump(settings, open(SETTINGS_FILE, "w", encoding="utf8"), indent=1, ensure_ascii=False)


# ------------------------------------------------------------------------------------------------
# Sessions: mod lists from the game's console.log
# ------------------------------------------------------------------------------------------------
LINE_GPROJ = re.compile(r"gproj: '([^']+)' guid: '([0-9A-Fa-f]{16})'")


class Session:
    def __init__(self, log, when, mods, server):
        self.log = log          # console.log path
        self.when = when        # "2026-12-19 08:58"
        self.mods = mods        # [(name, guid, folder)], workshop mods only
        self.server = server    # server name if the log shows one, else ""

    def label(self):
        where = "server: " + self.server if self.server else "not a server (menu or local test)"
        return f"{self.when}  |  {len(self.mods)} mods  |  {where}"


def _folder_name(folder):
    base = os.path.basename(folder.rstrip("/\\"))
    m = re.match(r"(.+)_[0-9A-Fa-f]{16}$", base)
    return m.group(1) if m else base


def list_sessions(game_logs, max_logs=15):
    """Every 'Loaded addons' block with workshop mods, newest first.
    When you join a server the game reloads with exactly the server's mods, so that block is the one."""
    logs = sorted(glob.glob(os.path.join(game_logs, "logs_*", "console.log")), reverse=True)[:max_logs]
    sessions = []
    for log in logs:
        m = re.search(r"logs_(\d{4}-\d\d-\d\d)_(\d\d)-(\d\d)", log)
        day = m.group(1) if m else "?"
        lines = open(log, encoding="utf8", errors="replace").read().splitlines()
        server = ""
        found = []
        i = 0
        while i < len(lines):
            line = lines[i]
            # "Server Join Data:" is followed by the server's ID and name; the next block is its mods.
            sm = re.search(r"Server Name:\s+'(.*)'\s*$", line)
            if sm:
                server = sm.group(1)
            if line.rstrip().endswith("Loaded addons:"):
                stamp = line[:5]
                mods = []
                i += 1
                while i < len(lines) and "gproj:" in lines[i]:
                    g = LINE_GPROJ.search(lines[i])
                    if g and not g.group(1).startswith("./"):
                        folder = os.path.dirname(g.group(1))
                        mods.append((_folder_name(folder), g.group(2).upper(), os.path.normpath(folder)))
                    i += 1
                if mods:
                    found.append(Session(log, f"{day} {stamp}", mods, server))
                server = ""
                continue
            i += 1
        sessions += reversed(found)
    return sessions


def index_addons(search_dirs):
    """GUID -> (name, folder) for every downloaded mod found in these folders (one level deep)."""
    found = {}
    for d in search_dirs:
        if not d or not os.path.isdir(d):
            continue
        for sub in os.listdir(d):
            folder = os.path.join(d, sub)
            for gproj in glob.glob(os.path.join(folder, "*.gproj")):
                try:
                    guid, _ = gproj_guid_and_deps(gproj)
                except OSError:
                    continue
                if guid and guid not in found:
                    found[guid] = (_folder_name(folder), os.path.normpath(folder))
    return found


def session_from_config(config_path, search_dirs):
    """Mod list from a dedicated server's config.json (game.mods[].modId), no need to join the server.
    The server also downloads every dependency of the listed mods, so those are followed too.
    Mods not found in search_dirs keep an empty folder: run_workbench names them."""
    cfg = json.load(open(config_path, encoding="utf-8-sig"))
    game = cfg.get("game", {})
    listed = [(m.get("name") or m.get("modId"), str(m.get("modId", "")).upper()) for m in game.get("mods", [])]
    listed = [(n, g) for n, g in listed if re.fullmatch(r"[0-9A-F]{16}", g)]
    index = index_addons(search_dirs)

    mods, seen = [], set()
    queue = list(listed)
    while queue:
        name, guid = queue.pop(0)
        if guid in seen or guid == VANILLA_GUID:
            continue
        seen.add(guid)
        if guid in index:
            mod_name, folder = index[guid]
            mods.append((mod_name, guid, folder))
            gproj = glob.glob(os.path.join(folder, "*.gproj"))[0]
            for dep in gproj_guid_and_deps(gproj)[1]:
                queue.append((dep, dep))
        else:
            mods.append((name, guid, ""))
    label = (game.get("name") or os.path.basename(config_path)) + " (config.json)"
    return Session(config_path, time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(config_path))),
                   mods, label)


def default_mod_dirs(env):
    """Where downloaded mods usually are: the game's and Workbench's addons folders."""
    dirs = [os.path.join(env["documents"], "My Games", "ArmaReforger", "addons")]
    if env.get("wb_profile"):
        dirs.append(os.path.join(os.path.dirname(env["wb_profile"]), "addons"))
    return dirs


# ------------------------------------------------------------------------------------------------
# Generator project + Workbench run
# ------------------------------------------------------------------------------------------------
def gproj_guid_and_deps(path):
    text = open(path, encoding="utf8", errors="replace").read()
    m = re.search(r'GUID\s+"([0-9A-Fa-f]{16})"', text)
    block = re.search(r"Dependencies\s*\{([^}]*)\}", text)
    deps = re.findall(r'"([0-9A-Fa-f]{16})"', block.group(1)) if block else []
    return (m.group(1).upper() if m else None), [d.upper() for d in deps]


def write_gproj(path, project_id, title, deps):
    """Keeps the GUID once made: it is the addon's identity (on the Workshop too)."""
    guid = None
    if os.path.isfile(path):
        guid, _ = gproj_guid_and_deps(path)
    guid = guid or os.urandom(8).hex().upper()
    lines = ["GameProject {", f' ID "{project_id}"', f' GUID "{guid}"', f' TITLE "{title}"', " Dependencies {"]
    lines += [f'  "{d}"' for d in deps]
    lines += [" }", "}", ""]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(lines))
    return guid


def make_generator_project(work_dir, session):
    project = os.path.join(work_dir, "Generator", "addon.gproj")
    deps = [VANILLA_GUID] + [g for _, g, _ in session.mods if g != VANILLA_GUID]
    write_gproj(project, "ArsenalPatchGenerator", "Arsenal Patch Generator", deps)
    scripts = os.path.join(work_dir, "Generator", "Scripts", "WorkbenchGame", "ArsenalPatch")
    os.makedirs(scripts, exist_ok=True)
    shutil.copy(os.path.join(HERE, PLUGIN_FILE), scripts)
    return project


def run_workbench(env, project, session, log=print, timeout_min=20):
    missing = [name for name, _, folder in session.mods if not folder or not glob.glob(os.path.join(folder, "*.gproj"))]
    if missing:
        raise RuntimeError(f"{len(missing)} mods are not downloaded on this PC: " + ", ".join(missing[:8]) +
                           ". Download them (join the server once, subscribe in the Workshop, or point to the server's addons folder).")
    bad = [m for k, ok, m in check_environment(env) if not ok and k != "game_logs"]
    if bad:
        raise RuntimeError("Path problem: " + " / ".join(bad))
    commas = [folder for _, _, folder in session.mods if "," in folder]
    if commas:
        raise RuntimeError("A mod folder path has a comma, which Workbench cannot take: " + commas[0])

    for name in (ITEMS_TSV, BEFORE_TSV):
        p = os.path.join(env["wb_profile"], name)
        if os.path.exists(p):
            os.remove(p)

    # Workbench must be given the game data and every folder the mods live in, or the project's
    # dependencies "can't be added". Its working folder must be its install folder.
    dirs = [env["game_addons"]]
    for _, _, folder in session.mods:
        parent = os.path.dirname(folder)
        if parent not in dirs:
            dirs.append(parent)
    dirs.append(os.path.dirname(os.path.dirname(project)))

    args = [env["workbench"], "-addonsDir", ",".join(dirs), "-gproj", project,
            "-wbModule=ResourceManager", "-plugin=" + PLUGIN_CLASS]
    started = time.time()
    log("Starting Workbench in the background (about 1-2 minutes)...")
    proc = subprocess.Popen(args, cwd=os.path.dirname(env["workbench"]))

    wb_log = None
    deadline = started + timeout_min * 60
    while proc.poll() is None:
        time.sleep(3)
        if not wb_log:
            for d in glob.glob(os.path.join(env["wb_logs"], "logs_*")):
                if os.path.getctime(d) >= started - 2:
                    wb_log = os.path.join(d, "console.log")
                    log("Workbench log: " + wb_log)
                    break
        if wb_log and os.path.isfile(wb_log):
            text = open(wb_log, encoding="utf8", errors="replace").read()
            if "Can't compile" in text or "Cannot initialize game project" in text:
                proc.kill()
                raise RuntimeError("Workbench could not load the project or compile scripts. See " + wb_log)
        if time.time() > deadline:
            proc.kill()
            raise RuntimeError(f"Workbench did not finish in {timeout_min} min (stopped). See {wb_log}")

    items = os.path.join(env["wb_profile"], ITEMS_TSV)
    if not os.path.isfile(items):
        raise RuntimeError("Workbench wrote no item list. See " + str(wb_log))
    if wb_log and os.path.isfile(wb_log):
        for line in open(wb_log, encoding="utf8", errors="replace"):
            if "[ARSENAL_PATCH]" in line:
                log(line.strip().split("SCRIPT       : ")[-1])
    return items, os.path.join(env["wb_profile"], BEFORE_TSV)


# ------------------------------------------------------------------------------------------------
# Patch addon + reports
# ------------------------------------------------------------------------------------------------
def stable_id(text):
    """Entry IDs stay the same between runs, so a rerun after a mod update changes little."""
    return hashlib.md5(text.encode("utf8")).hexdigest()[:16].upper()


def read_tsv(path, cols):
    rows = []
    if path and os.path.isfile(path):
        with open(path, encoding="utf8") as f:
            for line in f:
                parts = line.rstrip("\r\n").split("\t")
                if len(parts) == cols:
                    rows.append(tuple(parts))
    return rows


def list_pak(pak):
    """File paths inside an Enfusion PAC1 pak (FORM header, big-endian chunks, FILE chunk = tree)."""
    b = open(pak, "rb").read()
    pos, fileb = 12, None
    while pos + 8 <= len(b):
        size = struct.unpack(">I", b[pos + 4:pos + 8])[0]
        if b[pos:pos + 4] == b"FILE":
            fileb = b[pos + 8:pos + 8 + size]
            break
        pos += 8 + size
    if fileb is None:
        return []
    out, st = [], [0]

    def walk(path):
        p = st[0]
        t, ln = fileb[p], fileb[p + 1]
        name = fileb[p + 2:p + 2 + ln].decode("utf8", "replace")
        p += 2 + ln
        if t == 0:
            cnt = struct.unpack("<I", fileb[p:p + 4])[0]
            st[0] = p + 4
            for _ in range(cnt):
                walk(path + name + "/" if name else path)
        else:
            st[0] = p + 24
            out.append(path + name)

    walk("")
    return out


def map_owners(mods):
    """prefab path -> (mod name, GUID) of the first session mod that has it."""
    owners = {}
    for name, guid, folder in mods:
        for pak in glob.glob(os.path.join(folder, "*.pak")):
            for path in list_pak(pak):
                if path.endswith(".et"):
                    owners.setdefault(path, (name, guid))
    return owners


# Categories a person can pick in place of the automatic one (SCR_EArsenalItemType names).
ARSENAL_TYPES = ["HEADWEAR", "TORSO", "VEST_AND_WAIST", "LEGS", "FOOTWEAR", "HANDWEAR", "BACKPACK",
                 "RADIO_BACKPACK", "RIFLE", "SNIPER_RIFLE", "MACHINE_GUN", "PISTOL", "ROCKET_LAUNCHER",
                 "WEAPON_ATTACHMENT", "LETHAL_THROWABLE", "NON_LETHAL_THROWABLE", "EXPLOSIVES", "HEAL",
                 "EQUIPMENT"]
WEAPON_TYPES = {"RIFLE", "SNIPER_RIFLE", "MACHINE_GUN", "PISTOL", "ROCKET_LAUNCHER"}


def mode_for(new_type, auto_type, auto_mode):
    """Item mode to write when a person changes the category. The mode decides how the arsenal
    treats the item (a gun, an attachment, a consumable), so it must follow the new category."""
    if new_type == auto_type:
        return auto_mode
    if new_type in WEAPON_TYPES:
        return "WEAPON"
    if new_type == "WEAPON_ATTACHMENT":
        return "ATTACHMENT"
    if new_type == "HEAL":
        return "CONSUMABLE"
    return "DEFAULT"


def read_overrides(path):
    """prefab path -> category the person picked (overrides.txt: prefab<TAB>TYPE per line)."""
    if not os.path.isfile(path):
        return {}
    out = {}
    for line in open(path, encoding="utf8"):
        parts = line.rstrip("\n").split("\t")
        if len(parts) == 2 and not line.startswith("#") and parts[1] in ARSENAL_TYPES:
            out[parts[0].strip()] = parts[1]
    return out


def write_overrides(path, overrides):
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write("# Categories changed by hand: prefab<TAB>TYPE. Kept across runs. Press Rebuild to apply.\n")
        for prefab in sorted(overrides):
            f.write(f"{prefab}\t{overrides[prefab]}\n")


def read_excludes(path):
    if not os.path.isfile(path):
        return set()
    return {l.strip() for l in open(path, encoding="utf8") if l.strip() and not l.startswith("#")}


def write_conf(path, items):
    lines = ["SCR_EntityCatalogMultiList {", " m_aEntityEntryList {"]
    for res, item_type, mode in items:
        lines += [f'  SCR_EntityCatalogInventoryItem "{{{stable_id("entry:" + res)}}}" {{',
                  f'   m_sEntityPrefab "{res}"', "   m_aEntityDataList {",
                  f'    SCR_ArsenalItem "{{{stable_id("data:" + res)}}}" {{', f"     m_eItemType {item_type}"]
        if mode != "DEFAULT":
            lines.append(f"     m_eItemMode {mode}")
        lines += ["     m_iSupplyCost 0", "    }", "   }", "  }"]
    lines += [" }", "}", ""]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(lines))
    meta = ["MetaFileClass {", f' Name "{{{CATALOG_GUID}}}{CATALOG_PATH}"', " Configurations {",
            "  CONFResourceClass PC {", "  }"]
    for platform in PLATFORMS:
        meta += [f"  CONFResourceClass {platform} : PC {{", "  }"]
    meta += [" }", "}", ""]
    with open(path + ".meta", "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(meta))


def report_dir(work_dir, project_id):
    return os.path.join(work_dir, "reports", project_id)


def build_patch(work_dir, session, out_dir, title, project_id, log=print):
    """Writes the addon from the last Workbench run's lists (kept in the report folder)."""
    rdir = report_dir(work_dir, project_id)
    items_all = read_tsv(os.path.join(rdir, "items.tsv"), 3)
    before = dict(read_tsv(os.path.join(rdir, "before.tsv"), 2))
    if not items_all:
        raise RuntimeError("No item list yet: run the generator first.")

    excludes = read_excludes(os.path.join(rdir, "excludes.txt"))
    overrides = read_overrides(os.path.join(rdir, "overrides.txt"))
    auto = {res: t for res, t, _ in items_all}
    items_all = [(res, overrides.get(res.split("}", 1)[1], t), mode_for(overrides.get(res.split("}", 1)[1], t), t, m))
                 for res, t, m in items_all]
    owners = map_owners(session.mods)

    def owner(path):
        return owners.get(path, ("(vanilla or unknown)", None))

    items = [it for it in items_all if it[0].split("}", 1)[1] not in excludes]
    items.sort(key=lambda it: (owner(it[0].split("}", 1)[1])[0].lower(), it[1], it[0].lower()))

    write_conf(os.path.join(out_dir, *CATALOG_PATH.split("/")), items)
    deps = [VANILLA_GUID]
    for res, _, _ in items:
        g = owner(res.split("}", 1)[1])[1]
        if g and g not in deps:
            deps.append(g)
    guid = write_gproj(os.path.join(out_dir, "addon.gproj"), project_id, title, deps)

    # Everything the GUI shows, in one file.
    rows = [{"prefab": p, "mod": owner(p)[0], "type": t, "status": "before"} for p, t in before.items()]
    for res, t, _ in items_all:
        p = res.split("}", 1)[1]
        rows.append({"prefab": p, "mod": owner(p)[0], "type": t, "auto": auto[res],
                     "status": "excluded" if p in excludes else "added"})
    json.dump({"guid": guid, "title": title, "out": out_dir, "rows": rows},
              open(os.path.join(rdir, "result.json"), "w", encoding="utf8"))
    write_reports(rdir, title, guid, deps, rows)
    log(f"Patch: {len(items)} items ({len(excludes)} excluded, {len(overrides)} recategorized), "
        f"{len(deps)} dependencies -> {out_dir}")
    return rdir


def summarize(rows):
    by_type = defaultdict(lambda: [0, 0])
    by_mod = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["status"] == "excluded":
            continue
        i = 0 if r["status"] == "before" else 1
        by_type[r["type"]][i] += 1
        by_mod[r["mod"]][i] += 1
    return by_type, by_mod


def write_reports(rdir, title, guid, deps, rows):
    by_type, by_mod = summarize(rows)

    with open(os.path.join(rdir, "compare.csv"), "w", encoding="utf-8-sig", newline="") as f:
        f.write("status,mod,type,prefab\n")
        for r in sorted(rows, key=lambda r: (r["mod"].lower(), r["type"], r["prefab"].lower())):
            f.write(f'{r["status"]},"{r["mod"]}",{r["type"]},"{r["prefab"]}"\n')

    def row(name, c):
        b, a = c
        grow = f"+{a * 100 // b}%" if b else ("new" if a else "")
        return f"| {name} | {b} | {a} | {b + a} | {grow} |"

    head = ["| | Before | Added | After | Change |", "|---|---:|---:|---:|---:|"]
    lines = [f"# {title}: catalogs before vs after", "",
             "Before = items already in an entity catalog of the loaded mods (all factions, also ones",
             "the mission may not use). Added = this patch. Every item: `compare.csv`.", "",
             "## Clothing and weapons", ""] + head
    total = [0, 0]
    for t in MAIN_TYPES:
        lines.append(row(t, by_type[t]))
        total = [total[0] + by_type[t][0], total[1] + by_type[t][1]]
    lines.append(row("**Total**", total))
    others = sorted(t for t in by_type if t not in MAIN_TYPES)
    if others:
        lines += ["", "## Equipment and other items", ""] + head + [row(t, by_type[t]) for t in others]
    lines += ["", "## By mod (mods that gain items)", ""] + head
    for mod in sorted((m for m in by_mod if by_mod[m][1]), key=lambda m: -by_mod[m][1]):
        lines.append(row(mod, by_mod[mod]))
    with open(os.path.join(rdir, "COMPARE.md"), "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    added = [r for r in rows if r["status"] == "added"]
    per_mod = defaultdict(lambda: defaultdict(list))
    for r in added:
        per_mod[r["mod"]][r["type"]].append(r["prefab"])
    rep = [f"# {title}", "", f"- Addon GUID: `{guid}`", f"- Items added: **{len(added)}**",
           f"- Dependencies: {len(deps)} (Arma Reforger + the mods these items come from)", ""]
    for mod in sorted(per_mod, key=str.lower):
        rep += [f"## {mod}"]
        for t in sorted(per_mod[mod]):
            rep += ["", f"### {t} ({len(per_mod[mod][t])})", ""]
            rep += [f"- `{p}`" for p in sorted(per_mod[mod][t], key=str.lower)]
        rep.append("")
    with open(os.path.join(rdir, "REPORT.md"), "w", encoding="utf8", newline="\n") as f:
        f.write("\n".join(rep) + "\n")


def generate(env, session, out_dir, title, project_id, log=print):
    """The whole run: generator project, Workbench, patch, reports."""
    project = make_generator_project(env["work_dir"], session)
    items, before = run_workbench(env, project, session, log)
    rdir = report_dir(env["work_dir"], project_id)
    os.makedirs(rdir, exist_ok=True)
    shutil.copy(items, os.path.join(rdir, "items.tsv"))
    if os.path.isfile(before):
        shutil.copy(before, os.path.join(rdir, "before.tsv"))
    skipped = os.path.join(os.path.dirname(items), "ArsenalPatch_skipped.tsv")
    if os.path.isfile(skipped):
        shutil.copy(skipped, os.path.join(rdir, "skipped.tsv"))
    json.dump({"log": session.log, "when": session.when, "server": session.server, "mods": session.mods},
              open(os.path.join(rdir, "session.json"), "w", encoding="utf8"), indent=1)
    return build_patch(env["work_dir"], session, out_dir, title, project_id, log)


def load_session(rdir):
    d = json.load(open(os.path.join(rdir, "session.json"), encoding="utf8"))
    return Session(d["log"], d["when"], [tuple(m) for m in d["mods"]], d.get("server", ""))


# ------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list-sessions", action="store_true", help="show mod lists found in the game logs")
    ap.add_argument("--server-config", help="read the mod list from a dedicated server's config.json instead of the game logs")
    ap.add_argument("--mods-dir", action="append", default=[], help="extra folder with downloaded mods (repeatable), e.g. the server's addons folder")
    ap.add_argument("--session", type=int, default=None, help="session number from --list-sessions (default: newest server join)")
    ap.add_argument("--out", help="patch addon folder (default: Workbench addons folder / ID)")
    ap.add_argument("--title", default=None, help='addon title (default "Arsenal Patch")')
    ap.add_argument("--id", default=None, help='addon ID, letters and digits (default "ArsenalPatch")')
    for key in USER_PATHS:
        ap.add_argument("--" + key.replace("_", "-"), dest=key, help=f"set the {key} path by hand (saved)")
    ap.add_argument("--rebuild", action="store_true", help="rewrite the patch from the last run (after editing excludes.txt or overrides.txt)")
    args = ap.parse_args()

    settings = load_settings()
    for key in USER_PATHS:
        if getattr(args, key):
            settings[key] = getattr(args, key)
    env = detect_environment(settings)
    project_id = args.id or settings.get("id") or "ArsenalPatch"
    title = args.title or settings.get("title") or "Arsenal Patch"
    out_dir = args.out or settings.get("out") or os.path.join(os.path.dirname(env["wb_profile"]), "addons", project_id)

    if args.rebuild:
        rdir = report_dir(env["work_dir"], project_id)
        build_patch(env["work_dir"], load_session(rdir), out_dir, title, project_id)
        return

    if args.server_config:
        session = session_from_config(args.server_config, default_mod_dirs(env) + args.mods_dir)
        print("Mod list:", session.label())
        missing = [n for n, _, f in session.mods if not f]
        if missing:
            print(f"  not found on this PC ({len(missing)}):", ", ".join(missing[:10]))
        if args.list_sessions:
            return
        rdir = generate(env, session, out_dir, title, project_id)
        settings.update({"id": project_id, "title": title, "out": out_dir})
        save_settings(settings)
        print("Reports:", rdir)
        return

    sessions = list_sessions(env["game_logs"])
    problems = [(k, m) for k, ok, m in check_environment(env) if not ok]
    if args.list_sessions:
        for k, ok, m in check_environment(env):
            print(f"{'OK ' if ok else 'BAD'} {k:12}: {env.get(k)}" + ("" if ok else f"\n    -> {m}"))
        print()
        for i, s in enumerate(sessions):
            print(f"[{i}] {s.label()}")
        return
    if problems:
        sys.exit("\n".join(f"{k}: {m}  (set it with --{k.replace('_', '-')})" for k, m in problems))
    if not sessions:
        sys.exit("No mod list found in the game logs. Join the server once, then run this again.")

    if args.session is None:
        servers = [i for i, s in enumerate(sessions) if s.server]
        if not servers:
            sys.exit("No server join found in the game logs. Join the server once, or pick one with --session N.")
        args.session = servers[0]
    session = sessions[args.session]
    print("Session:", session.label())
    rdir = generate(env, session, out_dir, title, project_id)
    settings.update({"id": project_id, "title": title, "out": out_dir})
    save_settings(settings)
    print("Reports:", rdir)


if __name__ == "__main__":
    main()
