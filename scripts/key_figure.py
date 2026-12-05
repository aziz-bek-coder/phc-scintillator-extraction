"""Key figure for the technical note (light: plotting only).

Reads the merged Monte Carlo results of the M4 comparison runs (downloaded with gh into
results/mc/<run-id>/ if missing) and draws, per outside medium:
  left:  photons detected by time t relative to the bare face, F(t) / F_bare(t) - 1,
         with 1-sigma bands (binomial, independent samples), for the first 400 ps;
  right: gain in photons detected by 100 ps against gain in photons detected by 5 ns,
         one point per readout, with 1-sigma error bars.
Writes docs/figures/key_figure.pdf/.png (style: phcscint.figstyle) and
results/key_figure.json (the plotted numbers).
Run: python scripts/key_figure.py --run grease:<mc-run-id> --run air:<mc-run-id>
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess

import numpy as np

from phcscint import figstyle as fs
from phcscint.provenance import REPO_ROOT, save_results

BARE = "bare readout"
T_MAX_PS = 400


def fetch(run: str):
    dest = REPO_ROOT / "results" / "mc" / run
    if not (dest / "summary.json").exists():
        subprocess.run(
            ["gh", "run", "download", run, "-n", "mc-result", "-D", str(dest)], check=True
        )
    summary = json.loads((dest / "summary.json").read_text())
    with (dest / "mc_cdf.csv").open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    names = rows[0][1:]
    data = np.array([[float(x) for x in r] for r in rows[1:]])
    return summary, data[:, 0], {n: data[:, i + 1] for i, n in enumerate(names)}


def ratio(f: np.ndarray, n: float, fb: np.ndarray, nb: float) -> tuple[np.ndarray, np.ndarray]:
    """F / F_bare - 1 and its 1-sigma error for independent binomial samples."""
    with np.errstate(divide="ignore", invalid="ignore"):
        r = f / fb
        rel = np.sqrt(f * (1 - f) / n) / f
        relb = np.sqrt(fb * (1 - fb) / nb) / fb
        return r - 1, r * np.hypot(rel, relb)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", nargs="+", required=True, help="medium:mc-run-id")
    args = ap.parse_args()
    panels = [r.split(":", 1) for r in args.run]
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.3 * len(panels), nrows=len(panels), ncols=2,
                          width_ratios=(1.6, 1))  # fmt: skip
    plotted = {}
    for row, (medium, run) in enumerate(panels):
        summary, t, curves = fetch(run)
        cases = {c["name"]: c for c in summary["cases"]}
        t_dir = summary["pixel"]["direct_transit_ps"]
        b = cases[BARE]
        ax = axes[row, 0]
        sel = (t >= 10) & (t <= T_MAX_PS)
        for name, y in curves.items():
            if name == BARE:
                continue
            g, s = ratio(y, cases[name]["n_emitted"], curves[BARE], b["n_emitted"])
            st = fs.style(fs.design_key(name))
            ax.plot(t[sel], 100 * g[sel], **st)
            ax.fill_between(t[sel], 100 * (g - s)[sel], 100 * (g + s)[sel], color=st["color"],
                            alpha=fs.BAND_ALPHA, lw=0)  # fmt: skip
        fs.zero_line(ax)
        for k in (1, 2):
            fs.reference_line(ax, x=k * t_dir)
            label = (" " if k == 1 else f" {k}") + r"$t_\mathrm{dir}$"
            ax.text(k * t_dir, 0.97, label, color=fs.MUTED, fontsize=7, va="top",
                    transform=ax.get_xaxis_transform())  # fmt: skip
        ax.set_xlim(0, T_MAX_PS)
        ax.set_xlabel("transport time $t$ (ps)")
        ax.set_ylabel(f"LYSO → {medium}\n" r"$N(t)/N_\mathrm{bare}(t) - 1$ (%)")
        if row == 0:
            ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93))
        ax = axes[row, 1]
        out = []
        ax.plot(0, 0, marker=fs.DESIGNS["bare"][3], color=fs.INK, ls="none", ms=4)
        ax.annotate("bare", (0, 0), textcoords="offset points", xytext=(4, -9), fontsize=7)
        for name, c in cases.items():
            if name == BARE:
                continue
            e, eb = c["early_yield"]["100"], b["early_yield"]["100"]
            ge, se = ratio(np.array(e["value"]), c["n_emitted"], np.array(eb["value"]),
                           b["n_emitted"])  # fmt: skip
            gt, st = ratio(np.array(c["efficiency_at_t_max"]), c["n_emitted"],
                           np.array(b["efficiency_at_t_max"]), b["n_emitted"])  # fmt: skip
            key = fs.design_key(name)
            _, color, _, marker = fs.DESIGNS[key]
            ax.errorbar(100 * gt, 100 * ge, xerr=100 * st, yerr=100 * se, fmt=marker,
                        color=color, ms=4.5, lw=0.8)  # fmt: skip
            short = {"reference": "reference", "early": "early-photon opt.",
                     "single_pass": "single-pass opt."}[key]  # fmt: skip
            ax.annotate(short, (100 * gt, 100 * ge), textcoords="offset points",
                        xytext=(0, 6), ha="center", fontsize=7)  # fmt: skip
            out.append({"name": name, "lut": c.get("lut"),
                        "gain_E100": float(ge), "sigma_gain_E100": float(se),
                        "gain_5ns": float(gt), "sigma_gain_5ns": float(st),
                        "E100": e, "detected_by_5ns": c["efficiency_at_t_max"],
                        "sigma_5ns": c["efficiency_sigma"]})  # fmt: skip
        fs.zero_line(ax)
        ax.set_xlabel("gain in photons detected by 5 ns (%)")
        ax.set_ylabel("gain by 100 ps (%)")
        ax.margins(x=0.28, y=0.3)
        plotted[medium] = {
            "mc_run": run,
            "mc_merged_at_commit": summary["merged_at_commit"],
            "bare": {"E100": b["early_yield"]["100"], "detected_by_5ns":
                     b["efficiency_at_t_max"], "sigma_5ns": b["efficiency_sigma"]},
            "designs": out,
        }  # fmt: skip
    fs.panel_labels(axes)
    runs = ", ".join(f"{m} {r}" for m, r in panels)
    fs.save(fig, "key_figure", f"Monte Carlo runs {runs}; scripts/key_figure.py")
    print(save_results("key_figure", {"panels": plotted}))


if __name__ == "__main__":
    main()
