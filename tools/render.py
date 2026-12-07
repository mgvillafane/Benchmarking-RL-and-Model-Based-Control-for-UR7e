import itertools, sys, os, json, pathlib, subprocess, multiprocessing as mp
import numpy as np
W = pathlib.Path(sys.argv[1]); LOGS = sys.argv[2]; JOB = sys.argv[3]
sys.path[:0] = [".", "scripts", "ros2/pid_gravity_control", str(W)]
from studio import *
from ur7e_bench.model import NOMINAL, build_model
from ur7e_bench.references import TASKS
FR = W / "frames"; FR.mkdir(exist_ok=True)
F = "/mnt/c/Windows/Fonts/"
def font(n, s): return ImageFont.truetype(F + n, s)

def fk(Q):
    m = build_model(NOMINAL); d = mujoco.MjData(m); sid = m.site("tcp").id; P = []
    for q in Q:
        d.qpos[:] = q; mujoco.mj_kinematics(m, d); P.append(d.site_xpos[sid].copy())
    return np.array(P)

def contact(im, cam, w, h, dark=0.50, rad=0.080, pad=0):
    """Replace the detached cast shadow with a soft contact shadow under the base."""
    look, az, el, dist = cam; a, e = np.radians(az), np.radians(el)
    fw = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)]); rt = np.cross(fw, [0, 0, 1.0]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw)
    A = np.full((h + pad, w, 3), 255, np.float32); A[:h] = np.asarray(im.convert("RGB"), np.float32)
    lo = A.min(-1); y0 = np.where((lo < 120).any(1))[0].max()          # lowest row of the base
    A[y0 + 2:] = 255; band = A[y0 - 26:y0 + 2]; band[band.min(-1) > 165] = 255
    th = np.linspace(0, 2 * np.pi, 60); P = np.stack([rad * np.cos(th), rad * np.sin(th), 0 * th], 1) - (np.array(look) - dist * fw)
    z = P @ fw; f = (h / 2) / np.tan(np.radians(45) / 2); xy = [(w / 2 + f * x, h / 2 - f * y + h / 150) for x, y in zip((P @ rt) / z, (P @ up) / z)]
    m = Image.new("L", (w, h + pad), 0); ImageDraw.Draw(m).polygon(xy, fill=255); m = m.filter(ImageFilter.GaussianBlur(h / 90))
    bg = np.clip((A.min(-1) - 150) / 60, 0, 1); k = dark * np.asarray(m, np.float32) / 255 * bg
    return Image.fromarray((A * (1 - k[..., None] * np.array([1.0, 0.93, 0.80], np.float32))).clip(0, 255).astype(np.uint8))

_st = {}
def studio(w, h, ss=2):
    if (w, h) not in _st: _st[(w, h)] = Studio(build_model(NOMINAL), w, h, ss)
    return _st[(w, h)]

def task(a):
    out, w, h, q, cam, paths, dots = a
    if os.path.exists(out): return
    studio(w, h).frame(q, camera(*cam), paths, dots).save(out)

def run(tasks, n=3):
    tasks = [t for t in tasks if not os.path.exists(t[0])]
    if not tasks: return
    with mp.get_context("spawn").Pool(n, maxtasksperchild=200) as p:
        for i, _ in enumerate(p.imap_unordered(task, tasks, chunksize=4)):
            if i % 100 == 0: print(i, "/", len(tasks), flush=True)

def encode(frames, out, fps, q=8):
    import imageio.v2 as imageio
    with imageio.get_writer(out, fps=fps, codec="libx264", macro_block_size=2, quality=None, ffmpeg_params=["-crf", str(q), "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]) as wr:
        for f in frames: wr.append_data(np.asarray(f))
    print(out, os.path.getsize(out) // 1024, "KB")

def hero(test=False):
    ref = TASKS["figure8"](speed=0.4); per = 4.0; t0 = 1.5; fps = 30
    N = int(per * fps); tk = []
    i0 = lambda t: int(round(t * 1000))
    P = ref.p[i0(t0):i0(t0 + per) + 1:16]
    for k in range(N):
        i = i0(t0 + k / fps)
        idx = np.arange(i - 1900, i + 1, 16); 
        # wrap the tail inside the periodic part so the loop is seamless
        idx = np.where(idx < i0(t0), idx + i0(per), idx)
        tail = ref.p[idx]
        tk.append((f"{FR}/hero_{k:04d}.png", 960, 880, ref.q[i], ((0.0, 0.26, 0.375), -48, -15, 1.36),
                   [(P, GREY, 2.0, .6, True), (tail, BLUE, 5.0, np.linspace(0, 1, len(tail) - 1) ** 1.3, True)], [(ref.p[i], BLUE, 5.5)]))
    if test: tk = tk[::40]
    run(tk, 3)
    if not test:
        one = lambda t: contact(Image.open(t[0]), t[4], 960, 880)
        encode((one(t) for t in tk), str(W / "hero.mp4"), fps, 20); one(tk[18]).save(W / "hero_poster.png")

PICK = [("MPC", "MPC_(feasible_ref)_figure8_x0.1_live_20261204_224929.npz", BLUE), ("PID+g", "PIDg_figure8_x0.1_live_20261204_221734.npz", BLUE), ("PPO", "PPO_figure8_x0.1_live_20261204_230436.npz", ORANGE)]
MAG = 20; RCAM = ((-0.08, 0.36, 0.345), -78, -8, 1.14)
def replay(test=False):
    ref = TASKS["figure8"](speed=0.1); fps, rate = 25, 2.0; w, h = 640, 560
    times = np.arange(0, ref.duration, rate / fps); tk = []; meta = {}
    for name, f, col in PICK:
        L = np.load(LOGS + "/" + f, allow_pickle=True); keep = L["t"] <= ref.duration; t, Q = L["t"][keep], L["q"][keep]
        P = fk(Q); R = np.array([ref.p[ref.index(x)] for x in t]); E = P - R; D = R + MAG * E; err = 1e3 * np.linalg.norm(E, axis=1)
        meta[name] = (t, err)
        for n, tn in enumerate(times):
            k = int(np.searchsorted(t, tn).clip(0, len(t) - 1))
            tk.append((f"{FR}/rep_{name.replace('+','')}_{n:04d}.png", w, h, Q[k], RCAM,
                       [(ref.p[::120], GREY, 2.0, .9, False), (D[:k + 1:12], col, 3.2, .95, False)], [(D[k], col, 5)]))
    if test: tk = [tk[i] for i in (len(times) - 40, 2 * len(times) - 40, 3 * len(times) - 40)]
    run(tk, 3)
    f1, f2, f3 = font("seguisb.ttf", 34), font("consola.ttf", 22), font("segoeui.ttf", 19)
    def compose(n):
        im = Image.new("RGB", (3 * w, h + 140), "white"); dr = ImageDraw.Draw(im)
        for c, (name, f, col) in enumerate(PICK):
            p = f"{FR}/rep_{name.replace('+','')}_{n:04d}.png"
            im.paste(contact(Image.open(p), RCAM, w, h), (c * w, 100))
            t, err = meta[name]; k = int(np.searchsorted(t, times[n]).clip(0, len(t) - 1))
            dr.rectangle([c * w + 36, 40, c * w + 44, 78], fill=col)
            dr.text((c * w + 60, 34), {"MPC": "MPC", "PID+g": "PID + gravity", "PPO": "PPO (learned)"}[name], font=f1, fill=INK)
            s = f"{err[k]:.2f} mm"; tw = dr.textlength(s, font=f2); dr.text(((c + 1) * w - 40 - tw, 48), s, font=f2, fill=(91, 98, 110))
            if c: dr.line([(c * w, 30), (c * w, h + 70)], fill=(225, 229, 235), width=2)
        s = f"Lab UR7e, Dec 4 logs replayed at 2x. Tracking error drawn {MAG}x. Grey: target path."
        dr.text((36, h + 104), s, font=f3, fill=(91, 98, 110))
        return im
    if test: compose(len(times) - 40).save(W / "replay_test.png"); return
    last = compose(len(times) - 1)
    encode(itertools.chain((compose(n) for n in range(len(times))), [last] * (fps * 2)), str(W / "hardware_replay.mp4"), fps, 21); last.save(W / "hardware_replay_poster.png")

SLATE = (44, 49, 60)
def deorange(im):
    """Swap the orange path for slate: orange is reserved for learned controllers."""
    A = np.asarray(im.convert("RGB"), np.float32); o = np.array(ORANGE[:3], np.float32); o = o * 255 if o.max() <= 1 else o
    a = np.clip((A[..., :1] - A[..., 2:]) / (o[0] - o[2]), 0, 1)
    return Image.fromarray((A + a * (np.array(SLATE, np.float32) - o)).clip(0, 255).astype(np.uint8))

def wrist(test=False):
    from view import make_controller, simulate
    from ur7e_bench.metrics import tracking_metrics
    fps, slow = 25, 4.0; w, h = 800, 560; tk = []; meta = []
    for name, col in (("MPC", ORANGE), ("MPC (feasible ref)", BLUE)):
        env, r = simulate(make_controller(name, "wrist", "pose", 0, 0), "wrist", 1.0, 0.0)
        mt = tracking_metrics(r); err = 1e3 * np.linalg.norm(r.tcp - r.tcp_ref, axis=1); print(name, mt["ee_rmse_mm"], mt["ee_peak_mm"], mt["ori_rms_deg"], r.t[-1], r.failed, r.tcp_ref.min(0), r.tcp_ref.max(0))
        meta.append((name, col, r, err, mt))
    times = np.arange(0, meta[0][2].t[-1], 1 / (fps * slow))
    for j, (name, col, r, err, mt) in enumerate(meta):
        c = r.tcp_ref.mean(0)
        for n, tn in enumerate(times):
            k = int(np.searchsorted(r.t, tn).clip(0, len(r.t) - 1))
            tk.append((f"{FR}/wr_{j}_{n:04d}.png", w, h, r.q[k], (tuple(c + np.array([0.02, -0.02, -0.035])), WAZ, WEL, 0.60),
                       [(r.tcp_ref[::10], GREY, 2.4, .95, False), (r.tcp[:k + 1:5], col, 3.6, .95, False)], [(r.tcp[k], col, 5)]))
    if test: tk = [tk[len(times) // 2], tk[len(times) + len(times) // 2]]
    run(tk, 3)
    f1, f2, f3 = font("seguisb.ttf", 32), font("consola.ttf", 22), font("segoeui.ttf", 19)
    def compose(n):
        im = Image.new("RGB", (2 * w, h + 140), "white"); dr = ImageDraw.Draw(im)
        for c, (name, col, r, err, mt) in enumerate(meta):
            im.paste(contact(deorange(Image.open(f"{FR}/wr_{c}_{n:04d}.png")), (tuple(r.tcp_ref.mean(0) + np.array([0.02, -0.02, -0.035])), WAZ, WEL, 0.60), w, h, pad=22), (c * w, 78)); k = int(np.searchsorted(r.t, times[n]).clip(0, len(r.t) - 1))
            dr.rectangle([c * w + 36, 40, c * w + 44, 78], fill=SLATE if col == ORANGE else col)
            dr.text((c * w + 60, 34), ["MPC on the raw IK reference", "MPC on a feasible plan"][c], font=f1, fill=INK)
            s = f"{err[k]:.2f} mm"; tw = dr.textlength(s, font=f2); dr.text(((c + 1) * w - 40 - tw, 46), s, font=f2, fill=(91, 98, 110))
        dr.line([(w, 30), (w, h + 70)], fill=(225, 229, 235), width=2)
        dr.text((36, h + 104), "Simulation, near-singular wrist sweep at full speed, shown 4x slower. True scale. Grey: target path.", font=f3, fill=(91, 98, 110))
        return im
    if test: compose(len(times) // 2).save(W / "wrist_test.png"); return
    last = compose(len(times) - 1)
    encode(itertools.chain((compose(n) for n in range(len(times))), [last] * (fps * 2)), str(W / "wrist_feasible.mp4"), fps, 21); compose(len(times) // 2).save(W / "wrist_feasible_poster.png")
WAZ, WEL = -78, -8

def still(test=False):
    ref = TASKS["figure8"](speed=0.4); i = 2700
    w, h = 1400, 1120; cam = ((0.0, 0.24, 0.36), -48, -14, 1.42); st = studio(w, h)
    contact(st.frame(ref.q[i], camera(*cam), [(ref.p[1500:5501:16], BLUE, 3.2, .95, True)], [(ref.p[i], BLUE, 6)]), cam, w, h).save(W / "arm_still.png")
    pts = {}
    for j in range(st.m.njnt): pts[st.m.joint(j).name] = st.d.xanchor[j].copy()
    pts["tcp"] = st.d.site("tcp").xpos.copy(); pts["path"] = ref.p[1500 + 500].copy()
    px = {k: (st.project(v[None], camera(*cam))[0][:2] / st.ss / np.array([w, h])).round(4).tolist() for k, v in pts.items()}
    json.dump(px, open(W / "arm_still.json", "w")); print(px)

TCAM = ((-0.095, -0.36, 0.335), 102, -8, 1.02)
def unsmudge(im):
    """Clear the floor shading left at the horizon, right of the arm."""
    A = np.asarray(im).copy(); R = A[:, int(0.76 * A.shape[1]):]; R[R.min(-1) > 190] = 255; return Image.fromarray(A)
def tuck(test=False):
    """MPC and PPO on the moved figure-8 (rollouts saved by exp/tuck_roll.py)."""
    Z = np.load(W.parent / "exp/tuck_roll.npz"); fps, slow = 25, 2.0; w, h = 800, 560; tk = []
    T = Z["mpc_t"]; times = np.arange(0, T[-1], 1 / (fps * slow)); S = (("mpc", "MPC", BLUE), ("ppo", "PPO (learned)", ORANGE))
    for key, _, col in S:
        q, P, R = Z[key + "_q"], Z[key + "_tcp"], Z[key + "_ref"]
        for n, tn in enumerate(times):
            k = int(np.searchsorted(T, tn).clip(0, len(T) - 1))
            tk.append((f"{FR}/tk_{key}_{n:04d}.png", w, h, q[k], TCAM, [(R[::10], GREY, 2.4, .95, False), (P[:k + 1:5], col, 3.4, .95, False)], [(P[k], col, 5)]))
    N = len(times); sel = [N - 60, 2 * N - 60] if test else range(len(tk)); run([tk[i] for i in sel], 2)
    f1, f2, f3 = font("seguisb.ttf", 32), font("consola.ttf", 22), font("segoeui.ttf", 19)
    def compose(n):
        im = Image.new("RGB", (2 * w, h + 140), "white"); dr = ImageDraw.Draw(im); k = int(np.searchsorted(T, times[n]).clip(0, len(T) - 1))
        for c, (key, lab, col) in enumerate(S):
            im.paste(unsmudge(contact(Image.open(f"{FR}/tk_{key}_{n:04d}.png"), TCAM, w, h)), (c * w, 90)); err = 1e3 * np.linalg.norm(Z[key + "_tcp"][k] - Z[key + "_ref"][k])
            dr.rectangle([c * w + 36, 40, c * w + 44, 78], fill=col); dr.text((c * w + 60, 34), lab, font=f1, fill=INK)
            s = f"{err:.1f} mm"; tw = dr.textlength(s, font=f2); dr.text(((c + 1) * w - 40 - tw, 46), s, font=f2, fill=(91, 98, 110))
        dr.line([(w, 30), (w, h + 70)], fill=(225, 229, 235), width=2)
        dr.text((36, h + 104), "Simulation, figure-8 moved to the resting pose, full speed shown 2x slower. True scale. Grey: target path.", font=f3, fill=(91, 98, 110))
        return im
    if test: compose(N - 60).save(W / "tuck_test.png"); return
    last = compose(N - 1)
    encode(itertools.chain((compose(n) for n in range(N)), [last] * (fps * 2)), str(W / "new_pose.mp4"), fps, 21); last.save(W / "new_pose_poster.png")

if __name__ == "__main__":
    {"hero": hero, "replay": replay, "wrist": wrist, "still": still, "tuck": tuck}[JOB]("test" in sys.argv[4:])
