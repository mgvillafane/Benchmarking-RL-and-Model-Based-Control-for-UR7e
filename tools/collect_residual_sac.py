"""Gather residual SAC validation curves and paired evaluations into data/ (usage: collect_residual_sac.py PROJECT_CHECKOUT)."""
import csv, pathlib, re, sys
R = pathlib.Path(sys.argv[1]) / "residual_sac"; D = pathlib.Path(__file__).resolve().parents[1] / "data"
with open(D / "residual_sac_learning.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["task", "seed", "steps", "failures", "shared_cost", "rmse_mm", "tilt_rms_deg"])
    for p in sorted((R / "models/tracking").glob("*/sac_seed*_validation.csv")):
        for r in csv.DictReader(open(p)): w.writerow([p.parent.name.split("_")[0], re.search(r"seed(\d)", p.name)[1], r["transitions"], r["failures"], r["ppo_episode_cost"], r["ee_rmse_mm"], r["ori_rms_deg"]])
E = sorted((R / "reports").glob("tracking_*/episodes.csv"))
if E:
    with open(D / "residual_sac_runs.csv", "w", newline="") as f:
        w = csv.writer(f); K = ["case_id", "scenario", "speed", "plant_index", "failed", "ee_rmse_mm", "ee_peak_mm", "ori_rms_deg", "ppo_episode_cost"]; w.writerow(["task", "seed", "network"] + K)
        for p in E:
            task, seed, net = re.fullmatch(r"tracking_(\w+)_seed(\d)_(selected|final)", p.parent.name).groups()      # selected: best on validation; final: last step
            for r in csv.DictReader(open(p)): w.writerow([task, seed, net] + [r[k] for k in K])
