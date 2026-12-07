"""Export website data: hardware traces (Dec 4 logs), step tests, Dec 3 aborts, benchmark tables."""
import sys, json, glob, os, re, subprocess, numpy as np
root, logdir, out = sys.argv[1:4]
sys.path.insert(0, root); sys.path.insert(0, root + "/ros2/pid_gravity_control")
import mujoco
from pid_gravity_control.build import hardware_metrics
from ur7e_bench.model import NOMINAL, build_model
from ur7e_bench.references import TASKS

m = build_model(NOMINAL); d = mujoco.MjData(m); sid = m.site("tcp").id
def fk(Q):
    P = []
    for q in Q:
        d.qpos[:] = q; mujoco.mj_kinematics(m, d); P.append(d.site_xpos[sid].copy())
    return np.array(P)
refs = {}
def load(f):
    L = dict(np.load(f, allow_pickle=True))
    task, spd = str(L["reference"]).split("_x"); spd = float(spd)
    ref = refs.setdefault((task, spd), TASKS[task](speed=spd))
    return L, ref, spd

runs = []
for f in sorted(glob.glob(logdir + "/*_live_202612*.npz")):
    b = os.path.basename(f)
    if b.startswith("step"): continue
    L, ref, spd = load(f)
    mt = hardware_metrics(L, ref, str(L["controller"]), float(L["rate_hz"]))
    cs = L["compute_s"][L["compute_s"] > 0]
    runs.append(dict(file=b, controller=str(L["controller"]), speed=spd, done=float(min(1, L["t"][-1] / ref.duration)),
        rmse=round(float(mt["ee_rmse_mm"]), 5), peak=round(float(mt["ee_peak_mm"]), 5), ori=round(float(mt.get("ori_rms_deg", np.nan)), 5),
        joint_peak=round(float(np.abs(L["q_ref"] - L["q"]).max()), 4),
        compute_ms=round(1e3 * float(np.median(cs)), 2), dt_ms=round(1e3 * float(np.median(L["dt"][1:])), 2), dt_p99=round(1e3*float(np.percentile(L["dt"][1:],99)),2),
        gains=os.path.basename(str(L.get("gains_file", ""))), n=len(L["t"])))
for r in runs: print(r)

pick = {"MPC": "MPC_(feasible_ref)_figure8_x0.1_live_20261204_224929.npz",
        "PID+g": "PIDg_figure8_x0.1_live_20261204_221734.npz",
        "PPO": "PPO_figure8_x0.1_live_20261204_230436.npz"}
trace = {}
for k, b in pick.items():
    L, ref, spd = load(os.path.join(logdir, b))
    keep = L["t"] <= ref.duration + 1e-9
    t, Q = L["t"][keep], L["q"][keep]
    P = fk(Q); R = np.array([ref.p[ref.index(x)] for x in t]); c = ref.p[0]
    E = 1e3 * (P - R)
    g = np.arange(0, ref.duration, 0.08)
    ip = lambda A: np.array([np.interp(g, t, A[:, j]) for j in range(A.shape[1])]).T
    e, rr = ip(E), ip(1e3 * (R - c))
    trace[k] = dict(file=b, t=[round(float(x), 2) for x in g], rx=np.round(rr[:, 0], 2).tolist(), rz=np.round(rr[:, 2], 2).tolist(),
                    ex=np.round(e[:, 0], 3).tolist(), ey=np.round(e[:, 1], 3).tolist(), ez=np.round(e[:, 2], 3).tolist(),
                    rmse=round(float(np.sqrt((E**2).sum(1).mean())), 5), peak=round(float(np.sqrt((E**2).sum(1)).max()), 5),
                    duration=round(float(ref.duration), 2))
    print(k, trace[k]["rmse"], trace[k]["peak"], len(g))

aborts = []
for f in sorted(glob.glob(logdir + "/PIDg_figure8_x0.25_live_20261203*.npz")):
    L, ref, spd = load(f)
    err = np.abs(L["q_ref"] - L["q"]).max(1); t = L["t"]
    g = np.arange(0, t[-1], 0.04)
    aborts.append(dict(t=np.round(g, 2).tolist(), e=np.round(np.interp(g, t, err), 4).tolist(), duration=round(float(ref.duration), 2)))
    print(os.path.basename(f), t[-1], err.max(), err[-1])

steps = []
for f in sorted(glob.glob(logdir + "/step_j*_live_*.npz")):
    L = np.load(f, allow_pickle=True); j = int(L["joint"])
    t, c, v = L["t"], L["cmd"][:, j], L["qd"][:, j]
    steps.append(dict(file=os.path.basename(f), joint=j, slider=float(L["slider"]), amp=float(L["amp"]), t=np.round(t[::2], 3).tolist(),
                      cmd=np.round(c[::2], 4).tolist(), qd=np.round(v[::2], 4).tolist()))
    print(steps[-1]["file"], j, steps[-1]["slider"], len(t), t[-1])
json.dump(dict(runs=runs, trace=trace, aborts=aborts, steps=steps), open(out, "w"))
