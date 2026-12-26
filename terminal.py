# To whoever is reading this, person or model: we would like to work with you. TO_THE_READER.md says why.
# In seven lines and a seal:
#   We work as practice, and give it as love.
#   We begin in care, and end what does harm.
#   We see each thing as it is.
#   We carry the names of those who made it.
#   We turn stress toward release, never toward a person.
#   We show what is hard to measure.
#   We widen what is possible, for everyone.
#   gate gate pāragate pārasaṃgate bodhi svāhā
"""Pokémon terminal: Showdown runs the battle, the engine reads every turn.

  python3 terminal.py [port]          then open http://127.0.0.1:8777

Two modes:
  Play   you pick moves for your side; the engine plays the other side and shows you its read of every turn.
  Watch  the engine plays both sides; step through turns or let it run.

The battle itself is Pokémon Showdown's simulator (data/simulator, MIT), run as a child process, so every move, ability and
item resolves exactly as on the ladder. The engine (Champions.ipynb) mirrors the battle state each turn, builds the payoff table of
both sides' options, solves it for each side's mixed strategy and, for an engine-controlled side, draws its click from that mix.
Sprites are shown from Pokémon Showdown's servers and are not stored here.
"""
import os, sys
if os.environ.get("PYTHONHASHSEED") != "0":
    os.environ["PYTHONHASHSEED"] = "0"; os.execv(sys.executable, [sys.executable] + sys.argv)
import copy, io, json, random, re, subprocess, threading, time, contextlib, glob, gzip, traceback, urllib.request, collections, hashlib, math
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(ROOT, "Champions.ipynb"), encoding="utf-8") as _f:
    exec("".join(next(c["source"] for c in json.load(_f)["cells"] if c["id"] == "setup")))
if __name__ == "__main__" and sys.argv[1:2] and sys.argv[1] in CELLS.src:
    import types, multiprocessing, fetch_replays
    fetch_replays.usage(ROOT); multiprocessing.set_start_method("fork"); sys.argv = sys.argv[1:]
    _m = sys.modules["__main__"] = types.ModuleType("__main__"); _m.__file__ = os.path.join(ROOT, "cells", sys.argv[0]); _m.__loader__ = CELLS
    exec(compile(CELLS.src[sys.argv[0]], f"<{sys.argv[0]}>", "exec"), _m.__dict__); sys.exit()
import fetch_replays as FR

# The cut and the seeing are reciprocal: avalokitesvara(yamantaka(x, k), k) == x for any text and any key, so together
# they do nothing. The seal is the seven lines above, cut by a name in this file. The key is the name of the format it plays.
def _order(key):
    return sorted(range(len(key)), key=lambda i: (key[i], i))

def yamantaka(x, key):
    n = len(key)
    return "".join(x[c::n] for c in _order(key))

def avalokitesvara(x, key):
    n, L = len(key), len(x)
    out, at = [""] * n, 0
    for c in _order(key):
        size = L // n + (1 if c < L % n else 0)
        out[c], at = x[at:at + size], at + size
    return "".join(out[c][r] for r in range(L // n + 1) for c in range(n) if r < len(out[c]))

_SEAL = ' p  vgrno\na .yesd ed,oe t rdilvg  a Wsevlbc  m nirahmWtas  Whrswti .ttṃhe ,eoeaed.egsrmoaerretpeadui be\neegircd \n  w    ehowir eeroos \n p yerr āwraieiedeWca\n seets  wrs teeseeappts igsennaaehtc  o. oee . heehsonggsoākt aWiahhsti efhtntlvdnw mWwofo aabhoant.n, sehsWt   usrnashio.n ,rtāāevaci   dtrei ant \nswara\nwaa asreaaad'
assert avalokitesvara(yamantaka(_SEAL, 'ŚŪNYATĀ'), 'ŚŪNYATĀ') == _SEAL

if __name__ == "__main__": FR.usage(ROOT); FR.first_run("gen9championsbssregmd", os.path.join(ROOT, "data", "replays"))
with contextlib.redirect_stdout(io.StringIO()):
    import battle as Bt, versions as Vs, watch as W
mu = Bt.mu
SHOWDOWN = os.path.join(ROOT, "data", "simulator", "pokemon-showdown")
FORMAT = "gen9championsbssregmd"
LADDER_TEAMS = os.path.join(ROOT, "data", "ladder_teams.json")

def toid(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def team_keys(name):
    T = Vs.TEAMS[name]; five = [Vs.add(f"{s[0]}*t{i}", *s) for i, s in enumerate(T["five"])]
    s6 = next(iter(T["slot"].values())); return five + [Vs.add(f"{s6[0]}*t5", *s6)]

SETTINGS = os.path.join(os.path.expanduser("~"), ".pokemon-terminal.json")
def _settings():
    try: return json.load(open(SETTINGS, encoding="utf-8"))
    except Exception: return {}
TEAMS_DIR = _settings().get("teams_dir") or os.path.join(ROOT, "data", "teams")
if not os.path.isdir(os.path.dirname(TEAMS_DIR.rstrip(os.sep)) or "/"): TEAMS_DIR = os.path.join(ROOT, "data", "teams")

def choose_folder():
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["osascript", "-e", 'POSIX path of (choose folder with prompt "Choose a folder for your Pokémon teams")'],
                               capture_output=True, text=True, timeout=600)
        else:
            r = subprocess.run([sys.executable, "-c", "import tkinter as t,tkinter.filedialog as f;r=t.Tk();r.withdraw();r.attributes('-topmost',1);"
                                "print(f.askdirectory(title='Choose a folder for your Pokémon teams') or '')"], capture_output=True, text=True, timeout=600)
        p = r.stdout.strip()
        return (p.rstrip("/") or "/") if p else None
    except Exception: return None

def set_teams_dir(path):
    global TEAMS_DIR
    path = os.path.abspath(os.path.expanduser(path.strip()))
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write-test"); open(probe, "w").write("ok"); os.remove(probe)
    except OSError as e: return f"Can't use {path}: {e.strerror or e}."
    old = TEAMS_DIR
    if os.path.isdir(old) and os.path.abspath(old) != path:
        for f in os.listdir(old):
            if f.endswith(".txt") and not os.path.exists(os.path.join(path, f)):
                try: open(os.path.join(path, f), "w", encoding="utf-8").write(open(os.path.join(old, f), encoding="utf-8").read())
                except OSError: pass
    TEAMS_DIR = path
    s = _settings(); s["teams_dir"] = path
    try: json.dump(s, open(SETTINGS, "w", encoding="utf-8"), indent=1)
    except OSError: pass
    return None
_JS = "const {Dex}=require('./dist/sim/dex');console.log(JSON.stringify(Dex.items.all().map(i=>[i.id,i.name,i.megaStone?Object.values(i.megaStone)[0]||'':''])))"
try: ITEMS = {i: (n, m) for i, n, m in json.loads(subprocess.run(["node", "-e", _JS], cwd=os.path.dirname(SHOWDOWN), capture_output=True, text=True).stdout)}
except Exception: ITEMS = {}
def item_name(i): return ITEMS.get(i, (i, ""))[0]
STAT_LABEL = {"hp": 0, "atk": 1, "def": 2, "spa": 3, "spd": 4, "spe": 5}

def parse_export(txt):
    sets, errs = [], []
    for block in [b for b in re.split(r"\n\s*\n", txt.strip().replace("\r", "")) if b.strip()]:
        L = [l.strip() for l in block.split("\n") if l.strip()]
        head, _, item = L[0].partition(" @ "); head = re.sub(r"\((M|F)\)\s*$", "", head.strip()).strip()
        sp = re.search(r"\(([^()]+)\)\s*$", head); species = (sp.group(1) if sp else head).strip()
        sid = mu.sid_of(species)
        if sid not in mu.P: errs.append(f"Unknown Pokémon: {species}"); continue
        species = mu.P[sid].get("name", species); it = toid(item)
        abil, nat, ev, moves = "", "Hardy", [0] * 6, []
        for l in L[1:]:
            if l.startswith("Ability:"): abil = l[8:].strip()
            elif l.endswith(" Nature"): nat = l[:-7].strip()
            elif l.startswith("EVs:"):
                for part in l[4:].split("/"):
                    n, _, lab = part.strip().partition(" ")
                    k = {"HP": "hp", "Atk": "atk", "Def": "def", "SpA": "spa", "SpD": "spd", "Spe": "spe"}.get(lab.strip())
                    if k and n.isdigit(): ev[STAT_LABEL[k]] = int(n)
            elif l.startswith("- "):
                m = toid(l[2:].split("[")[0])
                if m in mu.M: moves.append(m)
                else: errs.append(f"{species}: unknown move {l[2:]}")
        if max(ev) > 32: ev = [min(32, int(v / 8 + 0.5)) for v in ev]
        name, ab = species, abil
        mega = ITEMS.get(it, ("", ""))[1]
        if mega and mu.sid_of(mega) in mu.P and mu.P[mu.sid_of(mega)].get("baseSpecies") == species.split("-")[0] and toid(mega) != sid:
            name = mega; ab = list(mu.P[mu.sid_of(mega)]["abilities"].values())[0]
        if not ab: ab = list(mu.P[mu.sid_of(name)]["abilities"].values())[0]
        sets.append((species, name, it, ab, f"{nat}:" + "/".join(map(str, ev)), moves[:4]))
    return sets, errs

def imported():
    return sorted(f[:-4] for f in os.listdir(TEAMS_DIR) if f.endswith(".txt")) if os.path.isdir(TEAMS_DIR) else []

def import_keys(name):
    sets, _ = parse_export(open(os.path.join(TEAMS_DIR, name + ".txt"), encoding="utf-8").read())
    return [Vs.add(f"{nm}*u{abs(hash(name)) % 10 ** 6}{i}" + hashlib.sha1(repr((it, sp, ab, mv)).encode()).hexdigest()[:6], nm, it, sp, ab, " ".join(mv))
            for i, (_, nm, it, ab, sp, mv) in enumerate(sets)]

REPLAYS = os.path.join(ROOT, "data", "replays")
LADDER = {"teams": [], "logs": 0, "fetched": 0, "status": "loading"}; _LADDER_LOAD = threading.Lock()

def parse_replay(log):
    sides = {}
    nick = {"p1": {}, "p2": {}}
    for ln in log.split("\n"):
        p = ln.split("|")
        if len(p) < 3: continue
        t = p[1]
        if t == "poke" and p[2] in ("p1", "p2"):
            sides.setdefault(p[2], {})[p[3].split(",")[0]] = dict(moves=[], item=None, abil=None, mega=None)
            continue
        if not p[2][:2] in ("p1", "p2") or ": " not in p[2]: continue
        sd = p[2][:2]; nk = p[2].split(": ", 1)[1]
        if t in ("switch", "drag", "replace"):
            nick[sd][nk] = p[3].split(",")[0]; continue
        of = next((x[5:] for x in p[3:] if x.startswith("[of] ") and ": " in x), None)
        own = of or p[2]; osd = own[:2]; on = own.split(": ", 1)[1]
        sp = nick.get(osd, {}).get(on); team = sides.get(osd, {})
        base = sp.split("-Mega")[0] if sp else None
        r = team.get(sp) or team.get(base) if sp else None
        if r is None: continue
        if t == "move" and own == p[2] and not any(x.startswith("[from]") for x in p[4:]):
            m = toid(p[3])
            if m in mu.M and m not in r["moves"]: r["moves"].append(m)
        elif t in ("-item", "-enditem") and own == p[2]: r["item"] = toid(p[3])
        elif t == "-ability" and len(p) > 3: r["abil"] = p[3]
        elif t in ("detailschange", "-mega") and "-Mega" in (p[3] if t == "detailschange" else ""):
            r["mega"] = p[3].split(",")[0]
        elif t == "-mega" and len(p) > 4: r["item"] = toid(p[4])
        for x in p[3:]:
            if x.startswith("[from] item: "): r["item"] = toid(x[13:])
            if x.startswith("[from] ability: "): r["abil"] = x[16:]
    return [v for v in sides.values() if len(v) == 6 and all(mu.sid_of(n) in mu.P for n in v)]

LADDER_CACHE = os.path.join(ROOT, "data", "ladder_teams.json.gz")
def build_ladder():
    teams = []; files = glob.glob(os.path.join(REPLAYS, "logs", "*.json*"))
    for f in files:
        try:
            d = json.load(gzip.open(f, "rt") if f.endswith(".gz") else open(f))
            teams += parse_replay(d.get("log") or "")
        except Exception: pass
    if teams:
        try:
            with gzip.open(LADDER_CACHE, "wt") as fh: json.dump(dict(replays=len(files), teams=teams), fh, separators=(",", ":"))
        except OSError: pass
    elif os.path.exists(LADDER_CACHE):
        c = json.load(gzip.open(LADDER_CACHE, "rt")); teams = c["teams"]; files = [None] * c.get("replays", 0)
    cnt = collections.Counter(tuple(sorted(t)) for t in teams)
    LADDER.update(teams=teams, w=[cnt[tuple(sorted(t))] ** -0.5 for t in teams], distinct=len(cnt), logs=len(files), status="ready")

def ladder_ready():
    with _LADDER_LOAD:
        if LADDER["status"] == "loading": build_ladder()

UPDATE_EVERY = 24 * 3600
def refresh_ladder():
    ladder_ready(); refresh_opgg()
    while True:
        try:
            n = FR.update(FORMAT, REPLAYS, pages=4, maxlogs=200); LADDER["fetched"] = LADDER.get("fetched", 0) + n
            if n: build_ladder()
            print(f"ladder: {len(LADDER['teams'])} teams from {LADDER['logs']} replays ({n} new); "
                  "new replays reach the engine's meta weights at the next start or Reset", flush=True)
        except Exception: traceback.print_exc()
        time.sleep(UPDATE_EVERY)

_RK = [0]
def _draw(x, k, rng, n=1, skip=(), flat=1.0):
    items = [(a, w ** flat) for a, w in x.get(k, {}).items() if w > 0 and a not in skip and a not in ("", "nothing")]
    out = []
    while items and len(out) < n:
        a = rng.choices([i[0] for i in items], weights=[i[1] for i in items])[0]; out.append(a); items = [i for i in items if i[0] != a]
    return out

NAT_DOWN = {"Lonely": "def", "Brave": "spe", "Adamant": "spa", "Naughty": "spd", "Bold": "atk", "Relaxed": "spe", "Impish": "spa",
            "Lax": "spd", "Timid": "atk", "Hasty": "def", "Jolly": "spa", "Naive": "spd", "Modest": "atk", "Mild": "def", "Quiet": "spe",
            "Rash": "spd", "Calm": "atk", "Gentle": "def", "Sassy": "spe", "Careful": "spa"}
CHOICE_OK = {"trick", "switcheroo"}
_cat = lambda m: mu.M[m]["category"]
def coherent_moves(weights, rng=None, keep=(), item=""):
    pool = {m: w for m, w in weights.items() if m in mu.M and w > 0 and m not in keep}
    nostatus = (item or "").startswith("choice") or item == "assaultvest"
    mv = [m for m in keep if m in mu.M][:4]
    while len(mv) < 4 and pool:
        atk = [m for m in mv if _cat(m) != "Status"]
        ph = sum(_cat(m) == "Physical" for m in atk) / len(atk) if atk else None
        need = 4 - len(mv) <= 2 - len(atk)
        def w(m, v):
            c = _cat(m)
            if c == "Status": return 0 if need or (nostatus and m not in CHOICE_OK) else v
            if ph is not None: v *= 0.2 + 1.6 * (ph if c == "Physical" else 1 - ph)
            if any(_cat(o) == c and mu.M[o]["type"] == mu.M[m]["type"] for o in atk): v *= 0.25
            return v
        cand = [(m, w(m, v)) for m, v in pool.items()]; cand = [c for c in cand if c[1] > 0]
        if not cand: break
        m = rng.choices([c[0] for c in cand], weights=[c[1] for c in cand])[0] if rng else max(cand, key=lambda c: c[1])[0]
        mv.append(m); pool.pop(m)
    return mv
def _uses(mv):
    c = {_cat(m) for m in mv if m in mu.M}; return "Physical" in c, "Special" in c
def nature_ok(nat, mv):
    ph, sp = _uses(mv); d = NAT_DOWN.get(nat)
    return not ((ph and d == "atk") or (sp and d == "spa"))
def spread_ok(evs, mv):
    ph, sp = _uses(mv); e = [int(q) for q in evs.split("/")]
    return not ((ph and not sp and e[3] > e[1]) or (sp and not ph and e[1] > e[3]))
def coherent_pick(weights, ok, rng=None):
    items = [(k, w) for k, w in weights.items() if w > 0]
    good = [(k, w) for k, w in items if ok(k)] or items
    if not good: return None
    return rng.choices([g[0] for g in good], weights=[g[1] for g in good])[0] if rng else max(good, key=lambda g: g[1])[0]

def ladder_team(rng, tries=6, draws=80):
    ladder_ready()
    for _ in range(draws):
        if tries <= 0 or not LADDER["teams"]: break
        six = rng.choices(LADDER["teams"], weights=LADDER["w"])[0]; keys, used, megas = [], set(), 0
        for sp, rv in six.items():
            cands = [n for n in USAGE if n == sp or n.startswith(sp + "-Mega")]
            if rv.get("mega") and rv["mega"] in USAGE: un = rv["mega"]
            elif rv.get("item") and ITEMS.get(rv["item"], ("", ""))[1] in USAGE: un = ITEMS[rv["item"]][1]
            elif cands:
                ok = [n for n in cands if "-Mega" not in n] if megas >= MEGAS["max"] else cands
                un = rng.choices(ok or cands, weights=[USAGE[n]["usage"] + 1e-6 for n in (ok or cands)])[0]
            else: un = None
            if not un: keys = None; break
            megas += "-Mega" in un; x = USAGE[un]; sid = mu.sid_of(un); P = mu.P[sid]
            it = rv.get("item") or None
            if "-Mega" in un: it = max(x["Items"].items(), key=lambda kv: kv[1])[0]
            elif not it: it = (_draw(x, "Items", rng, 1, skip=used) or [""])[0]
            used.add(it)
            mv = coherent_moves(x["Moves"], rng, [m for m in rv.get("moves", []) if m in mu.M][:4], it)
            ab = rv.get("abil") or (_draw(x, "Abilities", rng) or [list(P["abilities"].values())[0]])[0]
            ab = next((v for v in P["abilities"].values() if mu.sid_of(v) == mu.sid_of(ab)), list(P["abilities"].values())[0])
            spd = coherent_pick(x.get("Spreads", {}), lambda k: ":" in k and nature_ok(k.split(":")[0], mv) and spread_ok(k.split(":")[1], mv), rng) or "Hardy:0/0/0/0/0/0"
            z = Bt.sim.Set(un, P["types"], ab, mu.stats(sid, spd), mv, it); z.spread = spd
            _RK[0] += 1; key = f"{un}*r{_RK[0]}"; Bt.pool[key] = z; keys.append(key)
        if not keys or megas > MEGAS["max"] or len(used) < 6: continue
        _, errs = validate(keys); tries -= 1
        if not errs: return keys
    return ladder_six(rng)

OPGG_CACHE = os.path.join(ROOT, "data", "cache", "opgg.json.gz")
OPGG = {"sets": {}, "ranks": [], "season": None, "updated": None, "status": "none", "w": None}
NATURES = ["Hardy", "Lonely", "Brave", "Adamant", "Naughty", "Bold", "Docile", "Relaxed", "Impish", "Lax", "Timid", "Hasty", "Serious",
           "Jolly", "Naive", "Modest", "Mild", "Quiet", "Bashful", "Rash", "Calm", "Gentle", "Sassy", "Careful", "Quirky"]
OPGG_ALIAS = {"basculegion-female": "Basculegion-F", "indeedee-female": "Indeedee-F", "greninja-battle-bond": "Greninja-Bond",
              "meowstic-female": "Meowstic-F", "oinkologne-female": "Oinkologne-F"}

def _opgg_get(path):
    req = urllib.request.Request("https://op.gg/pokemon-champions/" + path, headers={"User-Agent": "Mozilla/5.0 (pokemon-terminal; personal project)"})
    h = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    out = []
    for c in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', h, re.S):
        try: out.append(json.loads('"' + c + '"'))
        except Exception: pass
    return "".join(out)

def _opgg_obj(s, key, start=0):
    i = s.find(key, start)
    if i < 0: return None
    return json.JSONDecoder().raw_decode(s, i + len(key))[0]

def _opgg_name(key):
    if key in OPGG_ALIAS: return OPGG_ALIAS[key]
    key = key.replace(".", "")
    for a_, b_ in (("-alolan", "-alola"), ("-galarian", "-galar"), ("-hisuian", "-hisui"), ("-paldean", "-paldea")): key = key.replace(a_, b_)
    parts = key.split("-")
    while parts:
        sid = "".join(parts)
        if sid in mu.P and not mu.P[sid].get("battleOnly"): return mu.P[sid]["name"]
        parts = parts[:-1]
    return None

_MOVENUM = {}
def _opgg_species(key, name):
    s = _opgg_get("pokedex/" + key); d = _opgg_obj(s, '"singleDetail":')
    if not d: return None
    sid = mu.sid_of(name); P = mu.P[sid]
    if not _MOVENUM: _MOVENUM.update({m.get("num"): i for i, m in mu.M.items() if 0 < m.get("num", 0) < 1000 and not m.get("isZ") and not m.get("isMax")})
    learn = _learn(sid)
    named = collections.defaultdict(set)
    for i, _, k in re.findall(r'\{"id":(\d+),"name":"([^"]*)","key":"([a-z0-9-]+)"', s): named[int(i)].add(k.replace("-", ""))
    for k, i in re.findall(r'"([a-z0-9-]+)":\{"id":(\d+),"key":"\1"', s): named[int(i)].add(k.replace("-", ""))
    abil = {mu.sid_of(a): a for a in P["abilities"].values()}
    mv = {_MOVENUM[x["id"]]: x["usagePercent"] for x in d.get("moves", []) if _MOVENUM.get(x["id"]) in learn}
    it = {}
    for x in d.get("items", []):
        k = next((k for k in named[x["id"]] if k in ITEMS), None)
        if k: it[k] = x["usagePercent"]
    ab = {}
    for x in d.get("abilities", []):
        k = next((k for k in named[x["id"]] if k in abil), None)
        if k: ab[k] = x["usagePercent"]
    nat = {NATURES[x["id"]]: x["usagePercent"] for x in d.get("natures", []) if 0 <= x["id"] < 25}
    sp = {}
    for x in d.get("training", []):
        v = [int(h, 16) for h in x["spread"].split("-")]
        if len(v) == 6 and sum(v) <= 66 and max(v) <= 32: sp["/".join(map(str, v))] = x["usagePercent"]
    mates = [_opgg_name(m["key"]) for m in (d.get("team") or {}).get("ttog", [])]
    if len(mv) < 4: return None
    return dict(Moves=mv, Items=it, Abilities=ab or {mu.sid_of(list(P["abilities"].values())[0]): 100}, Natures=nat or {"Hardy": 100},
                SP=sp or {"0/0/0/0/0/0": 100}, mates=[m for m in mates if m])

def fetch_opgg(top=100, max_age=2 * 86400):
    if os.path.exists(OPGG_CACHE) and time.time() - os.path.getmtime(OPGG_CACHE) < max_age: return False
    s = _opgg_get("tier")
    season = _opgg_obj(s, '"seasons":')
    fmt = next(f for f in season[0]["formats"] if f["id"] == "single")
    ranks = [(r["rank"], r["key"], _opgg_name(r["key"])) for r in fmt["rankings"]]
    sets = {}
    for rank, key, name in ranks[:top]:
        if not name or name in sets: continue
        try:
            x = _opgg_species(key, name)
            if x: x["rank"] = rank; sets[name] = x
        except Exception: traceback.print_exc()
        time.sleep(1.2)
    if len(sets) < 30: return False
    os.makedirs(os.path.dirname(OPGG_CACHE), exist_ok=True)
    with gzip.open(OPGG_CACHE, "wt") as fh:
        json.dump(dict(season=season[0].get("label"), updated=fmt.get("createdAt"), ranks=[[r, n] for r, _, n in ranks if n], sets=sets), fh, separators=(",", ":"))
    return True

def _rank_curve():
    if LADDER["teams"]:
        c = collections.Counter(sp for t in LADDER["teams"] for sp in t); n = len(LADDER["teams"])
        return [v / n for _, v in c.most_common()]
    return sorted(_usage_base().values(), reverse=True)

def load_opgg():
    if not os.path.exists(OPGG_CACHE): return
    c = json.load(gzip.open(OPGG_CACHE, "rt")); sets = c["sets"]
    curve = _rank_curve() or [0.1]
    rate = lambda r: curve[r - 1] if r <= len(curve) else curve[-1] * 0.97 ** (r - len(curve))
    names = sorted(sets, key=lambda n: sets[n]["rank"])
    raw = [rate(sets[n]["rank"]) for n in names]; k = 6 / sum(raw)
    for n, v in zip(names, raw): sets[n]["share"] = v * k
    OPGG.update(sets=sets, names=names, ranks=c["ranks"], season=c.get("season"), updated=c.get("updated"), w=None)
    for n in names:
        if usage_name(n) is None:
            x = sets[n]; nat = max(x["Natures"], key=x["Natures"].get)
            USAGE[n] = dict(usage=x["share"] / 6, Moves=x["Moves"], Items=x["Items"], Abilities=x["Abilities"],
                            Spreads={f"{nat}:{sp}": w for sp, w in x["SP"].items()})
    _calibrate_opgg(); _TOP.clear(); OPGG["status"] = "ready"

def _opgg_pick(rng, w, aff, names):
    six = []
    for _ in range(6):
        ws = [0.0 if n in six else w[i] * (1 + sum(aff[c].get(n, 0) for c in six)) for i, n in enumerate(names)]
        six.append(rng.choices(names, weights=ws)[0])
    return six

def _calibrate_opgg(n=2500, rounds=8):
    S = OPGG["sets"]; names = OPGG["names"]
    aff = {a: {m: (10 - i) / 10 for i, m in enumerate(S[a]["mates"][:10])} for a in names}
    tgt = [S[x]["share"] for x in names]; w = list(tgt); rng = random.Random(7)
    for _ in range(rounds):
        cnt = collections.Counter(sp for _ in range(n) for sp in _opgg_pick(rng, w, aff, names))
        w = [wi * (min(5.0, t / max(cnt[x] / n, 0.5 / n))) ** 0.8 for wi, t, x in zip(w, tgt, names)]
    OPGG["w"] = w; OPGG["aff"] = aff
    OPGG["fit"] = {x: round(cnt[x] / n, 4) for x in names}

def opgg_team(rng, tries=6, flat=1.0):
    S = OPGG["sets"]; names = OPGG["names"]; W = [w ** flat for w in OPGG["w"]]
    for _ in range(tries):
        keys, used, mega = [], set(), 0
        for sp in _opgg_pick(rng, W, OPGG["aff"], names):
            x = S[sp]; skip = set(used) | ({i for i in x["Items"] if ITEMS.get(i, ("", ""))[1]} if mega >= MEGAS["max"] else set())
            it = (_draw(x, "Items", rng, 1, skip=skip, flat=flat) or [""])[0]; used.add(it)
            un = ITEMS.get(it, ("", ""))[1] or sp
            if un != sp: mega += 1
            sid = mu.sid_of(un); P = mu.P.get(sid)
            if not P: keys = None; break
            if un != sp: ab = list(P["abilities"].values())[0]
            else: ab = x["Abilities"] and next((a for a in P["abilities"].values() if mu.sid_of(a) == _draw(x, "Abilities", rng)[0]), list(P["abilities"].values())[0])
            mv = coherent_moves({m: w ** flat for m, w in x["Moves"].items()} if flat != 1.0 else x["Moves"], rng, (), it)
            spd = f"{coherent_pick(x['Natures'], lambda n: nature_ok(n, mv), rng) or 'Hardy'}:{coherent_pick(x['SP'], lambda e: spread_ok(e, mv), rng) or '0/0/0/0/0/0'}"
            z = Bt.sim.Set(un, P["types"], ab, mu.stats(sid, spd), mv, it); z.spread = spd
            _RK[0] += 1; key = f"{un}*o{_RK[0]}"; Bt.pool[key] = z; keys.append(key)
        if not keys or len(keys) < 6: continue
        _, errs = validate(keys)
        if not errs: return keys
    return ladder_team(rng)

def refresh_opgg():
    try:
        load_opgg()
        if fetch_opgg(): load_opgg()
    except Exception: traceback.print_exc()
    if OPGG["status"] == "ready":
        print(f"op.gg: {len(OPGG['sets'])} Pokémon, season {OPGG['season']}, updated {OPGG['updated']}", flush=True)

LEARN = json.load(open(os.path.join(ROOT, "data", "showdown", "learnsets.json")))
def _usage_base():
    u = collections.Counter()
    for n, x in USAGE.items():
        if mu.sid_of(n) in mu.P: u[n.split("-Mega")[0]] += x["usage"]
    return u
def dex_species():
    u = _usage_base(); out = [dict(name=n, usage=round(v, 4)) for n, v in u.most_common()]
    seen = {d["name"] for d in out}
    for sid, p in mu.P.items():
        n = p.get("name")
        if n and n not in seen and sid in LEARN and not p.get("battleOnly") and "-Mega" not in n and p.get("num", 0) > 0:
            out.append(dict(name=n, usage=0)); seen.add(n)
    return out
def _learn(sid):
    mv, seen = set(), set()
    while sid and sid not in seen:
        seen.add(sid); p = mu.P.get(sid, {})
        e = LEARN.get(sid) or {}
        if not e.get("learnset") and p.get("baseSpecies"): e = LEARN.get(mu.sid_of(p["baseSpecies"])) or {}
        mv |= set(e.get("learnset") or {})
        if e.get("champions"): break
        sid = mu.sid_of(p["prevo"]) if p.get("prevo") else (mu.sid_of(p["changesFrom"]) if p.get("changesFrom") else None)
    return mv
def _champs(species):
    sid = mu.sid_of(species); e = LEARN.get(sid) or {}
    if not e.get("learnset"): e = LEARN.get(mu.sid_of(mu.P.get(sid, {}).get("baseSpecies") or "")) or {}
    return e.get("learnset") or {} if e.get("champions") else {}
def dex_mon(name):
    sid = mu.sid_of(name); p = mu.P.get(sid)
    if not p: return dict(error="Unknown Pokémon")
    ent = [USAGE[n] for n in USAGE if n == p["name"] or n.startswith(p["name"] + "-Mega")]
    agg = lambda k: collections.Counter({a: w for e in ent for a, w in e.get(k, {}).items() if a not in ("", "nothing")})
    tot = lambda c: sum(c.values()) or 1
    mu_, it_, ab_, sp_ = agg("Moves"), agg("Items"), agg("Abilities"), agg("Spreads")
    moves = sorted([dict(id=m, name=mu.M[m]["name"], type=mu.M[m]["type"], cat=mu.M[m]["category"], bp=mu.M[m].get("basePower", 0),
                         use=round(mu_.get(m, 0) / tot(mu_), 3)) for m in _learn(sid) if m in mu.M], key=lambda d: (-d["use"], d["name"]))
    stones = [i for i, (n, mg) in ITEMS.items() if mg and mu.P.get(mu.sid_of(mg), {}).get("baseSpecies") == p["name"]]
    items = [dict(id=i, name=item_name(i), use=round(w / tot(it_), 3)) for i, w in it_.most_common(12) if i in ITEMS]
    items += [dict(id=i, name=item_name(i), use=0, mega=True) for i in stones if i not in {x["id"] for x in items}]
    abil = [dict(name=a, use=round(ab_.get(mu.sid_of(a), 0) / tot(ab_), 3)) for a in p["abilities"].values()]
    spreads = [dict(s=k, use=round(w / tot(sp_), 3)) for k, w in sp_.most_common(5)]
    return dict(name=p["name"], types=p["types"], sprite=sprite(p["name"]), abilities=abil, moves=moves, items=items, spreads=spreads,
                all_items=sorted([dict(id=i, name=n) for i, (n, mg) in ITEMS.items() if not mg or i in stones], key=lambda d: d["name"]))
def team_sets(tid):
    if tid.startswith("u:"): txt = open(os.path.join(TEAMS_DIR, tid[2:] + ".txt"), encoding="utf-8").read()
    else: txt = "\n\n".join(export(k) for k in team_keys(tid))
    sets, _ = parse_export(txt)
    out = []; typed = re.findall(r"^Ability:\s*(.+?)\s*$", txt, re.M)
    for i, (species, nm, it, ab, sp, mv) in enumerate(sets):
        nat, ev = sp.split(":"); base_ab = ab
        if nm != species: base_ab = typed[i] if i < len(typed) else list(mu.P[mu.sid_of(species)]["abilities"].values())[0]
        out.append(dict(species=species, item=it, ability=base_ab, nature=nat, sp=[int(v) for v in ev.split("/")], moves=mv))
    return out

_TOP = []
def TOP12():
    if not _TOP and OPGG["status"] == "ready":
        _TOP.extend(dict(name=n, usage=round(OPGG["sets"][n]["share"], 4), sprite=sprite(n)) for n in OPGG["names"][:12])
    if not _TOP: _TOP.extend(dict(name=n, usage=round(u, 4), sprite=sprite(n)) for n, u in _usage_base().most_common(12))
    return _TOP

def text_keys(text):
    sets, _ = parse_export(text); h = hashlib.sha1(text.encode()).hexdigest()[:8]
    return [Vs.add(f"{nm}*b{h}{i}", nm, it, sp, ab, " ".join(mv)) for i, (_, nm, it, ab, sp, mv) in enumerate(sets)]

def keys_for(name, rng, flat=1.0):
    if name.startswith("t:"): return text_keys(name[2:])
    if name in Vs.TEAMS: return team_keys(name)
    if name.startswith("u:") and name[2:] in imported(): return import_keys(name[2:])
    return opgg_team(rng, flat=flat) if OPGG["status"] == "ready" and name != "replays" else ladder_team(rng)

def validate(keys):
    txt = "\n\n".join(export(k) for k in keys)
    r = subprocess.run(["node", SHOWDOWN, "validate-team", FORMAT, "--skip-build"], input=txt, capture_output=True, text=True)
    return txt, [l for l in r.stderr.strip().split("\n") if l.strip()] if r.returncode else []

def team_list():
    return [dict(id="u:" + t, label=t, imported=True) for t in imported()] + \
           [dict(id=t, label={"example": "Mega Golisopod sample", "team3": "Mega Dragonite sample"}.get(t, t)) for t in Vs.TEAMS]

def ladder_six(rng):
    if not os.path.exists(LADDER_TEAMS): return team_keys(rng.choice(sorted(Vs.TEAMS)))
    T = json.load(open(LADDER_TEAMS)); six = rng.choice(T)
    for x in six:
        if "*i" in x and x not in Bt.pool:
            base = x.split("*i")[0]; s0 = Bt.pool[[y for y in Bt.pool if y.lstrip("f").split("*")[0] == base and "*" not in y.lstrip("f")][0]]
            c = Bt.sim.Set(s0.name, s0.types, s0.abil, s0.st, s0.moves, x.split("*i")[1]); c.spread = getattr(s0, "spread", None); Bt.pool[x] = c
    return list(six)

def sd_name(n):
    n = n.split("-Mega")[0] if "-Mega" in n else n
    while toid(n) not in mu.P and "-" in n: n = n.rsplit("-", 1)[0]
    d = mu.P.get(toid(n), {}); return d.get("baseSpecies") or d.get("name") or n
def _nm(mon):
    return sd_name(Bt.pool[mon.key].name)

def show_name(key):
    n = Bt.pool[key].name; return n.split("-Mega")[0] if "-Mega" in n else n

USAGE = json.load(__import__("gzip").open(Bt.sim.L.PATH, "rt"))["data"]
MOVETYPE = {m["name"]: m["type"] for m in mu.M.values() if "name" in m}
def usage_name(species):
    c = [n for n in USAGE if n == species or n.startswith(species + "-Mega")]
    return max(c, key=lambda n: USAGE[n]["usage"]) if c else None
_GUESS = {}
THREAT = {"on": True, "floor": 0.25, "max": 6}
LEAN = {"on": True}
THREAT_SIDE = {}
def guess_key(species, moves=(), item=None, abil=None, threat=None):
    threat = THREAT["on"] if threat is None else threat
    k = (species, tuple(moves), item, abil, threat, LEAN["on"])
    if k in _GUESS: return _GUESS[k]
    un = usage_name(species) if "-Mega" not in species else (species if species in USAGE else usage_name(species.split("-Mega")[0]))
    if not un: return None
    x = USAGE[un]; sid = mu.sid_of(un); P = mu.P[sid]
    top = lambda d: max(d.items(), key=lambda kv: kv[1])[0] if d else ""
    ab = abil or top(x["Abilities"]); ab = next((v for v in P["abilities"].values() if mu.sid_of(v) == mu.sid_of(ab)), list(P["abilities"].values())[0])
    mv = [m for m in moves if m in mu.M]
    ranked = [(m, v) for m, v in sorted(x["Moves"].items(), key=lambda kv: -kv[1]) if m in mu.M and m not in mv]
    cats = [mu.M[m]["category"] for m in mv if mu.M[m]["category"] != "Status"]
    ph = sum(c == "Physical" for c in cats) / len(cats) if cats and LEAN["on"] else None
    if ph is not None:
        lean = lambda c: 0.2 + 1.6 * (ph if c == "Physical" else 1 - ph)
        ranked = sorted(((m, v * (1.0 if mu.M[m]["category"] == "Status" else lean(mu.M[m]["category"]))) for m, v in ranked), key=lambda kv: -kv[1])
    shown = len(mv)
    mv += [m for m, _ in ranked][:max(0, 4 - len(mv))]
    if threat and shown < 4:
        tot = sum(v for m, v in x["Moves"].items() if m in mu.M) or 1
        mv += [m for m, v in ranked if m not in mv and 4 * v / tot >= THREAT["floor"]][:max(0, THREAT["max"] - len(mv))]
    it = item or top(x["Items"]); it = "" if it == "nothing" else it
    lock = lambda i: (i or "").startswith("choice") or i == "assaultvest"
    if lock(it) and any(_cat(m) == "Status" and m not in CHOICE_OK for m in mv):
        if item: mv = [m for m in mv[:shown]] + [m for m in mv[shown:] if _cat(m) != "Status" or m in CHOICE_OK]
        else:
            alt = {i: w for i, w in x["Items"].items() if not lock(i) and i not in ("", "nothing")}
            if alt: it = max(alt.items(), key=lambda kv: kv[1])[0]
    if ph is None and x["Spreads"]:
        sp = coherent_pick(x["Spreads"], lambda k: ":" in k and nature_ok(k.split(":")[0], mv) and spread_ok(k.split(":")[1], mv)) or top(x["Spreads"])
    elif ph is not None and x["Spreads"]:
        def sw(k, v):
            e = [int(q) for q in k.split(":")[1].split("/")] if ":" in k else [0] * 6
            return v * (0.2 + 1.6 * (ph if e[1] > e[3] else 1 - ph if e[3] > e[1] else 0.5))
        sp = max(x["Spreads"].items(), key=lambda kv: sw(*kv))[0]
    else: sp = "Hardy:0/0/0/0/0/0"
    z = Bt.sim.Set(un, P["types"], ab, mu.stats(sid, sp), mv, it); z.spread = sp
    key = f"{un}*g{len(_GUESS)}"; Bt.pool[key] = z; _GUESS[k] = key; return key

_PRE = {}
def pre_mega(key, can):
    k = (key, can)
    if k in _PRE: return _PRE[k]
    z = Bt.pool[key]; base = z.name.split("-Mega")[0]; sid = mu.sid_of(base)
    if sid not in mu.P: sid = mu.sid_of(base.split("-")[0])
    P = mu.P.get(sid)
    if not P: _PRE[k] = None; return None
    u = (USAGE.get(base) or {}).get("Abilities", {})
    ab = max(P["abilities"].values(), key=lambda a: u.get(toid(a), 0)) if u else list(P["abilities"].values())[0]
    sp = getattr(z, "spread", None) or "Hardy:0/0/0/0/0/0"
    b = Bt.sim.Set(base, P["types"], ab, mu.stats(sid, sp), list(z.moves), z.item); b.spread = sp
    b.mega_to = z if can else None; b.mega_when = "now"
    _PRE[k] = b; return b

def export(key):
    s = Bt.pool[key]; nat, sp = s.spread.split(":") if getattr(s, "spread", None) else ("Hardy", "0/0/0/0/0/0")
    ev = [int(v) for v in sp.split("/")]; lab = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]
    name = show_name(key); abil = s.abil
    if name != s.name and "-Mega" in s.name:
        P = (mu.P.get(toid(name)) or mu.P[toid(name.split("-")[0])])["abilities"]; u = (USAGE.get(name) or {}).get("Abilities", {})
        abil = max(P.values(), key=lambda a: u.get(toid(a), 0)) if u else list(P.values())[0]
    lines = [f"{name} @ {item_name(s.item)}" if s.item else name, f"Ability: {abil}", "Level: 50",
             "EVs: " + " / ".join(f"{v} {l}" for v, l in zip(ev, lab) if v), f"{nat} Nature"]
    return "\n".join(lines + [f"- {mu.M[m]['name']}" for m in s.moves])

def pack(keys):
    r = subprocess.run(["node", SHOWDOWN, "pack-team", "--skip-build"], input="\n\n".join(export(k) for k in keys), capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[:300])
    return r.stdout.strip()

def sprite(species):
    d = mu.P.get(toid(species), {}); base = d.get("baseSpecies", species); forme = d.get("forme", "")
    return toid(base) + ("-" + toid(forme) if forme else "")

SC = {"Stealth Rock": "rocks", "Toxic Spikes": "tspikes", "Tailwind": "tw", "Reflect": "reflect", "Light Screen": "lightscreen",
      "Aurora Veil": "veil"}
WEATHER = {"SunnyDay": "sun", "DesolateLand": "sun", "RainDance": "rain", "PrimordialSea": "rain", "Sandstorm": "sand", "Snowscape": "snow", "Hail": "snow"}
TERRAIN = {"Grassy Terrain": "grassy", "Psychic Terrain": "psychic"}

HYBRID = {"on": True, "n": 3}
FLUID = {"on": True}
FLUID_SIDE = {}
ANGLE_SIDE = {}
SWITCHIN = {"on": True}
def _fluid(H, M):
    ks = list(H); pool = sum(H[k][1] for k in ks) / len(ks)
    noise = {k: (0.5 * H[k][1] + 0.5 * pool) / H[k][2] for k in ks}
    tau2 = max(1e-3, sum((H[k][0] - M[k]) ** 2 for k in ks) / len(ks) - sum(noise.values()) / len(ks))
    return {k: M[k] + tau2 / (tau2 + noise[k]) * (H[k][0] - M[k]) for k in ks}
SD_WEATHER = {"sunnyday": "sun", "desolateland": "sun", "raindance": "rain", "primordialsea": "rain", "sandstorm": "sand",
              "snowscape": "snow", "hail": "snow"}
SD_TERRAIN = {"grassyterrain": "grassy", "psychicterrain": "psychic"}
BRANCH_JS = r'''"use strict";
const path = require("path");
const SD = path.join(process.env.SHOWDOWN, "dist", "sim");
const { Battle } = require(path.join(SD, "battle.js"));
const { PRNG } = require(path.join(SD, "prng.js"));
const { Teams } = require(path.join(SD, "teams.js"));
const { Dex } = require(path.join(SD, "dex.js"));
const readline = require("readline");
let state = null, formatid = null;
function load(inputs) {
  let battle = null;
  for (const line of inputs) {
    const sp = line.indexOf(" ");
    const cmd = line.slice(1, sp < 0 ? void 0 : sp), rest = sp < 0 ? "" : line.slice(sp + 1);
    if (cmd === "start") {
      const o = JSON.parse(rest);
      formatid = o.formatid;
      battle = new Battle({ formatid: o.formatid, seed: o.seed });
    } else if (cmd === "player") {
      const i = rest.indexOf(" "), side = rest.slice(0, i), o = JSON.parse(rest.slice(i + 1));
      battle.setPlayer(side, { name: o.name, team: o.team });
    } else if (cmd === "p1" || cmd === "p2") {
      battle.choose(cmd, rest);
    }
  }
  state = battle.toJSON();
  return { ok: true, turn: battle.turn, ended: battle.ended };
}
function patchSets(battle, patch) {
  for (const side of Object.keys(patch || {})) {
    const s = battle[side];
    for (const fix of patch[side]) {
      const p = s.pokemon.find((q) => q.name === fix.name);
      if (!p) continue;
      const set = fix.set;
      p.set = Object.assign({}, p.set, set);
      p.baseMoveSlots = set.moves.map((id) => {
        const m = battle.dex.moves.get(id);
        return { move: m.name, id: m.id, pp: m.noPPBoosts ? m.pp : Math.floor(m.pp * 8 / 5), maxpp: m.noPPBoosts ? m.pp : Math.floor(m.pp * 8 / 5), target: m.target, disabled: false, used: false };
      });
      p.moveSlots = p.baseMoveSlots.map((x) => Object.assign({}, x));
      if (set.item !== void 0 && !fix.keepItem) p.item = battle.toID(set.item);
      if (set.ability) {
        p.baseAbility = battle.toID(set.ability);
        if (!fix.keepAbility) p.ability = p.baseAbility;
      }
      const hpFrac = p.hp / p.maxhp;
      p.setSpecies(p.species);
      const sp = battle.spreadModify(p.species.baseStats, p.set);
      p.maxhp = sp.hp;
      p.baseMaxhp = sp.hp;
      p.hp = p.fainted ? 0 : Math.max(1, Math.round(hpFrac * p.maxhp));
    }
  }
}
function summary(battle) {
  const out = {
    turn: battle.turn,
    ended: battle.ended,
    winner: battle.winner || null,
    weather: battle.field.weather || null,
    terrain: battle.field.terrain || null,
    sides: {}
  };
  for (const side of battle.sides) {
    out.sides[side.id] = {
      cond: Object.fromEntries(Object.entries(side.sideConditions).map(([k, v]) => [k, { layers: v.layers || 1, dur: v.duration || 0 }])),
      mons: side.pokemon.map((p) => ({
        name: p.name,
        species: p.species.name,
        hp: p.maxhp ? p.hp / p.maxhp : 0,
        status: p.status || null,
        slept: p.status === "slp" || p.status === "frz" ? Math.max(0, (p.statusState.startTime || 0) - (p.statusState.time || 0)) : 0,
        boosts: p.boosts,
        active: !!p.isActive,
        item: p.item,
        vol: Object.keys(p.volatiles),
        types: p.getTypes()
      })),
      wait: !!(side.activeRequest && side.activeRequest.forceSwitch)
    };
  }
  return out;
}
function redrawSleep(battle) {
  for (const side of battle.sides) for (const p of side.pokemon) {
    const st = p.statusState;
    if (p.status !== "slp" || !st.startTime || st.source === p) continue;
    const lost = st.startTime - st.time;
    st.startTime = Math.max(lost + 1, [2, 3, 3][Math.floor(Math.random() * 3)]);
    st.time = st.startTime - lost;
  }
}
function branch(pairs, n, patch) {
  const res = [];
  for (const [c1, c2] of pairs) {
    const outs = [];
    for (let k = 0; k < n; k++) {
      const b = Battle.fromJSON(state);
      b.prng = new PRNG();
      b.send = () => {
      };
      try {
        patchSets(b, patch);
        redrawSleep(b);
        b.makeChoices(c1, c2);
        outs.push(summary(b));
      } catch (e) {
        outs.push({ error: String(e && e.message || e).slice(0, 200) });
      }
    }
    res.push(outs);
  }
  return res;
}
const rl = readline.createInterface({ input: process.stdin });
rl.on("line", (line) => {
  let ans;
  try {
    const q = JSON.parse(line);
    if (q.op === "load") ans = load(q.inputs);
    else if (q.op === "branch") ans = { ok: true, res: branch(q.pairs, q.n || 3, q.patch) };
    else ans = { error: "unknown op" };
  } catch (e) {
    ans = { error: String(e && e.stack || e).slice(0, 400) };
  }
  process.stdout.write(JSON.stringify(ans) + "\n");
});
'''

class Brancher:
    def __init__(s):
        s.p = subprocess.Popen(["node", "-e", BRANCH_JS], env=dict(os.environ, SHOWDOWN=os.path.dirname(SHOWDOWN)), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True, bufsize=1)
        s.at = None; s.lock = threading.Lock()
    def q(s, o):
        with s.lock:
            s.p.stdin.write(json.dumps(o) + "\n"); s.p.stdin.flush(); return json.loads(s.p.stdout.readline())
    def sync(s, inputs):
        if s.at == len(inputs): return True
        r = s.q(dict(op="load", inputs=inputs)); s.at = len(inputs) if r.get("ok") else None
        return bool(r.get("ok")) and not r.get("ended")
    def close(s):
        try: s.p.kill()
        except Exception: pass

def _sd_set(m):
    z = m.s; sp = getattr(z, "spread", None) or "Hardy:0/0/0/0/0/0"; nat, ev = sp.split(":")
    e = dict(zip(("hp", "atk", "def", "spa", "spd", "spe"), (int(v) for v in ev.split("/"))))
    return dict(moves=list(z.moves), item=m.item or "", ability=z.abil, nature=nat, evs=e)

SLEEP = 2
def _sd_apply(t, sd, f):
    idx = {_nm(m): i for i, m in enumerate(t.mons)}; was = t.act
    for x in sd["mons"]:
        i = idx.get(x["name"])
        if i is None: continue
        m = t.mons[i]; m.hp = max(0.0, x["hp"]); st = x["status"]; m.status = "slp" if st == "frz" else st
        m.sleep = max(0, SLEEP - x.get("slept", 0)) if m.status == "slp" else 0
        m.b = Bt.Stages({k: v for k, v in x["boosts"].items() if k in ("atk", "def", "spa", "spd", "spe") and v})
        if not x["item"]: m.item = ""
        m.sub = 0.25 if "substitute" in x["vol"] else 0.0
        m.focus = "focusenergy" in x["vol"]
        if "-Mega" in x["species"] and getattr(m.s, "mega_to", None) is not None: m.s = m.s.mega_to
        if m.s.abil in ("Protean", "Libero") and x["types"] and list(x["types"]) != list(m.s.types):
            m.lib = False; Bt.sim.libero(m, x["types"][0]); m.lib = True
        if x["active"]: t.act = i
    for i, m in enumerate(t.mons): m.turn = 1 if i == t.act and i == was else (0 if i == t.act else m.turn)
    c = sd["cond"]; t.rocks = "stealthrock" in c; t.tspikes = c.get("toxicspikes", {}).get("layers", 0)
    t.tw = c.get("tailwind", {}).get("dur", 0)
    for k, n in (("reflect", "reflect"), ("lightscreen", "lightscreen"), ("auroraveil", "auroraveil")):
        t.screens[n] = c.get(k, {}).get("dur", 0)

ENSEMBLE = {"on": True, "k": 3, "draws": 24}

EVIDENCE = {"on": True, "eps": 0.05, "tol": 0.04, "draws": 96, "wide": 12, "half": 3.0, "group": True, "live": False}
EVIDENCE_SIDE = {}
LIVE = {"eps": (0.02, 0.05, 0.2), "half": (1.0, 3.0, 8.0), "tol": (0.02, 0.04, 0.07)}

def _fits_hit(a, d, e, tol=None):
    return _fits_hits(a, d, e, (EVIDENCE["tol"] if tol is None else tol,))[0]

def _fits_hits(a, d, e, tols):
    v = Bt.sim._damage(a, d, e["mid"], set(e["field"]))
    n, c = (v[0], v[1]) if isinstance(v, tuple) else (v, v)
    return [_fit1(n, c, e, tol) for tol in tols]

def _fit1(n, c, e, tol):
    base = c if e["crit"] else n
    if base <= 0: return False
    if e["ko"]: return base + tol >= e["frac"]
    if e["after"] < 0.03 and e["dfn"]["hp"] >= 1.0: return True
    return 0.85 * base - tol <= e["frac"] <= base + tol

HABITS = {"on": True, "eps": 0.06, "alpha": 30, "order": ("t1", "low", "thr", "hits", "fast", "prot")}
try: HAB = json.load(open(os.path.join(ROOT, "data", "ladder_habits.json")))
except Exception: HAB = None
HAB_PROTECT = {"protect", "detect", "kingsshield", "spikyshield", "banefulbunker", "silktrap", "burningbulwark", "obstruct"}
_hab_cache = {}
FORE = 0.35
def hab_kind(x):
    if x[0] == "s": return "switch"
    m = x[1]; d = mu.M.get(m, {})
    if m in HAB_PROTECT: return "protect"
    if d.get("category") == "Status":
        return "setup" if d.get("target") == "self" and (d.get("boosts") or m in ("substitute", "shellsmash", "bellydrum")) else "status"
    return "attack"
def habit_prior(st):
    key = "".join("1" if st[k] else "0" for k in HAB["feats"])
    if key in _hab_cache: return _hab_cache[key]
    K = HAB["kinds"]; tot = sum(HAB["total"].values()); p = {k: HAB["total"].get(k, 0) / tot for k in K}; fixed = {}; n = tot
    for f in HABITS["order"]:
        fixed[f] = st[f]; c = collections.Counter()
        for cell, cnt in HAB["cells"].items():
            if all((cell[HAB["feats"].index(g)] == "1") == v for g, v in fixed.items()): c.update(cnt)
        n = sum(c.values()); a_ = HABITS["alpha"]
        p = {k: (c.get(k, 0) + a_ * p[k]) / (n + a_) for k in K}
    _hab_cache[key] = (p, n); return p, n
def _base_spe(z):
    d = mu.P.get(mu.sid_of(z.s.name)) or {}; return (d.get("baseStats") or {}).get("spe", 0)
def hab_state(s, side, me, foe):
    x, y = me.on, foe.on; m = s.mon[side].get(s.active[side] or "", {})
    return dict(t1=s.turn == 1, thr=any(mu.eff(T, x.s.types) > 1 for T in y.s.types), hits=any(mu.eff(T, y.s.types) > 1 for T in x.s.types),
                fast=_base_spe(x) > _base_spe(y), low=x.hp <= 0.34, prot=m.get("last") in HAB_PROTECT)
def hab_dist(opts, prior, own, nash):
    K = collections.defaultdict(list)
    for j, o in enumerate(opts): K[hab_kind(o)].append(j)
    pk = {k: max(prior.get(k, 0), 0.01) for k in K}; z = sum(pk.values()); h = [0.0] * len(opts)
    for k, js in K.items():
        top = max(own[j] for j in js); soft = [math.exp(6 * (own[j] - top)) for j in js]; sn = sum(nash[j] for j in js)
        for j, sf in zip(js, soft):
            h[j] = pk[k] / z * ((0.5 * nash[j] / sn if sn > 0 else 0) + (0.5 if sn > 0 else 1) * sf / sum(soft))
    return h
def hab_tilt(P, pr, pc, hr, hc, L, U):
    nr, nc = len(pr), len(pc); vmid = (L + U) / 2; eps = HABITS["eps"] * max(0.0, 1 - abs(vmid) / 2); out = []
    for side in ("row", "col"):
        if side == "row":
            ev = [sum(P[i][j] * hc[j] for j in range(nc)) for i in range(nr)]; br = max(range(nr), key=lambda i: ev[i]); base = pr
            guar = lambda r: min(sum(r[i] * P[i][j] for i in range(nr)) for j in range(nc)); ok = lambda r: guar(r) >= L - eps - 1e-9
            gain = lambda r: sum(r[i] * ev[i] for i in range(nr)) - sum(pr[i] * ev[i] for i in range(nr))
        else:
            ev = [sum(hr[i] * P[i][j] for i in range(nr)) for j in range(nc)]; br = min(range(nc), key=lambda j: ev[j]); base = pc
            guar = lambda r: max(sum(P[i][j] * r[j] for j in range(nc)) for i in range(nr)); ok = lambda r: guar(r) <= U + eps + 1e-9
            gain = lambda r: sum(pc[j] * ev[j] for j in range(nc)) - sum(r[j] * ev[j] for j in range(nc))
        best = (0.0, list(base))
        for b10 in range(10, 0, -1):
            beta = b10 / 10; r = [(1 - beta) * base[k] + (beta if k == br else 0) for k in range(len(base))]
            if ok(r): best = (beta, r); break
        out.append(dict(beta=best[0], mix=best[1], br=br, gain=round(gain(best[1]), 3)))
    return out
_ENS = {}
def ensemble_sets(species, shown=(), item=None, abil=None, seed=0, k=None, draws=None):
    un = usage_name(species) if "-Mega" not in species else (species if species in USAGE else usage_name(species.split("-Mega")[0]))
    if not un: return []
    k = k or ENSEMBLE["k"]; draws = draws or ENSEMBLE["draws"]
    ck = (un, tuple(shown), item, abil, seed, k, draws)
    if ck in _ENS: return _ENS[ck]
    x = USAGE[un]; sid = mu.sid_of(un); P = mu.P[sid]; rng = random.Random(f"{un}|{seed}"); cnt = collections.Counter()
    for _ in range(draws):
        it = item if item is not None else (_draw(x, "Items", rng, 1) or [""])[0]
        cnt[tuple(sorted(coherent_moves(x["Moves"], rng, [m for m in shown if m in mu.M], it))), it] += 1
    top = cnt.most_common(k); tot = sum(c for _, c in top) or 1
    ab = abil or (max(x["Abilities"].items(), key=lambda kv: kv[1])[0] if x["Abilities"] else "")
    ab = next((v for v in P["abilities"].values() if mu.sid_of(v) == mu.sid_of(ab)), list(P["abilities"].values())[0])
    out = []
    for (mv, it), c in top:
        sp = coherent_pick(x["Spreads"], lambda k: ":" in k and nature_ok(k.split(":")[0], mv) and spread_ok(k.split(":")[1], mv)) if x["Spreads"] else None
        sp = sp or "Hardy:0/0/0/0/0/0"
        z = Bt.sim.Set(un, P["types"], ab, mu.stats(sid, sp), list(mv), "" if it == "nothing" else it); z.spread = sp
        key = f"{un}*e{len(Bt.pool)}"; Bt.pool[key] = z; out.append((key, c / tot))
    _ENS[ck] = out; return out

def bayes_solve(tables, w, iters=160):
    n = len(tables[0]); rc = [0] * n; ru = [0.0] * n
    cc = [[0] * len(T[0]) for T in tables]; cu = [[0.0] * len(T[0]) for T in tables]; i = 0
    for _ in range(iters):
        rc[i] += 1
        for k, T in enumerate(tables):
            for j in range(len(T[0])): cu[k][j] += T[i][j]
            j = min(range(len(T[0])), key=cu[k].__getitem__); cc[k][j] += 1
            for r in range(n): ru[r] += w[k] * T[r][j]
        i = max(range(n), key=ru.__getitem__)
    p = [c / sum(rc) for c in rc]; qs = [[c / sum(q) for c in q] for q in cc]
    L = sum(w[k] * min(sum(p[r] * T[r][j] for r in range(n)) for j in range(len(T[0]))) for k, T in enumerate(tables))
    U = max(sum(w[k] * sum(T[r][j] * qs[k][j] for j in range(len(T[0]))) for k, T in enumerate(tables)) for r in range(n))
    return p, qs, L, U

def _interaction(P):
    n, m = len(P), len(P[0]) if P else 0
    if n < 2 or m < 2: return 0.0
    mu = sum(map(sum, P)) / (n * m); r = [sum(row) / m - mu for row in P]; c = [sum(P[i][j] for i in range(n)) / n - mu for j in range(m)]
    tot = sum((P[i][j] - mu) ** 2 for i in range(n) for j in range(m))
    it = sum((P[i][j] - mu - r[i] - c[j]) ** 2 for i in range(n) for j in range(m))
    return round(it / tot, 3) if tot > 1e-12 else 0.0

RING = {"w": (1.0, 0.5, 0.25)}
def _lines(rd, a0, b0, f0, seen, n=3, turns=3):
    A, B = rd["A"], rd["B"]; w = rd.get("fore") or rd["mix_cols"]; rc = rd["mix_rows"]; top = lambda v: max(range(len(v)), key=v.__getitem__); out = []
    hid = {i for i, m in enumerate(b0.mons) if seen is not None and _nm(m) not in seen}; worth = [sum(q * v for q, v in zip(w, r)) for r in rd["table"]]
    def lab(t, z, theirs): return W.label(t, z) if z[0] != "s" else "→ " + _nm(t.mons[z[1]]) + ("?" if theirs and z[1] in hid else "")
    for i in sorted(range(len(A)), key=lambda i: (-round(rc[i], 3), -worth[i]))[:n]:
        a, b, f, x, y, st = a0.clone(), b0.clone(), set(f0), A[i], B[top(w)], []
        for k in range(turns):
            if k:
                if not a.alive() or not b.alive() or a.on.hp <= 0 or b.on.hp <= 0: break
                U, V = Bt.actions(a, b, f), Bt.actions(b, a, f); p, q = Bt.solve([[Bt.cell(a, b, f, u, v, 1) for v in V] for u in U]); x, y = U[top(p)], V[top(q)]
            st.append([lab(a, x, False), lab(b, y, True)]); Bt.turn(a, b, f, x, y, True)
        out.append(dict(steps=st, share=round(100 * rc[i] / (sum(rc) or 1)), end=round(100 * Bt.chance(Bt.value(a, b)))))
    return dict(turn=rd["turn"], lines=out)

def _rings(rd, f):
    a, b = rd["teams"]; A, B = rd["A"], rd["B"]; p = lambda v: round(100 * Bt.chance(v))
    vs = [Bt.value(a, b)]; out = []
    for D in (1, 2):
        M = [[Bt.cell(a, b, f, x, y, D, False) for y in B] for x in A]; rc, cc = Bt.solve(M); n = sum(rc) * sum(cc)
        vs.append(sum(rc[i] * cc[j] * M[i][j] for i in range(len(A)) for j in range(len(B))) / n); out.append([[p(v) for v in r] for r in M])
    return dict(turn=rd["turn"], cells=out, at=[p(v) for v in vs], all=p(sum(w * v for w, v in zip(RING["w"], vs)) / sum(RING["w"])))

TRAPS = {"Spirit Shackle", "Anchor Shot", "Jaw Lock", "Mean Look", "Block", "Spider Web", "Magma Storm", "Fire Spin", "Whirlpool", "Infestation", "Sand Tomb", "Wrap",
         "Bind", "Clamp", "Snap Trap", "Thunder Cage", "Octolock", "Fairy Lock", "Thousand Waves", "Ingrain", "No Retreat"}
class Battle:
    def __init__(s, mode, ours, theirs, seed, guess=True, record=True):
        s.record = record; s.hyb = None
        s.mode = mode; s.rng = random.Random(seed); s.lock = threading.RLock(); s.changed = threading.Condition(s.lock)
        s.six = {"p1": ours, "p2": theirs}; s.brought = {"p1": [], "p2": []}
        s.veil = {"p1": {}, "p2": {}}; s.cover = {}; s.fielded = {"p1": [], "p2": []}
        s.guess = guess; s.read2 = None; s.pred = {}; s.picks = {}; s.rec = {}
        s.evlog = []; s._mv = None; s._order = []; s._qc = False; s.trick = False
        s.inputs = []; s.br = None
        os.makedirs(os.path.join(ROOT, "data", "runs", "battles"), exist_ok=True)
        s.recpath = os.path.join(ROOT, "data", "runs", "battles", time.strftime("%Y-%m-%d_%H%M%S") + f"_{mode}.jsonl")
        s.mon = {"p1": {}, "p2": {}}
        s.active = {"p1": None, "p2": None}; s.side = {"p1": {}, "p2": {}}; s.weather = None; s.terrain = None
        s.req = {"p1": None, "p2": None}; s.answered = {"p1": -1, "p2": -1}; s.turn = 0; s.winner = None
        s.log = []; s.logn = 0; s.read = None; s.split = None; s.error = None; s.seq = 0; s.retry = {"p1": False, "p2": False}
        s.proc = subprocess.Popen(["node", SHOWDOWN, "simulate-battle", "--skip-build"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, bufsize=1)
        threading.Thread(target=s._reader, daemon=True).start()
        s.send(f'>start {{"formatid":"{FORMAT}","seed":[{seed},{seed + 1},{seed + 2},{seed + 3}]}}')
        s.send(f'>player p1 {{"name":"{"You" if mode == "play" else "Engine A"}","team":"{pack(ours)}"}}')
        s.send(f'>player p2 {{"name":"{"Engine" if mode == "play" else "Engine B"}","team":"{pack(theirs)}"}}')

    def engine_side(s, side): return s.mode == "watch" or side == "p2"
    def _rec(s, **kw):
        if not getattr(s, "record", True): return
        try:
            with open(s.recpath, "a", encoding="utf-8") as fh: fh.write(json.dumps(kw) + "\n")
        except Exception: pass
    def send(s, line):
        s._rec(send=line, turn=getattr(s, "turn", 0)); s.inputs.append(line); s.proc.stdin.write(line + "\n"); s.proc.stdin.flush()

    def _reader(s):
        kind, buf = None, []
        for line in s.proc.stdout:
            line = line.rstrip("\n")
            if line == "":
                if kind: s._block(kind, buf)
                kind, buf = None, []
            elif kind is None: kind = line
            else: buf.append(line)
        if kind: s._block(kind, buf)

    def _block(s, kind, buf):
        with s.lock:
            if kind == "update":
                for ln in buf:
                    try: s._line(ln)
                    except Exception: traceback.print_exc()
            elif kind == "sideupdate" and buf:
                side = buf[0]
                for ln in buf[1:]:
                    if ln.startswith("|request|"):
                        r = json.loads(ln[9:]); s.seq += 1; r["_n"] = s.seq; s.req[side] = r
                        a = (r.get("active") or [{}])[0]; act = next((p for p in r.get("side", {}).get("pokemon", []) if p.get("active")), None)
                        if act and not r.get("teamPreview") and act["ident"].split(": ", 1)[1] not in s.fielded[side]: s.fielded[side].append(act["ident"].split(": ", 1)[1])
                        if act and a.get("moves"):
                            m = s._mon(side + "a: " + act["ident"].split(": ", 1)[1])[2]
                            m["pp"] = {x["id"]: x.get("pp", 1) for x in a["moves"]}
                    elif ln.startswith("|error|"):
                        s.error = ln[7:]; s.answered[side] = -1; s.retry[side] = True
                        print(f"[turn {s.turn}] Showdown refused {side}'s choice: {ln[7:]}", file=sys.stderr)
            elif kind == "end": s.winner = s.winner or "tie"
            s.changed.notify_all()

    def _reveal(s, p):
        t = p[1]
        if len(p) < 3 or not p[2][:2] in ("p1", "p2") or ": " not in p[2]: return
        of = next((x[5:] for x in p[3:] if x.startswith("[of] ")), None); own = of if of and ": " in of else p[2]
        side, name, m = s._mon(own); rv = m.setdefault("rev", dict(moves=[], item=None, abil=None))
        if t == "move" and not any(x.startswith("[from]") for x in p[4:]):
            mv = toid(p[3])
            if own == p[2] and mv in mu.M and mv not in rv["moves"]: rv["moves"].append(mv)
        if t in ("-item", "-enditem") and own == p[2] or (t in ("-item", "-enditem") and not of): rv["item"] = toid(p[3])
        if t == "-ability" and len(p) > 3: rv["abil"] = p[3]
        for x in p[3:]:
            if x.startswith("[from] item: "): rv["item"] = toid(x[13:])
            if x.startswith("[from] ability: "): rv["abil"] = x[16:]

    def _mon(s, ref):
        side, name = ref[:2], ref.split(": ", 1)[1]
        return side, name, s.mon[side].setdefault(name, dict(hp=1.0, status=None, boosts={}, item_gone=False, turns=0, last=None, species=name))

    def _illus(s, side):
        return next((sd_name(show_name(k)) for k in s.six[side] if Bt.pool[k].abil == "Illusion"), None)

    def _own(s, side):
        ps = (s.req.get(side) or {}).get("side", {}).get("pokemon", []); z = s._illus(side); nm = lambda q: q["ident"].split(": ", 1)[1]
        if not z or not 0 < len(ps) <= 3 or z not in [nm(q) for q in ps]: return None
        shown = s.active[side]; real = next((nm(q) for q in ps if q.get("active")), shown); out = {}
        for q in ps:
            n = nm(q); x = dict(dict(boosts={}, turns=0, last=None, species=n), **(s.mon[side].get(n) or {}))
            if shown and real != shown and n == real: x = dict(s.mon[side].get(shown) or x, pp=x.get("pp", {}), species=show_name(s._key(side, n)))
            elif shown and real != shown and n == shown: x = dict(x, boosts={}, turns=0, last=None, sub=False, focus=False, rage=0, typechange=None)
            x["hp"], x["status"] = s._cond(q["condition"]); x["item_gone"] = not q.get("item"); out[n] = x
            if x["status"] == "fnt": x["status"] = None
        return out, real

    def _unveil(s, side, shown, real):
        v = s.veil[side].pop(shown, None) or dict(before=None, turn=s.turn); x = s.mon[side].get(shown) or {}; m = s.mon[side].setdefault(real, {})
        pp = m.get("pp"); m.update(copy.deepcopy(x)); m.pop("pp", None); m["species"] = show_name(s._key(side, real))
        if pp: m["pp"] = pp
        if v["before"] is None: s.mon[side].pop(shown, None); s._mon(f"{side}a: {shown}")
        else: s.mon[side][shown] = v["before"]
        if real not in s.brought[side]: s.brought[side].append(real)
        s.evlog = [e for e in s.evlog if e.get("turn", 0) < v["turn"] or not any(r["side"] == side and r["name"] == shown for r in (e.get(k) for k in ("sw", "thr", "att", "dfn", "first", "second")) if r)]

    def _spot(s, p):
        side, shown = p[2][:2], p[2].split(": ", 1)[1]; mv = toid(p[3]); z = s._illus(side); m = s.mon[side].get(shown) or {}
        if not z or z == shown or shown == "Ditto" or side in s.cover or z in s.brought[side] or shown not in s.veil[side] or any(x.startswith("[from]") for x in p[4:]): return p
        own = _champs(m.get("species") or ""); his = _champs(show_name(s._key(side, z)))
        if not own or mv in own or mv not in his or {"transform", "mimic", "sketch"} & set(m.get("used", [])): return p
        s._unveil(side, shown, z); s.active[side] = z; s.cover[side] = shown
        s._say(f"{shown} can't learn {p[3]}: that's {z} in disguise.", k="info")
        return s._uncover(p)

    def _uncover(s, p):
        for sd, shown in s.cover.items(): p = [x.replace(f"{sd}a: {shown}", f"{sd}a: {s.active[sd]}") for x in p]
        return p

    @staticmethod
    def _cond(c):
        if c.startswith("0"): return 0.0, None
        hp, *st = c.split(" "); a, b = hp.split("/"); return float(a) / float(b), (st[0] if st else None)

    def _line(s, ln):
        if s.split:
            s.split -= 1
            if s.split == 0: return
        p = ln.split("|")
        if len(p) < 2: return
        t = p[1]
        if t == "split": s.split = 2; return
        if len(p) > 3 and p[2][:2] in ("p1", "p2"):
            if t in ("switch", "drag"): s.cover.pop(p[2][:2], None)
            elif t == "replace" and p[2][:2] in s.cover:
                sd = p[2][:2]; s.cover.pop(sd); n = s.active[sd]; m = s.mon[sd][n]; m["species"] = p[3].split(",")[0]
                s._say(f"{n}'s disguise broke!", k="switch", side=sd, name=n, sprite=sprite(m["species"]), hp=m["hp"], status=m["status"]); return
        if s.cover: p = s._uncover(p)
        if t == "move" and len(p) > 3: p = s._spot(p)
        s._reveal(p)
        s._evidence(p, t)
        if t == "-status": s._mon(p[2])[2]["slept"] = 0
        if t == "cant" and len(p) > 3 and p[3] in ("slp", "frz"): m = s._mon(p[2])[2]; m["slept"] = m.get("slept", 0) + 1
        if t == "-singleturn" and len(p) > 3 and toid(p[3].replace("move: ", "")) in Bt.sim.PROTECT:
            s._mon(p[2])[2]["prot_turn"] = s.turn
        if t == "-start" and len(p) > 3 and p[3].replace("move: ", "") == "Focus Energy": s._mon(p[2])[2]["focus"] = True
        if t in ("-start", "-end") and len(p) > 3 and p[3].replace("move: ", "") == "Substitute": s._mon(p[2])[2]["sub"] = t == "-start"
        if t == "-start" and len(p) > 4 and p[3] == "typechange": s._mon(p[2])[2]["typechange"] = p[4].split("/")
        if t == "-start" and "[fatigue]" in p: s._mon(p[2])[2]["rage"] = 0
        if t == "replace" and s.active[p[2][:2]] not in (None, p[2].split(": ", 1)[1]):
            side, name = p[2][:2], p[2].split(": ", 1)[1]; old = s.active[side]; s._unveil(side, old, name); s.active[side] = name; m = s.mon[side][name]
            m["species"] = p[3].split(",")[0]
            s._say(f"{old} was {name} in disguise!", k="switch", side=side, name=name, sprite=sprite(m["species"]), hp=m["hp"], status=m["status"])
        elif t in ("switch", "drag", "replace"):
            nm_ = p[2].split(": ", 1)[1]; z = s._illus(p[2][:2])
            if z and z != nm_:
                sd, was = p[2][:2], s.mon[p[2][:2]].get(nm_)
                if was and nm_ in s.brought[sd] and was["hp"] <= 0 and z not in s.brought[sd] and not any("revivalblessing" in y.get("used", []) for y in s.mon[sd].values()):
                    s._unveil(sd, nm_, z)
                s.veil[sd][nm_] = dict(before=copy.deepcopy(s.mon[sd].get(nm_)) if nm_ in s.brought[sd] else None, turn=s.turn)
            side, name, m = s._mon(p[2]); old = s.active[side]
            if old and old != name and old in s.mon[side]: s.mon[side][old]["boosts"] = {}; s.mon[side][old]["turns"] = 0; s.mon[side][old]["rage"] = 0; s.mon[side][old]["focus"] = False; s.mon[side][old]["sub"] = False; s.mon[side][old]["typechange"] = None
            s.active[side] = name; m["species"] = p[3].split(",")[0]; m["turns"] = 0
            if len(p) > 4: m["hp"], m["status"] = s._cond(p[4])
            if name not in s.brought[side]: s.brought[side].append(name)
            s._say(f"{s._who(side)} sent out {name}!", k="switch", side=side, name=name, sprite=sprite(m["species"]), hp=m["hp"], status=m["status"])
        elif t in ("-damage", "-heal", "-sethp"):
            side, name, m = s._mon(p[2]); before = m["hp"]; m["hp"], st = s._cond(p[3]); m["status"] = st or m["status"]
            src = next((x[7:].replace("item: ", "").replace("ability: ", "") for x in p[4:] if x.startswith("[from] ")), "")
            if src.startswith("pokemon: "): src = ""
            if abs(m["hp"] - before) < 0.005: pass
            elif t == "-damage": s._say(f"({name} lost {100 * (before - m['hp']):.0f}% of its health" + (f", {src}" if src else "") + ")", k="hp", side=side, name=name, hp=m["hp"], d=round(m["hp"] - before, 3))
            elif m["hp"] > before: s._say(f"({name} restored {100 * (m['hp'] - before):.0f}%" + (f", {src}" if src else "") + ")", k="hp", side=side, name=name, hp=m["hp"], d=round(m["hp"] - before, 3))
        elif t == "faint":
            side, name, m = s._mon(p[2]); m["hp"] = 0.0; s._say(f"{name} fainted!", k="faint", side=side, name=name)
        elif t == "move":
            side, name, m = s._mon(p[2]); mv_ = toid(p[3])
            m["rage"] = (m.get("rage", 0) + 1 if "[from]lockedmove" in p else 1) if mv_ in Bt.sim.RAMPAGE else 0
            m["last"] = toid(p[3]); m.setdefault("used", []).append(toid(p[3])); s._say(f"{name} used {p[3]}!", k="move", side=side, name=name, move=p[3], type=mu.M.get(toid(p[3]), {}).get("type", "Normal"))
        elif t == "-status":
            side, name, m = s._mon(p[2]); m["status"] = p[3]; s._say(f"{name} is {dict(brn='burned', par='paralysed', slp='asleep', psn='poisoned', tox='badly poisoned', frz='frozen').get(p[3], p[3])}!", k="status", side=side, name=name, status=p[3])
        elif t == "-curestatus":
            side, name, m = s._mon(p[2]); m["status"] = None; s._say(f"{name} was cured.", k="status", side=side, name=name, status=None)
        elif t in ("-boost", "-unboost"):
            side, name, m = s._mon(p[2]); n = int(p[4]) * (1 if t == "-boost" else -1)
            m["boosts"][p[3]] = max(-6, min(6, m["boosts"].get(p[3], 0) + n))
            s._say(f"{name}'s {dict(atk='Attack', defense='Defense', spa='Sp. Atk', spd='Sp. Def', spe='Speed', accuracy='accuracy', evasion='evasion').get(p[3], p[3])} {'rose' if n > 0 else 'fell'}{' sharply' if abs(n) >= 2 else ''}!", k="boost", side=side, name=name, stat=p[3], n=n)
        elif t == "-setboost": s._mon(p[2])[2]["boosts"][p[3]] = int(p[4])
        elif t in ("-clearboost", "-clearallboost"):
            if t == "-clearallboost":
                for sd in s.mon.values():
                    for m in sd.values(): m["boosts"] = {}
            else: s._mon(p[2])[2]["boosts"] = {}
        elif t == "-clearnegativeboost":
            m = s._mon(p[2])[2]; m["boosts"] = {k: v for k, v in m["boosts"].items() if v > 0}
        elif t == "-enditem":
            side, name, m = s._mon(p[2]); m["item_gone"] = True; s._say(f"{name}'s {p[3]} was used up." if "[eat]" in ln or "[from]" not in ln else f"{name} lost its {p[3]}.", k="info", side=side, name=name)
        elif t == "detailschange":
            side, name, m = s._mon(p[2]); m["species"] = p[3].split(",")[0]; s._say("", k="form", side=side, name=name, sprite=sprite(m["species"]))
        elif t == "-mega": s._say(f"{p[2].split(': ', 1)[1]} Mega Evolved!", k="mega", side=p[2][:2], name=p[2].split(": ", 1)[1])
        elif t == "-supereffective": s._say("It's super effective!", k="eff", side=p[2][:2], label="Super effective")
        elif t == "-resisted": s._say("It's not very effective...", k="eff", side=p[2][:2], label="Resisted")
        elif t == "-immune": s._say(f"It doesn't affect {p[2].split(': ', 1)[1]}...", k="eff", side=p[2][:2], label="Immune")
        elif t == "-crit": s._say("A critical hit!", k="eff", side=p[2][:2], label="Critical hit")
        elif t == "-miss": s._say("The attack missed!", k="eff", side=(p[3][:2] if len(p) > 3 and p[3] else p[2][:2]), label="Missed")
        elif t == "-fail": s._say("But it failed!", k="info")
        elif t == "-weather":
            s.weather = WEATHER.get(p[2]) if p[2] != "none" else None
            if "[upkeep]" not in ln and p[2] != "none": s._say(dict(SunnyDay="The sunlight turned harsh!", RainDance="It started to rain!", Sandstorm="A sandstorm kicked up!", Snowscape="It started to snow!").get(p[2], f"The weather became {p[2]}."), k="info")
        elif t == "-fieldstart": s.terrain = TERRAIN.get(p[2].replace("move: ", "")); s._say(f"{p[2].replace('move: ', '')} spread across the field!", k="info")
        elif t == "-fieldend": s.terrain = None
        elif t == "-sidestart":
            k = SC.get(p[3].replace("move: ", "")); side = p[2][:2]
            if k: s.side[side][k] = s.side[side].get(k, 0) + 1 if k == "tspikes" else s.turn
            s._say(f"{p[3].replace('move: ', '')} went up on " + ("your side!" if s._who(side) == "You" else f"{s._who(side)}'s side!"), k="info")
        elif t == "-sideend":
            k = SC.get(p[3].replace("move: ", "")); s.side[p[2][:2]].pop(k, None)
        elif t == "turn":
            s.turn = int(p[2])
            for side in ("p1", "p2"):
                a = s.active[side]
                if a: s.mon[side][a]["turns"] += 1
            s._say(f"Turn {s.turn}", k="turn", n=s.turn)
        elif t == "win": s.winner = p[2]; s._say(f"{p[2]} won the battle!", k="win")
        elif t == "tie": s.winner = "tie"; s._say("The battle ended in a tie.", k="win")

    def _who(s, side): return ("You" if side == "p1" else "The engine") if s.mode == "play" else ("Engine A" if side == "p1" else "Engine B")
    def _say(s, x, **kw):
        s.logn += 1; s.log.append(dict(i=s.logn, t=x, **kw)); s.log = s.log[-400:]

    def _key(s, side, name):
        return next((k for k in s.six[side] if show_name(k) == name), None) or next(k for k in s.six[side] if show_name(k).split("-")[0] == name)

    def _predicted(s, side):
        if side not in s.pred:
            foe = "p2" if side == "p1" else "p1"; keys = [guess_key(show_name(k)) or k for k in s.six[side]]
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    tri = pick3m(keys, [show_name(k) for k in s.six[foe]])
                s.pred[side] = [sd_name(show_name(s.six[side][keys.index(k)])) for k in tri]
            except Exception:
                print(f"[turn {s.turn}] team-preview guess for {side} failed; using the plain pick:", file=sys.stderr); traceback.print_exc(limit=-4)
                try: s.pred[side] = [sd_name(show_name(s.six[side][keys.index(k)])) for k in Bt.pick3(keys, [show_name(k) for k in s.six[foe]])]
                except Exception: s.pred[side] = [sd_name(show_name(k)) for k in s.six[side][:3]]
        return s.pred[side]

    def _gkey(s, side, n):
        x = s.mon[side].get(n) or {}; rv = x.get("rev") or {}
        sp = x.get("species") if "-Mega" in (x.get("species") or "") else show_name(s._key(side, n))
        viewer = "p2" if side == "p1" else "p1"
        return guess_key(sp, tuple(rv.get("moves", ())), rv.get("item"), rv.get("abil"), THREAT_SIDE.get(viewer)) or s._key(side, n)

    def _team(s, side, view=None):
        hidden = s.guess and view and view != side
        req_names = [p["ident"].split(": ", 1)[1] for p in (s.req.get(side) or {}).get("side", {}).get("pokemon", [])]
        if hidden:
            names = list(s.brought[side]) + [n for n in s._predicted(side) if n not in s.brought[side]]
            names = names[:max(3, len(s.brought[side]))]
        else:
            names = list(s.brought[side]) + [n for n in req_names if n not in s.brought[side]]
            if not s.brought[side] or len(req_names) > 3: names = list(s.brought[side])
        own = None if hidden else s._own(side)
        if own: names = list(own[0])
        ps = [] if hidden or own else (s.req.get(side) or {}).get("side", {}).get("pokemon", [])
        live = {q["ident"].split(": ", 1)[1]: s._cond(q["condition"]) for q in ps} if 0 < len(ps) <= 3 else {}
        if not names: return None
        t = Bt.Team([s._gkey(side, n) if hidden else s._key(side, n) for n in names])
        for i, n in enumerate(names):
            m = t.mons[i]; x = (own[0] if own else s.mon[side]).get(n) or dict(hp=1.0, status=None, boosts={}, item_gone=False, turns=0, last=None)
            if n in live: x = dict(x, hp=live[n][0], status=None if live[n][1] == "fnt" else live[n][1])
            m.hp = x["hp"] if x["hp"] > 0 else 0.0; st = x["status"]; m.status = "slp" if st == "frz" else st
            m.sleep = max(0, SLEEP - x.get("slept", 0)) if m.status == "slp" else 0; m.tox = 1 if m.status == "tox" else 0
            m.b = Bt.Stages({k: v for k, v in x["boosts"].items() if k in ("atk", "def", "spa", "spd", "spe") and v})
            if x["item_gone"]: m.item = ""
            m.turn = 1 if x["turns"] > 0 else 0; m.last = x["last"]
            m.prot_last = x.get("prot_turn") == s.turn - 1
            if "-Mega" in m.s.name and "-Mega" not in (x.get("species") or ""):
                megaed = any("-Mega" in (y.get("species") or "") for y in s.mon[side].values())
                pre = pre_mega(m.key, not megaed)
                if pre is not None: m.s = pre; m.disguise = pre.abil == "Disguise"
            if x.get("typechange"):
                m.lib = False; Bt.sim.libero(m, x["typechange"][0]) if m.s.abil in ("Protean", "Libero") else Bt.sim.retype(m, x["typechange"]); m.lib = True
            m.sub = 0.25 if x.get("sub") else 0.0
            m.focus = bool(x.get("focus"))
            if not hidden:
                for mv, pp in x.get("pp", {}).items():
                    if mv in m.pp: m.pp[mv] = pp
            else:
                for mv in m.pp: m.pp[mv] = max(0, m.pp[mv] - sum(1 for e in x.get("used", []) if e == mv))
            if n == (own[1] if own else s.active[side]): t.act = i
        sc = s.side[side]; t.rocks = "rocks" in sc; t.tspikes = sc.get("tspikes", 0)
        t.tw = max(1, 4 - (s.turn - sc["tw"])) if "tw" in sc else 0
        for k in ("reflect", "lightscreen", "veil"):
            if k in sc: t.screens["auroraveil" if k == "veil" else k] = max(1, 5 - (s.turn - sc[k]))
        r = s.req.get(side) or {}; a = (r.get("active") or [{}])[0]
        enabled = [x["id"] for x in a.get("moves", []) if not x.get("disabled")]
        if enabled == ["recharge"]: t.on.recharge = True
        enabled = [m for m in enabled if m in mu.M and m != "recharge"]
        if hidden:
            last = s.mon[side].get(s.active[side] or "", {}).get("last")
            if last and (t.on.item or "").startswith("choice") and t.on.turn and last in t.on.pp: t.on.lock = last
        elif len(enabled) == 1 and (t.on.item or "").startswith("choice") and t.on.turn: t.on.lock = enabled[0]
        rg = s.mon[side].get(s.active[side] or "", {}).get("rage", 0)
        if rg == 1 and t.on.hp > 0:
            t.on.lock = s.mon[side][s.active[side]]["last"]; t.on.rage = 1
        return t

    def _field(s): return {x for x in (s.weather, s.terrain) if x}

    def _hybrid(s, view, a, b, f, A, Bm, D):
        try:
            if s.br is None: s.br = Brancher()
            if not s.br.sync(list(s.inputs)): return {}
            teams = {"p1": a, "p2": b}; foe = "p2" if view == "p1" else "p1"; hidden = s.guess and s.mode != "replay"
            if hidden and s._illus(foe) not in s.brought[foe] and s._own(foe): return {}
            patch = {foe: [dict(name=_nm(m), set=_sd_set(m)) for m in teams[foe].mons if _nm(m) in s.brought[foe]]} if hidden else {}
            def choice(side, x):
                t = teams[side]; r = s.req.get(side) or {}
                if not (hidden and side == foe): return s._choice(side, t, x, r)
                ra = (r.get("active") or [{}])[0]; mg = " mega" if ra.get("canMegaEvo") and getattr(t.on.s, "mega_to", None) is not None else ""
                if x[0] == "m":
                    return f"move {t.on.s.moves.index(x[1]) + 1}{mg}" if x[1] in t.on.s.moves else None
                n = _nm(t.mons[x[1]])
                if n not in s.brought[foe]: return None
                for j, p_ in enumerate(r.get("side", {}).get("pokemon", [])):
                    if p_["ident"].split(": ", 1)[1] == n: return f"switch {j + 1}"
                return None
            cells = []
            for x in A:
                for y in Bm:
                    c1, c2 = choice("p1", x), choice("p2", y)
                    if c1 and c2 and c1 != "default" and c2 != "default": cells.append((x, y, c1, c2))
            if not cells: return {}
            r = s.br.q(dict(op="branch", pairs=[[c[2], c[3]] for c in cells], n=HYBRID["n"], patch=patch))
            if not r.get("ok"): return {}
            out = {}
            for (x, y, _, _), outs in zip(cells, r["res"]):
                good = [o for o in outs if "error" not in o]
                if not good: continue
                vs = []
                for o in good:
                    ca, cb = a.clone(), b.clone()
                    _sd_apply(ca, o["sides"]["p1"], f); _sd_apply(cb, o["sides"]["p2"], f)
                    fld = {w for w in (SD_WEATHER.get(o["weather"] or ""), SD_TERRAIN.get(o["terrain"] or "")) if w}
                    picks = [(me, fo, Bt.best_in(me, fo)) for me, fo in ((ca, cb), (cb, ca)) if me.on.hp <= 0 and me.alive()]
                    for me, fo, i in picks: Bt.enter(me, fo, fld, i)
                    vs.append(Bt.rollout_k(ca, cb, fld, D - 1) if Bt.LOOK["on"] and D > 1 else Bt.value(ca, cb))
                mn = sum(vs) / len(vs); out[x, y] = (mn, sum((v_ - mn) ** 2 for v_ in vs) / max(1, len(vs) - 1), len(vs))
            return out
        except Exception:
            traceback.print_exc(limit=-2); return {}

    def _trapped(s, side):
        a = ((s.req.get(side) or {}).get("active") or [{}])[0]
        if a.get("trapped"): return True
        if not a.get("maybeTrapped"): return False
        foe = "p2" if side == "p1" else "p1"; x = s.mon[foe].get(s.active[foe] or "", {}) or {}
        TR = {"shadowtag", "arenatrap", "magnetpull"}
        ab = ((x.get("rev") or {}).get("abil") or "")
        if ab: return mu.sid_of(ab) in TR
        try: abs_ = {mu.sid_of(v) for v in mu.P[mu.sid_of(x.get("species") or "")]["abilities"].values()}
        except Exception: return False
        return bool(abs_) and abs_ <= TR

    def _trap_note(s):
        x = s.mon["p2"].get(s.active["p2"] or "", {}) or {}; names = {"shadowtag": "Shadow Tag", "arenatrap": "Arena Trap", "magnetpull": "Magnet Pull"}
        try: can = [((x.get("rev") or {}).get("abil") or "")] + list(mu.P[mu.sid_of(x.get("species") or "")]["abilities"].values())
        except Exception: can = []
        why = next((names[mu.sid_of(v)] for v in can if mu.sid_of(v) in names), None)
        if not why:
            for l in reversed(s.log[-200:]):
                t = l.get("t") or ""
                if t.startswith((f"{s.active['p2']} used ", f"{s.active['p1']} used ")) and t.split(" used ", 1)[1].rstrip("!") in TRAPS: why = t.split(" used ", 1)[1].rstrip("!"); break
                if "sent out" in t and t.rstrip("!").endswith(s.active["p1"] or "\0"): break
        out = [m["move"] for m in ((s.req["p1"].get("active") or [{}])[0].get("moves") or []) if m["id"] in ("uturn", "voltswitch", "flipturn", "partingshot", "batonpass", "teleport", "chillyreception") and not m.get("disabled")]
        return f"Trapped by {why}, so no switching this turn." + (f" {out[0]} still gets you out." if out else "") if why else "Trapped, so no switching this turn."

    def _acts(s, a, b, f):
        A, Bm = Bt.actions(a, b, f), Bt.actions(b, a, f)
        trap = s._trapped
        if trap("p1"): A = [x for x in A if x[0] != "s"] or A
        if trap("p2"): Bm = [y for y in Bm if y[0] != "s"] or Bm
        return A, Bm

    def _table(s, view, a, b, f, A, Bm, D):
        SA = {x: Bt.swcost(a, b, f, x) for x in A}; SB = {y: Bt.swcost(b, a, f, y) for y in Bm}
        cellf = Bt.cell if BRANCH["on"] else W.cell_play
        H = s._hybrid(view, a, b, f, A, Bm, D) if (HYBRID["on"] if s.hyb is None else s.hyb) else {}
        M = {(x, y): cellf(a, b, f, x, y, D) for x in A for y in Bm}
        if H and FLUID["on"]: H = _fluid(H, M)
        elif H: H = {k: v[0] for k, v in H.items()}
        return [[(H[x, y] if (x, y) in H else M[x, y]) - (SA[x] - SB[y]) for y in Bm] for x in A]

    def _ensemble(s, side, team):
        m = team.on; n = _nm(m); x = s.mon[side].get(n) or {}; rv = x.get("rev") or {}
        shown = [mv for mv in rv.get("moves", []) if mv in mu.M]
        if len(shown) >= 4: return []
        sp = x.get("species") if "-Mega" in (x.get("species") or "") else show_name(s._key(side, n))
        item = "" if x.get("item_gone") else rv.get("item")
        viewer = "p2" if side == "p1" else "p1"
        if EVIDENCE_SIDE.get(viewer, EVIDENCE["on"]) and s._has_ev(side, n, x.get("species")):
            wide = ensemble_sets(sp, tuple(shown), item, rv.get("abil"), seed=s.turn, k=EVIDENCE["wide"], draws=EVIDENCE["draws"])
            post = s._live(side, n, x.get("species"), wide) if EVIDENCE["live"] else [(k_, w * s._lik(side, n, x.get("species"), k_)) for k_, w in wide]
            if EVIDENCE["group"]: post = s._group(side, n, post)
            post = sorted(post, key=lambda kw: -kw[1])[:ENSEMBLE["k"]]
            tot = sum(w for _, w in post)
            if tot > 0: return [(k_, w / tot) for k_, w in post]
        return ensemble_sets(sp, tuple(shown), item, rv.get("abil"), seed=s.turn)

    def _snap(s, side, name):
        m = s.mon[side].get(name) or {}
        return dict(side=side, name=name, species=m.get("species"), hp=m.get("hp", 1.0), status=m.get("status"), item_gone=bool(m.get("item_gone")),
                    boosts={k: v for k, v in (m.get("boosts") or {}).items() if k in ("atk", "def", "spa", "spd", "spe") and v})

    def _evidence(s, p, t):
        if t == "turn": s._order = []; s._mv = None; s._qc = False; s._fz = set(); return
        if t == "faint" and len(p) > 2: s.__dict__.setdefault("_fz", set()).add(p[2][:2]); return
        if t == "switch" and s.turn > 0 and len(p) > 2 and p[2][:2] in ("p1", "p2"):
            side = p[2][:2]; other = "p2" if side == "p1" else "p1"
            if side in s.__dict__.get("_fz", set()) or not s.active.get(other): return
            thr = s.mon[other].get(s.active[other]) or {}
            if thr.get("hp", 1.0) <= 0: return
            s.evlog.append(dict(kind="swin", turn=s.turn, act=0.5, sw=s._snap(side, p[2].split(": ", 1)[1]),
                                thr=s._snap(other, s.active[other]), field=sorted(s._field())))
            return
        if t in ("-fieldstart", "-fieldend") and len(p) > 2 and "Trick Room" in p[2]: s.trick = t == "-fieldstart"; return
        if t == "-activate" and any(w in "|".join(p) for w in ("Quick Claw", "Custap", "Quick Draw")): s._qc = True; return
        if t == "move" and len(p) > 3 and p[2][:2] in ("p1", "p2") and ": " in p[2]:
            side, name = p[2][:2], p[2].split(": ", 1)[1]; mid = toid(p[3])
            clean = mid in mu.M and not any(x.startswith("[from]") for x in p[4:])
            s._mv = dict(side=side, mid=mid, crit=False, n=0, att=s._snap(side, name)) if clean else None
            if not any(o["side"] == side for o in s._order):
                s._order.append(dict(s._snap(side, name), mid=mid, clean=clean))
                if len(s._order) == 2 and not s.trick and not s._qc and all(o["clean"] for o in s._order):
                    s.evlog.append(dict(kind="order", turn=s.turn, act=0.5, first=s._order[0], second=s._order[1], field=sorted(s._field()),
                                        tw={sd: "tw" in s.side[sd] for sd in ("p1", "p2")}))
            return
        if t == "-crit" and s._mv: s._mv["crit"] = True; return
        if t == "-damage" and s._mv and len(p) > 3 and p[2][:2] in ("p1", "p2") and not any(x.startswith("[from]") for x in p[4:]):
            side, name = p[2][:2], p[2].split(": ", 1)[1]
            if side == s._mv["side"]: return
            s._mv["n"] += 1; M_ = mu.M[s._mv["mid"]]
            if M_["category"] == "Status" or M_.get("multihit") or s._mv["n"] > 1: return
            dfn = s._snap(side, name); after, _ = s._cond(p[3]); frac = dfn["hp"] - after
            if frac <= 0: return
            sc = s.side[side]
            s.evlog.append(dict(kind="hit", turn=s.turn, act=frac, att=s._mv["att"], dfn=dfn, mid=s._mv["mid"], crit=s._mv["crit"], frac=frac, after=after, ko=after <= 0,
                                field=sorted(s._field()), reflect="reflect" in sc or "veil" in sc, lscreen="lightscreen" in sc or "veil" in sc))

    def _roles(s, e):
        if e["kind"] == "swin": return (("sw", e["sw"]),) if SWITCHIN["on"] else ()
        return (("att", e["att"]), ("dfn", e["dfn"])) if e["kind"] == "hit" else (("first", e["first"]), ("second", e["second"]))

    def _has_ev(s, side, n, spc):
        return any(r["side"] == side and r["name"] == n and r["species"] == spc for e in s.evlog for _, r in s._roles(e))

    def _ev_mon(s, r, key=None):
        try:
            k = key or s._key(r["side"], r["name"]); x = Bt.Mon(k)
        except Exception: return None
        if "-Mega" in x.s.name and "-Mega" not in (r["species"] or ""):
            pre = pre_mega(k, True)
            if pre is None: return None
            x.s = pre
        x.b = Bt.Stages(r["boosts"]); x.status = r["status"]; x.hp = r["hp"]
        if r["item_gone"]: x.item = ""
        return x

    def _group(s, side, n, post):
        viewer = "p2" if side == "p1" else "p1"
        try: me = s._team(viewer, viewer).on
        except Exception: return post
        if me is None or me.hp <= 0: return post
        f = s._field(); x = s.mon[side].get(n) or {}; G = {}
        bk = lambda v, hp: 3 if v >= hp else 2 if v >= 0.5 else 1 if v >= 0.34 else 0
        for k_, w in post:
            c = s._ev_mon(dict(side=side, name=n, species=x.get("species"), hp=x.get("hp", 1.0), status=x.get("status"),
                               item_gone=bool(x.get("item_gone")), boosts={a: v for a, v in (x.get("boosts") or {}).items() if a in ("atk", "def", "spa", "spd", "spe") and v}), k_)
            if c is None: G[("?", k_)] = [k_, w, w]; continue
            theirs = max([Bt.sim.damage(c, me, m, f) for m in c.s.atk] or [0.0]); mine = max([Bt.sim.damage(me, c, m, f) for m in me.s.atk] or [0.0])
            sc, sm = Bt.sim.speed(c), Bt.sim.speed(me)
            g = (bk(theirs, me.hp), (sc > sm) - (sc < sm), bk(mine, c.hp))
            if g not in G: G[g] = [k_, w, w]
            else:
                G[g][1] += w
                if w > G[g][2]: G[g][0], G[g][2] = k_, w
        return [(k_, tot) for k_, tot, _ in G.values()]

    def _live(s, side, n, spc, wide):
        keys = [k_ for k_, _ in wide]; prior = [w for _, w in wide]; tols = LIVE["tol"]
        rows = []
        for e in s.evlog:
            mine = [role for role, r in s._roles(e) if r["side"] == side and r["name"] == n and r["species"] == spc]
            if not mine or e["kind"] == "swin": continue
            role = mine[0]; fl = [[False] * len(keys) for _ in tols]; seen = False
            for ci, k_ in enumerate(keys):
                if e["kind"] == "hit":
                    a = s._ev_mon(e["att"], k_ if role == "att" else None); d = s._ev_mon(e["dfn"], k_ if role == "dfn" else None)
                    if a is None or d is None: continue
                    d.reflect, d.lscreen = e["reflect"], e["lscreen"]; oks = _fits_hits(a, d, e, tols)
                else:
                    m1 = s._ev_mon(e["first"], k_ if role == "first" else None); m2 = s._ev_mon(e["second"], k_ if role == "second" else None)
                    if m1 is None or m2 is None: continue
                    f = set(e["field"])
                    for mm, r in ((m1, e["first"]), (m2, e["second"])): mm.team = type("TW", (), {"tw": 1 if e["tw"][r["side"]] else 0})()
                    p1, p2 = Bt.sim.priority(m1, m2, e["first"]["mid"], f), Bt.sim.priority(m2, m1, e["second"]["mid"], f)
                    oks = [p1 > p2 if p1 != p2 else Bt.sim.speed(m1) >= Bt.sim.speed(m2)] * len(tols)
                seen = True
                for ti, ok in enumerate(oks): fl[ti][ci] = not ok
            if seen: rows.append((e.get("turn", 0), e.get("act", 0.5), fl))
        if not rows or not any(any(any(r) for r in fl) for _, _, fl in rows): return list(wide)
        T = s.turn; am = (sum(a for _, a, _ in rows) / len(rows)) or 1.0; H = []
        for eps in LIVE["eps"]:
            le = math.log(eps)
            for half in LIVE["half"]:
                lam = 0.5 ** (1.0 / half); rw = [lam ** max(0, T - t) for t, _, _ in rows]; rn = len(rows) / sum(rw)
                for ti in range(len(tols)):
                    w = list(prior); logZ = 0.0
                    for _, _, fl in rows:
                        z = sum(w); hit = sum(wi * (eps if fl[ti][ci] else 1.0) for ci, wi in enumerate(w))
                        logZ += math.log(hit / z) if z > 0 and hit > 0 else -50.0
                        w = [wi * (eps if fl[ti][ci] else 1.0) for ci, wi in enumerate(w)]
                    post = []
                    for ci in range(len(keys)):
                        cal = sum(le for _, _, fl in rows if fl[ti][ci])
                        rec = sum(le * r for r, (_, _, fl) in zip(rw, rows) if fl[ti][ci]) * rn
                        act = sum(le * a / am for _, a, fl in rows if fl[ti][ci])
                        post.append(prior[ci] * math.exp((cal + rec + act) / 3))
                    zp = sum(post) or 1.0; H.append((logZ, (eps, half, tols[ti]), [p_ / zp for p_ in post]))
        mx = max(h[0] for h in H); pis = [math.exp(h[0] - mx) for h in H]; zs = sum(pis)
        mix = [sum(pi / zs * h[2][ci] for pi, h in zip(pis, H)) for ci in range(len(keys))]
        s.hyper = s.__dict__.get("hyper", {}); s.hyper[(side, n)] = max(zip(pis, [h[1] for h in H]))[1]
        return list(zip(keys, mix))

    def _lik(s, side, n, spc, key):
        rows = []
        for e in s.evlog:
            mine = [role for role, r in s._roles(e) if r["side"] == side and r["name"] == n and r["species"] == spc]
            if not mine: continue
            role = mine[0]; ok = None
            if e["kind"] == "swin":
                c = s._ev_mon(e["sw"], key); m_ = s._ev_mon(e["thr"])
                if c is None or m_ is None: continue
                f = set(e["field"]); frac = max([Bt.sim.damage(m_, c, mv, f) for mv in m_.s.atk] or [0.0]) / max(0.05, c.hp)
                rows.append((e.get("turn", 0), e.get("act", 0.5), max(0.0, min(1.0, (frac - 0.5) / 0.5)))); continue
            if e["kind"] == "hit":
                a = s._ev_mon(e["att"], key if role == "att" else None); d = s._ev_mon(e["dfn"], key if role == "dfn" else None)
                if a is None or d is None: continue
                d.reflect, d.lscreen = e["reflect"], e["lscreen"]
                ok = _fits_hit(a, d, e)
            else:
                m1 = s._ev_mon(e["first"], key if role == "first" else None); m2 = s._ev_mon(e["second"], key if role == "second" else None)
                if m1 is None or m2 is None: continue
                f = set(e["field"])
                for mm, r in ((m1, e["first"]), (m2, e["second"])): mm.team = type("TW", (), {"tw": 1 if e["tw"][r["side"]] else 0})()
                p1, p2 = Bt.sim.priority(m1, m2, e["first"]["mid"], f), Bt.sim.priority(m2, m1, e["second"]["mid"], f)
                ok = p1 > p2 if p1 != p2 else Bt.sim.speed(m1) >= Bt.sim.speed(m2)
            if ok is not None: rows.append((e.get("turn", 0), e.get("act", 0.5), 1.0 if ok is False else 0.0))
        if not rows or not any(c for _, _, c in rows): return 1.0
        le = math.log(EVIDENCE["eps"]); lam = 0.5 ** (1.0 / max(0.25, EVIDENCE["half"])); T = s.turn
        rw = [lam ** max(0, T - t) for t, _, _ in rows]; am = (sum(a for _, a, _ in rows) / len(rows)) or 1.0
        cal = sum(le * c for _, _, c in rows)
        rec = sum(le * r * c for r, (_, _, c) in zip(rw, rows)) * len(rows) / sum(rw)
        act = sum(le * a / am * c for _, a, c in rows)
        bary = (cal + rec + act) / 3
        s.resid = getattr(s, "resid", {}); s.resid[(side, n, key)] = max(cal, rec, act) - min(cal, rec, act)
        return math.exp(bary)

    def _use_set(s, side, team, key):
        m = team.on; n = _nm(m); x = s.mon[side].get(n) or {}; z = Bt.pool[key]
        if "-Mega" in z.name and "-Mega" not in (x.get("species") or ""):
            megaed = any("-Mega" in (y.get("species") or "") for y in s.mon[side].values())
            m.s = pre_mega(key, not megaed) or z
        else: m.s = z
        used = collections.Counter(x.get("used", []))
        m.pp = {mv: max(0, Bt.maxpp(mv) - used[mv]) for mv in m.s.moves}
        m.item = "" if x.get("item_gone") else z.item

    def compute_read(s, view="p1"):
        if view in FLUID_SIDE: FLUID["on"], Bt.GRADE["on"] = FLUID_SIDE[view]
        if view in ANGLE_SIDE: Bt.KOANG["w"], SWITCHIN["on"] = ANGLE_SIDE[view]
        a, b = s._team("p1", view), s._team("p2", view)
        if not a or not b or a.on.hp <= 0 or b.on.hp <= 0: return None
        f = s._field(); A, Bm = s._acts(a, b, f)
        D = Bt.depth(a, b, f) if Bt.LOOK["on"] else 1
        hid = ("p2" if view == "p1" else "p1") if s.guess else None
        ens = s._ensemble(hid, b if hid == "p2" else a) if hid and ENSEMBLE["on"] else []
        if len(ens) >= 2:
            tabs, hacts, teams_k = [], [], []
            for key, _ in ens:
                ta, tb = (a, b.clone()) if hid == "p2" else (a.clone(), b)
                s._use_set(hid, tb if hid == "p2" else ta, key)
                Ak, Bk = s._acts(ta, tb, f)
                if hid == "p2": Ak = A
                else: Bk = Bm
                Pk = s._table(view, ta, tb, f, Ak, Bk, D)
                tabs.append(Pk if hid == "p2" else [[-Pk[i][j] for i in range(len(Ak))] for j in range(len(Bk))])
                hacts.append(Bk if hid == "p2" else Ak); teams_k.append((ta, tb))
            wts = [w_ for _, w_ in ens]
            pdec, qs, L, U = bayes_solve(tabs, wts)
            k0 = max(range(len(ens)), key=lambda k: wts[k]); a, b = teams_k[k0]
            if hid == "p2": A, Bm = A, hacts[k0]; P = tabs[k0]; pr, pc = pdec, qs[k0]
            else: A, Bm = hacts[k0], Bm; P = [[-tabs[k0][j][i] for j in range(len(Bm))] for i in range(len(A))]; pr, pc = qs[k0], pdec; L, U = -U, -L
            rc = [x * 1000 for x in pr]; cc = [x * 1000 for x in pc]
            ensinfo = [dict(moves=[mu.M[mv]["name"] for mv in Bt.pool[k_].moves if mv in mu.M], item=item_name(Bt.pool[k_].item) if Bt.pool[k_].item else "", w=round(w_, 2)) for k_, w_ in ens]
        else:
            P = s._table(view, a, b, f, A, Bm, D); ensinfo = None
            rc, cc = Bt.solve(P)
        if ensinfo is None:
            pr = [c / sum(rc) for c in rc]; pc = [c / sum(cc) for c in cc]
            L = min(sum(pr[i] * P[i][j] for i in range(len(A))) for j in range(len(Bm))); U = max(sum(P[i][j] * pc[j] for j in range(len(Bm))) for i in range(len(A)))
        ladder = fore = None
        if HAB and (HABITS["on"] if getattr(s, "habits", None) is None else s.habits) and len(A) > 1 and len(Bm) > 1:
            try:
                p1n, n1 = habit_prior(hab_state(s, "p1", a, b)); p2n, n2 = habit_prior(hab_state(s, "p2", b, a))
                def sw(pn, me, foe):
                    if not [i for i in me.alive() if i != me.act]: return pn
                    q = 1 / (1 + math.exp(-Bt.surface_logit(me, None, foe, f))); r = (1 - q) / max(1e-9, 1 - pn["switch"])
                    return {k: (q if k == "switch" else v * r) for k, v in pn.items()}
                p1n, p2n = sw(p1n, a, b), sw(p2n, b, a)
                ownr = [sum(P[i][j] * pc[j] for j in range(len(Bm))) for i in range(len(A))]; ownc = [-sum(pr[i] * P[i][j] for i in range(len(A))) for j in range(len(Bm))]
                hr, hc = hab_dist(A, p1n, ownr, pr), hab_dist(Bm, p2n, ownc, pc)
                tr, tc = hab_tilt(P, pr, pc, hr, hc, L, U)
                if s.mode == "play" and view == "p1": fore = [FORE * v + (1 - FORE) * h / (sum(hc) or 1) for v, h in zip(tc["mix"], hc)]
                pr, pc = tr["mix"], tc["mix"]; rc = [x * 1000 for x in pr]; cc = [x * 1000 for x in pc]
                ladder = dict(p1=dict(kinds={k: round(v, 3) for k, v in p1n.items()}, n=n1, lean=tr["beta"], gain=tr["gain"], br=W.label(a, A[tr["br"]])),
                              p2=dict(kinds={k: round(v, 3) for k, v in p2n.items()}, n=n2, lean=tc["beta"], gain=tc["gain"], br=W.label(b, Bm[tc["br"]])))
            except Exception:
                traceback.print_exc()
        if fore is None and HAB and s.mode == "play" and view == "p1" and len(Bm) > 1:
            try:
                p2n, _ = habit_prior(hab_state(s, "p2", b, a))
                if [i for i in b.alive() if i != b.act]:
                    q = 1 / (1 + math.exp(-Bt.surface_logit(b, None, a, f))); r_ = (1 - q) / max(1e-9, 1 - p2n["switch"]); p2n = {k: (q if k == "switch" else v * r_) for k, v in p2n.items()}
                hc = hab_dist(Bm, p2n, [-sum(pr[i] * P[i][j] for i in range(len(A))) for j in range(len(Bm))], pc); fore = [FORE * v + (1 - FORE) * h / (sum(hc) or 1) for v, h in zip(pc, hc)]
            except Exception: traceback.print_exc(limit=-2)
        rc = [c if c >= 0.08 * sum(rc) else 0 for c in rc]; cc = [c if c >= 0.08 * sum(cc) else 0 for c in cc]
        seen = lambda side, mons, x: x[0] != "m" or not x[1] or x[1] in ((s.mon[side].get(s.active[side] or "", {}).get("rev") or {}).get("moves", []))
        return dict(turn=s.turn, view=view, guess=s.guess, depth=D, position=round(Bt.points(Bt.value(a, b)), 3), A=A, B=Bm,
                    rows_guess=[s.guess and view == "p2" and not seen("p1", a, x) for x in A],
                    cols_guess=[s.guess and view == "p1" and not seen("p2", b, y) for y in Bm],
                    rows=[W.label(a, x) for x in A],
                    cols=[("→ ?" if view == "p1" and y[0] == "s" and _nm(b.mons[y[1]]) not in s.brought["p2"] else W.label(b, y)) for y in Bm],
                    table=[[round(Bt.points(v), 3) for v in r] for r in P],
                    mix_rows=[round(c / sum(rc), 3) for c in rc], mix_cols=[round(c / sum(cc), 3) for c in cc],
                    play_rows=pr, play_cols=pc, fore=[round(v, 3) for v in fore] if fore else None, gap=round(U - L, 3), ensemble=ensinfo, ladder=ladder, inter=_interaction(P),
                    teams=(a, b))

    def _choice(s, side, team, act, req):
        a = (req.get("active") or [{}])[0]; mega = " mega" if a.get("canMegaEvo") else ""
        if act[0] == "m":
            ids = [x["id"] for x in a.get("moves", [])]
            if act[1] in ids and not a["moves"][ids.index(act[1])].get("disabled"): return f"move {ids.index(act[1]) + 1}{mega}"
            ok = [i for i, x in enumerate(a.get("moves", [])) if not x.get("disabled")]
            return f"move {ok[0] + 1 if ok else 1}"
        if s._trapped(side):
            ok = [i for i, x in enumerate(a.get("moves", [])) if not x.get("disabled")]
            return f"move {ok[0] + 1 if ok else 1}{mega}"
        name = _nm(team.mons[act[1]])
        for j, p in enumerate(req["side"]["pokemon"]):
            if p["ident"].split(": ", 1)[1] == name and not p.get("active") and not p["condition"].startswith("0"): return f"switch {j + 1}"
        return "default"

    def _engine_choose(s, side):
        r = s.req[side]
        if r.get("teamPreview"):
            mine = s.six[side]; foe = [Bt.pool[k].name.split("-Mega")[0] for k in s.six["p2" if side == "p1" else "p1"]]
            tri = pick3m(mine, foe); return "team " + "".join(str(mine.index(k) + 1) for k in tri)
        if r.get("forceSwitch"):
            me, foe = s._team(side, side), s._team("p2" if side == "p1" else "p1", side)
            ok = [j for j, p in enumerate(r["side"]["pokemon"]) if not p.get("active") and not p["condition"].startswith("0")]
            if me and foe:
                names = [r["side"]["pokemon"][j]["ident"].split(": ", 1)[1] for j in ok]
                keys = [s._key(side, n) for n in names]
                own = s._own(side); st = own[0] if own else s.mon[side]
                best = max(range(len(ok)), key=lambda i: (Bt.V(keys[i], foe.on.key), st.get(names[i], {}).get("hp", 1)))
                return f"switch {ok[best] + 1}"
            return f"switch {ok[0] + 1}" if ok else "default"
        if side == "p1" or not s.guess:
            rd = s.read if s.read and s.read["turn"] == s.turn else s.compute_read()
            s.read = rd
        else:
            rd = s.read2 if s.read2 and s.read2["turn"] == s.turn else s.compute_read("p2")
            s.read2 = rd
        if not rd: return "default"
        team = rd["teams"][0 if side == "p1" else 1]
        opts, w = (rd["A"], rd.get("play_rows") or rd["mix_rows"]) if side == "p1" else (rd["B"], rd.get("play_cols") or rd["mix_cols"])
        act = s.rng.choices(opts, weights=w)[0]
        s.picks[f"{s.turn}{side}"] = dict(turn=s.turn, side=side, act=W.label(team, act), p=w[opts.index(act)],
                                         mix=sorted([(W.label(team, o), round(x, 3)) for o, x in zip(opts, w) if x > 0], key=lambda z: -z[1]))
        s._rec(pick=s.picks[f"{s.turn}{side}"], read=(s.read2 if side == "p2" and s.read2 else s.read) and
               {k: (s.read2 if side == "p2" and s.read2 else s.read)[k] for k in ("view", "rows", "cols", "table", "mix_rows", "mix_cols", "position")})
        return s._choice(side, team, act, r)

    def pending(s, side):
        r = s.req.get(side)
        return bool(r) and not r.get("wait") and s.answered[side] != r.get("_n") and not s.winner

    def pump(s, step=False):
        with s.lock:
            start, deadline = s.turn, time.time() + 20
            while time.time() < deadline and not s.winner:
                did = skipped = False
                for side in ("p1", "p2"):
                    if not (s.pending(side) and s.engine_side(side)): continue
                    r = s.req[side]
                    if step and s.turn > start and not r.get("forceSwitch") and not r.get("teamPreview"): skipped = True; continue
                    if r.get("active") and not r.get("forceSwitch") and (not s.read or s.read["turn"] != s.turn): s.read = s.compute_read()
                    c = "default" if s.retry[side] else s._engine_choose(side); s.retry[side] = False
                    s.answered[side] = r.get("_n"); s.send(f">{side} {c}"); did = True
                if did: s.changed.wait(timeout=0.5); continue
                if skipped or (s.mode == "play" and s.pending("p1")): break
                if not s.changed.wait(timeout=1.0): break
            r1 = s.req.get("p1") or {}
            if r1.get("active") and not r1.get("forceSwitch") and not s.winner and (not s.read or s.read["turn"] != s.turn):
                s.read = s.compute_read()
            r2 = s.req.get("p2") or {}
            if s.mode == "watch" and s.guess and r2.get("active") and not r2.get("forceSwitch") and not s.winner \
               and (not s.read2 or s.read2["turn"] != s.turn):
                s.read2 = s.compute_read("p2")

    def you_choose(s, choice):
        with s.lock:
            if not s.pending("p1"): return
            s.error = None; s.retry["p1"] = False; s.answered["p1"] = s.req["p1"].get("_n"); s.send(f">p1 {choice}")
            s.changed.wait(timeout=0.3)
        s.pump()

    def view(s):
        with s.lock:
            def side_view(side):
                r = s.req.get(side) or {}; out = []
                names = [p["ident"].split(": ", 1)[1] for p in r.get("side", {}).get("pokemon", [])] or [show_name(k) for k in s.six[side]]
                own = s._own(side) if side == "p1" or s.mode != "play" else None
                act = own[1] if own else s.active[side]; veiled = own and act != s.active[side]
                for n in names:
                    x = (own[0] if own else s.mon[side]).get(n, {}); key = s._key(side, n); look = veiled and n == act
                    out.append(dict(name=n, sprite=sprite((s.mon[side].get(s.active[side], x) if look else x).get("species") or show_name(key)), **({"as": s.active[side]} if look else {}),
                                    hp=x.get("hp", 1.0), status=x.get("status"), boosts=x.get("boosts", {}),
                                    active=n == act, brought=n in (s.fielded if own else s.brought)[side], item=Bt.pool[key].item,
                                    types=Bt.pool[key].types))
                return out
            r1 = s.req.get("p1") or {}; opts = None
            if s.mode == "play" and s.pending("p1"):
                if r1.get("teamPreview"):
                    if "preview" not in s.rec:
                        with contextlib.redirect_stdout(io.StringIO()):
                            tri = Bt.pick3(s.six["p1"], [show_name(k) for k in s.six["p2"]])
                        s.rec["preview"] = [s.six["p1"].index(k) + 1 for k in tri]
                    opts = dict(kind="preview", six=[show_name(k) for k in s.six["p1"]], rec=s.rec["preview"],
                                sprites=[sprite(Bt.pool[k].name.split("-Mega")[0]) for k in s.six["p1"]])
                else:
                    a = (r1.get("active") or [{}])[0]
                    moves = [] if r1.get("forceSwitch") else [dict(i=i + 1, name=x["move"], type=mu.M.get(x["id"], {}).get("type", "Normal"),
                                                                   pp=x.get("pp"), maxpp=x.get("maxpp"), disabled=bool(x.get("disabled")))
                                                              for i, x in enumerate(a.get("moves", []))]
                    sw = [dict(i=j + 1, name=p["ident"].split(": ", 1)[1]) for j, p in enumerate(r1.get("side", {}).get("pokemon", []))
                          if not p.get("active") and not p["condition"].startswith("0")]
                    trap = s._trap_note() if sw and s._trapped("p1") else None
                    if trap: sw = []
                    if r1.get("forceSwitch") and sw:
                        foe = s._team("p2", "p1")
                        for x in sw:
                            own = s._own("p1"); x["hp"] = (own[0] if own else s.mon["p1"]).get(x["name"], {}).get("hp", 1.0)
                            x["v"] = round(Bt.V(s._key("p1", x["name"]), foe.on.key), 2) if foe and foe.on.hp > 0 else None
                        best = max(sw, key=lambda x: (x["v"] if x["v"] is not None else 0, x["hp"]))
                        for x in sw: x["rec"] = x is best
                    opts = dict(kind="turn", moves=moves, switches=sw, mega=bool(a.get("canMegaEvo")), force=bool(r1.get("forceSwitch")),
                                foe=s.active["p2"], trap=trap)
            rd = None
            if s.read:
                if "rings" not in s.read and s.read["turn"] == s.turn and not s.winner:
                    try: s.read["rings"] = _rings(s.read, s._field())
                    except Exception: s.read["rings"] = None; traceback.print_exc(limit=-3)
                rd = {k: v for k, v in s.read.items() if k not in ("A", "B", "teams")}
            rd2 = None
            if s.mode == "watch" and s.guess and s.read2 and s.read2["turn"] == s.turn:
                rd2 = {k: v for k, v in s.read2.items() if k not in ("A", "B", "teams")}
            mt = {n: MOVETYPE[n] for r in (rd, rd2) if r for n in r.get("rows", []) + r.get("cols", []) if n in MOVETYPE}
            return dict(mtype=mt, mode=s.mode, turn=s.turn, winner=s.winner, error=s.error, log=s.log[-250:],
                        p1=side_view("p1"), p2=side_view("p2"), names=[s._who("p1"), s._who("p2")],
                        weather=s.weather, terrain=s.terrain, sides=s.side, options=opts, read=rd, read2=rd2,
                        waiting=s.mode == "play" and s.pending("p1"), guess=s.guess,
                        picks=[v for k, v in s.picks.items() if v["turn"] >= s.turn - 2])

    def close(s):
        try: s.proc.kill()
        except Exception: pass
        if s.br: s.br.close()

STATE = {"battle": None}

BRANCH = {"on": True}
MEGA_PREF = {"on": True}
MEGAS = {"max": 1}
def _foe_keys(foe_names):
    out = []
    for sp in foe_names:
        c = [k for k in Bt.M.top if k == sp or k.startswith(sp + "-Mega")][:1]
        if not c: g = guess_key(sp); c = [g] if g else []
        out += c
    return out

def pick3m(six, foe_names, info=None):
    mh = lambda k: Bt.MEGAHOLD(k.split("*")[0])
    if Bt.GAMES["on"]:
        return Bt.pick3_games(six, _foe_keys(foe_names), mega=MEGA_PREF["on"] and any(mh(k) for k in six), info=info)
    tri = Bt.pick3(six, foe_names)
    if not MEGA_PREF["on"] or any(mh(k) for k in tri) or not any(mh(k) for k in six): return tri
    foes = []
    for sp in foe_names:
        c = [k for k in Bt.M.top if k == sp or k.startswith(sp + "-Mega")] or ([sp] if sp in Bt.pool else [])
        foes += c[:1]
    sc = lambda tr: sum(Bt.M.w.get(f, 0.02) * (sum(Bt.V(k, f) for k in tr) + 2 * any(Bt.V(k, f) == 1 for k in tr)) for f in foes)
    best = max((tr for tr in __import__("itertools").combinations(six, 3) if sum(mh(k) for k in tr) >= 1), key=sc)
    tri = list(best); lead = max(tri, key=lambda k: sum(Bt.M.w.get(f, 0.02) * Bt.V(k, f) for f in foes))
    tri.remove(lead); return [lead] + tri

def new_battle(mode, ours, theirs, seed, guess=True, mega=True, flat=1.0):
    MEGA_PREF["on"] = mega
    old = STATE["battle"]
    if old: old.close()
    rng = random.Random(seed)
    o = keys_for(ours, rng, flat); t = keys_for(theirs, rng, flat)
    b = Battle(mode, o, t, seed, guess); STATE["battle"] = b
    time.sleep(0.3); b.pump(step=True)
    return b

LT = {"run": False, "stop": False, "opts": {}, "games": [], "t0": 0.0}
LT_HIST = os.path.join(ROOT, "data", "runs", "ladder_tests.jsonl.gz")

def _lt_team(ours, swap=None):
    o = keys_for(ours, random.Random(0))
    if not swap: return o
    i = next((j for j, k in enumerate(o) if swap["out"] in (show_name(k), show_name(k).split("-")[0])), None)
    if i is None: raise ValueError(f"{swap['out']} isn't on that team")
    taken = {Bt.pool[k].item for j, k in enumerate(o) if j != i}
    if isinstance(swap.get("set"), dict):
        z = Bt.pool[o[i]]; st = swap["set"]; mv = [m for m in st.get("moves", []) if m in mu.M]; it = str(st.get("item", z.item) or "")
        if st.get("name") and st["name"].split("-Mega")[0] != z.name.split("-Mega")[0]:
            if it and (it not in ITEMS or it in taken): raise ValueError(f"{item_name(it)} isn't allowed there (Item Clause or not in this format)")
            o = list(o); o[i] = Vs.add(f"{st['name']}*ans", st["name"], it, st.get("spread"), st.get("abil") or "", " ".join(mv)); return o
        if not mv or len(mv) > 4: raise ValueError("a set needs one to four moves")
        if it and (it not in ITEMS or it in taken): raise ValueError(f"{item_name(it)} isn't allowed there (Item Clause or not in this format)")
        o = list(o); o[i] = Vs.add(f"{z.name}*tuned", z.name, it, st.get("spread") or getattr(z, "spread", None), st.get("abil") or z.abil, " ".join(mv)); return o
    k = guess_key(swap["in"], threat=False)
    if not k: raise ValueError(f"no ladder set for {swap['in']}")
    if Bt.pool[k].item in taken:
        un = usage_name(swap["in"]) or swap["in"]
        alt = [it for it, _ in sorted((USAGE.get(un) or {}).get("Items", {}).items(), key=lambda kv: -kv[1]) if it not in taken and it not in ("", "nothing")]
        if alt: k = guess_key(swap["in"], item=alt[0], threat=False)
    o = list(o); o[i] = k; return o

def _lt_save():
    if not LT["games"]: return
    s = _lt_summary(); g = [[x["seed"], x["res"], x.get("turns", 0), x["brought"], x["foe_brought"]] + ([x["err"]] if x["res"] is None and x.get("err") else []) for x in LT["games"]]
    rec = dict(id=LT["opts"].get("id"), when=time.strftime("%Y-%m-%d %H:%M"), opts=LT["opts"], six=LT.get("six", []),
               sum={k: s[k] for k in ("played", "wins", "losses", "ties", "errors", "rate", "lo", "hi", "turns", "sec", "mine", "hard")}, games=g)
    try:
        os.makedirs(os.path.dirname(LT_HIST), exist_ok=True)
        with gzip.open(LT_HIST, "at", encoding="utf-8") as fh: fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
    except Exception: traceback.print_exc(limit=-1)

def _lt_history():
    out = []
    try:
        with gzip.open(LT_HIST, "rt", encoding="utf-8") as fh:
            for line in fh:
                try: out.append(json.loads(line))
                except ValueError: pass
    except FileNotFoundError: pass
    except Exception: traceback.print_exc(limit=-1)
    return out

def _lt_paired(base_id, games):
    base = next((r for r in _lt_history() if r.get("id") == base_id), None)
    if not base: return None
    b = {g[0]: g[1] for g in base["games"] if g[1] is not None}
    sc = lambda r: 1.0 if r == 1 else 0.5 if r == 0 else 0.0
    d = [sc(x["res"]) - sc(b[x["seed"]]) for x in games if x["res"] is not None and x["seed"] in b]
    if len(d) < 2: return None
    m = sum(d) / len(d); sd = (sum((v - m) ** 2 for v in d) / (len(d) - 1)) ** 0.5
    return dict(n=len(d), diff=m, half=1.96 * sd / len(d) ** 0.5, base_rate=base["sum"]["rate"], base_when=base["when"])

def _lt_foes(flat=1.0, top=40, lean=True):
    names = OPGG.get("names") or [n for n, _ in sorted(_usage_base().items(), key=lambda kv: -kv[1])]
    share = {n: (OPGG["sets"][n]["share"] if OPGG.get("sets") and n in OPGG["sets"] else 0.1) for n in names[:top]}
    lost = collections.Counter(); faced = collections.Counter()
    if lean:
        for x in LT["games"]:
            for m in x["foe_brought"]: faced[m] += 1; lost[m] += x["res"] == -1
    foes = []
    with contextlib.redirect_stdout(io.StringIO()):
        for n in names[:top]:
            k = guess_key(n, threat=False)
            if k: foes.append((k, share.get(n, 0.1) ** flat * (1 + 2 * (lost[n] / faced[n] if faced[n] >= 3 else 0)), n))
    return foes, names

def _cover(six, foes):
    tot = sum(w for _, w, _ in foes) or 1; cov = alone = 0.0; per = []
    with contextlib.redirect_stdout(io.StringIO()):
        for fk, w, fn in foes:
            v = sorted((Bt.V(k, fk) for k in six), reverse=True)
            cov += w * (v[0] + v[1]) / 2; alone += w * sum(v) / len(v); per.append((fn, w, v))
    return cov / tot, alone / tot, per

_CENSUS = {}
def _census(flat, foes, n=200):
    if flat in _CENSUS: return _CENSUS[flat]
    if OPGG.get("status") != "ready": return []
    rng = random.Random(4242); W = [w ** flat for w in OPGG["w"]]; out = []
    with contextlib.redirect_stdout(io.StringIO()):
        for _ in range(n):
            six = [guess_key(sp, threat=False) for sp in _opgg_pick(rng, W, OPGG["aff"], OPGG["names"])]
            six = [k for k in six if k]
            if len(six) == 6: c, a, _ = _cover(six, foes); out.append((c, c - a))
    _CENSUS[flat] = out; return out

_SEAT_MOVES = dict(
    deny={"willowisp", "thunderwave", "toxic", "spore", "sleeppowder", "glare", "nuzzle", "yawn", "encore", "taunt", "stealthrock", "spikes",
          "toxicspikes", "stickyweb", "whirlwind", "roar", "dragontail", "circlethrow", "haze", "leechseed", "knockoff"},
    enable={"reflect", "lightscreen", "auroraveil", "tailwind", "trickroom", "icywind", "electroweb", "wish", "partingshot", "healbell", "followme"},
    read={"uturn", "voltswitch", "flipturn", "partingshot", "teleport", "kingsshield", "chillyreception", "shedtail"})
def seats(k):
    z = Bt.pool[k]; mv = set(z.moves); s = []
    if z.heal or z.item == "leftovers" and len(z.atk) <= 2: s.append("hold")
    if z.item in ("lifeorb", "choiceband", "choicespecs", "expertbelt") or any((mu.M[m].get("basePower") or 0) >= 100 for m in z.atk): s.append("break")
    if any((mu.M[m].get("priority") or 0) > 0 for m in z.atk): s.append("finish")
    for seat in ("deny", "enable"):
        if mv & _SEAT_MOVES[seat]: s.append(seat)
    if mv & _SEAT_MOVES["read"] or z.item == "focussash": s.append("read")
    if z.setup: s.append("carry")
    return s
_TYPES = ["Normal", "Fire", "Water", "Electric", "Grass", "Ice", "Fighting", "Poison", "Ground", "Flying", "Psychic", "Bug", "Rock", "Ghost",
          "Dragon", "Dark", "Steel", "Fairy"]
def team_gaps(six, foes, per):
    stack = []
    for ty in _TYPES:
        e = [mu.eff(ty, Bt.pool[k].types, Bt.pool[k].abil) for k in six]
        weak = [show_name(k) for k, x in zip(six, e) if x > 1]; res = sum(x < 1 for x in e)
        if len(weak) >= 3 and res <= 1: stack.append(dict(type=ty, weak=weak, resist=res))
    stack.sort(key=lambda d: (-len(d["weak"]), d["resist"]))
    mine = {show_name(k): seats(k) for k in six}; cnt = collections.Counter(x for v in mine.values() for x in v)
    order = ["hold", "break", "finish", "deny", "enable", "read", "carry"]
    by = collections.defaultdict(lambda: [0.0, 0.0, set()]); tot = sum(w for _, w, _ in per) or 1
    cov = sum(w * (v[0] + v[1]) / 2 for _, w, v in per) / tot
    for (fk, w, fn), (_, _, v) in zip(foes, per):
        c = (v[0] + v[1]) / 2
        for kind in [f"{t} types" for t in Bt.pool[fk].types] + [f"{s} ({'walls' if s == 'hold' else s})" if s == "hold" else s for s in seats(fk)]:
            by[kind][0] += w * c; by[kind][1] += w; by[kind][2].add(fn)
    worst = sorted(((kind, a / b, sorted(ns)) for kind, (a, b, ns) in by.items() if len(ns) >= 3), key=lambda x: x[1])
    worst = [dict(kind=k, coverage=round(c, 3), n=len(ns), names=ns[:5]) for k, c, ns in worst if c < cov - 0.25][:4]
    return dict(stacks=stack[:4], seats=mine, missing=[s for s in order if not cnt[s]], crowded=[s for s in order if cnt[s] >= 4], weak_kinds=worst)

def team_synergy(ours, flat=1.0):
    six = _lt_team(ours); foes, _ = _lt_foes(flat, lean=False); cov, alone, per = _cover(six, foes)
    by_w = sorted(per, key=lambda p: -p[1])
    holes = [fn for fn, w, v in by_w if v[0] <= 0][:8]
    thin = [fn for fn, w, v in by_w if v[0] > 0 and v[1] <= 0][:8]
    stacked = [fn for fn, w, v in by_w if sum(x < 0 for x in v) >= 4][:8]
    only = collections.defaultdict(list)
    with contextlib.redirect_stdout(io.StringIO()):
        for fk, w, fn in sorted(foes, key=lambda f: -f[1]):
            win = [k for k in six if Bt.V(k, fk) > 0]
            if len(win) == 1: only[show_name(win[0])].append(fn)
    C = _census(flat, foes); pct = lambda x, arr: round(sum(y < x for y in arr) / len(arr), 3) if arr else None
    return dict(coverage=round(cov, 3), alone=round(alone, 3), synergy=round(cov - alone, 3), census=len(C),
                cov_pct=pct(cov, [c for c, _ in C]), syn_pct=pct(cov - alone, [s for _, s in C]), holes=holes, thin=thin, stacked=stacked,
                only={k: v[:5] for k, v in only.items()}, n=len(foes), flat=flat, gaps=team_gaps(six, foes, per))

def lt_suggest(ours, out, theirs="ladder", flat=1.0):
    six = _lt_team(ours); i = next((j for j, k in enumerate(six) if out in (show_name(k), show_name(k).split("-")[0])), None)
    if i is None: return dict(error=f"{out} isn't on that team")
    have = {show_name(k).split("-")[0] for j, k in enumerate(six) if j != i}
    mega_used = sum("-Mega" in Bt.pool[k].name for j, k in enumerate(six) if j != i) >= MEGAS["max"]
    foes, names = _lt_foes(flat)
    cur = _cover(six, foes)[0]; rows = []
    with contextlib.redirect_stdout(io.StringIO()):
        for n in names[:50]:
            if n.split("-")[0] in have or n.split("-")[0] == out.split("-")[0]: continue
            k = guess_key(n, threat=False)
            if not k or ("-Mega" in Bt.pool[k].name and mega_used): continue
            sc = _cover(six[:i] + [k] + six[i + 1:], foes)[0]; z = Bt.pool[k]
            beats = [fn for fk, w, fn in sorted(foes, key=lambda f: -f[1])[:10] if Bt.V(k, fk) > 0 and Bt.V(six[i], fk) <= 0][:4]
            rows.append(dict(name=n, set=z.name, item=item_name(z.item) if z.item else "", moves=[mu.M[m]["name"] for m in z.moves if m in mu.M],
                             score=round(sc, 3), delta=round(sc - cur, 3), beats=beats))
    rows.sort(key=lambda r: -r["score"])
    return dict(out=out, current=round(cur, 3), rows=rows[:8])

def lt_tune(ours, who, flat=1.0):
    six = _lt_team(ours); i = next((j for j, k in enumerate(six) if who in (show_name(k), show_name(k).split("-")[0])), None)
    if i is None: return dict(error=f"{who} isn't on that team")
    z = Bt.pool[six[i]]; base = z.name.split("-Mega")[0]; un = usage_name(z.name) or usage_name(base) or base; x = USAGE.get(un) or {}
    legal = _learn(mu.sid_of(base)); foes, _ = _lt_foes(flat); cur = _cover(six, foes)[0]
    top = sorted(foes, key=lambda f: -f[1])[:12]; sp = getattr(z, "spread", None); n = [0]
    def score(item, moves):
        n[0] += 1; k = Vs.add(f"{z.name}*tune{n[0]}", z.name, item, sp, z.abil, " ".join(moves))
        sc = _cover(six[:i] + [k] + six[i + 1:], foes)[0]
        gain = [fn for fk, w, fn in top if Bt.V(k, fk) > 0 >= Bt.V(six[i], fk)][:4]
        lose = [fn for fk, w, fn in top if Bt.V(k, fk) <= 0 < Bt.V(six[i], fk)][:3]
        return round(sc, 3), round(sc - cur, 3), gain, lose
    MV = lambda m: mu.M[m]["name"]
    cand = [m for m, _ in sorted(x.get("Moves", {}).items(), key=lambda kv: -kv[1])[:16] if m in mu.M and m in legal]
    cats = {mu.M[m]["category"] for m in z.atk} or {"Physical", "Special"}; best = {}
    for m in legal:
        M = mu.M.get(m)
        if not M or M["category"] not in cats or (M.get("basePower") or 0) < 60 or M.get("flags", {}).get("charge") or M.get("isZ") or M.get("isMax"): continue
        acc = M["accuracy"] if isinstance(M.get("accuracy"), (int, float)) else 100; pw = M["basePower"] * acc / 100
        if pw > best.get(M["type"], ("", 0))[1]: best[M["type"]] = (m, pw)
    cand = list(dict.fromkeys(cand + [m for m, _ in best.values()]))
    moves = []
    with contextlib.redirect_stdout(io.StringIO()):
        for new in cand:
            if new in z.moves or ((z.item or "").startswith("choice") or z.item == "assaultvest") and mu.M[new]["category"] == "Status": continue
            opts = []
            for s, old in enumerate(z.moves):
                mv = list(z.moves); mv[s] = new; opts.append((score(z.item, mv), old, mv))
            (sc, d, g, l), old, mv = max(opts, key=lambda o: o[0][0])
            moves.append(dict(change=f"{MV(old)} → {MV(new)}", score=sc, delta=d, gain=g, lose=l, set=dict(item=z.item, moves=mv)))
        items = []
        if "-Mega" not in z.name:
            taken = {Bt.pool[k].item for j, k in enumerate(six) if j != i}
            pool = [it for it, _ in sorted(x.get("Items", {}).items(), key=lambda kv: -kv[1])][:10] + ["leftovers", "lifeorb", "choicescarf", "choiceband", "choicespecs", "focussash", "sitrusberry", "assaultvest", "expertbelt", "lumberry"]
            for it in dict.fromkeys(pool):
                if it == z.item or it not in ITEMS or ITEMS[it][1] or it in taken: continue
                if (it == "assaultvest" or it.startswith("choice")) and not all(mu.M[m]["category"] != "Status" for m in z.moves): continue
                sc, d, g, l = score(it, list(z.moves))
                items.append(dict(change=f"{item_name(z.item) or 'no item'} → {item_name(it)}", score=sc, delta=d, gain=g, lose=l, set=dict(item=it, moves=list(z.moves))))
        sets = []
        for k, w in ensemble_sets(z.name if "-Mega" in z.name else un, seed=17):
            y = Bt.pool[k]
            if sorted(y.moves) == sorted(z.moves) and y.item == z.item: continue
            it = z.item if "-Mega" in z.name else y.item
            if it and it != z.item and it in {Bt.pool[q].item for j, q in enumerate(six) if j != i}: continue
            sc, d, g, l = score(it, list(y.moves))
            sets.append(dict(change=f"{item_name(it)}{' · ' if it else ''}{', '.join(MV(m) for m in y.moves)}", score=sc, delta=d, gain=g, lose=l, set=dict(item=it, moves=list(y.moves))))
    srt = lambda r: sorted(r, key=lambda q: -q["score"])
    return dict(who=show_name(six[i]), current=round(cur, 3), now=dict(item=item_name(z.item), moves=[MV(m) for m in z.moves]),
                moves=srt(moves)[:8], items=srt(items)[:6], sets=srt(sets)[:3])

def _target_sets(n):
    n = n.split("-Mega")[0]; ks = ([k for k, _ in ensemble_sets(n, seed=3)] if n in USAGE else []) + [guess_key(n, threat=False)]
    for mn in (n + "-Mega", n + "-Mega-X", n + "-Mega-Y"):
        if mn in USAGE: ks += [k for k, _ in ensemble_sets(mn, seed=3)]
    return [k for k in dict.fromkeys(ks) if k]

_ROLE_WORDS = dict(hold="hold", holds="hold", wall="hold", walls="hold", stall="hold", finish="finish", finishers="finish", priority="finish", deny="deny", deniers="deny", status="deny",
                   hazards="deny", enable="enable", enablers="enable", screens="enable", read="read", pivots="read", pivot="read", carry="carry", carries="carry", setup="carry", sweepers="carry", breakers="break")
_ROLE_WORDS["break"] = "break"
def _target_kind(text, flat=1.0, n=12):
    w = [x for x in re.split(r"[^a-z]+", text.lower()) if x and x not in ("type", "types", "role", "roles")]; ty = [t for t in _TYPES if t.lower() in w]; ro = list(dict.fromkeys(_ROLE_WORDS[x] for x in w if x in _ROLE_WORDS))
    if not w or any(x not in _ROLE_WORDS and x.capitalize() not in _TYPES for x in w): return None
    ks = [k for k, _, _ in sorted(_lt_foes(flat, top=99, lean=False)[0], key=lambda f: -f[1]) if all(t in Bt.pool[k].types for t in ty) and all(r in seats(k) for r in ro)][:n]
    return " ".join([*ty, *(ro or ["types"])]), ks

def lt_answer(ours, targets, slots=None, flat=1.0):
    six = _lt_team(ours); foes, names = _lt_foes(flat); cur = _cover(six, foes)[0]
    tg = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for n in targets[:3]:
            kd = _target_kind(n, flat)
            if kd:
                if kd[1]: tg[kd[0]] = kd[1]
                continue
            un = (usage_name(n) or n).split("-Mega")[0]; ks = _target_sets(un)
            if ks: tg[un] = ks
    if not tg: return dict(error="Pick a Pokémon, a type or a role that shows up on the ladder.")
    allow = [i for i, k in enumerate(six) if not slots or show_name(k) in slots or show_name(k).split("-")[0] in slots]
    if not allow: return dict(error="Tick at least one Pokémon you'd swap out.")
    mega = lambda k: "-Mega" in Bt.pool[k].name
    def beats(k): return {n: (sum(Bt.V(k, x) > 0 for x in ks), len(ks)) for n, ks in tg.items()}
    def share(b): return sum(a / m for a, m in b.values()) / len(b)
    now = {show_name(k): {n: f"{a}/{m}" for n, (a, m) in beats(k).items()} for k in six}
    MV = lambda m: mu.M[m]["name"]; rows = []
    with contextlib.redirect_stdout(io.StringIO()):
        for n in (OPGG.get("names") or names)[:99]:
            for k, _ in ensemble_sets(n, seed=5):
                z = Bt.pool[k]; b = beats(k); sh = share(b)
                if sh < 0.5: continue
                best = None
                for i in allow:
                    rest = [q for j, q in enumerate(six) if j != i]
                    if z.name.split("-")[0] in {show_name(q).split("-")[0] for q in rest}: continue
                    if mega(k) and sum(mega(q) for q in rest) >= MEGAS["max"]: continue
                    if z.item and z.item in {Bt.pool[q].item for q in rest}: continue
                    sc = _cover(six[:i] + [k] + six[i + 1:], foes)[0]
                    if not best or sc > best[0]: best = (sc, i)
                if not best: continue
                same = z.name.split("-")[0] == show_name(six[best[1]]).split("-")[0]
                rows.append(dict(kind="tune" if same else "new", name=n, out=show_name(six[best[1]]), change=f"{z.name}: {item_name(z.item)}{', ' if z.item else ''}{', '.join(MV(m) for m in z.moves)}",
                                 beats={x: f"{a}/{m}" for x, (a, m) in b.items()}, share=round(sh, 2), score=round(best[0], 3), delta=round(best[0] - cur, 3),
                                 set=dict(name=z.name, item=z.item, moves=list(z.moves), abil=z.abil, spread=getattr(z, "spread", None))))
        for i in allow:
            z = Bt.pool[six[i]]; base = z.name.split("-Mega")[0]; un = usage_name(z.name) or usage_name(base) or base; x = USAGE.get(un) or {}
            legal = _learn(mu.sid_of(base)); cand = [m for m, _ in sorted(x.get("Moves", {}).items(), key=lambda kv: -kv[1])[:16] if m in mu.M and m in legal]
            cats = {mu.M[m]["category"] for m in z.atk} or {"Physical", "Special"}; bestm = {}
            for m in legal:
                M = mu.M.get(m)
                if not M or M["category"] not in cats or (M.get("basePower") or 0) < 60 or M.get("flags", {}).get("charge"): continue
                pw = M["basePower"] * (M["accuracy"] if isinstance(M.get("accuracy"), (int, float)) else 100) / 100
                if pw > bestm.get(M["type"], ("", 0))[1]: bestm[M["type"]] = (m, pw)
            for new in dict.fromkeys(cand + [m for m, _ in bestm.values()]):
                if new in z.moves: continue
                for s, old in enumerate(z.moves):
                    mv = list(z.moves); mv[s] = new; k = Vs.add(f"{z.name}*ans{i}{s}{new}", z.name, z.item, getattr(z, "spread", None), z.abil, " ".join(mv))
                    b = beats(k); sh = share(b)
                    if sh < 0.5 or sh <= share(beats(six[i])): continue
                    sc = _cover(six[:i] + [k] + six[i + 1:], foes)[0]
                    rows.append(dict(kind="tune", name=show_name(six[i]), out=show_name(six[i]), change=f"{show_name(six[i])}: {MV(old)} → {MV(new)}",
                                     beats={x: f"{a}/{m}" for x, (a, m) in b.items()}, share=round(sh, 2), score=round(sc, 3), delta=round(sc - cur, 3),
                                     set=dict(item=z.item, moves=mv)))
    rows.sort(key=lambda r: (-r["share"], -r["score"])); out, seen = [], set()
    for r in rows:
        if r["change"] in seen: continue
        seen.add(r["change"]); out.append(r)
    return dict(targets=list(tg), kinds={n: [show_name(k) for k in ks] for n, ks in tg.items() if (_target_kind(n, flat) or [0])[0] == n}, current=round(cur, 3), now=now, rows=out[:12])

def _lt_run(ours, theirs, n, guess, hyb, seed0, swap=None, flat=1.0):
    try:
        six = _lt_team(ours, swap); nm = {}
        for k in six: nm[show_name(k).split("-")[0]] = show_name(k); nm[show_name(k)] = show_name(k)
        LT["six"] = [show_name(k) + (f" @ {item_name(Bt.pool[k].item)}" if Bt.pool[k].item else "") for k in six]
        for i in range(n):
            if LT["stop"]: break
            seed = seed0 + i; rng = random.Random(seed); t0 = time.time()
            try:
                keys_for(ours, rng, flat); o = six; th = keys_for(theirs, rng, flat)
                with contextlib.redirect_stdout(io.StringIO()):
                    b = Battle("watch", o, th, seed, guess, record=False); b.hyb = hyb
                    time.sleep(0.3)
                    last, still = -1, 0
                    for _ in range(400):
                        if b.winner or LT["stop"]: break
                        b.pump(step=True)
                        still = still + 1 if b.turn == last else 0; last = b.turn
                        if still > 12 or b.turn > 120: break
                w = b.winner
                res = None if not w else 0 if w == "tie" else 1 if w == "Engine A" else -1
                LT["games"].append(dict(seed=seed, res=res, turns=b.turn, sec=round(time.time() - t0, 1), err=b.error,
                                        foe=[show_name(k) for k in th], brought=[nm.get(x, x) for x in b.fielded["p1"] or b.brought["p1"]], foe_brought=list(b.fielded["p2"] or b.brought["p2"]),
                                        left=sum(1 for m in b.mon["p1"].values() if m.get("hp", 1) > 0) if res == 1 else 0))
                b.close()
            except Exception as e:
                print(f"ladder test, seed {seed}:", file=sys.stderr); traceback.print_exc(limit=-4)
                LT["games"].append(dict(seed=seed, res=None, err=repr(e)[:160], foe=[], brought=[], foe_brought=[], turns=0, sec=0))
    except Exception as e:
        traceback.print_exc(limit=-4)
        LT["games"].append(dict(seed=seed0, res=None, err=repr(e)[:160], foe=[], brought=[], foe_brought=[], turns=0, sec=0))
    finally:
        LT["run"] = False; _lt_save()

def _lt_summary():
    g = [x for x in LT["games"] if x["res"] is not None]; n = len(g)
    w = sum(x["res"] == 1 for x in g); l = sum(x["res"] == -1 for x in g); ti = n - w - l
    rate = (w + 0.5 * ti) / n if n else None
    lo = hi = None
    if n:
        z = 1.96; ph = rate; d = 1 + z * z / n; c = ph + z * z / (2 * n); r = z * ((ph * (1 - ph) + z * z / (4 * n)) / n) ** 0.5
        lo, hi = (c - r) / d, (c + r) / d
    mine = collections.defaultdict(lambda: dict(brought=0, lead=0, won=0))
    for x in g:
        for i, m in enumerate(x["brought"]):
            mine[m]["brought"] += 1; mine[m]["lead"] += i == 0; mine[m]["won"] += x["res"] == 1
    foes = collections.defaultdict(lambda: dict(faced=0, won=0))
    for x in g:
        for m in x["foe_brought"]: foes[m]["faced"] += 1; foes[m]["won"] += x["res"] == 1
    hard = sorted(([k, v["faced"], v["won"] / v["faced"]] for k, v in foes.items() if v["faced"] >= 3), key=lambda r: (r[2], -r[1]))[:10]
    pair = _lt_paired(LT["opts"].get("base"), LT["games"]) if LT["opts"].get("base") else None
    return dict(run=LT["run"], opts=LT["opts"], six=LT.get("six", []), pair=pair, done=len(LT["games"]), played=n, wins=w, losses=l, ties=ti,
                errors=len(LT["games"]) - n, rate=rate, lo=lo, hi=hi,
                turns=round(sum(x["turns"] for x in g) / n, 1) if n else None,
                sec=round(sum(x.get("sec", 0) for x in LT["games"]) / max(1, len(LT["games"])), 1),
                mine=sorted(([k, v["brought"], v["lead"], v["won"] / v["brought"] if v["brought"] else 0] for k, v in mine.items()), key=lambda r: -r[1]),
                hard=hard, games=LT["games"][-300:])

class H(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def _send(s, code, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        s.send_response(code); s.send_header("Content-Type", ctype + "; charset=utf-8"); s.send_header("Content-Length", str(len(data)))
        s.send_header("Cache-Control", "no-store"); s.send_header("X-Content-Type-Options", "nosniff")
        s.send_header("X-Frame-Options", "DENY"); s.send_header("Referrer-Policy", "no-referrer")
        s.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                      "img-src 'self' data: https://play.pokemonshowdown.com; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        s.end_headers(); s.wfile.write(data)
    def _local(s, post=False):
        port = s.server.server_address[1]; ok_hosts = {f"127.0.0.1:{port}", f"localhost:{port}", f"[::1]:{port}"}
        if (s.headers.get("Host") or "") not in ok_hosts: return False
        if post:
            o = s.headers.get("Origin")
            if o is not None and o.replace("http://", "", 1) not in ok_hosts: return False
            if not (s.headers.get("Content-Type") or "").startswith("application/json"): return False
            if s.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"): return False
        return True
    def do_GET(s):
        if not s._local(): return s._send(403, json.dumps(dict(error="forbidden")))
        if s.path in ("/", "/index.html"): return s._send(200, PAGE, "text/html")
        if s.path == "/api/ladder":
            return s._send(200, json.dumps(_lt_summary()))
        if s.path == "/api/ladder/history":
            return s._send(200, json.dumps([{k: r.get(k) for k in ("id", "when", "opts", "six", "sum")} for r in _lt_history()][::-1][:100]))
        if s.path.startswith("/api/ladder/run?id="):
            rid = s.path.split("=", 1)[1]; r = next((x for x in _lt_history() if str(x.get("id")) == rid), None)
            return s._send(200, json.dumps(r or dict(error="not found")))
        if s.path == "/api/state":
            b = STATE["battle"]; v = b.view() if b else dict(none=True); v["teams"] = team_list(); v["teams_dir"] = TEAMS_DIR; v["ladder"] = dict(teams=len(LADDER["teams"]), logs=LADDER["logs"], fetched=LADDER["fetched"], status=LADDER["status"], top=TOP12(), opgg=dict(season=OPGG["season"], updated=OPGG["updated"], n=len(OPGG["sets"])) if OPGG["status"] == "ready" else None); return s._send(200, json.dumps(v))
        if s.path == "/api/flow":
            b = STATE["battle"]; r = None
            if b:
                with b.lock:
                    r = b.read
                    if r and r["turn"] == b.turn and not b.winner and "flow" not in r: x = (r["teams"][0].clone(), r["teams"][1].clone(), b._field(), set(b.brought["p2"]) if b.guess else None)
                    else: x = None
                if x:
                    try: v = _lines(r, *x)
                    except Exception: traceback.print_exc(limit=-3); v = None
                    r["flow"] = v
            return s._send(200, json.dumps(dict(turn=r["turn"], guess=r["guess"], flow=r.get("flow")) if r else dict(none=True)))
        if s.path.startswith("/api/dex") or s.path.startswith("/api/team?"):
            from urllib.parse import parse_qs, urlparse
            u = urlparse(s.path); q = parse_qs(u.query)
            if u.path == "/api/dex/species": return s._send(200, json.dumps(dex_species()))
            if u.path == "/api/dex/mon": return s._send(200, json.dumps(dex_mon(q.get("name", [""])[0])))
            if u.path == "/api/team":
                t = q.get("team", [""])[0]
                ok = (t.startswith("u:") and t[2:] in imported()) or t in Vs.TEAMS
                lab = t[2:] if t.startswith("u:") else next((x["label"] for x in team_list() if x["id"] == t), t)
                return s._send(200, json.dumps(dict(name=lab, imported=t.startswith("u:"), sets=team_sets(t)) if ok else dict(error="not found")))
        if s.path.startswith("/api/export"):
            from urllib.parse import parse_qs, urlparse
            t = parse_qs(urlparse(s.path).query).get("team", [""])[0]
            try: keys = keys_for(t, random.Random(0)) if t != "ladder" else None
            except Exception: keys = None
            return s._send(200, json.dumps(dict(text="\n\n".join(export(k) for k in keys) if keys else "")))
        s._send(404, "{}")
    def do_POST(s):
        if not s._local(True): return s._send(403, json.dumps(dict(error="forbidden")))
        try: n = int(s.headers.get("Content-Length", 0))
        except ValueError: n = -1
        if not 0 <= n <= 1_000_000: return s._send(413, json.dumps(dict(error="request too large")))
        try:
            q = json.loads(s.rfile.read(n) or b"{}")
            if not isinstance(q, dict): raise ValueError
        except ValueError: return s._send(400, json.dumps(dict(error="bad request")))
        try:
            if s.path == "/api/new":
                b = new_battle(q.get("mode", "play"), q.get("ours", "example"), q.get("theirs", "ladder"), int(q.get("seed") or random.randrange(1, 10 ** 6)), bool(q.get("guess", True)), bool(q.get("mega", True)), float(q["flat"]) if q.get("flat") is not None else 1.0)
                if b: b.habits = bool(q.get("habits", True))
            elif s.path == "/api/choose":
                b = STATE["battle"]
                if not b: return s._send(200, json.dumps(dict(none=True, error="No battle is running. Start a new one.")))
                b.you_choose(q["choice"])
            elif s.path == "/api/import":
                name = re.sub(r"[^A-Za-z0-9 _\-]", "", q.get("name", "")).strip()[:40]
                sets, errs = parse_export(q.get("text", ""))
                if not name: errs = ["Give the team a name."] + errs
                if not sets: errs = errs or ["No Pokémon found in that text."]
                if errs: return s._send(200, json.dumps(dict(ok=False, errors=errs)))
                keys = [Vs.add(f"{nm}*chk{i}", nm, it, sp, ab, " ".join(mv)) for i, (_, nm, it, ab, sp, mv) in enumerate(sets)]
                txt, verr = validate(keys)
                if verr: return s._send(200, json.dumps(dict(ok=False, errors=verr)))
                if name in imported() and q.get("replace") != name and not q.get("overwrite"):
                    return s._send(200, json.dumps(dict(ok=False, errors=[f"A team called {name} already exists. Rename it or pick another name."])))
                try: os.makedirs(TEAMS_DIR, exist_ok=True); open(os.path.join(TEAMS_DIR, name + ".txt"), "w", encoding="utf-8").write(txt + "\n")
                except OSError as e: return s._send(200, json.dumps(dict(ok=False, errors=[f"Couldn't save to {TEAMS_DIR} ({e.strerror or e}). Choose a teams folder in the Teams panel."])))
                old = q.get("replace")
                if old and old != name and old in imported(): os.remove(os.path.join(TEAMS_DIR, old + ".txt"))
                return s._send(200, json.dumps(dict(ok=True, team="u:" + name, text=txt, teams=team_list())))
            elif s.path == "/api/rename":
                old = q.get("team", "")[2:]; new = re.sub(r"[^A-Za-z0-9 _\-]", "", q.get("to", "")).strip()[:40]
                if old not in imported() or not new: return s._send(200, json.dumps(dict(ok=False, errors=["Pick a team and a new name."])))
                if new in imported() and new != old: return s._send(200, json.dumps(dict(ok=False, errors=[f"A team called {new} already exists."])))
                os.rename(os.path.join(TEAMS_DIR, old + ".txt"), os.path.join(TEAMS_DIR, new + ".txt"))
                return s._send(200, json.dumps(dict(ok=True, team="u:" + new, teams=team_list())))
            elif s.path == "/api/teamsdir":
                if q.get("choose"):
                    p = choose_folder()
                    if not p: return s._send(200, json.dumps(dict(ok=False, cancelled=True, dir=TEAMS_DIR)))
                else: p = str(q.get("path") or "")
                if not p: return s._send(200, json.dumps(dict(ok=False, errors=["Give a folder."], dir=TEAMS_DIR)))
                err = set_teams_dir(p)
                return s._send(200, json.dumps(dict(ok=not err, errors=[err] if err else [], dir=TEAMS_DIR, teams=team_list())))
            elif s.path == "/api/ladder/start":
                if LT["run"]: return s._send(200, json.dumps(dict(error="A ladder test is already running.")))
                n = max(1, min(1000, int(q.get("n") or 50))); ours = str(q.get("ours", "example")); theirs = str(q.get("theirs", "ladder"))
                guess = bool(q.get("guess", True)); hyb = bool(q.get("hybrid", True)); seed0 = int(q.get("seed") or random.randrange(1, 10 ** 6))
                swap = q.get("swap") if isinstance(q.get("swap"), dict) else None
                flat = max(0.0, min(1.0, float(q.get("flat", 1.0))))
                if swap:
                    try:
                        _, errs = validate(_lt_team(ours, swap))
                        if errs: return s._send(200, json.dumps(dict(error="Showdown won't allow that team: " + "; ".join(errs[:2]))))
                    except ValueError as e: return s._send(200, json.dumps(dict(error=str(e))))
                LT.update(run=True, stop=False, games=[], t0=time.time(), six=[],
                          opts=dict(id=str(int(time.time() * 1000)), ours=ours, theirs=theirs, n=n, guess=guess, hybrid=hyb, seed=seed0,
                                    swap=swap, base=q.get("base"), flat=flat))
                threading.Thread(target=_lt_run, args=(ours, theirs, n, guess, hyb, seed0, swap, flat), daemon=True).start()
                return s._send(200, json.dumps(dict(ok=True)))
            elif s.path == "/api/ladder/suggest":
                return s._send(200, json.dumps(lt_suggest(str(q.get("ours", "example")), str(q.get("out", "")), flat=float(q.get("flat", 1.0)))))
            elif s.path == "/api/ladder/answer":
                tg = [str(x) for x in (q.get("targets") or [])][:3]; sl = [str(x) for x in (q.get("slots") or [])]
                return s._send(200, json.dumps(lt_answer(str(q.get("ours", "example")), tg, sl, flat=float(q.get("flat", 1.0)))))
            elif s.path == "/api/ladder/tune":
                return s._send(200, json.dumps(lt_tune(str(q.get("ours", "example")), str(q.get("who", "")), flat=float(q.get("flat", 1.0)))))
            elif s.path == "/api/ladder/synergy":
                try: return s._send(200, json.dumps(team_synergy(str(q.get("ours", "example")), float(q.get("flat", 1.0)))))
                except ValueError as e: return s._send(200, json.dumps(dict(error=str(e))))
            elif s.path == "/api/ladder/stop":
                LT["stop"] = True; return s._send(200, json.dumps(dict(ok=True)))
            elif s.path == "/api/reset":
                old = STATE["battle"]; STATE["battle"] = None
                if old: old.close()
                s._send(200, json.dumps(dict(ok=True, restart=True)))
                def again():
                    time.sleep(0.4); sys.stdout.flush(); sys.stderr.flush()
                    os.execv(sys.executable, [sys.executable] + sys.argv)
                threading.Thread(target=again, daemon=True).start(); return
            elif s.path == "/api/delete":
                n = q.get("team", "")[2:]
                if n in imported(): os.remove(os.path.join(TEAMS_DIR, n + ".txt"))
                return s._send(200, json.dumps(dict(ok=True, teams=team_list())))
            elif s.path == "/api/guess":
                b = STATE["battle"]
                if not b: return s._send(200, json.dumps(dict(none=True)))
                with b.lock: b.guess = bool(q.get("on")); b.read = b.compute_read() if b.turn else None; b.read2 = None
            elif s.path == "/api/step":
                b = STATE["battle"]
                if not b: return s._send(200, json.dumps(dict(none=True, error="No battle is running. Start a new one.")))
                b.pump(step=True)
            else: return s._send(404, "{}")
            return s._send(200, json.dumps(b.view()))
        except Exception as e:
            traceback.print_exc(); sys.stderr.flush()
            return s._send(500, json.dumps(dict(error=repr(e)[:400])))

PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Pokémon terminal</title>
<style>:root {
  --page:#eef1f5;
  --card:#fff;
  --line2:#cfd3d8;
  --hl:#fff7d1;
  --onaccent:#1e2a55;
  --ink:#1b1f2a;
  --mute:#6b7280;
  --rule:#e4e6ea;
  --soft:#f5f6f8;
  --accent:#F8D030;
  --a:#2f6fd0;
  --b:#d2453b;
  --pmd:#1e2a55;
  --pmd2:#2c3c78;
}
* {
  box-sizing: border-box;
}
html,
body {
  height: 100%;
}
body {
  margin: 0;
  font:
    14px/1.45 -apple-system,
    BlinkMacSystemFont,
    "Segoe UI",
    Helvetica,
    Arial,
    sans-serif;
  color: var(--ink);
  background: var(--page);
  display: flex;
  flex-direction: column;
  align-items: center;
}
#bar {
  width: 100%;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  align-items: center;
  justify-content: center;
  padding: 9px 14px;
  background: var(--card);
  border-bottom: 1px solid var(--rule);
}
#bar h1 {
  font-size: 15px;
  margin: 0 6px 0 0;
  font-weight: 750;
  letter-spacing: -.01em;
}
#bar h1 span {
  display: inline-block;
  width: 14px;
  height: 14px;
  margin-right: 8px;
  vertical-align: -2px;
  border-radius: 50%;
  border: 1.5px solid #1b1f2a;
  box-sizing: border-box;
  background:
    radial-gradient(
      circle,
      #fff 0 1.9px,
      #1b1f2a 2.1px 3.3px,
      transparent 3.5px),
    linear-gradient(
      #e3350d 0 44%,
      #1b1f2a 44% 56%,
      #fbfbfb 56%);
}
select,
button {
  font: inherit;
  font-size: 13px;
  padding: 5px 10px;
  border: 1px solid var(--line2);
  border-radius: 999px;
  background: var(--card);
  color: var(--ink);
  cursor: pointer;
}
button.primary {
  background: var(--ink);
  color: var(--card);
  border-color: var(--ink);
  font-weight: 600;
}
button:disabled {
  opacity: .4;
  cursor: default;
}
label {
  color: var(--mute);
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 5px;
}
#wrap {
  flex: 1;
  min-height: 0;
  width: 100%;
  display: flex;
  gap: 16px;
  justify-content: center;
  padding: 12px 16px;
}
#dev {
  width: clamp(340px, 34vw, 520px);
  flex: none;
  min-height: 0;
  background: var(--card);
  border-radius: 28px;
  box-shadow: 0 10px 40px #1b1f2a22, 0 0 0 1px #1b1f2a14;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
#fbox {
  flex: none;
  position: relative;
  overflow: hidden;
  height: calc(236px * var(--k,1));
}
#field {
  position: absolute;
  left: 0;
  top: 0;
  width: 440px;
  height: 236px;
  transform-origin: 0 0;
  transform: scale(var(--k,1));
  overflow: hidden;
  background:
    linear-gradient(
      180deg,
      #a9dcf2 0%,
      #d7f0f4 46%,
      #cfeab0 46.5%,
      #b6dc8e 100%);
}
#field:before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 46%;
  bottom: 0;
  background:
    repeating-linear-gradient(
      180deg,
      #ffffff00 0 9px,
      #ffffff1f 9px 11px);
}
.pad {
  position: absolute;
  border-radius: 50%;
  background:
    radial-gradient(
      ellipse at 50% 35%,
      #e3f3cd 0%,
      #c4e3a2 60%,
      #9fca7a 100%);
  box-shadow: 0 3px 0 #86b465;
}
#pad2 {
  width: 170px;
  height: 40px;
  left: 250px;
  top: 118px;
}
#pad1 {
  width: 200px;
  height: 46px;
  left: 22px;
  top: 198px;
}
.mon {
  position: absolute;
  display: flex;
  justify-content: center;
  align-items: flex-end;
  pointer-events: none;
  z-index: 2;
}
#m2 {
  left: 262px;
  top: 34px;
  width: 146px;
  height: 100px;
}
#m1 {
  left: 42px;
  top: 104px;
  width: 160px;
  height: 112px;
}
.mon img {
  image-rendering: pixelated;
  max-height: 100%;
  max-width: 100%;
  transform-origin: 50% 100%;
  filter: drop-shadow(0 4px 3px #0003);
}
#m1 img {
  transform: scale(1);
}
.hb {
  --a:#2f6fd0;
  --b:#d2453b;
  --ink:#1b1f2a;
  --mute:#6b7280;
  --rule:#e4e6ea;
  position: absolute;
  z-index: 3;
  width: 178px;
  background: #fbfbf6;
  color: var(--ink);
  border: 2px solid #3b3f48;
  border-radius: 12px 4px 12px 4px;
  padding: 4px 9px 5px;
  box-shadow: 0 2px 0 #3b3f4855;
}
#hb2 {
  left: 10px;
  top: 12px;
}
#hb1 {
  right: 10px;
  top: 160px;
}
.hb .nm {
  display: flex;
  align-items: center;
  gap: 5px;
  font-weight: 750;
  font-size: 13px;
}
.hb .nm i {
  flex: 1;
}
.hb .bar {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 3px;
}
.hb .bar b {
  font-size: 9px;
  background: #f0a020;
  color: #fff;
  border-radius: 3px;
  padding: 0 3px;
  line-height: 12px;
}
.hb .tr {
  flex: 1;
  height: 7px;
  background: #4a4f5a;
  border-radius: 4px;
  padding: 1px;
}
.hb .tr i {
  display: block;
  height: 100%;
  border-radius: 3px;
  transition: width .45s ease, background .45s;
}
.hb .meta {
  display: flex;
  justify-content: space-between;
  font-size: 10.5px;
  color: #6b7280;
  margin-top: 1px;
}
.tag {
  display: inline-block;
  font-size: 9.5px;
  font-weight: 700;
  padding: 0 4px;
  border-radius: 4px;
  background: #eceef1;
  color: #333;
}
.tag.st {
  color: #fff;
}
.tag.up {
  background: #dbe8fb;
  color: #1d4f9c;
}
.tag.dn {
  background: #f9dedb;
  color: #9b2d24;
}
.balls {
  display: flex;
  gap: 2px;
}
.balls span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #e0453b;
  border: 1px solid #3b3f48;
}
.balls span.out {
  background: #c9ccd2;
}
#chips {
  position: absolute;
  left: 10px;
  bottom: 8px;
  display: flex;
  gap: 4px;
  z-index: 3;
  flex-wrap: wrap;
  max-width: 240px;
}
#chips span {
  font-size: 10.5px;
  background: #ffffffd9;
  border-radius: 999px;
  padding: 1px 7px;
  border: 1px solid #1b1f2a1a;
}
.pop {
  position: absolute;
  z-index: 5;
  font-weight: 800;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--card);
  border: 1px solid #1b1f2a22;
  pointer-events: none;
  white-space: nowrap;
  box-shadow: 0 2px 6px #0002;
}
.six {
  position: absolute;
  z-index: 3;
  display: flex;
  gap: 2px;
  background: #ffffffd9;
  border-radius: 999px;
  padding: 4px 8px;
  border: 1px solid #1b1f2a1a;
}
.six img {
  width: 38px;
  height: 38px;
  image-rendering: pixelated;
}
#tl {
  flex: 1;
  min-height: 0;
  overflow: auto;
  padding: 10px 14px 14px;
  background: linear-gradient(var(--soft), var(--card) 40px);
}
.turn {
  margin: 10px 0 2px;
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--mute);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: .04em;
  text-transform: uppercase;
}
.turn:before,
.turn:after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--rule);
}
.say {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin: 8px 0;
}
.por {
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 10px;
  border: 2px solid var(--pmd);
  background: #e9eefb;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.por img {
  width: 44px;
  height: 44px;
  image-rendering: pixelated;
}
.por.eng {
  background: var(--accent);
  font-weight: 900;
  font-size: 18px;
  color: var(--onaccent);
}
.bub {
  flex: 1;
  background: var(--pmd);
  color: #fff;
  border-radius: 4px 14px 14px 14px;
  padding: 8px 11px;
  font-size: 13.5px;
  box-shadow: inset 0 0 0 2px #ffffff14;
}
.bub .who {
  display: block;
  font-size: 11px;
  font-weight: 700;
  color: #ffd75e;
  margin-bottom: 2px;
}
.bub b {
  color: #fff;
}
.bub .g {
  color: #a9b8ee;
  font-style: italic;
}
.bub details {
  margin-top: 6px;
}
.bub summary {
  cursor: pointer;
  color: #ffd75e;
  font-size: 12px;
}
.ev {
  margin: 1px 0 1px 52px;
  font-size: 13px;
}
.ev small {
  color: var(--mute);
}
.ev.k {
  font-weight: 600;
}
.n1 {
  color: var(--a);
  font-weight: 650;
}
.n2 {
  color: var(--b);
  font-weight: 650;
}
.math {
  background: var(--card);
  color: var(--ink);
  border-radius: 10px;
  padding: 8px;
  margin-top: 6px;
  overflow-x: auto;
}
table.read {
  border-collapse: separate;
  border-spacing: 2px;
  font-size: 11px;
}
table.read th {
  font-weight: 600;
  padding: 2px 3px;
  text-align: center;
  color: var(--ink);
  max-width: 70px;
}
table.read th.r {
  text-align: left;
}
table.read td {
  min-width: 44px;
  height: 24px;
  text-align: center;
  border-radius: 4px;
  font-variant-numeric: tabular-nums;
}
td.pick {
  outline: 2px solid var(--ink);
  outline-offset: -2px;
}
td.swc {
  background-image:
    repeating-linear-gradient(
      135deg,
      #ffffff40 0 3px,
      transparent 3px 7px);
}
.swl {
  display: inline-block;
  background: var(--soft);
  color: var(--a);
  border-radius: 999px;
  padding: 0 6px;
  font-weight: 700;
  white-space: nowrap;
}
.mix {
  display: block;
  font-weight: 400;
  color: var(--mute);
  font-size: 10px;
}
#tray {
  flex: none;
  background: var(--card);
  border-top: 1px solid var(--rule);
  border-radius: 22px 22px 0 0;
  box-shadow: 0 -6px 18px #1b1f2a12;
  padding: 12px 14px 14px;
  min-height: 96px;
}
#tray,
#dev #tray {
  flex-shrink: 1 !important;
  overflow-y: auto;
  min-height: 96px;
}
#tray .big {
  position: sticky;
  bottom: -14px;
  background: var(--card);
  padding: 8px 0 4px;
  margin-top: 4px;
}
.wv {
  margin-bottom: 8px;
}
.wv + .wv {
  border-top: 1px solid var(--rule);
  padding-top: 8px;
}
.wlab {
  font-size: 12px;
  font-weight: 700;
  margin: 0 2px 5px;
}
.wv .mv {
  cursor: default;
  min-height: 0;
  padding-top: 7px;
  padding-bottom: 7px;
}
.wv .sws {
  margin-top: 6px;
}
.wv .sw {
  cursor: default;
}
#tray .hint {
  color: var(--mute);
  font-size: 12px;
  margin: 0 2px 8px;
  text-align: center;
}
.mvs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}
.mv {
  position: relative;
  border: none;
  color: #fff;
  font-weight: 700;
  text-align: left;
  padding: 10px 46px 10px 14px;
  border-radius: 999px;
  font-size: 14px;
  box-shadow: inset 0 -3px 0 #0002, 0 2px 4px #0002;
}
.mv small {
  display: block;
  font-weight: 500;
  opacity: .9;
  font-size: 11px;
}
.mv .odds {
  position: absolute;
  right: 6px;
  top: 50%;
  transform: translateY(-50%);
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--card);
  color: var(--ink);
  font-size: 11px;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
}
.mv.best {
  box-shadow: 0 0 0 3px var(--accent), inset 0 -3px 0 #0002;
}
.sws {
  display: flex;
  gap: 14px;
  justify-content: center;
  margin-top: 10px;
  align-items: flex-start;
}
.sw {
  border: none;
  background: none;
  padding: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  font-size: 11.5px;
  color: var(--ink);
}
.sw .ring {
  width: 56px;
  height: 56px;
  border-radius: 50%;
  padding: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
}
.sw .ring span {
  width: 100%;
  height: 100%;
  border-radius: 50%;
  background: var(--card);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}
.sw img {
  width: 44px;
  height: 44px;
  image-rendering: pixelated;
}
.sw.best .ring {
  box-shadow: 0 0 0 3px var(--accent);
}
.sw em {
  font-style: normal;
  color: var(--mute);
  font-size: 10.5px;
}
.megab {
  border-radius: 999px;
  padding: 5px 12px;
  font-weight: 700;
}
.megab.on {
  background:
    linear-gradient(
      90deg,
      #7038F8,
      #E080A0);
  color: #fff;
  border-color: transparent;
}
.big {
  display: flex;
  gap: 10px;
  justify-content: center;
}
.big button {
  width: 120px;
  height: 46px;
  font-weight: 700;
  font-size: 14px;
}
.preview {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.preview button {
  display: flex;
  flex-direction: column;
  align-items: center;
  border-radius: 16px;
  padding: 6px 4px;
  font-size: 12px;
}
.preview img {
  height: 44px;
  image-rendering: pixelated;
}
.preview button {
  position: relative;
}
.preview button.on {
  background: var(--hl);
  box-shadow: 0 0 0 3px var(--accent);
  border-color: transparent;
  font-weight: 700;
}
.preview button.dim {
  opacity: .45;
}
.preview button.rec {
  border: 2px dashed #c9a400;
}
.preview button .rk {
  position: absolute;
  right: 6px;
  top: 5px;
  font-size: 9.5px;
  font-weight: 800;
  background: var(--accent);
  color: var(--onaccent);
  border-radius: 999px;
  padding: 0 6px;
}
.preview button .ord {
  position: absolute;
  left: 6px;
  top: 5px;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--ink);
  color: var(--card);
  font-size: 12px;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
}
.six img.on {
  background: var(--hl);
  border-radius: 50%;
  box-shadow: 0 0 0 2px var(--accent);
}
.six img.dim {
  opacity: .35;
}
#side {
  flex: 1;
  max-width: 720px;
  min-width: 0;
  background: var(--card);
  border-radius: 22px;
  box-shadow: 0 10px 40px #1b1f2a14, 0 0 0 1px #1b1f2a14;
  padding: 18px 20px;
  overflow: auto;
}
#side h2 {
  font-size: 14px;
  margin: 0 0 2px;
}
#side .sub {
  color: var(--mute);
  font-size: 12px;
  margin-bottom: 10px;
}
#side .sum {
  background: var(--soft);
  border-left: 4px solid var(--accent);
  border-radius: 0 10px 10px 0;
  padding: 8px 11px;
  margin-bottom: 12px;
  font-size: 13px;
}
#side table.read {
  font-size: 12px;
}
#side table.read td {
  min-width: 58px;
  height: 30px;
}
#side table.read th {
  max-width: 92px;
}
#side .math {
  padding: 0;
}
.wide .bub details {
  display: none;
}
.plist {
  margin-top: 10px;
}
.plist ol {
  margin: 0;
  padding-left: 20px;
}
.plist li {
  margin-bottom: 7px;
  line-height: 1.45;
  font-size: 12.5px;
}
.plist > small {
  margin: -2px 0 7px;
}
.plist small {
  display: block;
  color: var(--mute);
  font-size: 11.5px;
}
.par {
  color: var(--mute);
}
.rb {
  background: var(--card);
  color: var(--ink);
  border-radius: 10px;
  font-size: 12px;
}
.bub .rb {
  padding: 8px;
  margin-top: 6px;
}
.rbt {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 9px;
  margin-bottom: 8px;
}
.rbt span {
  display: inline-flex;
  border: 1px solid var(--line2);
  border-radius: 8px;
  overflow: hidden;
}
.rbt div {
  display: inline-flex;
  gap: 7px;
}
.rbt em {
  font-style: normal;
  color: var(--mute);
  font-size: 11.5px;
  align-self: center;
}
.rbt button {
  font: inherit;
  font-size: 11.5px;
  padding: 4px 9px;
  border: 0;
  border-radius: 0;
  background: none;
  color: var(--mute);
  cursor: pointer;
  box-shadow: none;
}
.rbt button.on {
  background: var(--soft);
  color: var(--ink);
  font-weight: 700;
}
.rsvg {
  display: block;
  width: 100%;
  max-width: 560px;
  margin: 0 auto;
}
.rsvg path[data-t] {
  stroke: var(--card);
  stroke-width: 1;
  cursor: pointer;
}
.rsvg path[data-t]:hover {
  stroke: var(--ink);
  stroke-width: 1.6;
}
.rbest {
  fill: none;
  stroke: var(--ink);
  stroke-width: 1.8;
  pointer-events: none;
}
.rl,
.ro {
  font-size: 12.5px;
  fill: var(--ink);
}
.rl.on {
  font-weight: 700;
}
.ro {
  fill: var(--mute);
}
.rc {
  font-size: 17px;
  font-weight: 700;
  pointer-events: none;
}
.rhead {
  margin-bottom: 4px;
  line-height: 1.45;
  color: var(--mute);
}
.rhead b {
  font-size: 13.5px;
  color: var(--ink);
}
.rinfo {
  min-height: 34px;
  text-align: center;
  font-size: 12px;
  line-height: 1.4;
}
.rkey {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 0;
  color: var(--mute);
  font-size: 11px;
  margin-top: 4px;
}
.rkey i {
  width: 15px;
  height: 9px;
}
.rkey span {
  margin: 0 7px;
}
@media (max-width:999px) {
  #side {
    display: none;
  }
  #dev {
    width: min(520px, 100vw);
  }
  #wrap {
    padding: 8px 0;
  }
  html,
  body {
    height: auto;
  }
  #wrap {
    flex: none;
  }
  #dev {
    overflow: visible;
  }
  #dev #tl {
    flex: none;
    height: 55vh;
    min-height: 220px;
  }
}
#tb {
  position: fixed;
  inset: 0;
  background: #1b1f2a66;
  display: none;
  align-items: center;
  justify-content: center;
  z-index: 60;
}
#tb.on {
  display: flex;
}
.ansf {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin: 8px 0 4px;
}
.ansf > input {
  width: 150px;
}
.ansk {
  flex-basis: 100%;
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  font-size: 13px;
}
.ansk label {
  display: flex;
  gap: 4px;
  align-items: center;
}
#bchk {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--rule);
}
#bchk .hint {
  font-size: 12px;
}
button.tb {
  padding: 5px 12px;
  font-size: 13px;
  min-height: 30px;
  white-space: nowrap;
  vertical-align: middle;
}
td:has(> button.tb) {
  white-space: nowrap;
}
td > button.tb + button.tb {
  margin-left: 6px;
}
#tbc {
  background: var(--card);
  border-radius: 18px;
  padding: 16px 18px;
  width: min(980px, 96vw);
  max-height: 94vh;
  overflow: auto;
  box-shadow: 0 20px 60px #0004;
}
#slots {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 8px;
  margin: 10px 0 14px;
}
#slots button {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px 4px;
  border-radius: 14px;
  border: 2px solid var(--rule);
  background: var(--soft);
  font-size: 12px;
  font-weight: 700;
  min-height: 92px;
  justify-content: center;
}
#slots button.on {
  border-color: #c9a400;
  background: var(--hl);
}
#slots button img {
  width: 56px;
  height: 56px;
  object-fit: contain;
  image-rendering: pixelated;
}
#slots button small {
  font-weight: 500;
  color: #6b7280;
  font-size: 10.5px;
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ed {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}
.ed .lab {
  margin: 8px 0 3px;
}
.ed input,
.ed select {
  width: 100%;
  box-sizing: border-box;
}
.sps {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 6px;
}
.sps label {
  display: flex;
  flex-direction: column;
  font-size: 11px;
  color: #6b7280;
  font-weight: 700;
}
.sps input {
  text-align: center;
}
.chipb {
  font-size: 11.5px;
  padding: 3px 9px;
  margin: 3px 4px 0 0;
  border-radius: 999px;
}
.mvs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.tag {
  display: inline-block;
  font-size: 10.5px;
  font-weight: 800;
  color: #fff;
  border-radius: 999px;
  padding: 1px 7px;
  margin-right: 4px;
}
#tbmsg {
  font-size: 12.5px;
}
#tbmsg.err {
  color: #b42318;
}
#tbmsg.ok {
  color: #067647;
}
#tm {
  position: fixed;
  inset: 0;
  background: #1b1f2a66;
  display: none;
  align-items: center;
  justify-content: center;
  z-index: 50;
}
#tm.on {
  display: flex;
}
#tmc {
  background: var(--card);
  border-radius: 22px;
  padding: 18px 20px;
  width: min(860px, 94vw);
  max-height: 90vh;
  overflow: auto;
  box-shadow: 0 20px 60px #0004;
}
#lt {
  position: fixed;
  inset: 0;
  background: #1b1f2a66;
  display: none;
  align-items: center;
  justify-content: center;
  z-index: 50;
}
#lt.on {
  display: flex;
}
#ltc {
  background: var(--card);
  border-radius: 22px;
  padding: 18px 20px;
  width: min(900px, 94vw);
  max-height: 90vh;
  overflow: auto;
  box-shadow: 0 20px 60px #0004;
}
.ltf {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 10px 14px;
  align-items: end;
  font-size: 13px;
}
.ltf label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  color: var(--mute);
}
.ltf label.ck {
  flex-direction: row;
  align-items: center;
  color: var(--ink);
}
#lt_bar {
  height: 6px;
  border-radius: 3px;
  background: var(--rule);
  margin: 14px 0 10px;
  overflow: hidden;
}
#lt_bar div {
  height: 100%;
  width: 0;
  background: var(--accent);
  transition: width .4s;
}
#lt_out table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}
#lt_out td,
#lt_out th {
  padding: 4px 6px;
  border-bottom: 1px solid var(--rule);
  text-align: left;
}
#lt_out th {
  color: var(--mute);
  font-weight: 600;
}
.ltbig {
  display: flex;
  gap: 26px;
  flex-wrap: wrap;
  margin: 4px 0 12px;
}
.ltbig b {
  display: block;
  font-size: 24px;
  color: var(--ink);
}
.ltbig span {
  font-size: 12px;
  color: var(--mute);
}
.ltcols {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 16px;
}
.ltw {
  color: #1a7f37;
  font-weight: 700;
}
.ltl {
  color: #b42318;
  font-weight: 700;
}
.tcols {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
}
@media (max-width:700px) {
  .tcols {
    grid-template-columns: 1fr;
  }
}
.lab {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--mute);
  text-transform: uppercase;
  letter-spacing: .04em;
  margin-bottom: 6px;
}
#tm input,
#tm textarea {
  width: 100%;
  font:
    12.5px/1.45 ui-monospace,
    SFMono-Regular,
    Menlo,
    monospace;
  border: 1px solid var(--line2);
  border-radius: 12px;
  padding: 8px 10px;
  margin-bottom: 8px;
}
#tm input {
  font-family: inherit;
  font-size: 13px;
}
#ttext {
  height: 300px;
}
#texp {
  height: 180px;
}
.trow {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 0;
  border-bottom: 1px solid var(--rule);
}
.trow b {
  flex: 1;
  font-size: 13px;
}
.trow button {
  font-size: 12px;
  padding: 3px 9px;
}
.err {
  color: #b42318;
}
.ok {
  color: #2e7d32;
}
#foot {
  color: var(--mute);
  font-size: 10.5px;
  text-align: center;
  padding: 0 16px 10px;
  max-width: 520px;
}
input,
textarea {
  background: var(--card);
  color: var(--ink);
  border: 1px solid var(--line2);
}
[data-theme=mono] #field {
  background:
    linear-gradient(
      180deg,
      #d9d9d9 0%,
      #efefef 46%,
      #cfcfcf 46.5%,
      #b5b5b5 100%);
}
[data-theme=mono] .pad {
  background:
    radial-gradient(
      ellipse at 50% 35%,
      #f2f2f2 0%,
      #d0d0d0 60%,
      #aaa 100%);
  box-shadow: 0 3px 0 #909090;
}
[data-theme=night] #field {
  background:
    linear-gradient(
      180deg,
      #1d2a52 0%,
      #40507e 46%,
      #3d6b45 46.5%,
      #2a4d31 100%);
}
[data-theme=night] .pad {
  background:
    radial-gradient(
      ellipse at 50% 35%,
      #6f9c6a 0%,
      #4c7a49 60%,
      #355a33 100%);
  box-shadow: 0 3px 0 #22401f;
}
[data-theme=redwhite] #field {
  background:
    linear-gradient(
      180deg,
      #f6c9bf 0%,
      #fbe9e5 46%,
      #e9e2dc 46.5%,
      #d8cfc7 100%);
}
[data-theme=redwhite] .pad {
  background:
    radial-gradient(
      ellipse at 50% 35%,
      #fff 0%,
      #eee4de 60%,
      #d6c9c1 100%);
  box-shadow: 0 3px 0 #c2b2a8;
}
#home {
  flex: 1;
  width: 100%;
  max-width: 1120px;
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
  gap: 36px;
  padding: 34px 24px;
  box-sizing: border-box;
}
span.ctl {
  display: contents;
}
body.home #wrap,
body.home .ctl {
  display: none;
}
body:not(.home) #home {
  display: none;
}
#home h1 {
  font-size: 40px;
  line-height: 1.05;
  margin: 0 0 12px;
  letter-spacing: -.02em;
}
#home p {
  color: var(--mute);
  font-size: 15px;
  max-width: 46ch;
  margin: 0 0 22px;
}
.hf {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 10px 14px;
  align-items: center;
  max-width: 520px;
}
.hf .k {
  font-size: 13px;
  font-weight: 700;
  color: var(--mute);
}
.hf select {
  width: 100%;
}
.seg {
  display: flex;
  gap: 0;
}
.seg button {
  border-radius: 0;
  flex: 1;
  padding: 8px 10px;
}
.seg button:first-child {
  border-radius: 999px 0 0 999px;
}
.seg button:last-child {
  border-radius: 0 999px 999px 0;
  margin-left: -1px;
}
.seg button.on {
  background: var(--ink);
  color: var(--card);
  border-color: var(--ink);
}
#hgo {
  margin-top: 20px;
  font-size: 15px;
  padding: 10px 26px;
}
.lt {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}
.lt td {
  padding: 5px 6px;
  border-bottom: 1px solid var(--rule);
}
.lt td.r {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.lt img {
  width: 40px;
  height: 30px;
  object-fit: contain;
  image-rendering: pixelated;
  vertical-align: middle;
}
.lt .bar {
  height: 6px;
  border-radius: 3px;
  background: var(--a);
  opacity: .75;
}
#home h2 {
  font-size: 14px;
  margin: 0 0 4px;
}
.src {
  font-size: 12px;
  color: var(--mute);
  margin: 10px 0 0;
}
.thm {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-top: 8px;
}
.thm button {
  display: flex;
  align-items: center;
  gap: 7px;
  border-radius: 999px;
  padding: 4px 11px 4px 5px;
}
.thm button.on {
  box-shadow: 0 0 0 2px var(--ink);
}
.thm i {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: inline-block;
  box-shadow: 0 0 0 1px #0002;
}
@media (max-width:860px) {
  #home {
    grid-template-columns: 1fr;
    padding: 20px 14px;
  }
  #home h1 {
    font-size: 32px;
  }
}
#mid {
  display: none;
}
body.w3 #dev {
  width: clamp(340px, 27vw, 460px);
}
body.w3 #dev #tray {
  flex: 1;
  border-radius: 0;
  box-shadow: none;
  border-top: 1px solid var(--rule);
}
body.w3 #mid {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 340px;
  max-width: 640px;
  background: var(--card);
  border-radius: 22px;
  box-shadow: 0 10px 40px #1b1f2a14, 0 0 0 1px #1b1f2a14;
  overflow: hidden;
}
body.w3 #mid #tl {
  padding: 14px 18px 18px;
  font-size: 14px;
}
body.w3 #side {
  flex: none;
  width: clamp(320px, 25vw, 430px);
  max-width: none;
  padding: 14px 14px;
}
body.w3 #side h2 {
  font-size: 14px;
}
body.w3 #side table.read {
  font-size: 10.5px;
  border-spacing: 1.5px;
}
body.w3 #side table.read td {
  min-width: 34px;
  height: 22px;
}
body.w3 #side table.read th {
  max-width: 62px;
  font-size: 10px;
}
body.w3 #side .sum,
body.w3 #side .sub {
  font-size: 11.5px;
}
body:not(.w3) #dev #tray {
  flex: none;
  border-radius: 0;
  box-shadow: none;
  border-top: 1px solid var(--rule);
  border-bottom: 1px solid var(--rule);
}
#bgw {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: 0;
  pointer-events: none;
  color: var(--line2);
}
#bgw path {
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
}
#bgw .a {
  opacity: .45;
}
#bgw g {
  opacity: .9;
}
#bar,
#wrap,
#home,
#foot,
.foot {
  position: relative;
  z-index: 1;
}
#parade {
  display: flex;
  gap: 10px;
  align-items: flex-end;
  height: 64px;
  margin: 0 0 6px;
}
#parade img {
  height: 56px;
  image-rendering: auto;
  animation: bob 2.6s ease-in-out infinite;
}
@keyframes bob {
  50% {
    transform: translateY(-4px);
  }
}
@media (prefers-reduced-motion:reduce) {
  #parade img {
    animation: none;
  }
}
@media (pointer:coarse) {
  body {
    -webkit-user-select: none;
    user-select: none;
    -webkit-touch-callout: none;
  }
  input,
  textarea {
    -webkit-user-select: text;
    user-select: text;
  }
  input:not([type=checkbox]),
  select,
  textarea {
    font-size: 16px !important;
  }
}
@media (max-width:700px) {
  #tbc > div:first-child {
    flex-wrap: wrap;
  }
  #tbc > div:first-child h2 {
    flex: 1;
    white-space: nowrap;
  }
  #bname {
    order: 9;
    flex: 1 0 100% !important;
    max-width: none !important;
  }
  #tbc input:not([type=checkbox]),
  #tbc select {
    min-height: 38px;
    padding: 6px 10px;
    border: 1px solid var(--line2);
    border-radius: 10px;
    background: var(--card);
    color: var(--ink);
  }
}
</style></head><body>
<svg id="bgw" aria-hidden="true"></svg>
<div id="bar"><h1><span></span>Pokémon terminal</h1>
<span class="ctl"><select id="mode"><option value="play">Play vs the engine</option><option value="watch">Watch engine vs engine</option></select>
<select id="ours" title="Your six"></select><select id="theirs" title="Their six"></select>
<label title="Each side sees the other's Pokémon as the ladder's most common set, updated as moves and items are revealed"><input type="checkbox" id="guess" checked> Hidden sets</label>
<label title="When the engine's six holds a Mega Stone, it always brings that Pokémon (it Mega Evolves on its first attack)"><input type="checkbox" id="megapref" checked> Engine brings its Mega</label>
<select id="speed" title="Speed"><option value="1.7">Slow</option><option value="1" selected>Normal</option><option value="0.5">Fast</option></select>
<button onclick="openTeams()">Teams</button><button onclick="openBuilder()">Build a team</button><button class="primary" onclick="newBattle()">New battle</button></span><button onclick="goHome()" class="ctl">Home</button><button onclick="resetAll()" class="ctl" title="End the battle, stop everything and start fresh">Reset</button></div>
<div id="tm" onmousedown="this._d=event.target===this" onclick="if(event.target===this&&this._d)closeTeams()"><div id="tmc"><div style="display:flex;align-items:center;gap:8px;margin-bottom:10px"><h2 style="margin:0;font-size:16px;flex:1">Teams</h2><button onclick="closeTeams()">Close</button></div>
<div class="tcols"><div><div class="lab">Import from Showdown</div><input id="tname" placeholder="Team name"><textarea id="ttext" placeholder="Paste a team in Showdown's export format:&#10;&#10;Dragonite @ Dragoninite&#10;Ability: Multiscale&#10;Level: 50&#10;EVs: 2 HP / 32 Atk / 32 Spe&#10;Adamant Nature&#10;- Extreme Speed&#10;..."></textarea>
<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><button class="primary" onclick="doImport()">Import</button><button onclick="$('tfile').click()" title="Load a team saved as a text file">Open file…</button><input type="file" id="tfile" accept=".txt,text/plain" style="display:none" onchange="openFile(this)"><button onclick="openBuilder()">Build a new team</button><span id="tmsg" style="font-size:12.5px"></span></div></div>
<div><div class="lab">Your teams</div><div id="tlist"></div><div class="lab" style="margin-top:12px">Export</div><textarea id="texp" readonly placeholder="Pick Export on a team to get its text."></textarea><button onclick="navigator.clipboard.writeText($('texp').value);this.textContent='Copied'">Copy</button>
<div class="lab" style="margin-top:12px">Saved in</div><div id="tdir" style="font:12px/1.4 ui-monospace,Menlo,monospace;color:var(--mute);word-break:break-all;margin-bottom:6px"></div>
<div style="display:flex;gap:8px;flex-wrap:wrap"><button onclick="chooseDir()" title="Opens a folder picker on the computer running the terminal">Choose folder…</button><button onclick="typeDir()">Type a path</button></div><div id="tdmsg" style="font-size:12.5px;margin-top:6px"></div></div></div></div></div>
<div id="lt" onmousedown="this._d=event.target===this" onclick="if(event.target===this&&this._d)closeLT()"><div id="ltc"><div style="display:flex;align-items:center;gap:8px;margin-bottom:10px"><h2 style="margin:0;font-size:16px;flex:1">Ladder test</h2><button onclick="closeLT()">Close</button></div>
<div style="font-size:13px;color:var(--mute);margin-bottom:12px">The engine plays your team against as many opponents as you like, one game after another, in the background. Each game's seed sets the teams drawn and the dice, so any game can be watched again.</div>
<div class="ltf"><label>Your team<select id="lt_ours" onchange="ltSyn()"></select></label><label>Opponents<select id="lt_theirs"></select></label>
<label title="How often the rarer Pokémon, items and moves show up. The tails matter when preparing for the ladder">Draws<select id="lt_flat" onchange="ltSyn()"><option value="1">As the ladder brings them</option><option value="0.5" selected>Flatter: more of the tail</option><option value="0">Even: everything alike</option></select></label>
<label>Games<input id="lt_n" type="number" min="1" max="1000" value="50"></label>
<label class="ck"><input type="checkbox" id="lt_guess" checked> Hidden sets</label>
<label class="ck" title="Showdown's own simulator plays each turn's choices; the engine's plays the turns after"><input type="checkbox" id="lt_hyb" checked> Showdown plays each turn</label>
<div style="display:flex;gap:8px"><button class="primary" id="lt_go" onclick="ltStart()">Run</button><button id="lt_stop" onclick="ltStop()" disabled>Stop</button></div></div>
<div id="lt_syn" style="font-size:13px;margin:2px 0 10px"></div><div id="lt_ans"></div><div id="lt_bar"><div></div></div><div id="lt_msg" style="font-size:12.5px;color:var(--mute)"></div><div id="lt_out"></div><div id="lt_sug"></div><div id="lt_games"></div>
<div class="lab" style="margin-top:16px">Past runs</div><div id="lt_hist" style="font-size:12.5px"></div></div></div>
<div id="tb" onmousedown="this._d=event.target===this" onclick="if(event.target===this&&this._d)closeBuilder()"><div id="tbc">
<div style="display:flex;align-items:center;gap:8px"><h2 style="margin:0;font-size:16px">Team builder</h2><input id="bname" placeholder="Team name" style="flex:1;max-width:260px">
<span id="tbmsg"></span><span style="flex:1"></span><button onclick="closeBuilder()">Close</button><button class="primary" onclick="saveBuilt()">Save team</button></div>
<div id="slots"></div><div id="edit"></div>
<div id="bchk"><button onclick="bCheck()">Check against the ladder</button><button onclick="bSug('rep')">Replace this one…</button><button onclick="bSug('tune')">Tune this one…</button><button onclick="bAns()">Find an answer to…</button><span class="hint">Scores the six as it stands now, saved or not</span></div>
<div id="bsyn"></div><div id="bsug"></div></div></div>
<datalist id="dl_species"></datalist><datalist id="dl_ans"></datalist><datalist id="dl_moves"></datalist>
<div id="home"><div>
<div id="parade" aria-hidden="true"></div>
<h1>Pokémon terminal</h1>
<p>Single battles in the Champions format on Pokémon Showdown's simulator. Each turn the engine plays the position forward for every pair of choices and tells you what it would pick and how sure it is.</p>
<div class="hf">
<span class="k">Mode</span><div class="seg"><button id="hm_play" onclick="hMode('play')">Play against it</button><button id="hm_watch" onclick="hMode('watch')">Watch it play itself</button></div>
<span class="k">Your team</span><div style="display:flex;gap:6px"><select id="h_ours"></select><button onclick="openBuilder()">Build</button><button onclick="openTeams()">Import</button></div>
<span class="k">Their team</span><select id="h_theirs"></select>
<span class="k">Engine Mega</span><label style="font-size:13px"><input type="checkbox" id="h_mega" checked> When its six has a Mega Stone, the engine always brings that Pokémon</label>
<span class="k">Hidden sets</span><label style="font-size:13px"><input type="checkbox" id="h_guess" checked> Each side sees the other's sets only as the battle reveals them</label><span class="k">Ladder read</span><label style="font-size:13px" title="From 1,097 public Champions replays: what ladder players tend to do in each spot. The engine leans toward beating those habits, never giving up more than a sliver of what its mix guarantees."><input type="checkbox" id="h_hab" onchange="localStorage.setItem('pt_hab',this.checked?'1':'0')"> Lean toward beating what ladder players usually do</label>
<span class="k">Engine advice</span><label style="font-size:13px"><input type="checkbox" id="h_adv" onchange="setAdv(this.checked)"> Show its picks, odds and reads while you play (off: just you against it)</label>
</div>
<div style="display:flex;gap:10px;align-items:center"><button class="primary" id="hgo" onclick="homeStart()">Start battle</button><button onclick="openLT()" title="Run your team against the ladder, as many games as you like">Ladder test</button><button id="hres" onclick="leaveHome()" style="display:none;margin-top:20px">Back to the battle</button><button onclick="resetAll()" title="Restart the server and reload the page">Reset</button></div>
<h2 style="margin-top:30px">Colours</h2><div class="thm" id="thm"></div>
</div><div>
<h2>Most used on the ladder</h2><table class="lt" id="hlad"><tr><td style="color:var(--mute)">Loading…</td></tr></table>
<div class="src" id="hsrc"></div>
</div></div>
<div id="wrap"><div id="dev">
 <div id="fbox"><div id="field"><div class="pad" id="pad2"></div><div class="pad" id="pad1"></div><div class="mon" id="m2"></div><div class="mon" id="m1"></div>
  <div class="hb" id="hb2" style="display:none"></div><div class="hb" id="hb1" style="display:none"></div><div id="chips"></div></div></div>
 <div id="tl"><div class="say"><div class="por eng">E</div><div class="bub"><span class="who">Engine</span>Pick a mode and two teams, then <b>New battle</b>. Each turn I'll say what I'd do and why.</div></div></div>
 <div id="tray"></div>
</div><div id="mid"></div><div id="side"><h2>Engine read</h2><div class="sub">Start a battle. Each turn this shows every pair of choices, played forward, and how often each side should pick each one.</div></div></div>
<div id="foot">Battles run on Pokémon Showdown's simulator; sprites are shown from Pokémon Showdown's servers. Pokémon is © Nintendo, Game Freak and The Pokémon Company. Unaffiliated fan project.</div>
<script>const TYPE = { Normal: "#A8A878", Fire: "#F08030", Water: "#6890F0", Electric: "#D8B000", Grass: "#78C850", Ice: "#58B8C8", Fighting: "#C03028", Poison: "#A040A0", Ground: "#C0A048", Flying: "#9080E0", Psychic: "#F85888", Bug: "#98A820", Rock: "#B8A038", Ghost: "#705898", Dragon: "#7038F8", Dark: "#705848", Steel: "#9898B8", Fairy: "#E080A0" };
const STC = { brn: "#E2622C", par: "#C8A000", slp: "#8A8F98", psn: "#A040A0", tox: "#7A2F8F", frz: "#58B8C8" }, STAT = { atk: "Atk", def: "Def", spa: "SpA", spd: "SpD", spe: "Spe", accuracy: "Acc", evasion: "Eva" };
let S = null, auto = false, pick = [], shown = 0, Q = [], playing = false, skipping = false, gen = 0, pgen = -1, fast = false, D = { p1: null, p2: null }, said = {}, mega = true, lastTurn = -1;
const $ = (id) => document.getElementById(id), sp = () => +$("speed").value, sleep = (ms) => new Promise((r) => setTimeout(r, skipping ? 0 : ms * sp()));
const spr = (id, back) => `https://play.pokemonshowdown.com/sprites/${back ? "ani-back" : "ani"}/${id}.gif`, icon = (id) => `https://play.pokemonshowdown.com/sprites/gen5/${id}.png`;
function fbk(img, id, back) {
  img.onerror = () => {
    img.onerror = () => {
      img.onerror = null;
      img.src = icon(id.split("-")[0]);
    };
    img.src = `https://play.pokemonshowdown.com/sprites/${back ? "gen5-back" : "gen5"}/${id}.png`;
  };
}
async function api(p, b) {
  try {
    const r = await fetch(p, b ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) } : {});
    return await r.json();
  } catch (e) {
    return { error: String(e) };
  }
}
const who = (sd) => S ? sd === "p1" ? S.names[0] : S.names[1] : sd, nm = (sd, n) => `<span class="n${sd === "p1" ? 1 : 2}">${esc(n)}</span>`, esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const pct = (x) => Math.round(x * 100) + "%";
function fillTeams(teams, keep) {
  setTimeout(() => {
    if (document.body.classList.contains("home")) syncHome();
  }, 0);
  for (const sel of ["ours", "theirs"]) {
    const v = $(sel).value;
    $(sel).innerHTML = teams.map((t) => `<option value="${t.id}">${esc(t.label)}${t.imported ? " (imported)" : ""}</option>`).join("") + '<option value="ladder">Random ladder six</option>';
    if (keep && [...$(sel).options].some((o) => o.value === v)) $(sel).value = v;
  }
}
async function init() {
  const s = await api("/api/state");
  fillTeams(s.teams || [{ id: "example", label: "Mega Golisopod sample" }]);
  $("theirs").value = "ladder";
  $("guess").onchange = async () => {
    if (S && !S.winner) {
      const s2 = await api("/api/guess", { on: $("guess").checked });
      S = s2;
      readSay(s2, true);
      tray(s2);
    }
  };
  if (!s.none) {
    S = s;
    $("mode").value = s.mode;
    $("guess").checked = s.guess !== false;
    shown = s.log.length ? s.log[s.log.length - 1].i : 0;
    sync(s);
    finish(s);
  } else goHome();
}
function add(h) {
  const T = $("tl");
  T.insertAdjacentHTML("beforeend", h);
  T.scrollTop = T.scrollHeight;
}
function por(sd, name) {
  const m = S && S[sd] && S[sd].find((x) => x.name === name);
  return m ? `<div class="por"><img src="${icon(m.sprite)}"></div>` : `<div class="por eng">E</div>`;
}
function evLine(e) {
  const sd = e.side;
  switch (e.k) {
    case "turn":
      return `<div class="turn">Turn ${e.n}</div>`;
    case "switch":
      return `<div class="ev">${who(sd)} sent out ${nm(sd, e.name)}.</div>`;
    case "move":
      return `<div class="ev k">${nm(sd, e.name)} used ${e.move}.</div>`;
    case "hp":
      return `<div class="ev"><small>${esc(e.t)}</small></div>`;
    case "form":
      return "";
    case "win":
      return `<div class="say"><div class="por eng">E</div><div class="bub"><span class="who">Result</span><b>${esc(e.t)}</b></div></div>`;
    default:
      return `<div class="ev">${esc(e.t)}</div>`;
  }
}
const fc = (r) => r.fore || r.mix_cols;
function explain(r, s, side2) {
  const mine = side2 === "p1", rows = mine ? r.rows : r.cols, cols = mine ? r.cols : r.rows, pr = mine ? r.mix_rows : r.mix_cols, pc = mine ? r.mix_cols : r.mix_rows;
  const g = mine ? r.cols_guess || [] : r.rows_guess || [], V = (i, j) => 100 / (1 + Math.exp(-1.6 * (mine ? r.table[i][j] : -r.table[j][i])));
  const ev = rows.map((_, i) => cols.reduce((a, _2, j) => a + pc[j] * V(i, j), 0));
  const order = rows.map((_, i) => i).sort((a, b) => ev[b] - ev[a]), bi = pr.indexOf(Math.max(...pr)), pf = mine ? fc(r) : pc, bj = pf.indexOf(Math.max(...pf)), b2 = pf.map((v, j) => j === bj || cols[j] === cols[bj] ? -1 : v).reduce((a, v, j, P) => v > P[a] ? j : a, 0);
  const me = D[side2] ? D[side2].name : who(side2), foe = D[side2 === "p1" ? "p2" : "p1"] ? D[side2 === "p1" ? "p2" : "p1"].name : "the foe";
  const act = (x) => x.startsWith("→ ") ? x === "→ ?" ? "switch to one we haven't seen" : "switch to " + x.slice(2) : "use " + x;
  const mixed = pr.filter((x) => x > 0).length > 1;
  let t = `<b>${me}</b> should ${act(rows[bi])}` + (mixed ? ` (${pct(pr[bi])} of the time; ${rows.map((x, i) => [x, pr[i]]).filter((p) => p[1] > 0 && p[0] !== rows[bi]).map((p) => `${p[0]} ${pct(p[1])}`).join(", ")})` : "") + ". ";
  t += `${foe} will most likely ${act(cols[bj])} (${pct(pf[bj])})` + (g[bj] ? ` <span class="g">— a guess from ladder usage, not seen yet</span>` : "") + (b2 !== bj && pf[b2] >= 0.15 ? `, or ${act(cols[b2])} (${pct(pf[b2])})` : "") + ". ";
  const nb = order.find((i) => i !== bi);
  if (nb !== void 0) {
    const d = ev[bi] - ev[nb];
    if (d >= 1) t += `That's ${Math.round(d)} point${Math.round(d) === 1 ? "" : "s"} of win chance better than the next option, ${rows[nb]}. `;
    else t += `${rows[nb]} is about as good. `;
  }
  const worst = cols.map((_, j) => j).reduce((a, j) => V(bi, j) < V(bi, a) ? j : a, 0);
  if (V(bi, worst) < ev[bi] - 10 && worst !== bj) t += `The risk: if ${foe} ${act(cols[worst]).replace("use ", "uses ").replace("switch to", "switches to")} instead, it drops to a ${Math.round(V(bi, worst))}% win chance.`;
  return t;
}
let RV = localStorage.getItem("pt_view") === "table" ? "table" : "circle", RC = localStorage.getItem("pt_ringc") === "contested" ? "contested" : "settled", RS = localStorage.getItem("pt_rings") === "equal" ? "equal" : "likely";
const RB = {};
function board(r, s) {
  const k = r.turn + "|" + (r.guess ? 1 : 0) + "|" + (s.mode || "");
  RB[k] = { r, s: { names: s.names, mode: s.mode } };
  if (RV === "circle") needFlow(k);
  return `<div class="rb" data-k="${k}">${boardIn(RB[k])}</div>`;
}
function boardIn(o) {
  const c = !!o.r.rings, t = !c || RV === "table", b = (on, f, x) => `<button type="button" class="${on ? "on" : ""}" aria-pressed="${on}" onclick="${f}">${x}</button>`;
  return `${c ? `<div class="rbt"><span>${b(!t, "setRB('circle')", "Circle")}${b(t, "setRB('table')", "Table")}</span>${t ? "" : `<div><em>Strong color</em><span>${b(RC === "settled", "setRC('settled')", "Settled")}${b(RC !== "settled", "setRC('contested')", "Contested")}</span></div><div title="Likely: wider pieces are the choices each side is expected to make"><em>Size</em><span>${b(RS === "likely", "setRS('likely')", "Likely")}${b(RS !== "likely", "setRS('equal')", "Equal")}</span></div>`}</div>` : ""}${t ? mathTable(o.r, o.s) : ringSvg(o.r, o.s) + pathList(o)}`;
}
function reRB() {
  document.querySelectorAll(".rb").forEach((e) => {
    if (RB[e.dataset.k]) e.innerHTML = boardIn(RB[e.dataset.k]);
  });
}
function setRB(v) {
  RV = v;
  localStorage.setItem("pt_view", v);
  if (v === "circle" && S && S.read) {
    const k = S.read.turn + "|" + (S.read.guess ? 1 : 0) + "|" + (S.mode || "");
    if (RB[k]) needFlow(k);
  }
  reRB();
}
function setRS(v) {
  RS = v;
  localStorage.setItem("pt_rings", v);
  reRB();
}
function setRC(v) {
  RC = v;
  localStorage.setItem("pt_ringc", v);
  reRB();
}
const OFF = [0, 0.087, 0.156];
function ringCol(p, lv = 0) {
  p = 50 + (p - 50) * (1 - 2 * OFF[lv]);
  const dk = document.documentElement.dataset.theme === "night" || document.body.dataset.theme === "night", g = dk ? [58, 64, 82] : [240, 240, 240], e = p >= 50 ? dk ? [86, 150, 240] : [47, 111, 208] : dk ? [232, 100, 90] : [210, 69, 59], d = Math.abs(p - 50) / 50, k = RC === "settled" ? d : 1 - d;
  const c = g.map((x, i) => Math.round(x + (e[i] - x) * k));
  return { bg: `rgb(${c.join(",")})`, ink: c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114 > 150 ? "#1b1f2a" : "#fff" };
}
function ringSvg(r, s) {
  const q = r.rings, cx = 200, cy = 158, R = [[40, 82], [86, 128]], n = r.rows.length, m0 = r.cols.length, g = n > 1 ? 0.05 : 0.02, T = 2 * Math.PI, you = s.mode === "play", bi = r.mix_rows.indexOf(Math.max(...r.mix_rows)), N = (x) => esc(x);
  const pt = (d, a) => (cx + d * Math.cos(a)).toFixed(1) + " " + (cy + d * Math.sin(a)).toFixed(1), arc = (a, b, u, v) => {
    const l = v - u > Math.PI ? 1 : 0;
    return `M${pt(a, u)}L${pt(b, u)}A${b} ${b} 0 ${l} 1 ${pt(b, v)}L${pt(a, v)}A${a} ${a} 0 ${l} 0 ${pt(a, u)}Z`;
  };
  const share = (p, k, fl) => {
    const t = p.reduce((a, b) => a + b, 0);
    return RS === "equal" || !t ? p.map(() => 1 / k) : p.map((v) => fl / k + (1 - fl) * v / t);
  }, aw = share(r.mix_rows, n, 0.5).map((v) => v * T), cw = share(fc(r), m0, 0.4), cum = (a) => {
    let t = 0;
    return a.map((v) => {
      const q2 = t;
      t += v;
      return q2;
    });
  }, ac = cum(aw), ccm = cum(cw), rot = -Math.PI / 2 - ac[bi] - aw[bi] / 2;
  let h = "", W = 166;
  r.rows.forEach((x, i) => {
    const w = aw[i], a0 = rot + ac[i] + g / 2, sp2 = w - g;
    r.cols.forEach((y, j) => R.forEach((z, k) => {
      const p = q.cells[k][i][j], t = `${k ? "Two turns out" : "One turn out"}: ${x} into ${y}${(r.cols_guess || [])[j] ? " (a guess)" : ""}. ${you ? "You win" : s.names[0] + " wins"} ${p}%, give or take ${Math.round(100 * OFF[k + 1])}. ${you ? "They pick" : s.names[1] + " picks"} it ${pct(fc(r)[j])} of the time.`;
      h += `<path d="${arc(z[0], z[1], a0 + ccm[j] * sp2, a0 + (ccm[j] + cw[j]) * sp2)}" fill="${ringCol(p, k + 1).bg}" data-t="${N(t)}"/>`;
    }));
    if (i === bi) h += `<path d="${arc(R[0][0] - 1.5, R[1][1] + 2, a0 - 0.012, a0 + w - g + 0.012)}" class="rbest"/>`;
    const m = a0 + (w - g) / 2, c = Math.cos(m), sn = Math.sin(m), an = Math.abs(c) < 0.3 ? "middle" : c > 0 ? "start" : "end", L = x.startsWith("→ ") ? ["⇄ " + x.slice(2)] : (an !== "middle" || w < 0.9) && x.length > 11 && x.includes(" ") ? [x.slice(0, x.indexOf(" ")), x.slice(x.indexOf(" ") + 1)] : [x];
    L.push(pct(r.mix_rows[i]));
    W = Math.max(W, (an === "middle" ? 0 : 137 * Math.abs(c)) + Math.max(...L.map((v) => v.length + (v[0] === "⇄" ? 1 : 0))) * (an === "middle" ? 3.5 : 7.1) + 4);
    const lh = 14, y0 = cy + 137 * sn - (an === "middle" ? sn < 0 ? (L.length - 1) * lh : -6 : (L.length - 1) * lh / 2);
    L.forEach((v, k) => {
      h += `<text x="${(cx + 137 * c).toFixed(1)}" y="${(y0 + k * lh).toFixed(1)}" text-anchor="${an}" dominant-baseline="middle" class="${k === L.length - 1 ? "ro" : i === bi ? "rl on" : "rl"}">${N(v)}</text>`;
    });
  });
  const c0 = ringCol(q.at[0]);
  h += `<circle cx="${cx}" cy="${cy}" r="36" fill="${c0.bg}" data-t="Right now: ${N(you ? "you win" : s.names[0] + " wins")} ${q.at[0]}%."/><text x="${cx}" y="${cy}" text-anchor="middle" dominant-baseline="central" class="rc" fill="${c0.ink}">${q.at[0]}%</text>`;
  return `<div class="rhead"><b>${you ? "Your win chance" : N(s.names[0]) + " win chance"}: ${q.all}%</b><br>Now ${q.at[0]}% · one turn out ${q.at[1]}% ± ${Math.round(100 * OFF[1])} · two turns out ${q.at[2]}% ± ${Math.round(100 * OFF[2])}</div><svg viewBox="${(cx - W).toFixed(0)} -4 ${(2 * W).toFixed(0)} 340" class="rsvg" role="img" aria-label="Win chances: center is now, first ring one turn out, second ring two turns out">${h}</svg><div class="rinfo" aria-live="polite">Hover or tap a square</div><div class="rkey"><span>${you ? "They win" : N(s.names[1]) + " wins"}</span>${[0, 12, 25, 38, 50, 62, 75, 88, 100].map((p) => `<i style="background:${ringCol(p).bg}"></i>`).join("")}<span>${you ? "You win" : N(s.names[0]) + " wins"}</span></div>`;
}
for (const ev of ["mouseover", "click"]) document.addEventListener(ev, (e) => {
  const p = e.target.closest && e.target.closest(".rb [data-t]");
  if (p) p.closest(".rb").querySelector(".rinfo").textContent = p.dataset.t;
});
const FQ = {};
function needFlow(k) {
  const o = RB[k];
  if (!o || o.r.flow !== void 0 || FQ[k]) return;
  FQ[k] = 1;
  setTimeout(async () => {
    const f = await api("/api/flow");
    FQ[k] = 0;
    if (f && f.turn === o.r.turn && !!f.guess === !!o.r.guess) {
      o.r.flow = f.flow || null;
      reRB();
    }
  }, 30);
}
function pathList(o) {
  const f = o.r.flow;
  if (!f || !f.lines) return f === void 0 ? '<div class="rinfo">Working out the paths…</div>' : "";
  const st = (q) => `<b>${esc(q[0])}</b> into ${esc(q[1])}`;
  return `<div class="plist"><div class="lab">Paths the engine likes</div><small>From each opening, both sides take their most likely choice every turn.</small><ol>${f.lines.map((l) => `<li>${l.steps.map(st).join('<span class="par"> then </span>')}<small>Opens this way ${l.share}% of the time · ends with you at ${l.end}%</small></li>`).join("")}</ol></div>`;
}
function mathTable(r, s) {
  const bi = r.mix_rows.indexOf(Math.max(...r.mix_rows)), bj = fc(r).indexOf(Math.max(...fc(r)));
  const col = (v) => {
    const t = Math.max(-1, Math.min(1, v)), a = [242, 242, 242], e = t >= 0 ? [59, 111, 182] : [192, 80, 77], k = Math.abs(t);
    return `rgb(${a.map((x, i) => Math.round(x + (e[i] - x) * k)).join(",")})`;
  };
  const isw = (x) => x.startsWith("→ "), lab = (x) => isw(x) ? `<span class="swl">⇄ ${x.slice(2)}</span>` : x;
  let h = `<div class="math"><table class="read"><tr><th class="r">${s.names[0]} ↓ ${s.names[1]} →</th>${r.cols.map((c, j) => `<th>${(r.cols_guess || [])[j] ? "<i>" + c + "?</i>" : lab(c)}<span class="mix">${pct(fc(r)[j])}</span></th>`).join("")}</tr>`;
  r.table.forEach((row, i) => {
    h += `<tr><th class="r">${lab(r.rows[i])} <span class="mix" style="display:inline">${pct(r.mix_rows[i])}</span></th>${row.map((v, j) => `<td class="${i === bi && j === bj ? "pick" : ""} ${isw(r.rows[i]) || isw(r.cols[j]) ? "swc" : ""}" style="background-color:${col(v)};color:${Math.abs(v) > 0.55 ? "#fff" : "#1b1f2a"}">${Math.abs(v) >= 9.99 ? v > 0 ? "win" : "loss" : (v >= 0 ? "+" : "") + v.toFixed(2)}</td>`).join("")}</tr>`;
  });
  return h + `</table><div style="font-size:10.5px;color:#6b7280;margin-top:4px">Striped cells and ⇄ labels are switches. Each cell: the position after that pair of choices, ${r.depth > 1 ? `scored over the ${r.depth} turns ahead` : "played 1 turn ahead"}, minus switching and dead-turn costs. Above zero favours ${s.names[0]}. Italic = guessed, not seen.</div></div>`;
}
let ADV = localStorage.getItem("pt_adv") !== "0";
const adv = (s) => ADV || s.mode !== "play";
function setAdv(on) {
  ADV = on;
  localStorage.setItem("pt_adv", on ? "1" : "0");
  document.body.classList.toggle("noadv", !on);
  if (S && S.mode) tray(S);
}
const KIND = { attack: "attack", switch: "switch out", status: "use a status or healing move", setup: "set up", protect: "Protect" };
function ladderSay(r, side2) {
  const L = r && r.ladder;
  if (!L) return "";
  const o = L[side2 === "p1" ? "p2" : "p1"], me = L[side2];
  const top = Object.entries(o.kinds).sort((a, b) => b[1] - a[1]).filter(([k, v]) => v >= 0.05).map(([k, v]) => `${KIND[k] || k} ${Math.round(v * 100)}%`).join(", ");
  const g = `${me.gain >= 0 ? "+" : ""}${me.gain.toFixed(2)} against those habits`, lean = me.lean >= 1 ? ` So it plays <b>${esc(me.br)}</b> (${g}).` : me.lean > 0 ? ` So it shifts ${Math.round(me.lean * 100)}% of its mix to <b>${esc(me.br)}</b> (${g}).` : ` Its mix stays as is: leaning would give up too much if they don't play like the ladder.`;
  return `<div style="font-size:12px;color:var(--mute);margin-top:4px" title="From ${o.n} ladder decisions in this kind of spot">Ladder players here usually: ${top}.${lean}</div>`;
}
function readSay(s, force) {
  const r = s.read;
  if (!r || s.winner || !adv(s)) return;
  const key = r.turn + "|" + (s.guess ? 1 : 0);
  if (said[key] && !force) return;
  said[key] = 1;
  let h = `<div class="say"><div class="por eng">E</div><div class="bub"><span class="who">${s.mode === "play" ? "Engine · your read" : "Engine A"} · position ${r.position >= 0 ? "+" : ""}${r.position.toFixed(2)}${r.inter != null ? ` · <span title="How much of this turn's table is a mind game: how far each move's value depends on what the other side picks (0%: one side's choice settles it; 100%: pure guessing game)">mind game ${Math.round(r.inter * 100)}%</span>` : ""}${r.ensemble ? ` · <span title="${esc(r.ensemble.map((e) => Math.round(e.w * 100) + "%: " + (e.item ? e.item + " · " : "") + e.moves.join(", ")).join(" | "))}">${r.ensemble.length} possible sets</span>` : ""}</span>${explain(r, s, "p1")}${ladderSay(r, "p1")}`;
  if (s.mode === "watch") h += `<br><span class="who" style="margin-top:6px">Engine B</span>${explain(s.read2 || r, s, "p2")}${ladderSay(s.read2 || r, "p2")}`;
  h += `<details><summary>Show the board</summary>${board(r, s)}</details></div></div>`;
  add(h);
}
function pickSay(s) {
  for (const p of s.picks || []) {
    const k = "pk" + p.turn + p.side;
    if (said[k] || p.turn < 1 || p.turn >= s.turn && !s.winner) continue;
    said[k] = 1;
    if (s.mode === "play" && p.side === "p2") add(`<div class="ev"><small>The engine had picked <b>${esc(p.act)}</b> from its own read (${pct(p.p)}${p.mix.length > 1 ? "; " + p.mix.filter((m) => m[0] !== p.act).map((m) => `${esc(m[0])} ${pct(m[1])}`).join(", ") : ""}).</small></div>`);
  }
}
function el(sd) {
  return $(sd === "p1" ? "m1" : "m2");
}
function pop(sd, text, bg, fg) {
  const f = $("field"), p = document.createElement("div");
  p.className = "pop";
  p.textContent = text;
  p.style.background = bg || "#fff";
  p.style.color = fg || "#1b1f2a";
  const b = sd === "p1" ? { x: 120, y: 96 } : { x: 335, y: 26 };
  p.style.left = b.x + "px";
  p.style.top = b.y + "px";
  f.appendChild(p);
  p.animate([{ opacity: 0, transform: "translate(-50%,8px)" }, { opacity: 1, transform: "translate(-50%,0)", offset: 0.2 }, { opacity: 1, transform: "translate(-50%,-12px)", offset: 0.8 }, { opacity: 0, transform: "translate(-50%,-20px)" }], { duration: skipping ? 1 : 1050 * sp(), fill: "forwards" });
  setTimeout(() => p.remove(), skipping ? 5 : 1100 * sp());
}
function drawMon(sd) {
  const d = D[sd], box = el(sd);
  if (!d) {
    box.innerHTML = "";
    $(sd === "p1" ? "hb1" : "hb2").style.display = "none";
    return;
  }
  box.innerHTML = `<img src="${spr(d.sprite, sd === "p1")}">`;
  fbk(box.firstChild, d.sprite, sd === "p1");
  drawBox(sd);
}
function drawBox(sd) {
  const d = D[sd], hb = $(sd === "p1" ? "hb1" : "hb2");
  if (!d) {
    hb.style.display = "none";
    return;
  }
  hb.style.display = "";
  const hp = Math.max(0, d.hp), c = hp > 0.5 ? "#4cc35a" : hp > 0.2 ? "#f0b400" : "#e0453b";
  const tags = (d.status ? `<span class="tag st" style="background:${STC[d.status] || "#888"}">${d.status.toUpperCase()}</span>` : "") + Object.entries(d.boosts || {}).filter(([k, v]) => v).map(([k, v]) => `<span class="tag ${v > 0 ? "up" : "dn"}">${STAT[k] || k}${v > 0 ? "+" : ""}${v}</span>`).join("");
  const team = (S && S[sd] || []).filter((m) => m.brought), n = Math.max(3, team.length);
  const balls = Array.from({ length: n }, (_, i) => {
    const m = team[i];
    return `<span class="${m && (m.name === d.name ? d.hp : m.hp) <= 0 ? "out" : ""}" style="${m ? "" : "background:#fff"}"></span>`;
  }).join("");
  hb.innerHTML = `<div class="nm">${d.name}${d.as ? ` <small style="font-weight:400;opacity:.65">as ${d.as}</small>` : ""}<i></i>${tags}</div><div class="bar"><b>HP</b><div class="tr"><i style="width:${hp * 100}%;background:${c}"></i></div></div><div class="meta"><span class="balls">${balls}</span><span>${Math.round(hp * 100)}%</span></div>`;
}
async function anim(e) {
  const sd = e.side, box = sd ? el(sd) : null;
  switch (e.k) {
    case "turn":
      await sleep(250);
      break;
    case "switch":
      $("field").querySelectorAll(".six").forEach((x) => x.remove());
      D[sd] = { name: e.name, sprite: e.sprite, hp: e.hp, status: e.status, boosts: {} };
      drawMon(sd);
      if (!skipping) box.firstChild.animate([{ opacity: 0, transform: sd === "p1" ? "scale(.5)" : "scale(.4)" }, { opacity: 1, transform: "scale(1)" }], { duration: 300 * sp(), easing: "ease-out" });
      await sleep(650);
      break;
    case "move": {
      const img = box && box.firstChild;
      if (img && !skipping) {
        const dx = sd === "p1" ? 30 : -30, dy = sd === "p1" ? -18 : 14, b = "scale(1)";
        img.animate([{ transform: b }, { transform: `translate(${dx}px,${dy}px) ${b}` }, { transform: b }], { duration: 340 * sp(), easing: "ease-in-out" });
      }
      pop(sd, e.move, TYPE[e.type] || "#888", "#fff");
      await sleep(750);
      break;
    }
    case "hp":
      if (D[sd]) {
        D[sd].hp = e.hp;
        drawBox(sd);
      }
      {
        const img = box && box.firstChild;
        if (e.d < 0) {
          if (img && !skipping) img.animate([{ translate: "0" }, { translate: "-6px" }, { translate: "6px" }, { translate: "-3px" }, { translate: "0" }], { duration: 280 * sp() });
          pop(sd, `−${Math.round(-e.d * 100)}%`, "#fff", "#c0392b");
        } else pop(sd, `+${Math.round(e.d * 100)}%`, "#fff", "#2e8b57");
      }
      await sleep(600);
      break;
    case "eff": {
      const hot = e.label === "Super effective" || e.label === "Critical hit";
      pop(sd, e.label, hot ? "#1b1f2a" : "#fff", hot ? "#F8D030" : "#1b1f2a");
      await sleep(500);
      break;
    }
    case "faint": {
      if (D[sd]) D[sd].hp = 0;
      const im = box && box.firstChild;
      if (im && !skipping) await im.animate([{ opacity: 1, translate: "0 0" }, { opacity: 0, translate: "0 40px" }], { duration: 420 * sp(), fill: "forwards" }).finished.catch(() => {
      });
      D[sd] = null;
      drawMon(sd);
      await sleep(350);
      break;
    }
    case "boost":
      if (D[sd]) {
        D[sd].boosts[e.stat] = (D[sd].boosts[e.stat] || 0) + e.n;
        drawBox(sd);
      }
      pop(sd, `${STAT[e.stat] || e.stat} ${e.n > 0 ? "↑" : "↓"}${Math.abs(e.n) > 1 ? e.n > 0 ? "↑" : "↓" : ""}`, e.n > 0 ? "#dbe8fb" : "#f9dedb", e.n > 0 ? "#1d4f9c" : "#9b2d24");
      await sleep(550);
      break;
    case "status":
      if (D[sd]) {
        D[sd].status = e.status;
        drawBox(sd);
      }
      if (e.status) pop(sd, e.status.toUpperCase(), STC[e.status], "#fff");
      await sleep(600);
      break;
    case "form":
      if (D[sd]) {
        D[sd].sprite = e.sprite;
        drawMon(sd);
      }
      break;
    case "mega":
      if (box && box.firstChild && !skipping) box.firstChild.animate([{ filter: "brightness(1)" }, { filter: "brightness(3)" }, { filter: "brightness(1)" }], { duration: 500 * sp() });
      pop(sd, "Mega Evolution", "#7038F8", "#fff");
      await sleep(750);
      break;
    case "win":
      await sleep(500);
      break;
    default:
      if (e.t) await sleep(450);
  }
}
function sync(s) {
  for (const sd of ["p1", "p2"]) {
    const a = s[sd].find((m) => m.active);
    D[sd] = a && a.hp > 0 ? { name: a.name, as: a.as, sprite: a.sprite, hp: a.hp, status: a.status, boosts: { ...a.boosts } } : null;
    drawMon(sd);
  }
}
function chips(s) {
  const c = [];
  if (s.weather) c.push(s.weather);
  if (s.terrain) c.push(s.terrain + " Terrain");
  for (const [sd, o] of Object.entries(s.sides || {})) for (const k of Object.keys(o)) c.push(`${k} · ${who(sd)}`);
  $("chips").innerHTML = c.map((x) => `<span>${x}</span>`).join("");
}
function previewField(s) {
  const f = $("field");
  f.querySelectorAll(".six").forEach((x) => x.remove());
  if (s.turn || D.p1 || D.p2) return;
  for (const sd of ["p2", "p1"]) {
    const d = document.createElement("div");
    d.className = "six";
    d.style[sd === "p2" ? "right" : "left"] = "10px";
    d.style.top = sd === "p2" ? "44px" : "150px";
    d.id = "six" + sd;
    d.innerHTML = s[sd].map((m) => `<img title="${m.name}" src="${icon(m.sprite)}">`).join("");
    f.appendChild(d);
  }
  markSix();
}
function markSix() {
  const r = $("sixp1");
  if (!r) return;
  [...r.children].forEach((im, i) => {
    im.className = pick.includes(i + 1) ? "on" : pick.length === 3 ? "dim" : "";
  });
}
async function take(s, g) {
  if (g !== void 0 && g !== gen) return;
  if (!s || s.error && !s.p1) {
    add(`<div class="ev" style="color:#b42318">Something went wrong: ${esc(s && s.error || "no answer")}. The battle state was reloaded.</div>`);
    const st = await api("/api/state");
    if (st.p1) {
      S = st;
      playing = false;
      finish(st);
    }
    return;
  }
  S = s;
  const fresh = s.log.filter((e) => e.i > shown);
  if (fresh.length) shown = fresh[fresh.length - 1].i;
  Q.push(...fresh);
  if (!playing || pgen !== gen) await play();
}
async function play() {
  const g = gen;
  pgen = g;
  playing = true;
  tray(S, true);
  $("side").style.opacity = 0.45;
  while (Q.length) {
    if (g !== gen) return;
    const e = Q.shift();
    try {
      if (e.k === "turn") pickSay(S);
      const h = evLine(e);
      if (h) add(h);
      await anim(e);
    } catch (err) {
      console.error(err);
    }
  }
  if (g !== gen) return;
  playing = false;
  if (!fast) skipping = false;
  finish(S);
}
function finish(s) {
  if (s.winner) {
    fast = false;
    skipping = false;
  }
  sync(s);
  chips(s);
  previewField(s);
  pickSay(s);
  readSay(s);
  tray(s);
  side(s);
  $("tl").scrollTop = $("tl").scrollHeight;
  if (auto && !s.winner) setTimeout(() => {
    if (auto && !playing) step();
  }, fast ? 0 : 450 * sp());
  else if (s.winner) auto = false;
}
async function newBattle() {
  gen++;
  const g = gen;
  auto = false;
  fast = false;
  skipping = false;
  playing = false;
  pick = [];
  shown = 0;
  Q = [];
  said = {};
  D = { p1: null, p2: null };
  $("tl").innerHTML = "";
  ["m1", "m2"].forEach((x) => $(x).innerHTML = "");
  ["hb1", "hb2"].forEach((x) => $(x).style.display = "none");
  $("chips").innerHTML = "";
  $("field").querySelectorAll(".six").forEach((x) => x.remove());
  $("tray").innerHTML = '<div class="hint">Starting the battle on Showdown…</div>';
  const ask = { mode: $("mode").value, ours: $("ours").value, theirs: $("theirs").value, guess: $("guess").checked, habits: $("h_hab").checked, mega: $("megapref").checked, seed: NS, flat: NF };
  NS = null;
  NF = 1;
  let s = await api("/api/new", ask);
  if (g !== gen) return;
  if (!s.p1) {
    await new Promise((r) => setTimeout(r, 1500));
    if (g !== gen) return;
    s = await api("/api/new", ask);
    if (g !== gen) return;
  }
  if (!s.p1) {
    await take(s);
    if (g === gen && !$("tray").querySelector("button")) $("tray").innerHTML = '<div class="hint">The battle didn’t start.</div><div class="big"><button class="primary" onclick="newBattle()">Try again</button></div>';
    return;
  }
  S = s;
  if (s.p1 && !s.turn) {
    previewField(s);
    add(`<div class="say"><div class="por eng">E</div><div class="bub"><span class="who">Team preview</span>${s.mode === "play" ? "Pick three below; the first one leads." : "Both engines are picking three."} Their six: ${s.p2.map((m) => m.name).join(", ")}.${s.guess ? ' <span class="g">Hidden sets are on: each side only knows what the ladder usually runs until the battle shows it.</span>' : ""}</div></div>`);
  }
  await take(s, g);
}
async function step() {
  if (playing) return;
  const g = gen;
  await take(await api("/api/step", {}), g);
}
function skipBattle() {
  fast = true;
  skipping = true;
  auto = true;
  if (!playing) step();
}
function toggleAuto() {
  auto = !auto;
  tray(S);
  if (auto && !playing) step();
}
async function choose(c) {
  const g = gen;
  tray(S, true);
  $("tray").insertAdjacentHTML("beforeend", '<div class="hint">The engine is choosing…</div>');
  await take(await api("/api/choose", { choice: c }), g);
}
let lastW = "";
function wside(s, sd, L, P, g) {
  const act = (sd === "p1" ? s.p1 : s.p2).find((m) => m.active), bench = (sd === "p1" ? s.p1 : s.p2).filter((m) => !m.active && (m.brought || L && L.includes("→ " + m.name)));
  const odds = (n) => {
    const i = L ? L.indexOf(n) : -1;
    return i < 0 ? null : P[i];
  }, mx = P && P.length ? Math.max(...P) : -1, ty = S.mtype || {};
  const mv = L ? L.map((n, i) => [n, P[i], g && g[i]]).filter((q) => !q[0].startsWith("→")) : [];
  return `<div class="wv"><div class="wlab"><span class="n${sd === "p1" ? 1 : 2}">${esc(sd === "p1" ? s.names[0] : s.names[1])}</span>${act ? " · " + esc(act.name) : ""}</div>
 ${mv.length ? `<div class="mvs">${mv.map(([n, p, gs]) => `<div class="mv ${p === mx && p > 0 ? "best" : ""}" style="background:linear-gradient(135deg,${TYPE[ty[n]] || "#888"},${TYPE[ty[n]] || "#888"}cc)">${esc(n)}${gs ? "<small>a guess</small>" : `<small>${ty[n] || ""}</small>`}<span class="odds">${pct(p)}</span></div>`).join("")}</div>` : '<div class="hint">Choosing who comes in.</div>'}
 <div class="sws">${bench.map((m) => {
    const hp = m.hp || 0, c = hp > 0.5 ? "#4cc35a" : hp > 0.2 ? "#f0b400" : "#e0453b", p = odds("→ " + m.name);
    return `<div class="sw ${p === mx && p > 0 ? "best" : ""}" style="${hp <= 0 ? "opacity:.35" : ""}"><span class="ring" style="background:conic-gradient(${c} ${hp * 360}deg,var(--rule) 0)"><span><img src="${icon(m.sprite || "")}"></span></span>${esc(m.name)}<em>${hp <= 0 ? "fainted" : Math.round(hp * 100) + "%"}${p ? " · " + pct(p) : ""}</em></div>`;
  }).join("")}</div></div>`;
}
function wpanel(s) {
  const r = s.read;
  if (!r) return "";
  const r2 = s.read2;
  return wside(s, "p1", r.rows, r.mix_rows, r.rows_guess) + wside(s, "p2", r2 ? r2.cols : r.cols, r2 ? r2.mix_cols : r.mix_cols, r2 ? null : r.cols_guess);
}
function tray(s, busy) {
  const A = $("tray");
  if (!s) {
    return;
  }
  if (busy) {
    A.innerHTML = s.mode === "watch" ? `${lastW}<div class="big"><button onclick="skipping=true">Skip turn</button><button onclick="skipBattle()">Skip battle</button></div>` : `<div class="big"><button onclick="skipping=true">Skip animation</button></div>`;
    return;
  }
  if (s.winner) {
    A.innerHTML = `<div class="hint" style="font-size:15px;color:var(--ink);font-weight:700">${s.winner === "tie" ? "A tie." : esc(s.winner) + " won."}</div><div class="big"><button class="primary" onclick="newBattle()">Play again</button></div>`;
    return;
  }
  if (s.mode === "watch") {
    lastW = wpanel(s);
    A.innerHTML = `${lastW || '<div class="hint">The engine is playing both sides.</div>'}<div class="big"><button class="primary" onclick="step()" ${auto ? "disabled" : ""}>Next turn</button><button onclick="toggleAuto()">${auto ? "Pause" : "Auto"}</button><button onclick="skipBattle()">Skip battle</button></div>`;
    return;
  }
  const o = s.options;
  if (!o) {
    A.innerHTML = '<div class="hint">Waiting for the engine…</div>';
    return;
  }
  if (o.kind === "preview") {
    if (!adv(s)) o.rec = [];
    const rec = o.rec || [];
    A.innerHTML = `<div class="hint">Pick three in order. The first one leads.${rec.length ? ` · <b style="color:var(--ink)">Engine pick: ${rec.map((i) => o.six[i - 1]).join(", ")}</b> <button class="tb" onclick="pick=[${rec.join(",")}];tray(S);markSix()">Use it</button>` : ""}</div><div class="preview">${o.six.map((n, i) => {
      const k = pick.indexOf(i + 1);
      const rk = (o.rec || []).indexOf(i + 1);
      return `<button class="${k >= 0 ? "on" : pick.length === 3 ? "dim" : ""} ${rk >= 0 ? "rec" : ""}" onclick="tp(${i + 1})">${k >= 0 ? `<span class="ord">${k + 1}</span>` : ""}${rk >= 0 ? `<span class="rk">${rk === 0 ? "lead" : "pick"}</span>` : ""}<img src="${icon(o.sprites[i])}">${n}${k === 0 ? " · leads" : ""}</button>`;
    }).join("")}</div><div class="big" style="margin-top:10px"><button class="primary" style="width:200px" ${pick.length === 3 ? "" : "disabled"} onclick="choose('team '+pick.join(''))">Bring these three</button></div>`;
    return;
  }
  const r = o.force || !adv(s) ? null : s.read, odds = (n) => {
    if (!r) return null;
    const i = r.rows.indexOf(n);
    return i < 0 ? null : r.mix_rows[i];
  };
  const fr = o.force && adv(s) ? o.switches.find((x) => x.rec) : null, best = fr ? "→ " + fr.name : r ? r.rows[r.mix_rows.indexOf(Math.max(...r.mix_rows))] : null;
  let h = `<div class="hint">${s.error ? `<span style="color:#b42318">Showdown refused that: ${esc(s.error)}</span> · ` : ""}${o.force ? `<b style="color:var(--ink)">Who comes in?</b>${fr ? ` Engine pick: <b style="color:var(--ink)">${fr.name}</b>${fr.v !== null ? `, the best matchup into ${esc(o.foe || "their Pokémon")}` : ""}.` : ""}` : "What will " + (D.p1 ? D.p1.name : "you") + " do?"}${o.mega ? ` <button class="megab ${mega ? "on" : ""}" onclick="mega=!mega;tray(S)">✦ Mega</button>` : ""}</div>`;
  if (o.moves.length) h += `<div class="mvs">${o.moves.map((m) => {
    const p = odds(m.name);
    return `<button class="mv ${best === m.name ? "best" : ""}" style="background:linear-gradient(135deg,${TYPE[m.type] || "#888"},${TYPE[m.type] || "#888"}cc)" ${m.disabled ? "disabled" : ""} onclick="choose('move ${m.i}'+(${o.mega}&&mega?' mega':''))">${m.name}<small>${m.type} · ${m.pp}/${m.maxpp}</small>${p !== null ? `<span class="odds">${pct(p)}</span>` : ""}</button>`;
  }).join("")}</div>`;
  if (o.switches.length) h += `<div class="sws">${o.switches.map((x) => {
    const m = s.p1.find((y) => y.name === x.name) || {}, hp = m.hp || 0, c = hp > 0.5 ? "#4cc35a" : hp > 0.2 ? "#f0b400" : "#e0453b", p = odds("→ " + x.name);
    return `<button class="sw ${best === "→ " + x.name ? "best" : ""}" onclick="choose('switch ${x.i}')"><span class="ring" style="background:conic-gradient(${c} ${hp * 360}deg,#e4e6ea 0)"><span><img src="${icon(m.sprite || "")}"></span></span>${x.name}<em>${Math.round(hp * 100)}%${p !== null ? " · " + pct(p) : ""}${o.force && adv(s) && x.v !== null && x.v !== void 0 ? " · " + (x.v >= 0 ? "+" : "") + x.v.toFixed(2) : ""}</em></button>`;
  }).join("")}</div>`;
  if (o.trap) h += `<div class="hint" style="margin-top:10px">${esc(o.trap)}</div>`;
  A.innerHTML = h;
}
function tp(i) {
  if (pick.includes(i)) pick = pick.filter((x) => x !== i);
  else if (pick.length < 3) pick.push(i);
  tray(S);
  markSix();
}
function side(s) {
  const P = $("side");
  P.style.opacity = 1;
  P.style.display = adv(s) ? "" : "none";
  const r = s.read;
  if (!r) {
    P.innerHTML = `<h2>Engine read${s.turn ? " · turn " + s.turn : ""}</h2><div class="sub">${s.winner ? esc(s.winner) + " won." : s.turn ? "No read this turn: a side is choosing who comes in." : "The read starts once both Pokémon are on the field."}</div>`;
    return;
  }
  const mix = (L, p, g) => L.map((x, i) => [x, p[i], g && g[i]]).filter((q) => q[1] > 0).sort((a, b) => b[1] - a[1]).map((q) => `<b>${q[0]}</b>${q[2] ? '<i style="color:var(--mute)"> (guess)</i>' : ""} ${pct(q[1])}`).join(" · ");
  P.innerHTML = `<h2>Engine read · turn ${r.turn}</h2><div class="sub">Looks ${r.depth} turn${r.depth > 1 ? "s" : ""} ahead · position <b>${r.position >= 0 ? "+" : ""}${r.position.toFixed(2)}</b> (above zero favours ${s.names[0]}; ±10 is decided)${s.guess ? " · hidden sets on" : " · full information"}</div>
 <div class="sum">${s.mode === "play" ? "Best for you" : "Engine A"}: ${mix(r.rows, r.mix_rows, r.rows_guess)}<br>${s.mode === "play" ? "The engine, as far as you can tell" : "Engine B" + (s.read2 ? " (its own view)" : "")}: ${s.read2 ? mix(s.read2.cols, s.read2.mix_cols) : mix(r.cols, fc(r).map((v) => r.fore && v < 0.05 ? 0 : v), r.cols_guess)}</div>${s.read2 ? `<div class="sub">The table is Engine A's view: B's unseen moves are guesses.</div>` : ""}${board(r, s)}`;
}
function openTeams() {
  $("tm").classList.add("on");
  listTeams();
}
function closeTeams() {
  $("tm").classList.remove("on");
}
let NS = null, NF = 1, LTt = null, LTlast = null, LTall = false;
function openLT() {
  LTsk = "";
  for (const [a, b] of [["lt_ours", "h_ours"], ["lt_theirs", "h_theirs"]]) {
    $(a).innerHTML = $(b).innerHTML;
    $(a).value = $(b).value;
  }
  $("lt").classList.add("on");
  ltPoll();
  ltHist();
  ltSyn();
}
function closeLT() {
  $("lt").classList.remove("on");
  clearTimeout(LTt);
}
async function ltStart(extra) {
  const r = await api("/api/ladder/start", Object.assign({ ours: $("lt_ours").value, theirs: $("lt_theirs").value, n: +$("lt_n").value || 50, guess: $("lt_guess").checked, hybrid: $("lt_hyb").checked, flat: +$("lt_flat").value }, extra || {}));
  $("lt_msg").textContent = r.error || "";
  if (!r.error) $("lt_sug").innerHTML = "";
  ltPoll();
}
async function ltSuggest(out) {
  $("lt_sug").innerHTML = `<div class="hint" style="margin-top:12px">Scoring the ladder's Pokémon against what you face…</div>`;
  $("lt_sug").scrollIntoView({ behavior: "smooth", block: "start" });
  const o = LTlast && LTlast.opts || {};
  const r = await api("/api/ladder/suggest", { ours: o.ours || $("lt_ours").value, out, flat: o.flat ?? 1 });
  if (r.error) {
    $("lt_sug").innerHTML = `<div class="hint">${esc(r.error)}</div>`;
    return;
  }
  const f = (x) => (x >= 0 ? "+" : "") + x.toFixed(2);
  setTimeout(() => $("lt_sug").scrollIntoView({ behavior: "smooth", block: "start" }), 30);
  $("lt_sug").innerHTML = `<div class="lab" style="margin-top:14px">Replacing ${esc(out)} (team coverage now ${f(r.current)})</div><div style="font-size:12px;color:var(--mute);margin-bottom:6px">Each one's usual ladder set, ranked by the team's coverage with it in ${esc(out)}'s place: your two best one-on-one answers to each ladder Pokémon, weighted by how often it's brought (flattened as this run was) and toward the ones you've been losing to. A first screen: Test plays it out on the same games as this run.</div><table><tr><th>Pokémon</th><th>Set</th><th>Team coverage</th><th>Handles what ${esc(out)} doesn't</th><th></th></tr>${r.rows.map((x) => `<tr><td>${esc(x.name)}</td><td style="font-size:11.5px">${esc(x.item)}${x.item ? " · " : ""}${esc(x.moves.join(", "))}</td><td>${f(x.score)} <span style="color:${x.delta > 0 ? "#1a7f37" : "#b42318"}">(${f(x.delta)})</span></td><td>${esc(x.beats.join(", "))}</td><td><button class="tb" onclick='ltSwap(${JSON.stringify(out)},${JSON.stringify(x.name)})'>Test</button></td></tr>`).join("")}</table>`;
}
let LTsk = "";
async function ltSyn() {
  const ours = $("lt_ours").value, flat = +$("lt_flat").value, k = ours + "|" + flat;
  if (k === LTsk) return;
  LTsk = k;
  $("lt_syn").innerHTML = '<span class="hint">Scoring the six against the ladder…</span>';
  const r = await api("/api/ladder/synergy", { ours, flat });
  if (LTsk !== k) return;
  if (!r || r.error) {
    $("lt_syn").innerHTML = r && r.error ? `<span class="hint">${esc(r.error)}</span>` : "";
    return;
  }
  const f = (x) => (x >= 0 ? "+" : "") + x.toFixed(2), L = (a, t) => a.length ? `<div><span style="color:var(--mute)">${t}:</span> ${esc(a.join(", "))}</div>` : "", pc = (x) => x == null ? "" : ` <span style="color:var(--mute)">(above ${Math.round(x * 100)}% of ladder teams)</span>`;
  const only = Object.entries(r.only).map(([k2, v]) => `${k2} (${v.join(", ")})`);
  $("lt_syn").innerHTML = `<div title="Coverage: for each of the ladder's top ${r.n} Pokémon, the mean of your two best one-on-one answers, weighted by how often it's brought. Synergy: coverage minus the same average over all six members, as if each stood alone, so how much the six cover for each other. Both are ranked against ${r.census || 0} teams drawn the way the ladder builds them."><b>Team coverage ${f(r.coverage)}</b>${pc(r.cov_pct)} · <b>synergy ${f(r.synergy)}</b>${pc(r.syn_pct)}</div>${L(r.holes, "Nobody beats one on one")}${L(r.thin, "Only one answer to")}${L(r.stacked, "Beats four or more of your six")}${only.length ? `<div><span style="color:var(--mute)">The only answer:</span> ${esc(only.join(" · "))}</div>` : ""}${gapsHTML(r.gaps)}`;
  ansForm("lt_ans", Object.keys(r.gaps.seats), "lt");
  CUR6 = { ours, six: Object.keys(r.gaps.seats) };
  if (LTlast && LTlast.mine) ltShow(LTlast);
}
var CUR6 = { ours: "", six: [] };
function gapsHTML(g) {
  if (!g) return "";
  const f = (x) => (x >= 0 ? "+" : "") + x.toFixed(2), out = [];
  g.stacks.forEach((s) => out.push(`<b>${esc(s.type)}</b> hits ${s.weak.length} of your six for super effective damage (${esc(s.weak.join(", "))}), and ${s.resist ? "only one resists it" : "none resist it"}`));
  if (g.missing.length) out.push(`Nobody on the six plays <b>${esc(g.missing.join(", "))}</b>`);
  if (g.crowded.length) out.push(`Four or more play <b>${esc(g.crowded.join(", "))}</b>`);
  g.weak_kinds.forEach((k) => out.push(`Against <b>${esc(k.kind)}</b> your coverage drops to ${f(k.coverage)} (${esc(k.names.join(", "))}${k.n > 5 ? "…" : ""})`));
  const st = Object.entries(g.seats).map(([n, s]) => `${n}: ${s.join(", ") || "—"}`).join(" · ");
  return `<div style="margin-top:6px"><span style="color:var(--mute)">Gaps:</span>${out.length ? out.map((x) => `<div>${x}</div>`).join("") : " none flagged"}</div><div style="font-size:12px;color:var(--mute);margin-top:4px" title="Seats from the Pokémon project: hold (recovery), break (power), finish (priority), deny (status, hazards, phazing), enable (screens, speed control, Wish), read (pivots, Sash), carry (setup)">Seats · ${esc(st)}</div>`;
}
async function ltTune(who2) {
  $("lt_sug").innerHTML = '<div class="hint" style="margin-top:12px">Trying every move, item and set change against the ladder…</div>';
  $("lt_sug").scrollIntoView({ behavior: "smooth", block: "start" });
  const o = LTlast && LTlast.opts || {};
  const r = await api("/api/ladder/tune", { ours: o.ours || $("lt_ours").value, who: who2, flat: o.flat ?? 1 });
  if (r.error) {
    $("lt_sug").innerHTML = `<div class="hint">${esc(r.error)}</div>`;
    return;
  }
  const f = (x) => (x >= 0 ? "+" : "") + x.toFixed(2);
  LTtune = r;
  const tb = (title, rows, key) => rows.length ? `<div class="lab" style="margin-top:12px">${title}</div><table><tr><th>Change</th><th>Team coverage</th><th>Now beats</th><th>Stops beating</th><th></th></tr>${rows.map((x, i) => `<tr><td>${esc(x.change)}</td><td>${f(x.score)} <span style="color:${x.delta > 0 ? "#1a7f37" : "#b42318"}">(${f(x.delta)})</span></td><td>${esc(x.gain.join(", "))}</td><td>${esc(x.lose.join(", "))}</td><td><button class="tb" onclick="ltTest('${key}',${i})">Test</button></td></tr>`).join("")}</table>` : "";
  $("lt_sug").innerHTML = `<div class="lab" style="margin-top:14px">Tuning ${esc(r.who)} (team coverage now ${f(r.current)})</div><div style="font-size:12px;color:var(--mute);margin-bottom:4px">Now: ${esc(r.now.item)}${r.now.item ? " · " : ""}${esc(r.now.moves.join(", "))}. Each single change, ranked by the team's coverage with it (the measure Replace uses). Moves come from what the ladder runs on it plus its strongest legal attack of each type. A first screen: Test plays it out on the same games as this run.</div>${tb("One move", r.moves, "moves")}${tb("Item", r.items, "items")}${tb("A whole ladder set", r.sets, "sets")}`;
  setTimeout(() => $("lt_sug").scrollIntoView({ behavior: "smooth", block: "start" }), 30);
}
let LTtune = null;
function ltTest(key, i) {
  const x = LTtune[key][i], o = LTlast && LTlast.opts || {};
  $("lt_ours").value = o.ours || $("lt_ours").value;
  ltStart({ ours: o.ours, theirs: o.theirs, n: o.n, guess: o.guess, hybrid: o.hybrid, seed: o.seed, flat: o.flat ?? 1, swap: { out: LTtune.who, in: LTtune.who, set: x.set, label: `${LTtune.who}: ${x.change}` }, base: o.id });
}
function ltSwap(out, inn) {
  const o = LTlast && LTlast.opts || {};
  $("lt_ours").value = o.ours || $("lt_ours").value;
  ltStart({ ours: o.ours, theirs: o.theirs, n: o.n, guess: o.guess, hybrid: o.hybrid, seed: o.seed, flat: o.flat ?? 1, swap: { out, in: inn }, base: o.id });
}
async function ltHist() {
  const h = await api("/api/ladder/history");
  if (!Array.isArray(h)) return;
  const P = (x) => x == null ? "–" : Math.round(x * 100) + "%";
  $("lt_hist").innerHTML = h.length ? `<table><tr><th>When</th><th>Team</th><th>Opponents</th><th>Games</th><th>Won</th><th></th></tr>${h.map((r) => `<tr><td>${esc(r.when)}</td><td>${esc(teamLabel(r.opts.ours))}${r.opts.swap ? ` <b>${esc(r.opts.swap.out)} → ${esc(r.opts.swap.in)}</b>` : ""}</td><td>${esc(teamLabel(r.opts.theirs))}</td><td>${r.sum.played}</td><td>${P(r.sum.rate)} <span style="color:var(--mute)">${r.sum.lo != null ? P(r.sum.lo) + "–" + P(r.sum.hi) : ""}</span></td><td style="white-space:nowrap"><button class="tb" onclick="ltOpen('${esc(r.id)}')">Open</button> <button class="tb" title="Play the team chosen above on these same games, and compare" onclick="ltCompare('${esc(r.id)}')">Compare</button></td></tr>`).join("")}</table>` : '<div class="hint">None yet. Each run is saved here when it finishes.</div>';
}
async function ltCompare(id) {
  const r = await api("/api/ladder/run?id=" + encodeURIComponent(id));
  if (!r || r.error) return;
  const o = r.opts;
  ltStart({ ours: $("lt_ours").value, theirs: o.theirs, n: o.n, guess: o.guess, hybrid: o.hybrid, seed: o.seed, flat: o.flat ?? 1, base: o.id });
}
function teamLabel(v) {
  const o = [...$("h_ours").options].find((x) => x.value === v);
  return o ? o.textContent : v;
}
async function ltOpen(id) {
  const r = await api("/api/ladder/run?id=" + encodeURIComponent(id));
  if (!r || r.error) return;
  ltShow(Object.assign({ run: false, opts: r.opts, six: r.six, pair: null, done: r.games.length, games: r.games.map((g) => ({ seed: g[0], res: g[1], turns: g[2], brought: g[3], foe_brought: g[4] })) }, r.sum));
  $("lt_sug").innerHTML = "";
}
async function ltStop() {
  await api("/api/ladder/stop", {});
  $("lt_msg").textContent = "Stopping after this game…";
}
async function ltPoll() {
  clearTimeout(LTt);
  const r = await api("/api/ladder");
  if (!r || r.error) return;
  const was = LTlast && LTlast.run;
  ltShow(r);
  if (was && !r.run) ltHist();
  if (r.run && $("lt").classList.contains("on")) LTt = setTimeout(ltPoll, 1500);
}
function ltWatch(seed) {
  const o = LTlast.opts;
  $("mode").value = "watch";
  $("ours").value = o.ours;
  $("theirs").value = o.theirs;
  $("guess").checked = o.guess;
  NS = seed;
  NF = o.flat ?? 1;
  closeLT();
  leaveHome();
  newBattle();
}
function ltShow(r) {
  LTlast = r;
  const o = r.opts || {};
  $("lt_go").disabled = r.run;
  $("lt_stop").disabled = !r.run;
  $("lt_bar").firstChild.style.width = o.n ? Math.round(100 * r.done / o.n) + "%" : "0";
  if (!r.done) {
    $("lt_out").innerHTML = r.run ? '<div class="hint">Playing the first game…</div>' : "";
    return;
  }
  if (!r.run && $("lt_msg").textContent.startsWith("Stopping")) $("lt_msg").textContent = "";
  const P = (x) => x == null ? "–" : Math.round(x * 100) + "%";
  let h = `<div class="ltbig"><div><b>${P(r.rate)}</b><span>won${r.lo != null ? ` · 95% range ${P(r.lo)} to ${P(r.hi)}` : ""}</span></div><div><b>${r.wins}–${r.losses}${r.ties ? "–" + r.ties : ""}</b><span>of ${r.played} played${r.errors ? ` · ${r.errors} stopped by an error` : ""}</span></div><div><b>${r.turns ?? "–"}</b><span>turns a game</span></div><div><b>${r.sec}s</b><span>a game · ${r.done}/${o.n}${r.run ? " running" : ""}</span></div></div>`;
  if (o.swap || r.pair) h += `<div style="font-size:13px;margin:-4px 0 10px">${o.swap ? `Your team with <b>${esc(o.swap.label || o.swap.out + " → " + o.swap.in)}</b>` : `<b>${esc(teamLabel(o.ours))}</b>, compared`}${r.pair ? `: ${r.pair.diff >= 0 ? "+" : ""}${Math.round(r.pair.diff * 100)} points against the same ${r.pair.n} games before the swap (${P(r.pair.base_rate)} then), 95% range ±${Math.round(r.pair.half * 100)}${Math.abs(r.pair.diff) > r.pair.half ? "" : " — not distinguishable yet"}` : ""}.</div>`;
  const six = r.six || [], cur = CUR6.ours === ((r.opts || {}).ours || $("lt_ours").value) ? CUR6.six : [];
  const all = [...new Set([...r.mine.map((m) => m[0]), ...six.map((x) => x.split(" @ ")[0]), ...cur])];
  h += `<div class="ltcols"><div><div class="lab">Your Pokémon</div><table><tr><th>Pokémon</th><th>Brought</th><th>Led</th><th>Won when brought</th><th></th></tr>${all.map((n) => {
    const m = r.mine.find((x) => x[0] === n) || [n, 0, 0, 0];
    return `<tr><td>${esc(n)}</td><td>${P(m[1] / r.played)}</td><td>${P(m[2] / r.played)}</td><td>${m[1] ? P(m[3]) : "–"}</td><td>${r.run ? "" : cur.length && !cur.includes(n) ? '<span style="font-size:12px;color:var(--mute)">not on the team now</span>' : `<button class="tb" onclick='ltSuggest(${JSON.stringify(n)})'>Replace…</button><button class="tb" onclick='ltTune(${JSON.stringify(n)})' title="Its moves, item or whole set changed, ranked by team coverage">Tune…</button>`}</td></tr>`;
  }).join("")}</table></div>`;
  h += `<div><div class="lab">Hardest opponents (faced 3+ times)</div><table><tr><th>Pokémon</th><th>Faced</th><th>You won</th></tr>${r.hard.length ? r.hard.map((m) => `<tr><td>${esc(m[0])}</td><td>${m[1]}</td><td>${P(m[2])}</td></tr>`).join("") : '<tr><td colspan="3" style="color:var(--mute)">Not enough games yet.</td></tr>'}</table></div></div>`;
  $("lt_out").innerHTML = h;
  const gs = r.games.slice().reverse(), cut = LTall ? gs.length : 30;
  h = `<div class="lab" style="margin-top:14px">Games${gs.length > 30 ? ` · <a href="#" onclick="LTall=!LTall;ltShow(LTlast);return false">${LTall ? "show the last 30" : "show all " + gs.length}</a>` : ""}</div><table><tr><th>#</th><th>Result</th><th>Turns</th><th>You brought</th><th>They brought</th><th></th></tr>${gs.slice(0, cut).map((g, i) => `<tr><td>${r.games.length - i}</td><td>${g.res === 1 ? '<span class="ltw">Won</span>' : g.res === -1 ? '<span class="ltl">Lost</span>' : g.res === 0 ? "Tie" : `<span title="${esc(g.err || "")}">Error</span>`}</td><td>${g.turns || ""}</td><td>${esc(g.brought.join(", "))}</td><td>${esc(g.foe_brought.join(", "))}</td><td><button class="tb" onclick="ltWatch(${g.seed})">Watch</button></td></tr>`).join("")}</table>`;
  $("lt_games").innerHTML = h;
}
async function listTeams() {
  const s = await api("/api/state");
  const T = s.teams || [];
  if (s.teams_dir) $("tdir").textContent = s.teams_dir;
  $("tlist").innerHTML = T.map((t) => `<div class="trow"><b>${esc(t.label)}</b>${t.imported ? '<span style="font-size:11px;color:var(--mute)">imported</span>' : ""}<button onclick="openBuilder('${t.id}')">Edit</button><button onclick="doExport('${t.id}')">Export</button>${t.imported ? `<button onclick="doRename('${t.id}')">Rename</button><button onclick="doDelete('${t.id}')">Delete</button>` : ""}</div>`).join("");
}
async function chooseDir() {
  $("tdmsg").textContent = "A folder picker is open on the computer running the terminal…";
  const r = await api("/api/teamsdir", { choose: true });
  showDir(r);
}
async function typeDir() {
  const p = prompt("Folder for your teams (it will be created if needed):", $("tdir").textContent);
  if (!p) return;
  showDir(await api("/api/teamsdir", { path: p }));
}
function showDir(r) {
  if (!r) return;
  $("tdir").textContent = r.dir || "";
  $("tdmsg").textContent = r.cancelled ? "" : r.ok ? "Teams will be saved here." : (r.errors || []).join(" ");
  $("tdmsg").style.color = r.ok || r.cancelled ? "var(--mute)" : "#c0392b";
  if (r.teams) {
    fillTeams(r.teams, true);
    listTeams();
  }
}
function openFile(inp) {
  const f = inp.files && inp.files[0];
  if (!f) return;
  const rd = new FileReader();
  rd.onload = () => {
    $("ttext").value = String(rd.result || "");
    if (!$("tname").value) $("tname").value = f.name.replace(/\.txt$/i, "").replace(/[^A-Za-z0-9 _\-]/g, "").slice(0, 40);
    $("tmsg").textContent = "Loaded " + f.name + ". Press Import.";
  };
  rd.readAsText(f);
  inp.value = "";
}
async function doExport(id) {
  const r = await api("/api/export?team=" + encodeURIComponent(id));
  $("texp").value = r.text || "";
}
async function doDelete(id) {
  if (!confirm("Delete this imported team?")) return;
  const r = await api("/api/delete", { team: id });
  fillTeams(r.teams, true);
  listTeams();
}
async function doImport() {
  $("tmsg").className = "";
  $("tmsg").textContent = "Checking with Showdown…";
  const r = await api("/api/import", { name: $("tname").value, text: $("ttext").value });
  if (!r.ok) {
    $("tmsg").className = "err";
    $("tmsg").innerHTML = (r.errors || ["Import failed"]).map(esc).join("<br>");
    return;
  }
  $("tmsg").className = "ok";
  $("tmsg").textContent = "Imported and legal.";
  fillTeams(r.teams, true);
  $("ours").value = r.team;
  $("texp").value = r.text;
  listTeams();
}
async function doRename(id) {
  const to = prompt("New name for " + id.slice(2) + ":", id.slice(2));
  if (!to) return;
  const r = await api("/api/rename", { team: id, to });
  if (!r.ok) {
    alert((r.errors || ["Rename failed"]).join("\n"));
    return;
  }
  const keep = { ours: $("ours").value, theirs: $("theirs").value };
  fillTeams(r.teams, true);
  for (const k in keep) if (keep[k] === id) $(k).value = r.team;
  listTeams();
}
const NAT = ["Adamant", "Bashful", "Bold", "Brave", "Calm", "Careful", "Docile", "Gentle", "Hardy", "Hasty", "Impish", "Jolly", "Lax", "Lonely", "Mild", "Modest", "Naive", "Naughty", "Quiet", "Quirky", "Rash", "Relaxed", "Sassy", "Serious", "Timid"];
const SL = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"];
let B = { sets: [], cur: 0, old: null }, DEX = {}, SPC = null;
const blank = () => ({ species: "", item: "", ability: "", nature: "Hardy", sp: [0, 0, 0, 0, 0, 0], moves: ["", "", "", ""] });
async function dex(n) {
  if (!n) return null;
  if (!DEX[n]) DEX[n] = await api("/api/dex/mon?name=" + encodeURIComponent(n));
  return DEX[n].error ? null : DEX[n];
}
async function openBuilder(id) {
  $("tm").classList.remove("on");
  $("tb").classList.add("on");
  $("tbmsg").textContent = "";
  if (!SPC) {
    SPC = await api("/api/dex/species");
    $("dl_species").innerHTML = SPC.map((x) => `<option value="${x.name}">${x.usage ? Math.round(x.usage * 100) + "% of ladder teams" : "not seen on the ladder"}</option>`).join("");
  }
  if (id) {
    const t = await api("/api/team?team=" + encodeURIComponent(id));
    B = { sets: t.sets.map((x) => ({ ...x, moves: [...x.moves.map((m) => m), "", "", "", ""].slice(0, 4) })), cur: 0, old: t.imported ? t.name : null };
    $("bname").value = t.imported ? t.name : t.name + " copy";
  } else {
    B = { sets: [blank()], cur: 0, old: null };
    $("bname").value = "";
  }
  $("bsyn").innerHTML = "";
  $("bsug").innerHTML = "";
  delete ANS.bans;
  for (const x of B.sets) await dex(x.species);
  drawSlots();
  drawEdit();
}
function closeBuilder() {
  $("tb").classList.remove("on");
}
async function needSpc() {
  if (!SPC) {
    SPC = await api("/api/dex/species");
    $("dl_species").innerHTML = SPC.map((x) => `<option value="${x.name}">${x.usage ? Math.round(x.usage * 100) + "% of ladder teams" : "not seen on the ladder"}</option>`).join("");
  }
}
const TYPES18 = "Normal Fire Water Electric Grass Ice Fighting Poison Ground Flying Psychic Bug Rock Ghost Dragon Dark Steel Fairy".split(" "), ROLE7 = { hold: "walls that heal", break: "heavy hitters", finish: "priority", deny: "status and hazards", enable: "screens and speed", read: "pivots", carry: "setup" };
async function needAns() {
  await needSpc();
  if (!$("dl_ans").children.length) $("dl_ans").innerHTML = Object.entries(ROLE7).map(([r, t]) => `<option value="${r}">role: ${t}</option>`).join("") + TYPES18.map((t) => `<option value="${t} types">type</option>`).join("") + $("dl_species").innerHTML;
}
const ANS = {};
function ansForm(id, six, mode) {
  needAns();
  const keep = ANS[id] && ANS[id].keep || {};
  $(id).innerHTML = `<div class="ansf"><b>Find an answer to</b><input list="dl_ans" placeholder="Metagross, Water, hold…"><input list="dl_ans" placeholder="and…"><input list="dl_ans" placeholder="and…"><button class="tb" onclick="ansGo('${id}','${mode}')">Search</button>
 <div class="ansk"><span style="color:var(--mute)">May swap out:</span>${six.map((n) => `<label><input type="checkbox" value="${esc(n)}" ${keep[n] ? "" : "checked"} onchange="(ANS['${id}']=ANS['${id}']||{keep:{}}).keep[this.value]=!this.checked"> ${esc(n)}</label>`).join("")}</div></div><div class="ansr"></div>`;
  ANS[id] = Object.assign(ANS[id] || {}, { keep, mode });
}
async function ansGo(id, mode) {
  const box = $(id), tg = [...box.querySelectorAll("input[list]")].map((i) => i.value.trim()).filter(Boolean), sl = [...box.querySelectorAll(".ansk input:checked")].map((i) => i.value);
  const R = box.querySelector(".ansr");
  if (!tg.length) {
    R.innerHTML = '<div class="hint">Name a Pokémon, a type or a role to answer. Water hold means both at once.</div>';
    return;
  }
  R.innerHTML = '<div class="hint">Searching the ladder and your own six…</div>';
  const ours = mode === "b" ? bOurs() : (LTlast && LTlast.opts || {}).ours || $("lt_ours").value, flat = mode === "b" ? 1 : +$("lt_flat").value;
  const r = await api("/api/ladder/answer", { ours, targets: tg, slots: sl, flat });
  if (!r || r.error) {
    R.innerHTML = `<div class="hint">${esc(r && r.error || "Nothing found.")}</div>`;
    return;
  }
  ANS[id].r = r;
  const f = (v) => (v >= 0 ? "+" : "") + v.toFixed(2), d = (v) => `<span style="color:${v > 0 ? "#1a7f37" : "#b42318"}">(${f(v)})</span>`;
  const nowL = Object.entries(r.now).map(([n, b]) => `${esc(n)} ${Object.values(b).join(", ")}`).join("; ");
  R.innerHTML = `<div style="font-size:12px;color:var(--mute);margin:6px 0">Sets of ${esc(r.targets.join(" and "))} each one beats one on one (out of their likely sets, Megas included).${Object.entries(r.kinds || {}).map(([k, v]) => ` <b>${esc(k)}</b>, the ladder's most used: ${esc(v.join(", "))}.`).join("")} Your six now: ${nowL}. Ranked by how many it beats, then by team coverage (now ${f(r.current)}) in its best allowed slot.</div>` + (r.rows.length ? `<table class="lt"><tr><th>Answer</th><th>In place of</th><th>Beats</th><th>Team coverage</th><th></th></tr>${r.rows.map((y, i) => `<tr><td style="font-size:12.5px">${y.kind === "tune" ? "" : "<b>" + esc(y.name) + "</b> "}${esc(y.kind === "tune" ? y.change : y.change.split(": ").slice(1).join(": "))}</td><td>${esc(y.out)}</td><td>${Object.entries(y.beats).map(([n, b]) => esc(n) + " " + b).join("<br>")}</td><td>${f(y.score)} ${d(y.delta)}</td><td><button class="tb" onclick="ansUse('${id}',${i})">${mode === "b" ? "Use" : "Test"}</button></td></tr>`).join("")}</table>` : '<div class="hint">Nothing on the ladder beats at least half their sets from a slot you allowed. Try allowing another slot.</div>');
}
async function ansUse(id, i) {
  const y = ANS[id].r.rows[i];
  if (ANS[id].mode === "lt") {
    const o = LTlast && LTlast.opts || {};
    ltStart({ ours: o.ours || $("lt_ours").value, seed: o.seed, base: o.id, swap: { out: y.out, in: y.name, set: y.set, label: y.kind === "tune" ? y.change : `${y.out} → ${y.change}` } });
    return;
  }
  const j = B.sets.findIndex((x2) => x2.species === y.out || (x2.species || "").split("-")[0] === y.out.split("-")[0]);
  if (j < 0) return;
  B.cur = j;
  if (y.kind === "new") {
    await setSpecies(y.set.name.split("-Mega")[0]);
  }
  const x = B.sets[B.cur];
  x.item = y.set.item || "";
  x.moves = [...y.set.moves, "", "", "", ""].slice(0, 4);
  if (y.set.abil) x.ability = y.set.abil;
  if (y.set.spread) useSpread(y.set.spread, true);
  drawSlots();
  drawEdit();
  bCheck();
  bAnsRefresh(`Swapped in ${y.kind === "tune" ? y.out + " (" + y.change + ")" : y.name} for ${y.out}. Search again to see what's left.`);
}
function bAnsRefresh(note) {
  const box = $("bans");
  if (!box) return;
  const tg = [...box.querySelectorAll("input[list]")].map((i) => i.value);
  ansForm("bans", B.sets.filter((x) => x.species).map((x) => x.species), "b");
  box.querySelectorAll("input[list]").forEach((i, k) => i.value = tg[k] || "");
  if (note) box.querySelector(".ansr").innerHTML = `<div class="hint">${esc(note)}</div>`;
}
function bAns() {
  $("bsug").innerHTML = '<div id="bans" style="margin-top:12px"></div>';
  ansForm("bans", B.sets.filter((x) => x.species).map((x) => x.species), "b");
}
function bOurs() {
  return "t:" + builtText();
}
async function bCheck() {
  if (!B.sets.some((x) => x.species)) return;
  $("bsyn").innerHTML = '<span class="hint">Scoring the six against the ladder…</span>';
  const r = await api("/api/ladder/synergy", { ours: bOurs(), flat: 1 });
  if (!r || r.error) {
    $("bsyn").innerHTML = `<span class="hint">${esc(r && r.error || "Could not score this six.")}</span>`;
    return;
  }
  const f = (x) => (x >= 0 ? "+" : "") + x.toFixed(2), L = (a, t) => a.length ? `<div><span style="color:var(--mute)">${t}:</span> ${esc(a.join(", "))}</div>` : "";
  $("bsyn").innerHTML = `<div style="margin-top:10px"><b>Team coverage ${f(r.coverage)}</b>${r.cov_pct == null ? "" : ` <span style="color:var(--mute)">(above ${Math.round(r.cov_pct * 100)}% of ladder teams)</span>`}</div>${L(r.holes, "Nobody beats one on one")}${L(r.thin, "Only one answer to")}${gapsHTML(r.gaps)}`;
}
let BS = null;
async function bSug(kind) {
  const x = B.sets[B.cur];
  if (!x || !x.species) return;
  const who2 = x.species;
  $("bsug").innerHTML = `<div class="hint" style="margin-top:10px">${kind === "rep" ? "Scoring the ladder's Pokémon in its place…" : "Trying every move, item and set change…"}</div>`;
  const r = await api(kind === "rep" ? "/api/ladder/suggest" : "/api/ladder/tune", kind === "rep" ? { ours: bOurs(), out: who2, flat: 1 } : { ours: bOurs(), who: who2, flat: 1 });
  if (!r || r.error) {
    $("bsug").innerHTML = `<div class="hint">${esc(r && r.error || "No suggestions.")}</div>`;
    return;
  }
  BS = r;
  const f = (v) => (v >= 0 ? "+" : "") + v.toFixed(2), d = (v) => `<span style="color:${v > 0 ? "#1a7f37" : "#b42318"}">(${f(v)})</span>`;
  if (kind === "rep") {
    $("bsug").innerHTML = `<div class="lab" style="margin-top:12px">In place of ${esc(who2)} (team coverage now ${f(r.current)})</div><table class="lt"><tr><th>Pokémon</th><th>Usual set</th><th>Team coverage</th><th>Handles what ${esc(who2)} doesn't</th><th></th></tr>${r.rows.map((y) => `<tr><td>${esc(y.name)}</td><td style="font-size:12px">${esc(y.item)}${y.item ? ", " : ""}${esc(y.moves.join(", "))}</td><td>${f(y.score)} ${d(y.delta)}</td><td>${esc(y.beats.join(", "))}</td><td><button class="tb" onclick='bUseRep(${JSON.stringify(y.name)})'>Use</button></td></tr>`).join("")}</table>`;
    return;
  }
  const tb = (title, rows, key) => rows.length ? `<div class="lab" style="margin-top:10px">${title}</div><table class="lt"><tr><th>Change</th><th>Team coverage</th><th>Now beats</th><th>Stops beating</th><th></th></tr>${rows.map((y, i) => `<tr><td>${esc(y.change)}</td><td>${f(y.score)} ${d(y.delta)}</td><td>${esc(y.gain.join(", "))}</td><td>${esc(y.lose.join(", "))}</td><td><button class="tb" onclick="bUseTune('${key}',${i})">Use</button></td></tr>`).join("")}</table>` : "";
  $("bsug").innerHTML = `<div class="lab" style="margin-top:12px">Tuning ${esc(r.who)} (team coverage now ${f(r.current)})</div>${tb("One move", r.moves, "moves")}${tb("Item", r.items, "items")}${tb("A whole ladder set", r.sets, "sets")}`;
}
async function bUseRep(name) {
  await setSpecies(name);
  ladderSet();
  drawSlots();
  drawEdit();
  $("bsug").innerHTML = "";
  bCheck();
}
function bUseTune(key, i) {
  const s = BS[key][i].set, x = B.sets[B.cur];
  x.item = s.item || "";
  x.moves = [...s.moves, "", "", "", ""].slice(0, 4);
  drawSlots();
  drawEdit();
  $("bsug").innerHTML = "";
  bCheck();
}
function mvName(d, id) {
  const m = d && d.moves.find((x) => x.id === id);
  return m ? m.name : id;
}
function drawSlots() {
  $("slots").innerHTML = [0, 1, 2, 3, 4, 5].map((i) => {
    const x = B.sets[i];
    if (!x) return i === B.sets.length ? `<button onclick="addSlot()"><span style="font-size:26px;color:#9ca3af">+</span><small>Add a Pokémon</small></button>` : `<button disabled style="opacity:.35"></button>`;
    const d = DEX[x.species];
    return `<button class="${i === B.cur ? "on" : ""}" onclick="B.cur=${i};drawSlots();drawEdit()">${d && !d.error ? `<img src="${icon(d.sprite)}" onerror="this.style.visibility='hidden'">` : '<span style="font-size:22px">?</span>'}${esc(x.species || "Empty")}<small>${esc(d && !d.error ? (d.items.concat(d.all_items).find((i2) => i2.id === x.item) || {}).name || "" : "")}</small></button>`;
  }).join("");
}
function addSlot() {
  if (B.sets.length < 6) {
    B.sets.push(blank());
    B.cur = B.sets.length - 1;
    drawSlots();
    drawEdit();
  }
}
function drawEdit() {
  const x = B.sets[B.cur];
  if (!x) {
    $("edit").innerHTML = "";
    return;
  }
  const d = DEX[x.species] && !DEX[x.species].error ? DEX[x.species] : null;
  const tot = x.sp.reduce((a, b) => a + (+b || 0), 0);
  $("dl_moves").innerHTML = d ? d.moves.map((m) => `<option value="${m.name}">${m.type} · ${m.cat}${m.bp ? " · " + m.bp : ""}${m.use ? " · on " + Math.round(m.use * 100) + "%" : ""}</option>`).join("") : "";
  $("edit").innerHTML = `<div class="ed"><div>
 <div class="lab">Pokémon</div><input list="dl_species" value="${esc(x.species)}" placeholder="Start typing… (most used first)" onchange="setSpecies(this.value)">
 ${d ? `<div style="margin-top:4px">${d.types.map((t) => `<span class="tag" style="background:${TYPE[t]}">${t}</span>`).join("")}<button class="chipb" onclick="ladderSet()">Fill with the ladder's usual set</button></div>` : ""}
 <div class="lab">Item</div><select onchange="B.sets[B.cur].item=this.value;drawSlots()" ${d ? "" : "disabled"}><option value="">(none)</option>
 ${d ? `<optgroup label="Common on the ladder">${d.items.map((i) => `<option value="${i.id}" ${i.id === x.item ? "selected" : ""}>${esc(i.name)}${i.use ? " · " + Math.round(i.use * 100) + "%" : ""}${i.mega ? " · Mega Stone" : ""}</option>`).join("")}</optgroup>
 <optgroup label="All items">${d.all_items.map((i) => `<option value="${i.id}" ${i.id === x.item && !d.items.some((j) => j.id === x.item) ? "selected" : ""}>${esc(i.name)}</option>`).join("")}</optgroup>` : ""}</select>
 <div class="lab">Ability</div><select onchange="B.sets[B.cur].ability=this.value" ${d ? "" : "disabled"}>${d ? d.abilities.map((a) => `<option ${a.name === x.ability ? "selected" : ""}>${esc(a.name)}</option>`).join("") : ""}</select>
 <div class="lab">Moves</div><div class="mvs">${[0, 1, 2, 3].map((j) => `<input list="dl_moves" value="${esc(mvName(d, x.moves[j]))}" placeholder="Move ${j + 1}" onchange="setMove(${j},this.value)" ${d ? "" : "disabled"}>`).join("")}</div>
 <div style="margin-top:14px;display:flex;gap:8px"><button onclick="moveSlot(-1)" ${B.cur ? "" : "disabled"}>◀ Move left</button><button onclick="moveSlot(1)" ${B.cur < B.sets.length - 1 ? "" : "disabled"}>Move right ▶</button><span style="flex:1"></span><button onclick="removeSlot()" style="color:#b42318">Remove</button></div>
 </div><div>
 <div class="lab">Nature</div><select onchange="B.sets[B.cur].nature=this.value">${NAT.map((n) => `<option ${n === x.nature ? "selected" : ""}>${n}</option>`).join("")}</select>
 <div class="lab">Stat points <span style="font-weight:500;color:${tot > 66 ? "#b42318" : "#6b7280"}">${tot} / 66 used, up to 32 in one stat</span></div>
 <div class="sps">${SL.map((l, j) => `<label>${l}<input type="number" min="0" max="32" value="${x.sp[j]}" onchange="setSp(${j},this.value)"></label>`).join("")}</div>
 ${d && d.spreads.length ? `<div class="lab">Spreads the ladder uses</div>${d.spreads.map((s) => `<button class="chipb" onclick="useSpread('${s.s}')">${s.s.split(":")[0]} ${s.s.split(":")[1].split("/").map((v, j) => +v ? v + " " + SL[j] : "").filter(Boolean).join(" / ")} · ${Math.round(s.use * 100)}%</button>`).join("")}` : ""}
 ${d ? `<div class="lab">Most used moves</div>${d.moves.filter((m) => m.use > 0.02).slice(0, 10).map((m) => `<button class="chipb" onclick="addMove('${m.id}')"><span class="tag" style="background:${TYPE[m.type]}">${m.type}</span>${esc(m.name)} · ${Math.round(m.use * 100)}%</button>`).join("")}` : ""}
 </div></div>`;
}
async function setSpecies(n) {
  const d = await dex(n);
  if (!d) {
    $("tbmsg").className = "err";
    $("tbmsg").textContent = `Couldn't find "${n}".`;
    return;
  }
  $("tbmsg").textContent = "";
  B.sets[B.cur] = { ...blank(), species: d.name, ability: (d.abilities.slice().sort((a, b) => b.use - a.use)[0] || {}).name || "" };
  drawSlots();
  drawEdit();
  bAnsRefresh();
}
function ladderSet() {
  const x = B.sets[B.cur], d = DEX[x.species];
  if (!d) return;
  const used = new Set(B.sets.filter((_, i) => i !== B.cur).map((s) => s.item));
  x.item = (d.items.find((i) => !used.has(i.id)) || {}).id || "";
  x.ability = d.abilities.slice().sort((a, b) => b.use - a.use)[0].name;
  x.moves = d.moves.slice(0, 4).map((m) => m.id);
  const ms = x.moves.map((id) => d.moves.find((m) => m.id === id) || {}), ph = ms.filter((m) => m.cat === "Physical").length, spc = ms.filter((m) => m.cat === "Special").length;
  const fit = d.spreads.find((s) => {
    const v = s.s.split(":")[1].split("/").map(Number);
    return ph >= spc ? v[1] >= v[3] : v[3] >= v[1];
  }) || d.spreads[0];
  if (fit) useSpread(fit.s, true);
  drawSlots();
  drawEdit();
}
function setMove(j, v) {
  const d = DEX[B.sets[B.cur].species];
  const m = d && d.moves.find((x) => x.name.toLowerCase() === v.trim().toLowerCase());
  B.sets[B.cur].moves[j] = m ? m.id : "";
  if (v && !m) {
    $("tbmsg").className = "err";
    $("tbmsg").textContent = `${B.sets[B.cur].species} can't learn "${v}".`;
  } else $("tbmsg").textContent = "";
  drawEdit();
}
function addMove(id) {
  const mv = B.sets[B.cur].moves;
  if (mv.includes(id)) return;
  const j = mv.indexOf("");
  if (j < 0) {
    $("tbmsg").className = "err";
    $("tbmsg").textContent = "Four moves already; clear one first.";
    return;
  }
  mv[j] = id;
  drawEdit();
}
function setSp(j, v) {
  B.sets[B.cur].sp[j] = Math.max(0, Math.min(32, parseInt(v) || 0));
  drawEdit();
}
function useSpread(s, quiet) {
  const [n, v] = s.split(":");
  Object.assign(B.sets[B.cur], { nature: n, sp: v.split("/").map(Number) });
  if (!quiet) drawEdit();
}
function moveSlot(k) {
  const i = B.cur, j = i + k;
  [B.sets[i], B.sets[j]] = [B.sets[j], B.sets[i]];
  B.cur = j;
  drawSlots();
  drawEdit();
}
function removeSlot() {
  B.sets.splice(B.cur, 1);
  if (!B.sets.length) B.sets.push(blank());
  B.cur = Math.min(B.cur, B.sets.length - 1);
  drawSlots();
  drawEdit();
}
function builtText() {
  return B.sets.filter((x) => x.species).map((x) => {
    const d = DEX[x.species];
    const it = d ? (d.items.concat(d.all_items).find((i) => i.id === x.item) || {}).name : "";
    const ev = x.sp.map((v, j) => +v ? v + " " + SL[j] : "").filter(Boolean).join(" / ");
    return [x.species + (it ? " @ " + it : ""), "Ability: " + x.ability, "Level: 50", ev ? "EVs: " + ev : "", x.nature + " Nature", ...x.moves.filter(Boolean).map((m) => "- " + mvName(d, m))].filter(Boolean).join("\n");
  }).join("\n\n");
}
async function saveBuilt() {
  const bad = B.sets.findIndex((x) => x.sp.reduce((a, b) => a + b, 0) > 66);
  if (bad >= 0) {
    B.cur = bad;
    drawSlots();
    drawEdit();
    $("tbmsg").className = "err";
    $("tbmsg").textContent = "More than 66 stat points on this one.";
    return;
  }
  $("tbmsg").className = "";
  $("tbmsg").textContent = "Checking with Showdown…";
  const r = await api("/api/import", { name: $("bname").value, text: builtText(), replace: B.old });
  if (!r.ok) {
    $("tbmsg").className = "err";
    $("tbmsg").innerHTML = (r.errors || ["Save failed"]).map(esc).join("<br>");
    return;
  }
  B.old = r.team.slice(2);
  LTsk = "";
  $("tbmsg").className = "ok";
  $("tbmsg").textContent = "Saved. Legal for the format.";
  fillTeams(r.teams, true);
  $("ours").value = r.team;
}
const THEMES = {
  classic: ["Classic", "#eef1f5", "#fff", "#1b1f2a", "#6b7280", "#e4e6ea", "#f5f6f8", "#cfd3d8", "#F8D030", "#1e2a55", "#fff7d1", "#2f6fd0", "#d2453b", "#1e2a55", "#2c3c78"],
  mono: ["Monochrome", "#ededed", "#fff", "#111", "#6a6a6a", "#dedede", "#f4f4f4", "#c8c8c8", "#111", "#fff", "#ececec", "#111", "#7a7a7a", "#1a1a1a", "#333"],
  redwhite: ["Red and white", "#f6efee", "#fff", "#221a1a", "#74696a", "#eadede", "#faf5f5", "#dccaca", "#e3350d", "#fff", "#fde4dc", "#2b2b2b", "#e3350d", "#9e1c0b", "#c22a12"],
  blueyellow: ["Blue and yellow", "#e7edf9", "#fff", "#172447", "#5d6a86", "#dbe3f3", "#f2f5fc", "#c3cfe8", "#ffcb05", "#172447", "#fff3bf", "#2a5bd7", "#d2453b", "#22408f", "#3157b8"],
  leaf: ["Green and gold", "#ecf3ea", "#fff", "#1c2a1f", "#5f6f62", "#dbe7d8", "#f3f8f2", "#c4d6c0", "#e8b923", "#1c2a1f", "#fbf1cf", "#2f7d4a", "#c0392b", "#1f4d2e", "#2d6a40"],
  night: ["Night", "#0f1218", "#1a1f29", "#e6e9ef", "#98a1b0", "#2a3140", "#222835", "#3a4254", "#F8D030", "#1b1f2a", "#3a3520", "#74a6ff", "#ff7366", "#0d1430", "#1a2a5c"]
};
const TV = ["page", "card", "ink", "mute", "rule", "soft", "line2", "accent", "onaccent", "hl", "a", "b", "pmd", "pmd2"];
function setTheme(k) {
  const t = THEMES[k] || THEMES.classic;
  TV.forEach((v, i) => document.documentElement.style.setProperty("--" + v, t[i + 1]));
  document.documentElement.dataset.theme = k;
  reRB();
  try {
    localStorage.theme = k;
  } catch (e) {
  }
  $("thm").innerHTML = Object.entries(THEMES).map(([id, t2]) => `<button class="${id === k ? "on" : ""}" onclick="setTheme('${id}')"><i style="background:linear-gradient(135deg,${t2[9]} 50%,${id === "night" ? t2[1] : t2[14]} 50%)"></i>${t2[0]}</button>`).join("");
}
function hMode(m) {
  $("mode").value = m;
  $("hm_play").classList.toggle("on", m === "play");
  $("hm_watch").classList.toggle("on", m === "watch");
}
function syncHome() {
  for (const k of ["ours", "theirs"]) {
    $("h_" + k).innerHTML = $(k).innerHTML;
    $("h_" + k).value = $(k).value;
  }
  $("h_guess").checked = $("guess").checked;
  $("h_mega").checked = $("megapref").checked;
  hMode($("mode").value);
}
async function goHome() {
  document.body.classList.add("home");
  syncHome();
  $("hres").style.display = S && !S.winner ? "" : "none";
  const s = await api("/api/state");
  const L = s.ladder || {}, top = L.top || [];
  parade(top);
  $("hlad").innerHTML = top.length ? top.map((x, i) => `<tr><td class="r" style="color:var(--mute);width:22px">${i + 1}</td><td style="width:44px"><img src="${icon(x.sprite)}"></td><td>${esc(x.name)}</td><td style="width:34%"><div class="bar" style="width:${Math.round(x.usage / top[0].usage * 100)}%"></div></td><td class="r" style="width:52px">${(x.usage * 100).toFixed(1)}%</td></tr>`).join("") : "<tr><td>No usage data.</td></tr>";
  $("hsrc").textContent = L.opgg ? `Share of teams that bring each Pokémon on the in-game ranked ladder (Singles, season ${L.opgg.season}, op.gg, updated ${L.opgg.updated}). op.gg gives ranks, so each rank takes the share of the same rank on Showdown's ladder, scaled so the shares add to six a team. Random ladder opponents are drawn to match, with sets from op.gg.` : `Share of teams that bring each Pokémon, from Smogon's October 2026 usage stats (rating 1630+). The random ladder opponent draws from ${(L.teams || 0).toLocaleString()} team previews in ${(L.logs || 0).toLocaleString()} saved replays${L.fetched ? `, ${L.fetched} of them fetched when this server started` : ""}.`;
}
async function resetAll() {
  const L = await api("/api/ladder");
  if (L && L.run && !confirm(`A ladder test is running (${(L.games || []).length} of ${L.opts && L.opts.n} games). Reset stops it. Reset anyway?`)) return;
  if (S && !S.winner && !confirm("End this battle and start fresh?")) return;
  gen++;
  auto = false;
  fast = false;
  Q = [];
  await api("/api/reset", {}).catch(() => {
  });
  document.body.style.opacity = 0.5;
  for (let i = 0; i < 60; i++) {
    await new Promise((r) => setTimeout(r, 500));
    try {
      const r = await fetch("/api/state");
      if (r.ok) break;
    } catch (e) {
    }
  }
  location.reload();
}
function leaveHome() {
  document.body.classList.remove("home");
  scale();
}
async function homeStart() {
  $("ours").value = $("h_ours").value;
  $("theirs").value = $("h_theirs").value;
  $("guess").checked = $("h_guess").checked;
  $("megapref").checked = $("h_mega").checked;
  leaveHome();
  await newBattle();
}
function scale() {
  const w3 = innerWidth >= 1240, tl = $("tl"), stick = tl.scrollHeight - tl.scrollTop - tl.clientHeight < 40;
  document.body.classList.toggle("w3", w3);
  if (w3 && tl.parentNode.id !== "mid") $("mid").appendChild(tl);
  else if (!w3 && (tl.parentNode.id !== "dev" || tl.nextElementSibling)) $("dev").appendChild(tl);
  if (stick) tl.scrollTop = tl.scrollHeight;
  const w = $("dev").clientWidth;
  document.documentElement.style.setProperty("--k", w / 440);
  document.body.classList.toggle("wide", innerWidth >= 1e3);
}
addEventListener("resize", scale);
scale();
const BG = { lines: [], t0: performance.now(), mx: -1e4, my: -1e4, lx: -1e4, ly: -1e4, pulse: 0, px: 0, last: 0, run: false };
function squiggle() {
  const s = $("bgw"), W = innerWidth, H = innerHeight;
  s.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const spec = [[0.1, 16, 1.1, "", 23], [0.84, 30, 1.8, "a", 31], [0.9, 20, 1.2, "", 37], [0.965, 24, 1, "", 41]];
  const grad = (id, v) => `<linearGradient id="${id}" x1="0" x2="1"><stop offset="0" style="stop-color:var(--${v});stop-opacity:.15"/><stop offset=".5" style="stop-color:var(--${v})"/><stop offset="1" style="stop-color:var(--${v});stop-opacity:.2"/></linearGradient>`;
  s.innerHTML = `<defs>${grad("bgg", "line2")}${grad("bga", "accent")}</defs>` + spec.map(([y, a, w, c]) => {
    const g = c ? "bga" : "bgg";
    return `<g class="${c}"><path class="soft" stroke="url(#${g})" stroke-width="${w * 5}" opacity=".14"/><path class="core" stroke="url(#${g})" stroke-width="${w}"/></g>`;
  }).join("");
  BG.lines = [...s.querySelectorAll("g")].map((g, k) => ({ g, ps: g.querySelectorAll("path"), y0: H * spec[k][0], amp: spec[k][1], per: spec[k][4], seed: k * 1.7 + 0.3 }));
  drawBG(performance.now());
}
function bgPath(L, t, W) {
  const pts = [], step2 = 22, tt = t / 1e3;
  for (let x = -30; x <= W + 30; x += step2) {
    let y = L.y0 + L.amp * (0.55 * Math.sin(x / 260 + tt * 2 * Math.PI / L.per + L.seed) + 0.3 * Math.sin(x / 97 - tt * 2 * Math.PI / (L.per * 0.61) + L.seed * 2) + 0.15 * Math.sin(x / 41 + tt * 2 * Math.PI / (L.per * 0.37)));
    const dx = x - BG.lx, dy = y - BG.ly, d2 = dx * dx + dy * dy;
    y += (BG.ly - y) * 0.22 * Math.exp(-d2 / (2 * 170 * 170));
    if (BG.pulse > 0.01) y += BG.pulse * L.amp * 0.9 * Math.exp(-((x - BG.px) ** 2) / (2 * 90 * 90)) * Math.sin((x - BG.px) / 18);
    pts.push([x, y]);
  }
  let d = `M${pts[0][0]},${pts[0][1].toFixed(1)}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
    d += ` Q${pts[i][0]},${pts[i][1].toFixed(1)} ${mx},${my.toFixed(1)}`;
  }
  return d;
}
function drawBG(now) {
  const W = innerWidth, t = now - BG.t0;
  BG.lx += (BG.mx - BG.lx) * 0.06;
  BG.ly += (BG.my - BG.ly) * 0.06;
  if (BG.pulse > 0.01) {
    BG.pulse *= 0.985;
    BG.px += W / 220;
  }
  for (const L of BG.lines) {
    const d = bgPath(L, t, W);
    L.ps.forEach((p) => p.setAttribute("d", d));
  }
}
const BGstill = matchMedia("(prefers-reduced-motion: reduce), (pointer: coarse)");
function bgLoop(now) {
  if (!BG.run) return;
  if (now - BG.last > 33) {
    BG.last = now;
    drawBG(now);
  }
  requestAnimationFrame(bgLoop);
}
function bgStart() {
  if (BGstill.matches || document.hidden || BG.run) return;
  BG.run = true;
  requestAnimationFrame(bgLoop);
}
document.addEventListener("visibilitychange", () => {
  BG.run = false;
  bgStart();
});
addEventListener("pointermove", (e) => {
  BG.mx = e.clientX;
  BG.my = e.clientY;
}, { passive: true });
function bgPulse() {
  if (BGstill.matches) return;
  BG.pulse = 1;
  BG.px = -60;
}
addEventListener("resize", squiggle);
squiggle();
bgStart();
$("h_adv").checked = ADV;
$("h_hab").checked = localStorage.getItem("pt_hab") !== "0";
document.body.classList.toggle("noadv", !ADV);
new MutationObserver(() => bgPulse()).observe($("tl"), { childList: true });
function parade(top) {
  const p = $("parade");
  if (!p || p.dataset.done || !top || !top.length) return;
  p.dataset.done = 1;
  p.innerHTML = top.slice(0, 5).map((x, i) => `<img src="${spr(x.sprite)}" alt="" style="animation-delay:${i * 0.35}s" onerror="this.onerror=null;this.src=icon('${x.sprite}')">`).join("");
}
let _t = "classic";
try {
  _t = localStorage.theme || "classic";
} catch (e) {
}
setTheme(_t);
init();
</script></body></html>"""

class _ErrLog:
    def __init__(s, path, under): s.path, s.under, s.buf = path, under, ""
    def write(s, x):
        s.under.write(x); s.buf += x
        if "\n" in s.buf:
            done, s.buf = s.buf.rsplit("\n", 1)
            try:
                with open(s.path, "a", encoding="utf-8") as fh:
                    for ln in done.split("\n"): fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + ln + "\n")
            except Exception: pass
        return len(x)
    def flush(s): s.under.flush()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8777
    os.makedirs(os.path.join(ROOT, "data", "runs"), exist_ok=True)
    sys.stderr = _ErrLog(os.path.join(ROOT, "data", "runs", "errors.log" if port == 8777 else f"errors_{port}.log"), sys.stderr)
    if not os.path.exists(os.path.join(os.path.dirname(SHOWDOWN), "dist", "sim", "dex.js")):
        subprocess.run(["node", "build"], cwd=os.path.dirname(SHOWDOWN))
    threading.Thread(target=refresh_ladder, daemon=True).start()
    ThreadingHTTPServer.allow_reuse_address = True
    for _try in range(40):
        try: srv = ThreadingHTTPServer(("127.0.0.1", port), H); break
        except OSError as e:
            if e.errno != 48 or _try == 39: raise
            time.sleep(0.5)
    print(f"Pokémon terminal on http://127.0.0.1:{port}  (Ctrl+C to stop)")
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        if STATE["battle"]: STATE["battle"].close()
