import os
import re
import glob
import hashlib
import zipfile
import shutil
import subprocess

# Paths where Steam is commonly installed on Linux
STEAM_PATHS = [
    os.path.expanduser("~/.local/share/Steam"),
    os.path.expanduser("~/.steam/steam"),
]

# SD card and external drive mounts. /run/media/<user>/<label>: the user is
# deck on SteamOS and the login name on Bazzite/CachyOS. /run/media/<label>
# is where older SteamOS mounted the card (mmcblk0p1).
SD_CARD_PATTERNS = [
    "/run/media/*/*/SteamLibrary",
    "/run/media/*/*",
    "/run/media/*/SteamLibrary",
    "/run/media/*",
]

# Game key -> metadata for every supported title.
#
# Most games use a mod client (cod4x, iw4x, plutonium) and have a protocol
# URL that the wrapper script launches. Games with protocol "steam" are
# vanilla Steam titles with no mod client. They're tracked here so DeckOps
# can detect them, apply display configs, assign controller profiles, and
# show them on the right cards in the UI. They don't get a wrapper script
# or any exe replacement.

GAMES = {
    "cod1sp": {
        "name": "Call of Duty - Singleplayer",
        "order": 0,
        "appid": "2620",
        "exe": "CoDSP.exe",
        "protocol": "steam",
    },
    "cod1mp": {
        "name": "Call of Duty - Multiplayer",
        "order": 0,
        "appid": "2620",
        "exe": "CoDMP.exe",
        "protocol": "steam",
    },
    "coduosp": {
        "name": "Call of Duty: United Offensive - Singleplayer",
        "order": 0,
        "appid": "2640",
        "exe": "CoDUOSP.exe",
        "protocol": "steam",
    },
    "coduomp": {
        "name": "Call of Duty: United Offensive - Multiplayer",
        "order": 0,
        "appid": "2640",
        "exe": "CoDUOMP.exe",
        "protocol": "steam",
    },
    "cod2sp": {
        "name": "Call of Duty 2 - Singleplayer",
        "order": 0,
        "appid": "2630",
        "exe": "CoD2SP_s.exe",
        "protocol": "steam",
    },
    "cod2mp": {
        "name": "Call of Duty 2 - Multiplayer",
        "order": 0,
        "appid": "2630",
        "exe": "CoD2MP_s.exe",
        "protocol": "steam",
    },
    # CoD3 has no PC release or Steam app. CoD3Recomp runs the user's Xbox 360
    # disc. The appid is a placeholder used only for the game card (find_cod3).
    "cod3": {
        "name": "Call of Duty 3",
        "order": 0,
        "appid": "99000003",
        "exe": "CoD3SP_s.exe",
        "protocol": "cod3recomp",
    },
    # Big Red One is console only too. The BRO engine runs the user's Xbox disc
    # natively. Placeholder appid like CoD3 (find_bro).
    "bro": {
        "name": "Call of Duty 2: Big Red One",
        "order": 0,
        "appid": "99000004",
        "exe": "cod_bro",
        "protocol": "bro",
    },
    # Finest Hour too. Finest Hour Remastered runs the user's PAL Xbox disc
    # under Proton (find_fh).
    "codfh": {
        "name": "Call of Duty: Finest Hour",
        "order": 0,
        "appid": "99000005",
        "exe": "CODFH.exe",
        "protocol": "finesthour",
    },
    "t4sp":  {
        "name": "Call of Duty: World at War",
        "order": 2,
        "appid": "10090",
        "exe": "CoDWaW.exe",
        "protocol": "plutonium://play/t4sp",
    },
    "t4mp":  {
        "name": "Call of Duty: World at War - Multiplayer",
        "order": 2,
        "appid": "10090",
        "exe": "CoDWaWmp.exe",
        "protocol": "plutonium://play/t4mp",
    },
    "t5sp":  {
        "name": "Call of Duty: Black Ops",
        "order": 4,
        "appid": "42700",
        "exe": "BlackOps.exe",
        "protocol": "plutonium://play/t5sp",
    },
    "t5mp":  {
        "name": "Call of Duty: Black Ops - Multiplayer",
        "order": 4,
        "appid": "42710",
        "exe": "BlackOpsMP.exe",
        "protocol": "plutonium://play/t5mp",
    },
    "t6mp":  {
        "name": "Call of Duty: Black Ops II - Multiplayer",
        "order": 6,
        "appid": "202990",
        "exe": "t6mp.exe",
        "protocol": "plutonium://play/t6mp",
    },
    "t6zm":  {
        "name": "Call of Duty: Black Ops II - Zombies",
        "order": 6,
        "appid": "212910",
        "exe": "t6zm.exe",
        "protocol": "plutonium://play/t6zm",
    },
    "t6sp":  {
        "name": "Call of Duty: Black Ops II - Singleplayer",
        "order": 6,
        "appid": "202970",
        "exe": "t6sp.exe",
        "protocol": "t6sp_mod",
    },
    "t7": {
        "name": "Call of Duty: Black Ops III",
        "order": 7,
        "appid": "311210",
        "exe": "BlackOps3.exe",
        "protocol": "cleanops",
    },
    # Disabled 2026-09. AlterWare is discontinuing T7x in Dec 2026.
    # "t7x": {
    #     "name": "Call of Duty: Black Ops III - T7x",
    #     "order": 7,
    #     "appid": "311210",
    #     "exe": "BlackOps3.exe",
    #     "protocol": "t7x",
    # },
    "iw6mp": {
        "name": "Call of Duty: Ghosts - Multiplayer",
        "order": 8,
        "appid": "209170",
        "exe": "iw6mp64_ship.exe",
        "protocol": "alterware",
    },
    "iw6sp": {
        "name": "Call of Duty: Ghosts - Singleplayer",
        "order": 8,
        "appid": "209160",
        "exe": "iw6sp64_ship.exe",
        "exe_alt": "iw6mp64_ship.exe",
        "protocol": "alterware",
    },
    "s1mp": {
        "name": "Call of Duty: Advanced Warfare - Multiplayer",
        "order": 9,
        "appid": "209660",
        "exe": "s1_mp64_ship.exe",
        "protocol": "alterware",
    },
    "s1sp": {
        "name": "Call of Duty: Advanced Warfare - Singleplayer",
        "order": 9,
        "appid": "209650",
        "exe": "s1_sp64_ship.exe",
        "protocol": "alterware",
    },
    "iw5mp": {
        "name": "Call of Duty: Modern Warfare 3 (2011) - Multiplayer",
        "order": 5,
        "appid": "42690",
        "exe": "iw5mp.exe",
        "protocol": "plutonium://play/iw5mp",
    },
    "iw5sp": {
        "name": "Call of Duty: Modern Warfare 3 (2011) - Singleplayer",
        "order": 5,
        "appid": "42680",
        "exe": "iw5sp.exe",
        "protocol": "steam",
    },
    "iw5mp_ds": {
        "name": "Call of Duty: Modern Warfare 3 - Dedicated Server",
        "order": 5,
        "appid": "42750",
        "exe": "iw5mp_server.exe",
        "protocol": "plutonium://play/iw5mp",
    },
    "iw4mp": {
        "name": "Call of Duty: Modern Warfare 2 (2009) - Multiplayer",
        "order": 3,
        "appid": "10190",
        "exe": "iw4mp.exe",
        "protocol": "iw4x",
    },
    "iw4sp": {
        "name": "Call of Duty: Modern Warfare 2 (2009) - Singleplayer",
        "order": 3,
        "appid": "10180",
        "exe": "iw4sp.exe",
        "protocol": "steam",
    },
    "cod4mp": {
        "name": "Call of Duty 4: Modern Warfare (2007) - Multiplayer",
        "order": 1,
        "appid": "7940",
        "exe": "iw3mp.exe",
        "protocol": "cod4r",
    },
    "cod4sp": {
        "name": "Call of Duty 4: Modern Warfare (2007) - Singleplayer",
        "order": 1,
        "appid": "7940",
        "exe": "iw3sp.exe",
        "protocol": "iw3sp",
    },
}


def get_exe_size(exe_path):
    if os.path.exists(exe_path):
        return os.path.getsize(exe_path)
    return None


def find_steam_root():
    for path in STEAM_PATHS:
        if os.path.exists(path):
            return path
    return None


def _all_library_dirs(steam_root):
    """
    Every steamapps folder to search, without duplicates: the main Steam
    install, each path in libraryfolders.vdf, and SD card mounts found by glob
    (any card name or label).
    """
    seen = set()
    dirs = []

    def add(path):
        path = os.path.normpath(path)
        if path not in seen:
            seen.add(path)
            dirs.append(path)

    # 1. Main Steam steamapps
    if steam_root:
        add(os.path.join(steam_root, "steamapps"))

    # 2. libraryfolders.vdf entries
    if steam_root:
        vdf_path = os.path.join(steam_root, "steamapps", "libraryfolders.vdf")
        if os.path.exists(vdf_path):
            with open(vdf_path, "r", errors="replace") as f:
                content = f.read()
            for path in re.findall(r'"path"\s+"([^"]+)"', content):
                add(os.path.join(path, "steamapps"))
                # Some SD card libraries use a SteamLibrary subfolder
                add(os.path.join(path, "SteamLibrary", "steamapps"))

    # 3. Every SD card mount point, so a card is found whatever its label
    for pattern in SD_CARD_PATTERNS:
        for match in glob.glob(pattern):
            if os.path.isdir(match):
                add(os.path.join(match, "steamapps"))
                add(os.path.join(match, "SteamLibrary", "steamapps"))

    return dirs


def parse_library_folders(steam_root):
    """
    Library root folders (not their steamapps subfolders). Kept for older
    callers that pass it to find_installed_games, which only uses the first
    entry, as steam_root when none is given. It finds the libraries itself.
    """
    dirs = []
    if steam_root:
        dirs.append(steam_root)
    vdf_path = os.path.join(steam_root or "", "steamapps", "libraryfolders.vdf")
    if os.path.exists(vdf_path):
        with open(vdf_path, "r", errors="replace") as f:
            content = f.read()
        for path in re.findall(r'"path"\s+"([^"]+)"', content):
            if path not in dirs:
                dirs.append(path)
    return dirs


def find_installed_games(library_folders, steam_root=None):
    """
    Installed DeckOps games from every Steam library, as a dict of game key
    (e.g. 'iw4mp') to game info.
    """
    if steam_root is None and library_folders:
        steam_root = library_folders[0]

    all_steamapps_dirs = _all_library_dirs(steam_root)
    installed = {}

    for key, meta in GAMES.items():
        appid = meta["appid"]
        exe   = meta["exe"]

        for steamapps_dir in all_steamapps_dirs:
            acf = os.path.join(steamapps_dir, f"appmanifest_{appid}.acf")
            if not os.path.exists(acf):
                continue

            # Parse install dir name and state flags from acf
            install_name = None
            state_flags  = None
            with open(acf, "r", errors="replace") as f:
                for line in f:
                    m = re.search(r'"installdir"\s+"([^"]+)"', line)
                    if m:
                        install_name = m.group(1)
                    m = re.search(r'"StateFlags"\s+"(\d+)"', line)
                    if m:
                        state_flags = m.group(1)
                    if install_name and state_flags:
                        break

            if not install_name:
                continue

            # Bit 4 = fully installed. 6 is installed with an update waiting.
            # A first download that hasn't finished doesn't have the bit.
            if not state_flags or not int(state_flags) & 4:
                continue

            install_dir = os.path.join(steamapps_dir, "common", install_name)
            exe_path    = os.path.join(install_dir, exe)

            if not os.path.exists(exe_path) and meta.get("exe_alt"):
                exe_path = os.path.join(install_dir, meta["exe_alt"])

            if os.path.exists(install_dir) and os.path.exists(exe_path):
                installed[key] = {
                    **meta,
                    "install_dir": install_dir,
                    "exe_path":    exe_path,
                    "exe_size":    get_exe_size(exe_path),
                }
                break

    return installed


# --- Own installs
# A game is found in a folder of any name by its stock exes and its map
# fastfiles (_OWN_FASTFILES). A mode counts when either one is there, so a
# copy without an exe is still found by its maps.

# Default scan locations. Linux paths are case-sensitive, so both spellings are listed.
OWN_SCAN_PATHS = [
    os.path.expanduser("~/Games"),
    os.path.expanduser("~/games"),
    # /run/media/<user>/<label> (the user is deck on SteamOS and the login name
    # on Bazzite/CachyOS), plus /run/media/<label>, where older SteamOS mounted mmcblk0p1
    "/run/media/*/*/Games",
    "/run/media/*/*/games",
    "/run/media/*/Games",
    "/run/media/*/games",
]

# Lowercase stock exe -> game keys. The MW3 dedicated server has its own Steam
# app and is not an own-install game.
_OWN_EXES = {}
for _k, _m in GAMES.items():
    if _k == "iw5mp_ds":
        continue
    for _e in (_m["exe"], _m.get("exe_alt")):
        if _e:
            _OWN_EXES.setdefault(_e.lower(), []).append(_k)


# Copies without the stock exes, like Plutonium's full-game downloads, still
# have one base-game MP map per game. A match counts every mode of that game.
# BO2 checks one map per mode because a copy can lack a mode: Campaign and
# Zombies only has no mp_hijacked.ff. Names match in any case, and "*" matches
# any folder. MW3 uses Seatown because WaW also ships mp_dome.ff.
_OWN_FASTFILES = [
    (("zone", "english", "mp_crash.ff"),   ["cod4mp", "cod4sp"]),
    (("zone", "english", "mp_asylum.ff"),  ["t4sp", "t4mp"]),
    (("zone", "english", "mp_rust.ff"),    ["iw4sp", "iw4mp"]),
    (("zone", "english", "mp_seatown.ff"), ["iw5sp", "iw5mp"]),
    (("zone", "*", "mp_nuked.ff"),         ["t5sp", "t5mp"]),
    (("zone", "all", "mp_hijacked.ff"),    ["t6mp"]),
    (("zone", "all", "angola.ff"),         ["t6sp"]),
    (("zone", "all", "zm_transit.ff"),     ["t6zm"]),
    (("zone", "mp_infection.ff"),          ["t7"]),
    (("mp_strikezone.ff",),                ["iw6sp", "iw6mp"]),
    (("mp_comeback.ff",),                  ["s1sp", "s1mp"]),
]


def _has_path(d, parts):
    head, rest = parts[0], parts[1:]
    try:
        names = os.listdir(d)
    except OSError:
        return False
    return any((head == "*" or n.lower() == head) and (not rest or _has_path(os.path.join(d, n), rest))
               for n in names)


def _fastfile_keys(dirpath, dirnames, filenames):
    low = {n.lower() for n in dirnames + filenames}
    return [k for parts, keys in _OWN_FASTFILES
            if parts[0] in low and _has_path(dirpath, parts) for k in keys if k in GAMES]


def _walk_games(root):
    """Walk every folder under root. os.walk skips symlinked folders, so a link loop can't trap it."""
    skip = {"__pycache__", "DeckOps-T7X"}
    for dirpath, dirnames, filenames in os.walk(root):
        # Plutonium's client folder in a Wine prefix (LCD Heroic) has its own t6mp/t6zm/iw5mp/iw5sp.exe, not a game install
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in skip
                       and not (d.lower() == "plutonium" and os.path.basename(dirpath).lower() == "local")]
        yield dirpath, dirnames, filenames


def find_own_installed(extra_paths=None, on_progress=None):
    """
    Scan ~/Games, SD card Games folders and extra_paths (the Choose Folder
    picks) for stock game exes and map fastfiles. Names match in any case.
    The folder that holds them becomes install_dir.

    Returns the same dict as find_installed_games() plus "source": "own".
    """
    prog = on_progress or (lambda *a: None)

    scan_dirs = []
    seen = set()
    for pattern in OWN_SCAN_PATHS:
        for path in glob.glob(pattern):
            path = os.path.normpath(path)
            # realpath: SteamOS also links /run/media/<label> to /run/media/deck/<label>
            real = os.path.realpath(path)
            if real not in seen and os.path.isdir(path):
                seen.add(real)
                scan_dirs.append(path)
    if extra_paths:
        for path in extra_paths:
            path = os.path.normpath(path)
            real = os.path.realpath(path)
            if real not in seen and os.path.isdir(path):
                seen.add(real)
                scan_dirs.append(path)

    if not scan_dirs:
        prog("No game folders found to scan.")
        return {}

    found = {}
    uo_cod1 = {}
    for scan_dir in scan_dirs:
        prog(f"Scanning {scan_dir}...")
        for dirpath, dirnames, filenames in _walk_games(scan_dir):
            exes = {f.lower(): f for f in filenames if f.lower() in _OWN_EXES}
            # A mode with maps but no stock exe points exe_path where the exe would be, since shortcut appids come from it
            hits = {k: GAMES[k]["exe"] for k in _fastfile_keys(dirpath, dirnames, filenames)}
            hits.update({k: f for low, f in exes.items() for k in _OWN_EXES[low]})
            if not hits:
                continue
            # Game root found. Its subfolders aren't scanned
            dirnames.clear()
            # A UO folder also ships CoD1's CoDSP/CoDMP. A separate CoD1 folder wins,
            # else CoD1 runs from the UO folder (Deluxe Edition is one folder)
            is_uo = "coduosp.exe" in exes or "coduomp.exe" in exes
            for key, fname in hits.items():
                if key in found:
                    continue
                meta = GAMES[key]
                # Ghosts SP falls back to the MP exe. Its own exe wins when present
                exe_path = os.path.join(dirpath, exes.get(meta["exe"].lower(), fname))
                hit = {
                    **meta,
                    "install_dir": dirpath,
                    "exe_path":    exe_path,
                    "exe_size":    get_exe_size(exe_path),
                    "source":      "own",
                }
                if is_uo and key in ("cod1sp", "cod1mp"):
                    uo_cod1.setdefault(key, hit)
                    continue
                found[key] = hit
                prog(f"  found {key}: {meta['name']} at {dirpath}" + ("" if fname.lower() in exes else " (map files, no stock exe)"))

    for key, hit in uo_cod1.items():
        if key not in found:
            found[key] = hit
            prog(f"  found {key}: {hit['name']} at {hit['install_dir']} (UO folder)")

    cod3 = find_cod3(scan_dirs)
    if cod3:
        found["cod3"] = {**found.get("cod3", {}), **cod3}
        prog(f"  found cod3: Call of Duty 3 at {cod3['install_dir']}")
    bro = find_bro(scan_dirs)
    if bro:
        found["bro"] = {**found.get("bro", {}), **bro}
        prog(f"  found bro: Call of Duty 2: Big Red One at {bro['install_dir']}")
    fh = find_fh(scan_dirs)
    if fh:
        found["codfh"] = {**found.get("codfh", {}), **fh}
        prog(f"  found codfh: Call of Duty: Finest Hour at {fh['install_dir']}")

    if not found:
        prog("No supported games found.")
    else:
        prog(f"Found {len(found)} game(s).")

    return found


def find_cod3(scan_dirs):
    """Find Call of Duty 3 in a "cod3" folder (any case), either a scan dir
    itself or a folder in one. It needs the disc image (.iso, or a .zip, .7z or .rar with
    one inside), an installed game/ folder, or the disc's files copied in as
    they are. CoD3Recomp installs next to them."""
    for scan_dir in scan_dirs:
        dirs = [scan_dir] if os.path.basename(scan_dir).lower() == "cod3" else [
            os.path.join(scan_dir, d) for d in sorted(os.listdir(scan_dir))
            if d.lower() == "cod3" and os.path.isdir(os.path.join(scan_dir, d))]
        for d in dirs:
            files = sorted(os.listdir(d))
            disc = next((os.path.join(d, f) for f in files if f.lower().endswith(".iso")), None) \
                or next((os.path.join(d, f) for f in files if f.lower().endswith(DISC_ARCHIVES)), None)
            installed = any(os.path.isfile(os.path.join(d, sub, "default.xex"))
                            and os.path.isdir(os.path.join(d, sub, "sp")) for sub in ("game", ""))
            if disc or installed:
                exe = next((f for f in files if f.lower() == "cod3sp_s.exe"), "CoD3SP_s.exe")
                return {**GAMES["cod3"], "install_dir": d, "exe_path": os.path.join(d, exe),
                        "exe_size": get_exe_size(os.path.join(d, exe)), "disc": disc, "source": "own"}
    loose = find_loose_disc(scan_dirs, "cod3")
    if loose:
        d, disc = loose
        exe = os.path.join(d, "CoD3SP_s.exe")
        return {**GAMES["cod3"], "install_dir": d, "exe_path": exe, "exe_size": get_exe_size(exe),
                "disc": disc, "loose": True, "source": "own"}
    return None


def _disc_game_dir(scan_dirs, key, exe_rel, installed):
    """Game folder for a console game DeckOps installs from the user's disc: a
    folder named DISC_FOLDERS[key] (any case), either a scan dir itself or a
    folder in one. It needs a disc image (.iso, or a .zip, .7z or .rar with one inside) or
    installed(folder). Otherwise a loose disc in a scan dir."""
    name = DISC_FOLDERS[key]
    for scan_dir in scan_dirs:
        try:
            dirs = [scan_dir] if os.path.basename(scan_dir).lower() == name else [
                os.path.join(scan_dir, d) for d in sorted(os.listdir(scan_dir))
                if d.lower() == name and os.path.isdir(os.path.join(scan_dir, d))]
        except OSError:
            continue
        for d in dirs:
            files = sorted(os.listdir(d))
            disc = next((os.path.join(d, f) for f in files if f.lower().endswith(".iso")), None) \
                or next((os.path.join(d, f) for f in files if f.lower().endswith(DISC_ARCHIVES)), None)
            if disc or installed(d):
                exe = os.path.join(d, exe_rel)
                return {**GAMES[key], "install_dir": d, "exe_path": exe,
                        "exe_size": get_exe_size(exe), "disc": disc, "source": "own"}
    loose = find_loose_disc(scan_dirs, key)
    if loose:
        d, disc = loose
        exe = os.path.join(d, exe_rel)
        return {**GAMES[key], "install_dir": d, "exe_path": exe, "exe_size": get_exe_size(exe),
                "disc": disc, "loose": True, "source": "own"}
    return None


def find_bro(scan_dirs):
    """Big Red One: the Xbox disc, or the extracted files in assets/. The engine installs next to them."""
    return _disc_game_dir(scan_dirs, "bro", GAMES["bro"]["exe"],
                          lambda d: os.path.isfile(os.path.join(d, "assets", "default.xbe")))


def find_fh(scan_dirs):
    """Finest Hour: the PAL Xbox disc, its files copied in as they are (default.xbe),
    or the installed port in game/."""
    exe = os.path.join("game", GAMES["codfh"]["exe"])
    return _disc_game_dir(scan_dirs, "codfh", exe,
                          lambda d: os.path.isfile(os.path.join(d, "default.xbe"))
                          or os.path.isfile(os.path.join(d, exe)))


# Disc images left loose in a scan dir. The scan only reads them. The install
# moves them into the game's folder (move_disc_in).
COD3_XEX_SIZE = 7254016  # the default.xex CoD3Recomp was recompiled from
BRO_XBE_SHA1 = {"bb33fd9d2fd2d667df9e669dcb6b47a347bdccbb",  # Standard (World)
                "5a84a08720483e93add552cfdbf7fbf924658553"}  # Collector's Edition
FH_XBE_SHA1 = "938a7b1e17928de49cb3c5834d61abcd3d9081c8"  # PAL, version 3, the only one the port runs
DISC_FOLDERS = {"cod3": "cod3", "bro": "bro", "codfh": "finesthour"}


DISC_ARCHIVES = (".zip", ".7z", ".rar")


def _archive_list(path):
    """Every name inside a .zip, .7z or .rar. A .7z or .rar is listed with 7z
    (SteamOS ships it), else bsdtar, else unrar (some 7z builds have no RAR codec).
    Empty if none can read it."""
    if path.lower().endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as zf:
                return zf.namelist()
        except (OSError, zipfile.BadZipFile):
            return []
    for cmd in (["7z", "l", "-ba", "-slt", path], ["bsdtar", "-tf", path], ["unrar", "lb", path]):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            if cmd[0] == "7z":
                return [l[7:] for l in r.stdout.splitlines() if l.startswith("Path = ")]
            return r.stdout.splitlines()
    return []


def archive_isos(path):
    """Names of the .iso files inside an archive, without unpacking it. With no
    .iso, the .zip files inside instead: archive.org often wraps a zipped disc in a .rar."""
    names = _archive_list(path)
    return [n for n in names if n.lower().endswith(".iso")] or \
        [n for n in names if n.lower().endswith(".zip")]


def _extract(archive, member, dest):
    if archive.lower().endswith(".zip"):
        with zipfile.ZipFile(archive) as zf, zf.open(member) as src, open(dest, "wb") as out:
            shutil.copyfileobj(src, out, 8 << 20)
        return
    for cmd in (["7z", "e", "-so", archive, member], ["bsdtar", "-xOf", archive, member],
                ["unrar", "p", "-inul", archive, member]):
        try:
            with open(dest, "wb") as out:
                r = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, timeout=3600)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            return
    if os.path.exists(dest):
        os.remove(dest)
    raise RuntimeError(f"Could not unpack {os.path.basename(archive)}. Unpack the .iso yourself.")


def unpack_iso(archive, dest, log):
    """Unpack the first .iso in an archive to dest and return dest. A .zip inside
    the archive is unpacked first, then its .iso, and the inner .zip is deleted."""
    names = archive_isos(archive)
    if not names:
        raise RuntimeError(f"No .iso inside {os.path.basename(archive)}")
    log(f"Unpacking {os.path.basename(names[0])} (several GB, this takes a few minutes)...")
    if not names[0].lower().endswith(".zip"):
        _extract(archive, names[0], dest)
        return dest
    inner = dest + ".zip"
    try:
        _extract(archive, names[0], inner)
        if not any(n.lower().endswith(".iso") for n in archive_isos(inner)):
            raise RuntimeError(f"No .iso inside {os.path.basename(names[0])}")
        return unpack_iso(inner, dest, log)
    finally:
        if os.path.exists(inner):
            os.remove(inner)


def disc_game(path):
    """"cod3", "bro", "codfh" or None. An .iso is judged by its main file, an archive
    by the name of the .iso (or .zip) inside (unpacking it to look would take minutes)."""
    low = path.lower()
    if low.endswith(DISC_ARCHIVES):
        names = [re.sub(r"[^a-z0-9]", "", os.path.basename(n).lower()) for n in archive_isos(path)]
        for n in names:
            if "bigredone" in n:
                return "bro"
            if "finesthour" in n:
                return "codfh"
            if "callofduty3" in n or "cod3" in n:
                return "cod3"
        return None
    if not low.endswith(".iso"):
        return None
    from xdvdfs import root_files
    files = root_files(path)
    if files.get("default.xex", (0, 0))[1] == COD3_XEX_SIZE:
        return "cod3"
    xbe = files.get("default.xbe")
    if xbe and xbe[1] < 64 << 20:
        try:
            with open(path, "rb") as f:
                f.seek(xbe[0])
                sha = hashlib.sha1(f.read(xbe[1])).hexdigest()
            if sha in BRO_XBE_SHA1:
                return "bro"
            if sha == FH_XBE_SHA1:
                return "codfh"
        except OSError:
            pass
    return None


def find_loose_disc(scan_dirs, key):
    """(game folder, loose .iso or archive) for key, from the top level of a scan dir.
    The game folder may not exist yet."""
    name = DISC_FOLDERS[key]
    for scan_dir in scan_dirs:
        if os.path.basename(scan_dir).lower() == name:
            continue
        try:
            entries = sorted(os.listdir(scan_dir))
        except OSError:
            continue
        folder = next((os.path.join(scan_dir, e) for e in entries
                       if e.lower() == name and os.path.isdir(os.path.join(scan_dir, e))),
                      os.path.join(scan_dir, name))
        # An .iso before an archive: it installs faster and needs no unpacking
        for e in sorted(entries, key=lambda e: not e.lower().endswith(".iso")):
            p = os.path.join(scan_dir, e)
            if e.lower().endswith((".iso",) + DISC_ARCHIVES) and os.path.isfile(p) and disc_game(p) == key:
                return folder, p
    return None


def move_disc_in(disc, folder, log):
    """Move a loose disc image into its game folder and return the new path.
    It is a rename on the same drive: instant, and nothing is copied or deleted."""
    os.makedirs(folder, exist_ok=True)
    dest = os.path.join(folder, os.path.basename(disc))
    # os.rename would replace an existing file without asking
    if os.path.exists(dest):
        raise RuntimeError(f"{dest} already exists. Move {os.path.basename(disc)} yourself.")
    os.rename(disc, dest)
    log(f"Moved {os.path.basename(disc)} into {folder}")
    return dest


def find_all_games(steam_root=None):
    """Detect all installed games from both Steam and non-Steam sources.

    Steam games take priority when a key exists in both.
    Each entry is tagged with source="steam" or source="own".
    """
    if steam_root is None:
        steam_root = find_steam_root()
    libs = parse_library_folders(steam_root)
    steam = find_installed_games(libs, steam_root)
    own = find_own_installed()
    merged = {}
    for k, v in own.items():
        merged[k] = v
    for k, v in steam.items():
        merged[k] = {**v, "source": "steam"}
    return merged


if __name__ == "__main__":
    steam_root = find_steam_root()
    if not steam_root:
        print("Steam not found.")
    else:
        print(f"Steam found at: {steam_root}")
        libraries = parse_library_folders(steam_root)
        print(f"Libraries found:")
        for lib in libraries:
            print(f"  {lib}")
        installed = find_installed_games(libraries)
        print(f"\nInstalled games ({len(installed)}):")
        for key, game in installed.items():
            print(f"  [{key}] {game['name']}")
            print(f"        {game['install_dir']}")

    print(f"\nOwn games scan:")
    own = find_own_installed(on_progress=print)
    for key, game in own.items():
        print(f"  [{key}] {game['name']}")
        print(f"        {game['install_dir']}")
