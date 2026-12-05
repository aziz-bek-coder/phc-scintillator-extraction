"""Period scan (M5): the early-photon optimum against the lattice period (light).

The two early-photon optima of M4 (grease, air) keep their fill factor and height while
the period changes (radius scaled with it). Configs are made by scripts/make_m5_configs.py
and run remotely with the ordercheck job at order 7. For every period the job gives the
early-photon objective (derivation 05, eq. 3, tau = 100 ps) and the single-pass extraction
(eq. 2); this script turns both into gains over the bare face on the same angle grid.

The angle grid matters, so the scan is repeated on three grids:
  18 x 4    configs/m5_period_scan.json (all periods; the optimiser's grid)
  36 x 8    configs/m5_period_scan_fine.json and configs/m5_period_scan_fine_edge.json
            (periods near and just above the optima)
  72 x 16   configs/m5_period_scan_dense.json (the optima and the competing periods)
The M4 fine tables (theta 1 deg x phi 5 deg, order 9; results/m4_table_checks.json) give a
fourth value at the two optima.

The figure marks the grating thresholds at normal incidence (lambda = 420 nm):
  a = lambda / n1          first diffracted order inside LYSO appears,
  a = lambda / n2          first diffracted order in the outside medium appears.

Run: python scripts/m5_period_scan.py --run 18x4:<id> --run 36x8:<id> --run 36x8:<id> \
         --run 72x16:<id>
         (reads results/ordercheck/<id>/summary.json, writes results/m5_period_scan.json
         and the figure)
     python scripts/m5_period_scan.py   (figure only, from the committed json)
"""

from __future__ import annotations

import argparse
import json

from phcscint import figstyle as fs
from phcscint import materials as m
from phcscint.provenance import REPO_ROOT, git_commit, save_results

N2 = {"grease": m.N_GREASE, "air": m.N_AIR}
M4_OPTIMUM_UM = {"grease": 0.23396, "air": 0.2324}
M4_TABLES = {"grease": "opt_early_lyso_grease_fine_M9", "air": "opt_early_lyso_air_fine_M9"}
STYLE = {"18x4": ("o-", "C0"), "36x8": ("^-", "C1"), "72x16": ("s-", "C2")}


def best(rows: list[dict]) -> dict:
    return max(rows, key=lambda r: r["gain_early"])


def collect(run: str) -> dict:
    s = json.loads((REPO_ROOT / "results" / "ordercheck" / run / "summary.json").read_text())
    if not s.get("complete"):
        raise SystemExit(f"run {run} is not complete")
    (order,) = s["orders"]
    media: dict[str, list] = {"grease": [], "air": []}
    for d in s["designs"]:
        medium = d["label"].split("_a")[0]  # labels <medium>_a<period>
        v, bare = d["by_order"][str(order)], d["bare_same_grid"]
        media[medium].append(
            {
                "period_um": d["layer"]["period_um"],
                "radius_um": d["layer"]["radius_um"],
                "height_um": d["layer"]["height_um"],
                "gain_early": v["early"] / bare["early"] - 1,
                "gain_single_pass": v["single_pass"] / bare["single_pass"] - 1,
            }
        )
    return {"runs": [run], "order": order, "grid": s["grid"], "tau_ps": s["tau_ps"],
            "max_energy_error": s["max_energy_error"], "media": media}  # fmt: skip


def merge(scans: list[dict]) -> dict:
    """One scan from several runs on the same grid and order (periods sorted)."""
    if len({(s["order"], json.dumps(s["grid"])) for s in scans}) != 1:
        raise SystemExit("runs of one grid differ in grid or order")
    media = {k: sorted((r for s in scans for r in s["media"][k]), key=lambda r: r["period_um"])
             for k in scans[0]["media"]}  # fmt: skip
    return {
        **scans[0],
        "runs": [r for s in scans for r in s["runs"]],
        "max_energy_error": max(s["max_energy_error"] for s in scans),
        "media": media,
        "best_early": {k: best(rows) for k, rows in media.items() if rows},
    }


def m4_tables() -> dict:
    t = json.loads((REPO_ROOT / "results" / "m4_table_checks.json").read_text())
    by_label = {x["label"]: x for x in t["tables"]}
    out = {}
    for medium, label in M4_TABLES.items():
        x = by_label[label]
        out[medium] = {
            "label": label,
            "lut_run": x["lut_run"],
            "period_um": x["layer"]["period_um"],
            "gain_early": x["gain_vs_flat"]["E100"] - 1,
            "gain_single_pass": x["gain_vs_flat"]["eta1"] - 1,
        }
    return out


def plot(data: dict) -> None:
    lam, n1 = m.LYSO.wavelength_um, m.LYSO.n
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 4.2, nrows=2, ncols=2, sharex=True)
    colors = dict(zip(STYLE, fs.sequential(len(STYLE)), strict=True))
    for col, medium in enumerate(("grease", "air")):
        for row, key in enumerate(("gain_early", "gain_single_pass")):
            ax = axes[row, col]
            for name, scan in data["scans"].items():
                rows = scan["media"][medium]
                g = scan["grid"]
                ax.plot([r["period_um"] for r in rows], [100 * r[key] for r in rows],
                        marker=STYLE[name][0][0], color=colors[name], ms=3.5, lw=0.9,
                        label=rf"{g['n_theta']} $\times$ {g['n_phi']} angle grid")  # fmt: skip
            t = data["m4_fine_tables"][medium]
            ax.plot(t["period_um"], 100 * t[key], "*", color=fs.DESIGNS["early"][1], ms=9,
                    mec=fs.INK, mew=0.4, ls="none",
                    label=r"M4 optimum, fine table (1$^\circ \times$ 5$^\circ$)")  # fmt: skip
            for x, txt in ((lam / n1, r"$\lambda/n_1$"), (lam / N2[medium], r"$\lambda/n_2$")):
                if x < 0.6:
                    fs.reference_line(ax, x=x)
                    ax.text(x, 0.03, " " + txt, transform=ax.get_xaxis_transform(),
                            fontsize=7, color=fs.MUTED)  # fmt: skip
            fs.zero_line(ax)
            if row == 1:
                ax.set_xlabel(r"lattice period $a$ ($\mu$m)")
        axes[0, col].set_title(f"LYSO → {medium} ($n_2$ = {N2[medium]})")
    axes[0, 0].set_ylabel("early-photon gain (%)")
    axes[1, 0].set_ylabel("single-pass gain (%)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=4)
    fs.panel_labels(axes)
    runs = ", ".join(r for s in data["scans"].values() for r in s["runs"])
    fs.save(fig, "m5_period_scan", f"ordercheck runs {runs}, order {data['order']}; "
            "results/m5_period_scan.json; scripts/m5_period_scan.py")  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", default=[],
                    help="<grid>:<ordercheck run id>, grid one of 18x4, 36x8, 72x16")  # fmt: skip
    args = ap.parse_args()
    print(f"commit {git_commit()}")
    if args.run:
        by_grid: dict[str, list] = {}
        for spec in args.run:
            name, run = spec.split(":")
            by_grid.setdefault(name, []).append(collect(run))
        scans = {k: merge(by_grid[k]) for k in STYLE if k in by_grid}
        for name, scan in scans.items():
            g = scan["grid"]
            if name != f"{g['n_theta']}x{g['n_phi']}":
                raise SystemExit(f"{name}: run {scan['runs']} has grid {g}")
        (order,) = {s["order"] for s in scans.values()}
        data = {"order": order, "scans": scans, "m4_fine_tables": m4_tables()}
        print(save_results("m5_period_scan", data).relative_to(REPO_ROOT))
    else:
        data = json.loads((REPO_ROOT / "results" / "m5_period_scan.json").read_text())
    for name, scan in data["scans"].items():
        for medium, b in scan["best_early"].items():
            print(f"{name}: {medium}: best early gain {100 * b['gain_early']:+.2f} % "
                  f"at a = {b['period_um']} um")  # fmt: skip
    plot(data)


if __name__ == "__main__":
    main()
