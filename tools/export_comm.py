"""Eight consecutive control steps from one robot run per controller, for the ROS 2 animation,
and how often the safety layer changed a command on Dec 4 at 0.1x.
usage: python tools/export_comm.py <folder with the .npz logs>"""
import json, pathlib, sys, numpy as np
LOGS = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(__file__).resolve().parents[1] / "data/comm.json"
PICK = {"MPC": "MPC_(feasible_ref)_figure8_x0.1_live_20261204_224929.npz", "PID": "PIDg_figure8_x0.1_live_20261204_221734.npz", "PPO": "PPO_figure8_x0.1_live_20261204_230436.npz"}
load = lambda f: np.load(f, allow_pickle=True); R = lambda a: (np.round(a, 4) + 0.0).tolist(); out = {}
for name, f in PICK.items():
    d = load(LOGS / f); i = int(np.searchsorted(d["t"], 12.0)); c = d["compute_s"]; i += int(c[i] == 0)      # PPO: begin on a step where it decides
    s = slice(i, i + 8); runs = sorted(LOGS.glob(f.split("_live_")[0].replace("(", "[(]").replace(")", "[)]") + "_live_20261204*.npz"))
    changed = [100 * float(np.mean(np.abs(x["raw"] - x["cmd"]).max(axis=1) > 0.01)) for x in map(load, runs)]
    out[name] = dict(file=f, ms=[round(1e3 * float(x), 2) for x in c[s]], read=R(d["q"][s]), asked=R(d["raw"][s]), sent=R(d["cmd"][s]), goal=R(d["q_ref"][0]), first=R(d["q"][0]),
                     median_ms=round(1e3 * float(np.median(c[c > 0])), 2), limited_pct=[round(x, 1) for x in changed], peak_asked=round(max(float(np.abs(x["raw"]).max()) for x in map(load, runs)), 2))
    print(name, "median", out[name]["median_ms"], "ms; changed by more than 0.01 rad/s in", out[name]["limited_pct"], "% of steps; peak asked", out[name]["peak_asked"])
    for k in ("goal", "first"): print("  ", k, out[name][k])
    for a, b in zip(out[name]["asked"][:4], out[name]["sent"][:4]): print("   asked", a, "sent", b)
OUT.write_text(json.dumps(out, separators=(",", ":")), encoding="utf8")
