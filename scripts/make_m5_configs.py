"""Write the M5 robustness configs (light; no physics).

restarts: python scripts/make_m5_configs.py restarts [--seed 20261017] [--steps 40]
          Three new starting designs for the early-photon optimisation, drawn by Latin
          hypercube sampling over the same bounds, with the M4 settings otherwise:
          configs/m5_opt_<medium>_early_restarts.json for grease and air. The same
          three starts are used for both media. Distances to the M4 starts are printed
          (in units of the bound widths) to show that the new starts are different.
periods:  python scripts/make_m5_configs.py periods
          Period scan of the two early-photon optima (grease, air): the fill factor and
          the height stay at the optimum, the period runs over PERIODS_UM (dense near
          lambda/n_LYSO = 0.232 um, where both optima sit). Order 7 on the 18 x 4
          optimisation grid, as in the spectral check: configs/m5_period_scan.json.
          --fine near: the periods near both optima (FINE_PERIODS_UM["near"], the M4
          optima included) on a 36 x 8 grid, to tell sharp angular features of the coarse
          grid from real ones: configs/m5_period_scan_fine.json.
          --fine edge: the same check just above the optima, where the coarse early gain
          falls (FINE_PERIODS_UM["edge"]): configs/m5_period_scan_fine_edge.json.
          --fine dense: a 72 x 16 grid, because 36 x 8 still misses the M4 fine table
          of the air optimum by 1.4 points (grease agrees within 0.1): the air periods
          that compete with the optimum and two grease periods
          (configs/m5_period_scan_dense.json).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.stats import qmc

REPO = Path(__file__).resolve().parents[1]
KEYS = ("period_um", "fill", "height_um")


def write(path: Path, obj: dict) -> None:
    path.write_bytes((json.dumps(obj, indent=2) + "\n").encode("utf-8"))  # LF on every OS


def cmd_restarts(args) -> None:
    for medium in ("grease", "air"):
        base = json.loads((REPO / "configs" / f"m4_opt_{medium}_early.json").read_text())
        lo = np.array([base["bounds"][k][0] for k in KEYS])
        hi = np.array([base["bounds"][k][1] for k in KEYS])
        u = qmc.LatinHypercube(d=3, seed=args.seed).random(3)
        starts = np.round(lo + (hi - lo) * u, 3)
        old = np.array(base["starts"])
        for s in starts:
            dist = np.min(np.linalg.norm((old - s) / (hi - lo), axis=1))
            print(f"{medium}: start {s.tolist()}, nearest M4 start at {dist:.2f} bound widths")
        cfg = {
            **base,
            "description": f"M5 robustness: the early-photon optimisation of M4 "
            f"(configs/m4_opt_{medium}_early.json) rerun from three new starts, Latin "
            f"hypercube over the same bounds (seed {args.seed}), {args.steps} Adam steps.",
            "steps": args.steps,
            "starts": starts.tolist(),
        }
        out = REPO / "configs" / f"m5_opt_{medium}_early_restarts.json"
        write(out, cfg)
        print(out.relative_to(REPO))


PERIODS_UM = (0.15, 0.17, 0.19, 0.2, 0.21, 0.22, 0.225, 0.23, 0.235, 0.24, 0.245, 0.25,
              0.26, 0.28, 0.3, 0.35, 0.4, 0.45, 0.5, 0.56)  # fmt: skip


FINE_PERIODS_UM = {
    "near": {
        "grease": (0.19, 0.2, 0.21, 0.22, 0.23, 0.23396, 0.24, 0.25),
        "air": (0.21, 0.22, 0.225, 0.2324, 0.235, 0.24),
    },
    "edge": {"grease": (0.26, 0.28, 0.3), "air": (0.25, 0.26, 0.28, 0.3)},
    "dense": {"grease": (0.22, 0.23396), "air": (0.22, 0.2324, 0.26, 0.28, 0.3, 0.35)},
}


def cmd_periods(args) -> None:
    designs = []
    for medium in ("grease", "air"):
        src = f"configs/m4_lut_opt_early_lyso_{medium}_fine_M9.json"
        lut = json.loads((REPO / src).read_text())["lut"]
        a0, r0 = lut["layer"]["period_um"], lut["layer"]["radius_um"]
        for a in FINE_PERIODS_UM[args.fine][medium] if args.fine else PERIODS_UM:
            layer = {**lut["layer"], "period_um": a, "radius_um": round(r0 * a / a0, 6)}
            designs.append(
                {
                    "lut": {
                        **lut,
                        "layer": layer,
                        "label": f"{medium}_a{a:.{5 if args.fine else 3}f}",
                    }
                }
            )
        print(
            f"{medium}: fill {3.141592653589793 * r0**2 / a0**2:.4f}, "
            f"height {lut['layer']['height_um']} um, optimum period {a0} um ({src})"
        )
    grid = {None: (18, 4), "near": (36, 8), "edge": (36, 8), "dense": (72, 16)}[args.fine]
    grid = {"n_theta": grid[0], "n_phi": grid[1]}
    cfg = {
        "description": "M5 period scan of the two early-photon optima (M4, grease and air): "
        "fill factor and height fixed at the optimum, period varied (radius scaled with "
        + (
            "it). Order 7 on a 36 x 8 grid, periods near the optima only (the M4 optima "
            "included), to check sharp features of the 18 x 4 scan."
            if args.fine == "near"
            else "it). Order 7 on a 36 x 8 grid, periods just above the optima, to check "
            "the fall of the early gain seen on the 18 x 4 scan."
            if args.fine == "edge"
            else "it). Order 7 on a 72 x 16 grid: the M4 optima and the periods that "
            "compete with them on the 36 x 8 grid."
            if args.fine
            else "it). Order 7 on the 18 x 4 optimisation grid, as in the spectral check."
        )
        + " Run with the ordercheck job.",
        "designs": designs,
        "orders": [7],
        "grid": grid,
        "tau_ps": 100,
        "lz_um": 20000,
        "n_group": None,
        "chunks": 6,
    }
    out = (
        REPO
        / "configs"
        / {
            None: "m5_period_scan.json",
            "near": "m5_period_scan_fine.json",
            "edge": "m5_period_scan_fine_edge.json",
            "dense": "m5_period_scan_dense.json",
        }[args.fine]
    )
    write(out, cfg)
    print(out.relative_to(REPO), len(designs), "designs")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("restarts")
    r.add_argument("--seed", type=int, default=20261017)
    r.add_argument("--steps", type=int, default=40)
    sub.add_parser("periods").add_argument("--fine", choices=("near", "edge", "dense"))
    args = ap.parse_args()
    {"restarts": cmd_restarts, "periods": cmd_periods}[args.cmd](args)


if __name__ == "__main__":
    main()
