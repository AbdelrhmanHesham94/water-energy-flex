"""Run the case study: baseline vs optimised schedule, flexibility envelope, and the value of
planning under uncertainty (equation 2), for each day of a price series.

    python run_demo.py --fetch 2025-07-14 2025-07-20     # download Spanish day-ahead prices (Energy-Charts)
    python run_demo.py --prices data/raw/prices.csv      # use a local CSV (date, hour_local, eur_per_mwh)
    python run_demo.py --illustrative                    # stylised price curve, no download
"""
import argparse, datetime as dt, json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from wef import config as C
from wef import data, model

cfg = {k: getattr(C, k) for k in ("RO", "PRODUCT_TANK", "PUMP", "SERVICE_TANK", "STOCH")}

ap = argparse.ArgumentParser()
g = ap.add_mutually_exclusive_group()
g.add_argument("--fetch", nargs=2, metavar=("START", "END"))
g.add_argument("--prices", default="data/raw/es_day_ahead_2025-07-14_20.csv")
g.add_argument("--illustrative", action="store_true")
ap.add_argument("--plot-day", default="2025-07-15")
args = ap.parse_args()

if args.illustrative:
    days, source = {"illustrative": data.illustrative_prices()}, "illustrative price curve (not market data)"
    args.plot_day = "illustrative"
elif args.fetch:
    days, source = data.fetch_energy_charts_prices(*args.fetch), f"Spanish day-ahead prices {args.fetch[0]} to {args.fetch[1]}"
else:
    days, source = data.load_prices_csv(args.prices), f"Spanish day-ahead prices from {Path(args.prices).name}"

dem = data.demand_profile(C.DEMAND["daily_m3"])
out = Path("results"); out.mkdir(exist_ok=True)
H = np.arange(24)

def pv_for(day):
    doy = 196 if day == "illustrative" else dt.date.fromisoformat(day).timetuple().tm_yday
    off = None if day == "illustrative" else 2  # Spanish summer time, UTC+2
    return data.clear_sky_pv(C.SITE["lat"], C.SITE["lon"], doy, C.PV["peak_kw"], C.PV["losses"], C.PV["tilt_deg"], off)

def metrics(r, pv):
    E = r["P"].sum(); solar = pv > 0.25 * pv.max()
    return dict(energy_kwh=float(E), grid_kwh=float(r["g"].sum()), cost_eur=float(r["cost"]),
                pv_kwh_used=float(np.minimum(r["P"], pv).sum()), solar_hours_kwh=float(r["P"][solar].sum()))

per_day, keep = {}, {}
for day, price in sorted(days.items()):
    pv = pv_for(day)
    base, opt = model.baseline_rule(cfg, price, pv, dem), model.deterministic(cfg, price, pv, dem)
    lo_t, hi_t = model.flexibility_envelope(cfg, price, pv, dem)
    lo_e, hi_e = model.flexibility_envelope(cfg, price, pv, dem, eps=0.05)
    pv_s, dem_s, prob = model.scenarios(cfg, pv, dem)
    mean = model.deterministic(cfg, price, pv_s.mean(0), dem_s.mean(0))
    det_eval = model.stochastic_day_ahead(cfg, price, pv_s, dem_s, prob, fixed_pda=mean["g"])
    sto = model.stochastic_day_ahead(cfg, price, pv_s, dem_s, prob)
    per_day[day] = dict(mean_price=float(price.mean()), baseline=metrics(base, pv), optimised=metrics(opt, pv),
                        tech_band_kw=float((hi_t - lo_t).mean()), econ_band_kw=float((hi_e - lo_e).mean()),
                        exp_cost_mean_plan=det_eval["objective"], exp_cost_stoch_plan=sto["objective"])
    keep[day] = (price, pv, base, opt, lo_t, hi_t, lo_e, hi_e)

def tot(which, k): return sum(d[which][k] for d in per_day.values())
B, O = (dict(cost=tot(w, "cost_eur"), energy=tot(w, "energy_kwh"), grid=tot(w, "grid_kwh"),
             pv=tot(w, "pv_kwh_used"), solar=tot(w, "solar_hours_kwh")) for w in ("baseline", "optimised"))
vss = sum(d["exp_cost_mean_plan"] - d["exp_cost_stoch_plan"] for d in per_day.values())
summary = dict(
    prices=source, pv="clear-sky model, 2 MWp, local clock (UTC+2)", days=len(per_day),
    totals=dict(baseline_cost_eur=round(B["cost"]), optimised_cost_eur=round(O["cost"]),
                cost_reduction_pct=round(100 * (1 - O["cost"] / B["cost"]), 1),
                baseline_grid_mwh=round(B["grid"] / 1000, 1), optimised_grid_mwh=round(O["grid"] / 1000, 1),
                baseline_pv_share=round(B["pv"] / B["energy"], 3), optimised_pv_share=round(O["pv"] / O["energy"], 3),
                baseline_solar_hours_share=round(B["solar"] / B["energy"], 3),
                optimised_solar_hours_share=round(O["solar"] / O["energy"], 3),
                mean_technical_band_kw=round(np.mean([d["tech_band_kw"] for d in per_day.values()])),
                mean_economic_band_kw=round(np.mean([d["econ_band_kw"] for d in per_day.values()])),
                value_of_stochastic_solution_eur=round(vss, 1),
                vss_pct_of_expected_cost=round(100 * vss / sum(d["exp_cost_mean_plan"] for d in per_day.values()), 2)),
    per_day={k: dict(mean_price=round(v["mean_price"], 1), baseline_cost=round(v["baseline"]["cost_eur"], 1),
                     optimised_cost=round(v["optimised"]["cost_eur"], 1)) for k, v in per_day.items()},
)
(out / "summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary, indent=2))

day = args.plot_day if args.plot_day in keep else sorted(keep)[0]
price, pv, base, opt, lo_t, hi_t, lo_e, hi_e = keep[day]
plt.rcParams.update({"font.family": "serif", "font.size": 9})
fig, ax = plt.subplots(3, 1, figsize=(7, 7.5), sharex=True)
ax[0].set_title(f"{day}: water-system power, PV and day-ahead price", fontsize=9)
ax[0].fill_between(H, pv, step="mid", color="0.85", label="PV output (clear-sky model)")
ax[0].step(H, base["P"], where="mid", color="0.5", ls="--", label="Baseline rule")
ax[0].step(H, opt["P"], where="mid", color="k", label="Optimised")
ax[0].set_ylabel("Power (kW)"); ax[0].legend(frameon=False, fontsize=8, loc="upper left")
a2 = ax[0].twinx(); a2.plot(H, price, color="0.3", lw=0.8, ls=":"); a2.set_ylabel("Price (EUR/MWh, dotted)")
ax[1].plot(range(25), opt["v1"], color="k", label="Product tank (optimised)")
ax[1].plot(range(25), opt["v2"], color="0.5", label="Service tank (optimised)")
ax[1].plot(range(25), base["v1"], color="k", ls="--", lw=0.8, label="Product tank (baseline)")
ax[1].set_ylabel("Volume (m$^3$)"); ax[1].legend(frameon=False, fontsize=8)
ax[2].fill_between(H, lo_t, hi_t, step="mid", color="0.88", label="Technical interval (all limits)")
ax[2].fill_between(H, lo_e, hi_e, step="mid", color="0.65", label="Economic interval (+5% cost)")
ax[2].step(H, opt["P"], where="mid", color="k", label="Optimised schedule")
ax[2].set_ylabel("Power (kW)"); ax[2].set_xlabel("Hour of day (local time)"); ax[2].legend(fontsize=8, loc="upper right", framealpha=0.9)
fig.tight_layout(); fig.savefig(out / "schedule_and_flexibility.png", dpi=200)
print("Figure saved to", out / "schedule_and_flexibility.png")
