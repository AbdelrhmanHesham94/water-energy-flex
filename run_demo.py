"""Run the demo: baseline vs optimised schedule, flexibility envelope, and the value of
planning under uncertainty (equation 2).

    python run_demo.py                       # illustrative prices, clear-sky PV
    python run_demo.py --omie 20250715       # real OMIE prices for that day (needs internet)
"""
import argparse, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from wef import config as C
from wef import data, model

cfg = {k: getattr(C, k) for k in ("RO", "PRODUCT_TANK", "PUMP", "SERVICE_TANK", "STOCH")}

ap = argparse.ArgumentParser()
ap.add_argument("--omie", help="YYYYMMDD: use OMIE Spanish day-ahead prices for this day")
ap.add_argument("--doy", type=int, default=196, help="day of year for clear-sky PV (196 = 15 July)")
args = ap.parse_args()

price = data.fetch_omie_day(args.omie) if args.omie else data.illustrative_prices()
pv = data.clear_sky_pv(C.SITE["lat"], C.SITE["lon"], args.doy, C.PV["peak_kw"], C.PV["losses"], C.PV["tilt_deg"])
dem = data.demand_profile(C.DEMAND["daily_m3"])
out = Path("results"); out.mkdir(exist_ok=True)
H = np.arange(24); solar = (pv > 0.25 * pv.max())

base = model.baseline_rule(cfg, price, pv, dem)
opt = model.deterministic(cfg, price, pv, dem)
lo_t, hi_t = model.flexibility_envelope(cfg, price, pv, dem)
lo_e, hi_e = model.flexibility_envelope(cfg, price, pv, dem, eps=0.05)

def metrics(r):
    E = r["P"].sum(); self_c = np.minimum(r["P"], pv).sum()
    return dict(energy_kwh=round(E), grid_kwh=round(r["g"].sum()), cost_eur=round(r["cost"], 1),
                pv_share_of_load=round(self_c / E, 3), energy_in_solar_hours=round(r["P"][solar].sum() / E, 3))

# value of the stochastic solution
pv_s, dem_s, prob = model.scenarios(cfg, pv, dem)
mean = model.deterministic(cfg, price, pv_s.mean(0), dem_s.mean(0))
det_eval = model.stochastic_day_ahead(cfg, price, pv_s, dem_s, prob, fixed_pda=mean["g"])
sto = model.stochastic_day_ahead(cfg, price, pv_s, dem_s, prob)

summary = dict(
    data=dict(prices="OMIE " + args.omie if args.omie else "illustrative (not market data)",
              pv="clear-sky model", day_of_year=args.doy),
    baseline=metrics(base), optimised=metrics(opt),
    flexibility=dict(technical_band_mean_kw=round(float((hi_t - lo_t).mean())),
                     economic_band_5pct_mean_kw=round(float((hi_e - lo_e).mean()))),
    uncertainty=dict(n_scenarios=len(prob),
                     expected_cost_mean_value_plan_eur=round(det_eval["objective"], 1),
                     expected_cost_stochastic_plan_eur=round(sto["objective"], 1),
                     value_of_stochastic_solution_eur=round(det_eval["objective"] - sto["objective"], 1),
                     expected_deviation_mean_value_plan_kwh=round(det_eval["exp_abs_dev_kwh"]),
                     expected_deviation_stochastic_plan_kwh=round(sto["exp_abs_dev_kwh"])),
)
(out / "summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))

plt.rcParams.update({"font.family": "serif", "font.size": 9})
fig, ax = plt.subplots(3, 1, figsize=(7, 7.5), sharex=True)
ax[0].fill_between(H, pv, step="mid", color="0.85", label="PV output")
ax[0].step(H, base["P"], where="mid", color="0.5", ls="--", label="Baseline rule")
ax[0].step(H, opt["P"], where="mid", color="k", label="Optimised")
ax[0].set_ylabel("Power (kW)"); ax[0].legend(frameon=False, fontsize=8)
a2 = ax[0].twinx(); a2.plot(H, price, color="0.3", lw=0.8, ls=":"); a2.set_ylabel("Price (EUR/MWh)")
ax[1].plot(range(25), opt["v1"], color="k", label="Product tank (optimised)")
ax[1].plot(range(25), opt["v2"], color="0.5", label="Service tank (optimised)")
ax[1].plot(range(25), base["v1"], color="k", ls="--", lw=0.8, label="Product tank (baseline)")
ax[1].set_ylabel("Volume (m$^3$)"); ax[1].legend(frameon=False, fontsize=8)
ax[2].fill_between(H, lo_t, hi_t, step="mid", color="0.88", label="Technical interval (all limits)")
ax[2].fill_between(H, lo_e, hi_e, step="mid", color="0.65", label="Economic interval (+5% cost)")
ax[2].step(H, opt["P"], where="mid", color="k", label="Optimised schedule")
ax[2].set_ylabel("Power (kW)"); ax[2].set_xlabel("Hour of day"); ax[2].legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(out / "schedule_and_flexibility.png", dpi=200)
print("Figure saved to", out / "schedule_and_flexibility.png")
