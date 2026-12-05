"""Redraw the figures of the remote jobs from their merged outputs (light: plotting only).

The remote jobs draw a quick diagnostic figure when they merge. The figures in
docs/figures are redrawn here instead, from the same merged outputs
(results/<job>/<run>/: summary.json, CSVs, lookup tables), in the common style of
phcscint.figstyle. Nothing is recomputed except plotted ratios.

  rcwa_benchmark       RCWA time per solve: laptop (results/m1_rcwa_benchmark.json) and runner
  m2_convergence       Fourier-order convergence of the reference lattice
  m2_lut_reference     coarse lookup tables of the reference lattice, both media
  m3_validation_cdf    Monte Carlo against the analytic CDF, with residuals in sigma
  m3_wall_models_cdf   wrapping models
  m3_reference_cdf     bare face against the reference photonic crystal
  m4_ordercheck        order check of the integrated objectives of the final designs
  m5_spectral          the final designs across the emission band
  optimisation_starts  every gradient run, start to end, with its gain (M4 and M5)

The optimisation histories (step by step) of most runs expired with their artifacts;
the summaries keep start, end and best objective, which is what optimisation_starts shows.

Run: python scripts/redraw_job_figures.py   (needs the run outputs: scripts/data_bundle.py fetch)
"""

from __future__ import annotations

import csv
import json
import math

import matplotlib.ticker
import numpy as np

from phcscint import figstyle as fs
from phcscint.fresnel import unpolarised_transmittance
from phcscint.lut import LUT
from phcscint.provenance import REPO_ROOT

RESULTS = REPO_ROOT / "results"
RUNS = {
    "benchmark": 38798175139,
    "convergence": 38901900762,
    "lut_grease": 38901905525,
    "lut_air": 38901911122,
    "mc_validation": 38902476498,
    "mc_walls": 38902480681,
    "mc_reference": 38903357645,
    "ordercheck": 38949360857,
    "spectral": 39019077411,
}
OPT_RUNS = {  # (objective, medium): [(run, milestone)]
    ("early", "grease"): [(38905901930, "M4"), (39018671447, "M5")],
    ("early", "air"): [(38950528275, "M4"), (39018677264, "M5")],
    ("single_pass", "grease"): [(38905905490, "M4")],
}
MEDIUM_MARKER_FILL = {"grease": "full", "air": "none"}  # filled: grease, open: air


def summary(job: str, run: int) -> dict:
    return json.loads((RESULTS / job / str(run) / "summary.json").read_text())


def read_csv(job: str, run: int, name: str) -> tuple[list[str], np.ndarray]:
    with (RESULTS / job / str(run) / name).open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return rows[0], np.array([[float(x) for x in r] for r in rows[1:]])


def medium_of(label: str) -> str:
    return "air" if "air" in label else "grease"


# ------------------------------------------------------------------ RCWA benchmark
def rcwa_benchmark() -> None:
    s = summary("benchmark", RUNS["benchmark"])
    laptop = json.loads((RESULTS / "m1_rcwa_benchmark.json").read_text())
    fig, axes = fs.figure(fs.ONE_COLUMN_IN, 2.5)
    ax = axes[0, 0]
    fw = s["forward"]
    nh = np.array([t["n_harmonics"] for t in fw])
    med = np.array([t["median_s"] for t in fw])
    ax.errorbar(nh, med, yerr=[med - [t["min_s"] for t in fw], [t["max_s"] for t in fw] - med],
                fmt="o-", color=fs.INK, ms=3.5, label="runner, forward solve")  # fmt: skip
    g = s["gradient"]
    ax.plot([(2 * t["order"] + 1) ** 2 for t in g], [t["median_backward_s"] for t in g], "s--",
            color=fs.INK, mfc="none", ms=3.5, label="runner, backward pass")  # fmt: skip
    rows = [r for r in laptop["rows"] if r["dtype"] == "c128"]
    ax.plot([r["n_harmonics"] for r in rows], [r["seconds"] for r in rows], "^:",
            color=fs.MUTED, ms=3.5,
            label="laptop, forward solve\n(placeholder lattice)")  # fmt: skip
    k = s["fit_exponent_time_vs_harmonics"]
    ax.text(0.05, 0.95, rf"$t \propto N^{{{k:.2f}}}$ (runner fit)", transform=ax.transAxes,
            va="top")  # fmt: skip
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([50, 100, 200, 400, 800])
    ax.xaxis.set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel(r"Fourier harmonics $N = (2M+1)^2$")
    ax.set_ylabel("time per solve (s)")
    ax.legend(loc="lower right")
    fs.save(fig, "rcwa_benchmark", f"benchmark run {RUNS['benchmark']}; "
            "results/m1_rcwa_benchmark.json (laptop); scripts/redraw_job_figures.py")  # fmt: skip


# ------------------------------------------------------------------ convergence
def convergence() -> None:
    s = summary("convergence", RUNS["convergence"])
    media = [m["name"] if isinstance(m, dict) else m for m in s["config"]["media"]]
    media = list(dict.fromkeys(r["medium"] for r in s["relative_change"]))
    inc = [tuple(x) for x in s["config"]["incidences_deg"]]
    colors = fs.sequential(len(inc))
    top = max(r["order"] for r in s["relative_change"])
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.6, ncols=len(media), sharey=True)
    for ax, med in zip(axes[0], media, strict=True):
        for (th, ph), c in zip(inc, colors, strict=True):
            sub = sorted((r for r in s["relative_change"] if r["medium"] == med
                          and (r["theta_deg"], r["phi_deg"]) == (th, ph) and r["order"] < top),
                         key=lambda r: r["order"])  # fmt: skip
            rel = [max(r["rel_change_vs_top"], 1e-8) for r in sub]
            ax.semilogy([r["order"] for r in sub], rel, "o-", color=c, ms=3.5,
                        label=rf"$\theta$ = {th:g}$^\circ$, $\phi$ = {ph:g}$^\circ$")  # fmt: skip
        fs.reference_line(ax, y=1e-2)
        ax.text(0.98, 1.15e-2, "1 %", transform=ax.get_yaxis_transform(), ha="right",
                color=fs.MUTED, fontsize=7)  # fmt: skip
        rec = s["recommended_order"][med]["max_rel_0.01"]
        ax.text(0.98, 0.95, f"LYSO → {med}\n1 % reached at $M$ = {rec}", ha="right", va="top",
                transform=ax.transAxes)  # fmt: skip
        ax.set_xlabel(f"Fourier order $M$ (reference: $M$ = {top})")
    axes[0, 0].set_ylabel(r"$|T(M) - T(M_\mathrm{ref})| \,/\, T(M_\mathrm{ref})$")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=5)
    fs.panel_labels(axes)
    fs.save(fig, "m2_convergence", f"convergence run {RUNS['convergence']}; "
            "scripts/redraw_job_figures.py")  # fmt: skip


# ------------------------------------------------------------------ lookup tables
def lut_reference() -> None:
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 4.2, nrows=2, ncols=2)
    for row, key in enumerate(("lut_grease", "lut_air")):
        run = RUNS[key]
        s = summary("lut", run)
        lut = LUT.load(RESULTS / "lut" / str(run) / s["lut_file"])
        cfg = lut.config
        theta_c = math.degrees(math.asin(cfg.n2 / cfg.n1))
        ax = axes[row, 0]
        im = ax.pcolormesh(np.degrees(lut.theta), np.degrees(lut.phi), lut.T.sum(-1).T,
                           vmin=0, vmax=1, cmap="Blues", shading="nearest",
                           rasterized=True)  # fmt: skip
        ax.axvline(theta_c, color=fs.INK, lw=0.6, ls="--")
        ax.text(theta_c, 1.01, r"$\theta_c$", transform=ax.get_xaxis_transform(), ha="center",
                va="bottom", fontsize=7)  # fmt: skip
        ax.set_ylabel(f"LYSO → {medium_of(key)}\n" r"azimuth $\phi$ (deg)")
        ax.set_xlim(0, 90)
        cb = fig.colorbar(im, ax=ax, pad=0.01, aspect=25)
        cb.set_label("total transmission $T$")
        cb.outline.set_linewidth(0.5)
        ax = axes[row, 1]
        th = np.linspace(0.0, math.radians(89.9), 900)
        ax.plot(np.degrees(th), unpolarised_transmittance(cfg.n1, cfg.n2, th), **fs.style("bare"))
        t_phi = np.trapezoid(lut.T.sum(-1), lut.phi, axis=1) / (lut.phi[-1] - lut.phi[0])
        ax.plot(np.degrees(lut.theta), t_phi, **fs.style("reference", label="reference PhC "
                                                         r"(mean over $\phi$)"))  # fmt: skip
        fs.reference_line(ax, x=theta_c)
        ax.set_xlim(0, 90)
        ax.set_ylim(0, 1.05)
        ax.set_ylabel("first-pass transmission $T$")
        if row == 1:
            for a in axes[row]:
                a.set_xlabel(r"polar angle in the crystal $\theta$ (deg)")
    axes[0, 1].legend(loc="lower left")
    fs.panel_labels(axes)
    fs.save(fig, "m2_lut_reference", f"lut runs {RUNS['lut_grease']}, {RUNS['lut_air']} "
            "(order 7, coarse); scripts/redraw_job_figures.py")  # fmt: skip


# ------------------------------------------------------------------ Monte Carlo CDFs
def mc_curves(run: int) -> tuple[dict, np.ndarray, dict[str, np.ndarray]]:
    s = summary("mc", run)
    names, data = read_csv("mc", run, "mc_cdf.csv")
    return s, data[:, 0], {n: data[:, i] for i, n in enumerate(names) if i > 0}


def mc_validation() -> None:
    s, t, curves = mc_curves(RUNS["mc_validation"])
    t_dir = s["pixel"]["direct_transit_ps"]
    cases = [c for c in s["cases"]]
    good = [c for c in cases if not c["name"].startswith("NEGATIVE")]
    neg = [c for c in cases if c["name"].startswith("NEGATIVE")]
    colors = dict(zip([c["name"] for c in good], fs.sequential(len(good)), strict=True))
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 3.0, ncols=2)
    ax, ax_r = axes[0]
    for c in good + neg:
        name = c["name"]
        mc, an = curves[name], curves[f"{name} (analytic)"]
        color = colors.get(name, fs.MUTED)
        label = "negative control (model not valid)" if c in neg else name
        ax.plot(t, mc, color=color, lw=1.0, label=label)
        ax.plot(t[::8], an[::8], "o", color=color, mfc="none", ms=2.5, mew=0.6)
        sig = np.sqrt(np.clip(mc * (1 - mc), 1e-12, None) / c["n_emitted"])
        z = (mc - an) / sig
        sel = t > 0
        ax_r.plot(t[sel], z[sel], color=color, lw=0.8, ls="--" if c in neg else "-")
    ax.plot([], [], "o", color=fs.INK, mfc="none", ms=2.5, label="analytic model")
    for a in (ax, ax_r):
        fs.reference_line(a, x=t_dir)
        a.set_xlim(0, t[-1])
        a.set_xlabel("transport time $t$ (ps)")
    ax.set_ylabel("detected per emitted photon, cumulative")
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3, fontsize=6.5)
    ax_r.axhspan(-2, 2, color=fs.SEQUENTIAL[0], alpha=0.35, lw=0, zorder=0)
    fs.zero_line(ax_r)
    ax_r.set_ylim(-6, 6)
    ax_r.set_ylabel(r"(Monte Carlo $-$ analytic) / $\sigma$")
    ax_r.text(0.98, 0.95, r"band: $\pm 2\sigma$; negative control leaves it", ha="right",
              va="top", transform=ax_r.transAxes, fontsize=7)  # fmt: skip
    fs.panel_labels(axes)
    fs.save(fig, "m3_validation_cdf", f"mc run {RUNS['mc_validation']}; "
            "scripts/redraw_job_figures.py")  # fmt: skip


def mc_two_ranges(name: str, run: int, keys: list[str], styles: dict[str, dict]) -> None:
    s, t, curves = mc_curves(run)
    t_dir = s["pixel"]["direct_transit_ps"]
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.4, ncols=2)
    for ax, xmax in zip(axes[0], (3 * t_dir, t[-1]), strict=True):
        for k in keys:
            ax.plot(t, curves[k], **styles[k])
        fs.reference_line(ax, x=t_dir)
        ax.text(t_dir, 0.97, r" $t_\mathrm{dir}$", transform=ax.get_xaxis_transform(),
                va="top", color=fs.MUTED, fontsize=7)  # fmt: skip
        ax.set_xlim(0, xmax)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("transport time $t$ (ps)")
    axes[0, 0].set_ylabel("detected per emitted photon, cumulative")
    axes[0, 1].legend(loc="lower right")
    fs.panel_labels(axes)
    fs.save(fig, name, f"mc run {run}; scripts/redraw_job_figures.py")


def mc_walls() -> None:
    _, _, curves = mc_curves(RUNS["mc_walls"])
    keys = [k for k in curves if not k.endswith("(analytic)")]
    colors = fs.sequential(len(keys))
    dashes = ["-", "--", "-.", ":", (0, (5, 1, 1, 1, 1, 1))]
    styles = {k: {"color": c, "ls": d, "label": k.replace("rho", "ρ")}
              for k, c, d in zip(keys, colors, dashes, strict=True)}  # fmt: skip
    mc_two_ranges("m3_wall_models_cdf", RUNS["mc_walls"], keys, styles)


def mc_reference() -> None:
    _, _, curves = mc_curves(RUNS["mc_reference"])
    keys = [k for k in curves if not k.endswith("(analytic)")]
    styles = {}
    for k in keys:
        design, medium = (x.strip() for x in k.split(","))
        st = fs.style(fs.design_key(design), label=f"{fs.DESIGNS[fs.design_key(design)][0]}, "
                      f"{medium}")  # fmt: skip
        if medium == "air":
            st["lw"] = 0.8
            st["alpha"] = 0.75
        else:
            st["lw"] = 1.6
        styles[k] = st
    mc_two_ranges("m3_reference_cdf", RUNS["mc_reference"], keys, styles)


# ------------------------------------------------------------------ order check, spectral
def design_marker(label: str) -> dict:
    key = fs.design_key(label)
    _, color, ls, marker = fs.DESIGNS[key]
    med = medium_of(label)
    return {"color": color, "ls": ls, "marker": marker, "ms": 3.5,
            "mfc": color if med == "grease" else "white", "mec": color,
            "label": f"{fs.DESIGNS[key][0]}, {med}"}  # fmt: skip


def ordercheck() -> None:
    s = summary("ordercheck", RUNS["ordercheck"])
    top = max(s["orders"])
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.3, ncols=2, sharey=True)
    for ax, kind, title in zip(axes[0], ("early", "single_pass"),
                               ("early-photon objective", "single-pass extraction"),
                               strict=True):  # fmt: skip
        for d in s["designs"]:
            rc = d.get("rel_change_vs_top", {})
            ms = sorted(int(m) for m in rc)
            ax.semilogy(ms, [max(rc[str(m)][kind], 1e-9) for m in ms], **design_marker(d["label"]))
        ax.set_xlabel(f"Fourier order $M$ (reference: $M$ = {top})")
        ax.set_xticks(sorted(int(m) for m in s["orders"] if int(m) < top))
        ax.minorticks_off()
        ax.text(0.97, 0.95, title, transform=ax.transAxes, ha="right", va="top")
    axes[0, 0].set_ylabel(r"$|J(M) - J(M_\mathrm{ref})| \,/\, J(M_\mathrm{ref})$")
    axes[0, 1].legend(loc="lower left", fontsize=6)
    fs.panel_labels(axes)
    fs.save(fig, "m4_ordercheck", f"ordercheck run {RUNS['ordercheck']}; "
            "scripts/redraw_job_figures.py")  # fmt: skip


def spectral() -> None:
    s = summary("spectral", RUNS["spectral"])
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.4, ncols=2)
    for ax, kind, title in zip(axes[0], ("early", "single_pass"),
                               ("early-photon gain (100 ps)", "single-pass gain"),
                               strict=True):  # fmt: skip
        for d in s["designs"]:
            wl = sorted(float(k) for k in d["by_wavelength"])
            g = [100 * d["by_wavelength"][f"{x:g}"][f"gain_{kind}"] for x in wl]
            ax.plot([1000 * x for x in wl], g, **design_marker(d["label"]))
        fs.zero_line(ax)
        fs.reference_line(ax, x=420)
        ax.set_xlabel("wavelength (nm)")
        ax.set_ylabel(f"{title} (%)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=3, fontsize=6.5)
    fs.panel_labels(axes)
    fs.save(fig, "m5_spectral", f"spectral run {RUNS['spectral']} (order 7, 18 x 4 grid); "
            "scripts/redraw_job_figures.py")  # fmt: skip


# ------------------------------------------------------------------ optimisation runs
def optimisation_starts() -> None:
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 5.6, nrows=3, ncols=3,
                          width_ratios=(1, 1, 0.8))  # fmt: skip
    for row, ((objective, medium), runs) in enumerate(OPT_RUNS.items()):
        key = "early" if objective == "early" else "single_pass"
        color = fs.DESIGNS[key][1]
        ax_f, ax_h, ax_g = axes[row]
        entries = []
        for run, milestone in runs:
            s = summary("optimize", run)
            bare = s["bare_objective_same_grid"]
            for st in s["starts"]:
                gain = st["best_objective"] / bare - 1
                entries.append((milestone, st["start"], st["final"], gain))
        best = max(entries, key=lambda e: e[3])
        for milestone, start, final, _ in entries:
            is_best = (milestone, start) == (best[0], best[1])
            c = color if is_best else fs.MUTED
            marker = "o" if milestone == "M4" else "^"
            for ax, j, fk in ((ax_f, 1, "fill"), (ax_h, 2, "height_um")):
                ax.annotate("", xy=(final["period_um"], final[fk]), xytext=(start[0], start[j]),
                            arrowprops={"arrowstyle": "-|>", "color": c, "lw": 0.7,
                                        "shrinkA": 2, "shrinkB": 2,
                                        "mutation_scale": 6})  # fmt: skip
                ax.plot(start[0], start[j], marker, color=c, mfc="white", ms=3.5, mew=0.7)
                ax.plot(final["period_um"], final[fk], marker, color=c, ms=4)
        order = sorted(entries, key=lambda e: e[3])
        y = np.arange(len(order))
        ax_g.hlines(y, 0, [100 * e[3] for e in order], color=fs.MUTED, lw=0.6)
        for yi, e in zip(y, order, strict=True):
            c = color if e is best else fs.MUTED
            ax_g.plot(100 * e[3], yi, "o" if e[0] == "M4" else "^", color=c, ms=4)
        ax_g.axvline(0, color=fs.INK, lw=0.5)
        ax_g.set_yticks([])
        ax_g.minorticks_off()
        ax_g.xaxis.set_minor_locator(matplotlib.ticker.AutoMinorLocator())
        ax_g.set_xlabel("gain over the bare face (%)" if row == 2 else "")
        name = "early photons" if objective == "early" else "single pass"
        ax_f.set_ylabel(f"{name}, {medium}\nfill factor $f$")
        ax_h.set_ylabel(r"height $h$ ($\mu$m)")
        for ax in (ax_f, ax_h):
            ax.set_xlim(0.15, 1.0)
            if row == 2:
                ax.set_xlabel(r"period $a$ ($\mu$m)")
    from matplotlib.lines import Line2D

    handles = [Line2D([], [], marker="o", color=fs.MUTED, mfc="white", ls="none", ms=3.5,
                      label="start"),
               Line2D([], [], marker="o", color=fs.MUTED, ls="none", ms=4, label="end, M4 run"),
               Line2D([], [], marker="^", color=fs.MUTED, ls="none", ms=4,
                      label="end, M5 restart"),
               Line2D([], [], marker="o", color=fs.DESIGNS["early"][1], ls="none", ms=4,
                      label="best run, design kept")]  # fmt: skip
    fig.legend(handles=handles, loc="outside upper center", ncol=4)
    fs.panel_labels(axes)
    runs = ", ".join(str(r) for v in OPT_RUNS.values() for r, _ in v)
    fs.save(fig, "optimisation_starts", f"optimize runs {runs} (order 5, 18 x 4 grid); "
            "scripts/redraw_job_figures.py")  # fmt: skip


def main() -> None:
    for f in (rcwa_benchmark, convergence, lut_reference, mc_validation, mc_walls, mc_reference,
              ordercheck, spectral, optimisation_starts):  # fmt: skip
        f()


if __name__ == "__main__":
    main()
