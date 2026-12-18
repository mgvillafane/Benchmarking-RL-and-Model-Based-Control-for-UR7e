"""Build the static site.

    npm install              (once, for KaTeX)
    python build.py OUT      (OUT: checkout of the gh-pages branch, default ../ur7e-website)

Pages are in src/, numbers in data/, videos and pictures in media/. Edit those, never the output.
"""
import csv, hashlib, html, json, math, pathlib, re, shutil, statistics, subprocess, sys
import comm
W = pathlib.Path(__file__).resolve().parent; SRC, DATA = W / "src", W / "data"; OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else W.parent / "ur7e-website")
BASE = "https://mgvillafane.github.io/Benchmarking-RL-and-Model-Based-Control-for-UR7e/"
A = OUT / "assets"
for d in ("css", "js", "media", "data"): (A / d).mkdir(parents=True, exist_ok=True)
show = lambda p: (DATA / p).read_text(encoding="utf8")
hw = json.loads((DATA / "hw.json").read_text())

# ---------- benchmark tables, parsed from the committed summary ----------
def tables(md):
    out, cur = {}, None
    for line in md.splitlines():
        if line.startswith("## "): cur = line[3:].strip(); out[cur] = {}; head = None
        elif line.startswith("|") and cur:
            c = [x.strip() for x in line.strip("|").split("|")]
            if c[0].lower() == "controller": out[cur]["_head"] = c[1:]
            elif not set(c[0]) <= set("-: "): out[cur][c[0]] = [None if v == "FAIL" else ("" if v == "" else float(v)) for v in c[1:]]
    return out
V = tables(show("summary_velocity.md"))
CTRL = [("MPC (feasible ref)", "MPC", "model", "Decides at 250 Hz"), ("NMPC", "Nonlinear MPC", "model", "Minimizes tool error directly, 100 Hz"),
        ("PID+g (feasible ref)", "PID + gravity", "model", "125 Hz"), ("PID+ModelFF refined (feasible ref)", "PID + model FF, improved", "model", "Inverts servo lag and delay, with anti-windup, 500 Hz"),
        ("VelPID+FF (feasible ref)", "PID + feedforward", "model", "500 Hz"), ("PPO residual", "Residual PPO", "hybrid", "PPO correction on the original PID + model FF"),
        ("PPO (tracking reward)", "PPO", "learned", "Tracking reward, 1M steps, 50 Hz"), ("PPO", "PPO, shared cost", "learned", "Trained on the rescaled shared cost, 3M steps"),
        ("SAC (tracking reward)", "SAC", "learned", "Tracking reward, 1M steps, 50 Hz")]
SETS = {"figure8|held": "figure8: held-out randomized plants", "figure8|ood": "figure8: unmodeled +2 kg payload (out of distribution)",
        "wrist|held": "wrist, pose cost: held-out randomized plants", "wrist|ood": "wrist, pose cost: unmodeled +2 kg payload (out of distribution)"}
# ---------- residual SAC, evaluated with the same protocol ----------
def sac_final(task, case, scenario="heldout", speed="1.0"):
    """Last networks, not the selected ones. Mean over robots, then median over three seeds; None if any run failed."""
    S = {}
    for r in csv.DictReader(open(DATA / "residual_sac_runs.csv", encoding="utf8")):
        if (r["task"], r["case_id"], r["network"], r["scenario"], r["speed"]) == (task, case, "final", scenario, speed): S.setdefault(r["seed"], []).append(None if r["failed"] == "True" else float(r["ee_rmse_mm"]))
    assert len(S) == 3, (task, len(S))
    return None if any(v is None for x in S.values() for v in x) else statistics.median(statistics.mean(x) for x in S.values())
SAC_DONE = {(r["task"], r["seed"]) for r in csv.DictReader(open(DATA / "residual_sac_runs.csv", encoding="utf8")) if r["network"] == "final"} == {(t, s) for t in ("figure8", "wrist") for s in "012"}
if SAC_DONE:
    for k, t in SETS.items(): V[t]["SAC residual"] = [sac_final(k.split("|")[0], "residual_sac", {"held": "heldout", "ood": "payload_2kg"}[k.split("|")[1]], v) for v in ("0.25", "0.5", "0.75", "1.0")]
    CTRL.insert(6, ("SAC residual", "Residual SAC", "hybrid", "SAC correction on the original PID + model FF, 200k steps"))
bench = dict(controllers=[dict(id=c[0], label=c[1], family=c[2], note=c[3]) for c in CTRL], values={k: {c[0]: V[t][c[0]] for c in CTRL} for k, t in SETS.items()})

fmt = lambda v: "Failed" if v is None else f"{v:.2f}"
def bench_table():
    h = "<div class=\"tbl\"><table><thead><tr><th>Controller, RMS error at 1&times; (mm)</th><th class=n>Figure-8</th><th class=n>Figure-8, +2 kg</th><th class=n>Wrist</th><th class=n>Wrist, +2 kg</th></tr></thead><tbody>"
    for c in CTRL: h += f'<tr><td><span class="key {c[2]}"></span>{c[1]}</td>' + "".join(f"<td class=n>{fmt(V[t][c[0]][3])}</td>" for t in SETS.values()) + "</tr>"
    return h.replace("class=n", 'class="n"') + "</tbody></table></div>"

# ---------- robustness heat table ----------
R = tables(show("robustness_sweep.md"))
for sec, t in tables(show("robustness_residual_sac.md")).items():       # same sweep, run later for residual SAC
    assert t["_head"] == R[sec]["_head"], sec; R[sec]["SAC residual"] = t["SAC residual"]
COLS = [("servo time constant (x nominal)", "1", "Nominal"), ("servo time constant (x nominal)", "2", "Servo twice as slow"), ("servo delay (ms)", "12", "12 ms delay (normally 4)"),
        ("link mass and inertia (x nominal)", "1.2", "Links 20 % heavier"), ("unmodeled payload (kg)", "3", "3 kg hidden payload"), ("joint-sensor noise (x measured)", "100", "100&times; sensor noise"), ("control rate (x tuned rate)", "0.25", "Quarter control rate")]
ROWS = [("MPC (feasible ref)", "MPC", "model"), ("NMPC", "Nonlinear MPC", "model"), ("PID+g (feasible ref)", "PID + gravity", "model"), ("PID+ModelFF refined (feasible ref)", "PID + model FF, improved", "model"),
        ("PID+ModelFF (feasible ref)", "PID + model FF, original", "model"), ("VelPID+FF (feasible ref)", "PID + feedforward", "model"), ("PPO residual", "Residual PPO", "hybrid"), ("SAC residual", "Residual SAC", "hybrid"), ("PPO (tracking reward)", "PPO", "learned"), ("SAC (tracking reward)", "SAC", "learned")]
def shade(v):
    u = min(1, max(0, (math.log10(v) - math.log10(0.2)) / (math.log10(16) - math.log10(0.2))))
    a, b = (244, 246, 250), (58, 66, 84); g = u ** 0.95
    c = [round(x + (y - x) * g) for x, y in zip(a, b)]; lum = (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])
    return f"background:rgb({c[0]},{c[1]},{c[2]});color:{'#16181d' if lum > 140 else '#fff'}"
def heat():
    h = "<table><thead><tr><th>Controller</th>" + "".join(f'<th style="text-align:right">{c[2]}</th>' for c in COLS) + "</tr></thead><tbody>"
    for rid, lab, fam in ROWS:
        h += f'<tr><td><span class="key {fam}"></span>{lab}</td>'
        for sec, x, _ in COLS:
            v = R[sec][rid][R[sec]["_head"].index(x)]
            h += '<td class="h na">n/a</td>' if v == "" else '<td class="h fail">Failed</td>' if v is None else f'<td class="h" style="{shade(v)}">{v:.2f}</td>'
        h += "</tr>"
    return h + "</tbody></table>"

# ---------- hardware rows ----------
def hwrows():
    out = ""
    for ctrl, lab, fam in (("MPC (feasible ref)", "MPC", "model"), ("PID+g", "PID + gravity", "model"), ("PPO", "PPO", "learned")):
        for sp in (0.1, 0.15):
            r = [x for x in hw["runs"] if x["controller"] == ctrl and x["speed"] == sp and "20261204" in x["file"]]
            if not r: continue
            j = lambda k, n: ", ".join(f"{x[k]:.{n}f}" for x in r)
            out += f'<tr><td><span class="key {fam}"></span>{lab}</td><td class="n">{sp}&times;</td><td class="n">{len(r)}</td><td class="n">{j("rmse", 2)}</td><td class="n">{j("peak", 1)}</td><td class="n">{j("ori", 2)}</td></tr>'
    return out
def hwrows_moved():                    # Dec 6: the figure-8 moved to the resting pose, one run per row
    out = ""
    for ctrl, lab, fam in (("MPC (feasible ref)", "MPC", "model"), ("PID+g", "PID + gravity", "model"), ("PPO residual", "Residual PPO", "hybrid")):
        for r in sorted((x for x in hw["runs"] if x["controller"] == ctrl and "figure8_tuck" in x["file"]), key=lambda x: x["speed"]):
            note = "Finished" if r["done"] >= 1 else f"Stopped at {r['n'] * r['dt_ms'] / 1000:.1f}&nbsp;s"
            out += f'<tr><td><span class="key {fam}"></span>{lab}</td><td class="n">{r["speed"]}&times;</td><td class="n">{r["rmse"]:.2f}</td><td class="n">{r["peak"]:.1f}</td><td>{note}</td></tr>'
    return out

# ---------- simulated prediction next to each robot run ----------
def sim_vs_robot():
    S = json.loads((DATA / "sim_vs_robot.json").read_text()); top = 0.4; x = lambda v: f"{92 * v / top:.2f}%"
    grid = "".join(f'<i style="left:{x(v)}"></i><em style="left:{x(v)}">{v:g} mm</em>' for v in (0, 0.1, 0.2, 0.3, 0.4)); out = ""
    for c, lab, sp in (("MPC (feasible ref)", "MPC", 0.1), ("MPC (feasible ref)", "MPC", 0.15), ("PID+g", "PID + gravity", 0.1)):
        real = [r["rmse"] for r in hw["runs"] if r["controller"] == c and r["speed"] == sp and "20261204" in r["file"]]
        sim = {r["slider"] == 1: r["rmse_mm"] for r in S if r["controller"] == c and r["speed"] == sp}
        tip = f"{lab} at {sp:g}x: robot {', '.join(f'{v:.2f}' for v in real)} mm, simulated {sim[False]:.2f} mm, without the slider {sim[True]:.2f} mm"
        out += (f'<div class="dots-row" title="{tip}"><div class="dots-name"><span class="key model"></span>{lab}, {sp:g}&times;</div><div class="dots-track" role="img" aria-label="{tip}">'
                f'<span class="tick off" style="left:{x(sim[True])}"></span><span class="tick" style="left:{x(sim[False])}"></span>' + "".join(f'<span class="dots-mark" style="left:{x(v)}"></span>' for v in real) + "</div></div>")
    return f'<div class="dots still"><div class="dots-grid">{grid}</div>{out}</div>'

# ---------- paths the policies never trained on ----------
def new_path(c, t, speed="1.0"):     # mean over robots, then median over seeds; None if any run failed
    seeds = {}
    for r in csv.DictReader(open(DATA / "new_paths.csv", encoding="utf8")):
        if (r["controller"], r["task"], r["speed"]) == (c, t, speed): seeds.setdefault(r["seed"], []).append(None if r["failed"] == "True" else float(r["rmse_mm"]))
    return None if any(v is None for x in seeds.values() for v in x) else statistics.median(statistics.mean(x) for x in seeds.values())
def new_paths(speed="1.0"):
    rows = [r for r in csv.DictReader(open(DATA / "new_paths.csv", encoding="utf8")) if r["speed"] == speed]; T = ("figure8", "figure8_tuck", "circle")
    h = '<table><thead><tr><th>Controller</th><th style="text-align:right">Original figure-8</th><th style="text-align:right">Moved to the resting pose</th><th style="text-align:right">Circle, a new path</th></tr></thead><tbody>'
    for c, lab, fam in (("MPC (feasible ref)", "MPC", "model"), ("PID+g (feasible ref)", "PID + gravity", "model"), ("PID+ModelFF refined (feasible ref)", "PID + model FF, improved", "model"),
                        ("PPO residual (published)", "Residual PPO", "hybrid"), ("SAC residual", "Residual SAC", "hybrid"), ("PPO (published, tracking)", "PPO", "learned")):
        if not any(r["controller"] == c for r in rows): continue
        v = [new_path(c, t, speed) for t in T]; h += f'<tr><td><span class="key {fam}"></span>{lab}</td>' + "".join('<td class="h fail">Failed</td>' if x is None else f'<td class="h" style="{shade(x)}">{x:.2f}</td>' for x in v) + "</tr>"
        print("new paths", lab, [None if x is None else round(x, 3) for x in v])
    return h + "</tbody></table>"

# ---------- residual SAC learning curves ----------
def sac_curves(task, title, total=200):
    """RMS error on the validation robots, relative to the controller underneath (zero correction)."""
    S = {}
    for r in csv.DictReader(open(DATA / "residual_sac_learning.csv", encoding="utf8")):
        if r["task"] == task: S.setdefault(r["seed"], []).append((int(r["steps"]) / 1000, float(r["rmse_mm"])))
    S = {k: [(x, 100 * (y / v[0][1] - 1)) for x, y in v] for k, v in S.items()}
    lo, hi, st = -20, 60, 20; W_, H_, L, R_, T, B = 400, 250, 52, 22, 14, 38
    X = lambda x: L + x / total * (W_ - L - R_); Y = lambda y: T + (hi - y) / (hi - lo) * (H_ - T - B)
    g = "".join(f'<line x1="{L}" x2="{W_ - R_}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="{"zero" if v == 0 else "gr"}"/><text x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{"+" if v > 0 else "&minus;" if v < 0 else ""}{abs(v)}%</text>' for v in range(lo, hi + 1, st))
    g += "".join(f'<text x="{X(v):.1f}" y="{H_ - B + 20}" text-anchor="middle">{v}k</text>' for v in range(0, total + 1, 50))
    g += '<g class="sweep">'
    for k, v in S.items():
        g += '<path d="' + "".join(f'{"L" if i else "M"}{X(x):.1f} {Y(y):.1f}' for i, (x, y) in enumerate(v)) + '"/>' + "".join(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="3.5"><title>Seed {k}, {x:.0f}k steps: {y:+.1f}%</title></circle>' for x, y in v)
        print("residual SAC", task, "seed", k, [round(y, 1) for _, y in v])
    return f'<div><h4>{title}</h4><svg class="curve" viewBox="0 0 {W_} {H_}" role="img" aria-label="Residual SAC, {title}: validation error relative to the controller underneath, by training steps">{g}</g></svg></div>'

def sac_table():
    B, N = "PID+ModelFF (feasible ref)", "SAC residual"; at = lambda sec, x: [R[sec][c][R[sec]["_head"].index(x)] for c in (B, N)]
    rows = [("Robots like the ones in training", [sac_final("figure8", c) for c in ("base", "residual_sac")]), ("2&nbsp;kg hidden payload", [sac_final("figure8", c, "payload_2kg") for c in ("base", "residual_sac")]),
            ("3&nbsp;kg hidden payload", at("unmodeled payload (kg)", "3")), ("12&nbsp;ms delay instead of 4", at("servo delay (ms)", "12")), ("Servo twice as slow", at("servo time constant (x nominal)", "2")),
            ("Figure-8 moved to the resting pose", [new_path(c, "figure8_tuck") for c in (B, N)]), ("Circle, a new path", [new_path(c, "circle") for c in (B, N)]),
            ("Wrist task", [sac_final("wrist", c) for c in ("base", "residual_sac")]), ("Wrist task, 2&nbsp;kg hidden payload", [sac_final("wrist", c, "payload_2kg") for c in ("base", "residual_sac")])]
    h = '<table><thead><tr><th>Test</th><th style="text-align:right">PID + model FF (original) alone</th><th style="text-align:right">With the SAC correction</th></tr></thead><tbody>'
    for lab, v in rows:
        print("residual SAC", lab, v); h += f"<tr><td>{lab}</td>" + "".join('<td class="h fail">Failed</td>' if x is None else f'<td class="h" style="{shade(x)}">{x:.2f}</td>' for x in v) + "</tr>"
    return h + "</tbody></table>"
def sac_charts():
    done = lambda t: sum(r["task"] == t and r["steps"] == "200000" for r in csv.DictReader(open(DATA / "residual_sac_learning.csv", encoding="utf8"))) == 3
    return "".join(sac_curves(t, lab) for t, lab in (("figure8", "Figure-8"), ("wrist", "Near-singular wrist")) if done(t))

# ---------- controller to robot: a few logged control steps per controller ----------
COMM = json.loads((DATA / "comm.json").read_text())
def limited(c):
    v = sorted(COMM[c]["limited_pct"]); n = lambda x: f"{x:.1f}" if x > 99 else f"{x:.0f}"
    return "never did" if v[-1] == 0 else f"{n(v[0])}&nbsp;to {n(v[-1])}&nbsp;%"

# ---------- data files ----------
steps = [s for s in hw["steps"] if s["joint"] == 0]; pick = {}
for s in steps: pick[s["slider"]] = s          # last run per slider
site = dict(trace={k: {x: v[x] for x in ("t", "rx", "rz", "ex", "ez", "rmse", "peak")} for k, v in hw["trace"].items()}, bench=bench,
            steps=[dict(slider=k, t=v["t"], cmd=v["cmd"], qd=v["qd"]) for k, v in sorted(pick.items())], aborts=hw["aborts"],
            comm={k: {x: v[x] for x in ("ms", "read", "asked", "sent", "goal", "first")} for k, v in COMM.items()})
(A / "js/data.js").write_text("/* Generated from the lab logs (Dec 3-4, 2026) and the benchmark's committed result tables. */\nwindow.SITE_DATA=" + json.dumps(site, separators=(",", ":")) + ";\n", encoding="utf8")
def wcsv(name, head, rows):
    with open(A / "data" / name, "w", newline="", encoding="utf8") as f: w = csv.writer(f, lineterminator="\n"); w.writerow(head); w.writerows(rows)
def stamp(f): m = re.search(r"_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)", f); return "{}-{}-{} {}:{}:{}".format(*m.groups())
wcsv("robot_runs.csv", ["time", "controller", "task", "speed", "path_completed", "rmse_mm", "peak_mm", "tilt_rms_deg", "max_joint_error_rad", "median_compute_ms", "median_loop_ms", "p99_loop_ms", "gains"],
     [[stamp(r["file"]), r["controller"], "figure8_tuck" if "figure8_tuck" in r["file"] else "figure8", r["speed"], round(r["done"], 3), r["rmse"], r["peak"], r["ori"], r["joint_peak"], r["compute_ms"], r["dt_ms"], r["dt_p99"], r["gains"] or "trained policy"] for r in sorted(hw["runs"], key=lambda r: stamp(r["file"]))])
wcsv("robot_paths.csv", ["controller", "t_s", "target_x_mm", "target_z_mm", "error_x_mm", "error_y_mm", "error_z_mm"],
     [[k, v["t"][i], v["rx"][i], v["rz"][i], v["ex"][i], v["ey"][i], v["ez"][i]] for k, v in hw["trace"].items() for i in range(len(v["t"]))])
wcsv("benchmark.csv", ["task", "load", "controller", "rmse_mm_0.25x", "rmse_mm_0.5x", "rmse_mm_0.75x", "rmse_mm_1x"],
     [[k.split("|")[0], {"held": "held-out robots", "ood": "+2 kg payload"}[k.split("|")[1]], c] + [fmt(x) for x in v] for k, t in SETS.items() for c, v in V[t].items() if c != "_head"])

for f in ("new_paths.csv", "residual_sac_learning.csv", "residual_sac_runs.csv"): shutil.copy(DATA / f, A / "data" / f)

# ---------- media ----------
for f in (A / "media").iterdir(): f.unlink()
for f in (W / "media").iterdir(): shutil.copy(f, A / "media" / f.name)

# ---------- pages ----------
PAGES = [("index", "Introduction", "Learned vs. model-based control on a UR7e", "A fair comparison of reinforcement learning and model-based control for path tracking on a real UR7e robot arm.", None, None),
 ("design", "Design", "A fair fight, by design", "The criteria, the controllers and the trade-offs behind our UR7e control benchmark.", "Any controller can be made to look good or bad. These are the rules we set so neither side could win by accident, and the controllers we put through them.", [("criteria", "Criteria"), ("design", "Chosen design"), ("tradeoffs", "Trade-offs"), ("impact", "Robustness, durability, efficiency")]),
 ("implementation", "Implementation", "From simulator to robot arm", "The hardware, software and step-by-step operation of our UR7e controllers.", "The arm, the parts, the code, how the controller talks to the robot, and what happens during one run.", [("hardware", "Hardware"), ("parts", "Parts"), ("software", "Software"), ("communication", "Controller to robot"), ("run", "Step by step")]),
 ("results", "Results", "MPC won, on the arm and in simulation", "Tracking results for MPC, PID, PPO, SAC and residual RL on a real UR7e and in simulation.", "Runs on the real robot, the full benchmark in simulation, and the conditions that break each controller.", [("filmed", "The robot at work"), ("robot", "Measured on the arm"), ("benchmark", "Full benchmark"), ("setup-matters", "Setup matters"), ("robust", "What breaks them"), ("residual-sac", "Residual SAC"), ("learning", "PPO learning"), ("pose", "New places and paths")]),
 ("conclusion", "Conclusion", "What we learned, and what we would fix", "How the results met the design criteria, what went wrong, and what we would do next.", "The answer is clear for this task. The road to it was less tidy.", [("criteria", "Against the criteria"), ("difficulties", "What went wrong"), ("flaws", "Flaws and shortcuts"), ("next", "With more time"), ("team", "Team")]),
 ("materials", "Materials", "Code, models, data and videos", "Code, launch files, robot models, data sheets, data and videos for the UR7e control benchmark.", "Everything needed to look closer, and the open work we built on.", [("code", "Code"), ("models", "Robot models"), ("datasheets", "Data sheets"), ("media", "Videos and data"), ("reading", "Further reading")])]
KCSS = '<link rel="stylesheet" href="assets/katex/katex.min.css">\n'
LOGO = '<svg viewBox="0 0 40 24" fill="none" aria-hidden="true"><path d="M20 12C15 5 11 3.5 8 3.5a6.5 8.5 0 0 0 0 17c3 0 7-1.500 12-8.500" stroke="#244ac4" stroke-width="3" stroke-linecap="round"/><path d="M20 12c5-7 9-8.500 12-8.500a6.500 8.500 0 0 1 0 17c-3 0-7-1.500-12-8.500" stroke="#c95414" stroke-width="3" stroke-linecap="round"/></svg>'
ARROW = '<svg class="arr" viewBox="0 0 22 12" fill="none" aria-hidden="true"><path d="M0 6h19M14 1l6 5-6 5" stroke="currentColor" stroke-width="1.6"/></svg>'
PINS = json.loads((DATA / "pins.json").read_text())
PINS = "".join(f'<span class="pin" style="left:{100 * x:.1f}%;top:{100 * y:.1f}%" aria-hidden="true">{i + 1}</span>' for i, (x, y) in enumerate(PINS))
SUB = {"%ARROW%": ARROW, "%PINS%": PINS, "%HWROWS%": hwrows(), "%HWMOVED%": hwrows_moved(), "%BENCHTABLE%": bench_table(), "%HEAT%": heat(), "%SIMREAL%": sim_vs_robot(), "%NEWPATHS%": new_paths(), "%SACCURVES%": sac_charts(), "%SACTABLE%": sac_table(), "%COMM%": comm.diagram(), **{f"%LIM_{c}%": limited(c) for c in COMM}}
def tex(body):
    """Typeset \\(...\\) and $$...$$ with KaTeX at build time."""
    pat = re.compile(r"\$\$(.+?)\$\$|\\\((.+?)\\\)", re.S); found = [(m[0] or m[1], bool(m[0])) for m in pat.findall(body)]
    if not found: return body, False
    r = subprocess.run(["node", str(W / "tex.js")], input=json.dumps(found).encode(), capture_output=True)
    if r.returncode: raise SystemExit(r.stderr.decode()[:900])
    it = iter(json.loads(r.stdout.decode("utf8"))); return pat.sub(lambda m: next(it), body), True
VER = hashlib.sha1(b"".join(f.read_bytes() for f in (SRC / "site.css", SRC / "site.js", A / "js/data.js"))).hexdigest()[:8]      # new files get a new address, so no browser mixes old and new
href = lambda n: "./" if n == "index" else n + ".html"
for slug, nav, title, desc, lead, toc in PAGES:
    body = (SRC / f"p_{slug}.html").read_text(encoding="utf8")
    for k, v in SUB.items(): body = body.replace(k, v)
    def stack(m):            # on phones these tables show one entry at a time, so each cell carries its column's name
        heads = re.findall(r"<th>(.*?)</th>", m[0]); n = iter(range(10 ** 6))
        def cell(c): i = next(n) % len(heads); return c[0] if i == 0 else f'<td data-h="{heads[i]}"><span class="v">{c[1]}</span></td>'
        return re.sub(r"<td>(.*?)</td>", cell, m[0])
    body = re.sub(r'<div class="tbl stack">.*?</table>', stack, body, flags=re.S)
    # long names in tables may break after _ and before /, never in the middle of a word
    body = re.sub(r"<td[^>]*>.*?</td>", lambda m: re.sub(r"<code>([^<]+)</code>", lambda c: "<code>" + re.sub(r"(?<=.)/", "<wbr>/", c[1].replace("_", "_<wbr>")) + "</code>", m[0]), body)
    body, math_on = tex(body)
    if slug != "index":
        head = f'<div class="page-head"><div class="wrap"><p class="eyebrow">{nav}</p><h1>{title}</h1><p class="lead">{lead}</p></div></div>\n'
        if toc:
            t = "".join(f'<li><a href="#{i}">{html.escape(l)}</a></li>' for i, l in toc)
            body = head + f'<div class="wrap doc">\n<nav class="toc" aria-label="On this page"><ol>{t}</ol></nav>\n<div>\n{body}</div>\n</div>\n'
        else: body = head + f'<div class="wrap" style="padding-block:24px 104px">\n{body}</div>\n'
    links = "".join(f'<a href="{href(s)}"{" aria-current=\"page\"" if s == slug else ""}>{n}</a>' for s, n, *_ in PAGES)
    full = title if slug == "index" else f"{nav} | Learned vs. model-based control on a UR7e"
    doc = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{full}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{full}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="website">
<meta property="og:url" content="{BASE}{"" if slug == "index" else slug + ".html"}">
<meta property="og:image" content="{BASE}assets/media/arm.jpg">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&display=swap">
{KCSS if math_on else ""}<link rel="stylesheet" href="assets/css/site.css?v={VER}">
<script>document.documentElement.classList.add("js")</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
<a class="brand" href="./">{LOGO}UR7e Benchmark</a>
<button class="menu" type="button" aria-expanded="false" aria-controls="nav">Menu</button>
<nav class="nav" id="nav" aria-label="Pages">{links}</nav>
</div></header>
<main id="main">
{body}</main>
<footer class="foot"><div class="wrap">
<div><a class="brand" href="./">{LOGO}UR7e Benchmark</a><p>Final project for EECS 106A/206A at UC Berkeley, Fall 2026. A fair comparison of learned and model-based control on a real robot arm.</p><p class="by">By Ryan Salman, Marcos Gomez Villafane, Mihir Kulkarni, Maria Vlahos and Tyler Chen. Project proposed by Valmik, Sastry Group.</p></div>
<div><h2>Pages</h2><ul>{"".join(f'<li><a href="{href(s)}">{n}</a></li>' for s, n, *_ in PAGES)}</ul></div>
<div><h2>Links</h2><ul><li><a href="https://github.com/Ryan032174/eecs106a-fa26-final-project">Project code (GitHub)</a></li><li><a href="https://github.com/mgvillafane/Benchmarking-RL-and-Model-Based-Control-for-UR7e">Source of this website (GitHub)</a></li><li><a href="https://arxiv.org/abs/2506.17832">Leveling the Playing Field (paper)</a></li><li><a href="materials.html#media">Videos and data</a></li></ul></div>
</div></footer>
<script src="assets/js/data.js?v={VER}"></script>
<script src="assets/js/site.js?v={VER}"></script>
</body>
</html>
'''
    assert "%" + "ARROW" not in doc
    (OUT / f"{slug}.html").write_text(doc, encoding="utf8", newline="\n")
shutil.copy(SRC / "site.css", A / "css/site.css"); shutil.copy(SRC / "site.js", A / "js/site.js")
(A / "favicon.svg").write_text(LOGO.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ').replace('viewBox="0 0 40 24"', 'viewBox="0 -8 40 40"').replace(' aria-hidden="true"', ""), encoding="utf8")
K = W / "node_modules/katex"; (A / "katex/fonts").mkdir(parents=True, exist_ok=True)
css = re.sub(r",url\(fonts/[^)]+\.(?:woff|ttf)\) format\(\"(?:woff|truetype)\"\)", "", (K / "dist/katex.min.css").read_text(encoding="utf8"))
(A / "katex/katex.min.css").write_text(css, encoding="utf8"); shutil.copy(K / "LICENSE", A / "katex/LICENSE")
for f in (K / "dist/fonts").glob("*.woff2"): shutil.copy(f, A / "katex/fonts" / f.name)
for f in OUT.glob("*.html"):
    if f.stem not in [p[0] for p in PAGES]: f.unlink()
(OUT / ".nojekyll").write_text("")
print("built", sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file() and ".git" not in f.parts) // 1024, "KB")
