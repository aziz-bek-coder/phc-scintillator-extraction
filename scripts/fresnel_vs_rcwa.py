"""Flat interface: analytic Fresnel vs torcwa zero-order RCWA (derivation 02, 2g).

Produces results/m1_fresnel_vs_rcwa.json and docs/figures/m1_fresnel_vs_rcwa.pdf/.png.
Run: python scripts/fresnel_vs_rcwa.py
"""

from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import numpy as np  # noqa: E402

from phcscint import analytic  # noqa: E402
from phcscint import figstyle as fs  # noqa: E402
from phcscint.fresnel import brewster_angle, fresnel_power  # noqa: E402
from phcscint.materials import BGO, LYSO, N_AIR, N_GREASE  # noqa: E402
from phcscint.provenance import git_commit, save_results  # noqa: E402
from phcscint.rcwa import flat_interface_sweep  # noqa: E402

PAIRS = [
    ("LYSO -> air", LYSO.n, N_AIR, LYSO.wavelength_um),
    ("LYSO -> grease", LYSO.n, N_GREASE, LYSO.wavelength_um),
    ("BGO -> air", BGO.n, N_AIR, BGO.wavelength_um),
]
N_THETA = 181  # 0.5 deg steps


def main() -> None:
    print(f"commit {git_commit()}")
    thetas = np.radians(np.linspace(0.0, 89.5, N_THETA))
    summary = []
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.4, ncols=len(PAIRS), sharey=True)
    axes = axes[0]
    for ax, (name, n1, n2, lam) in zip(axes, PAIRS, strict=True):
        Rs, Rp, Ts, Tp = fresnel_power(n1, n2, thetas)
        rc = flat_interface_sweep(n1, n2, lam, thetas, phi=math.radians(20.0))
        dev = {
            "R_s": float(np.max(np.abs(rc["R_s"] - Rs))),
            "R_p": float(np.max(np.abs(rc["R_p"] - Rp))),
            "T_s": float(np.max(np.abs(rc["T_s"] - Ts))),
            "T_p": float(np.max(np.abs(rc["T_p"] - Tp))),
            "cross_pol_max": float(max(np.max(rc[k]) for k in ("R_sp", "R_ps", "T_sp", "T_ps"))),
            "R_plus_T_minus_1_max": float(
                max(
                    np.max(np.abs(rc["R_s"] + rc["T_s"] - 1)),
                    np.max(np.abs(rc["R_p"] + rc["T_p"] - 1)),
                )
            ),
        }
        # geometric escape fraction from RCWA: indicator(T>0) integrated over hemisphere
        w = 0.5 * np.sin(thetas)
        unpol = 0.5 * (rc["T_s"] + rc["T_p"])
        eta_geom_rcwa = float(np.trapezoid((unpol > 0).astype(float) * w, thetas))
        eta_fresnel_rcwa = float(np.trapezoid(unpol * w, thetas))
        eta_1 = analytic.escape_fraction_one_face(n1, n2)
        row = {
            "case": name,
            "n1": n1,
            "n2": n2,
            "wavelength_um": lam,
            "R_normal_incidence": float(Rs[0]),
            "brewster_deg": math.degrees(brewster_angle(n1, n2)),
            "critical_deg": math.degrees(analytic.critical_angle(n1, n2)),
            "max_abs_dev_rcwa_vs_fresnel": dev,
            "eta_1_analytic": eta_1,
            "eta_1_geometric_from_rcwa_grid": eta_geom_rcwa,
            "eta_1_fresnel_weighted_from_rcwa_grid": eta_fresnel_rcwa,
            "n_theta": N_THETA,
        }
        summary.append(row)
        print(
            f"{name:16s} R(0)={Rs[0]:.4f} thetaB={row['brewster_deg']:.2f} "
            f"thetaC={row['critical_deg']:.2f}  max|dev|={max(dev.values()):.2e}  "
            f"eta1={100 * eta_1:.3f}%  eta1(grid,T>0)={100 * eta_geom_rcwa:.3f}%  "
            f"eta1^F(grid)={100 * eta_fresnel_rcwa:.3f}%"
        )
        deg = np.degrees(thetas)
        for y, ls, lab in ((Rs, "-", "$R_s$"), (Rp, "--", "$R_p$"), (Ts, "-", "$T_s$"),
                           (Tp, "--", "$T_p$")):  # fmt: skip
            pol = {"-": "s", "--": "p"}[ls]
            ax.plot(deg, y, color=fs.INK, ls=ls, lw=0.9,
                    label=f"Fresnel, {pol} polarisation" if "R" in lab else None)  # fmt: skip
        for i, k in enumerate(("R_s", "R_p", "T_s", "T_p")):
            ax.plot(deg[::6], rc[k][::6], "o", ms=3, mfc="none", mew=0.7,
                    color=fs.DESIGNS["reference"][1],
                    label="RCWA, zeroth order" if i == 0 else None)  # fmt: skip
        ax.text(5, Ts[0] - 0.06, "$T$", va="top")
        ax.text(5, Rs[0] + 0.04, "$R$", va="bottom")
        fs.reference_line(ax, x=row["critical_deg"])
        ax.text(row["critical_deg"], 0.5, r" $\theta_c$", color=fs.MUTED, fontsize=7)
        medium = name.replace("->", "→")
        right = row["critical_deg"] < 45  # put the label where the panel is empty
        ax.text(0.97 if right else 0.05, 0.8 if right else 0.5,
                f"{medium}\n$n_1$ = {n1}, $n_2$ = {n2}", fontsize=7, transform=ax.transAxes,
                ha="right" if right else "left", va="center")  # fmt: skip
        ax.set_xlabel(r"angle of incidence $\theta$ (deg)")
        ax.set_xlim(0, 90)
        ax.set_ylim(-0.02, 1.02)
    axes[0].set_ylabel("power coefficient")
    axes[-1].legend(loc="center right", bbox_to_anchor=(1.0, 0.36))
    fs.panel_labels(axes)
    fs.save(fig, "m1_fresnel_vs_rcwa", "scripts/fresnel_vs_rcwa.py (torcwa, flat layer)")
    path = save_results("m1_fresnel_vs_rcwa", {"azimuth_deg": 20.0, "cases": summary})
    print(f"saved {path}")


if __name__ == "__main__":
    main()
