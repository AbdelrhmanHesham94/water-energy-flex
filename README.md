# water-energy-flex

A small, open model of how much electricity an island water system can shift in time.
It covers one reverse osmosis (RO) desalination plant, a product-water tank, a
distribution pumping station and an elevated service tank, scheduled hour by hour
against PV output and day-ahead electricity prices.

I wrote it as a starting point for the TERRA-MED UDG1 PhD topic (energy flexibility of
integrated urban water systems, Formentera living lab). It is deliberately simple:
linear, one day, one plant. Its job is to show the structure of the problem and to
make clear which measurements would turn it into a site model
(see [MEASUREMENT_PLAN.md](MEASUREMENT_PLAN.md)).

## What it computes

1. **Baseline rule.** RO runs flat at the average demand rate and the pump follows demand,
   which is roughly how a utility runs when electricity timing is ignored.
2. **Optimised schedule.** A linear programme that minimises the cost of grid energy while
   meeting demand, tank limits, the RO minimum load and ramp limits. The tank balance is

   V(k,t+1) = V(k,t) + Δt · (Q_in(k,t) − Q_out(k,t)),  V_min(k) ≤ V(k,t) ≤ V_max(k)

3. **Flexibility envelope.** For every hour, the lowest and highest power the water system
   can take while every other hour stays feasible (technical interval), and the same band
   when the daily cost may rise by at most 5% (economic interval).
4. **Planning under uncertainty.** A two-stage stochastic day-ahead problem with 20 PV and
   demand scenarios:

   min Σ_t c_t P_DA(t) + Σ_s π_s Σ_t λ_t |P_s(t) − P_DA(t)|

   compared with a plan built on the mean forecast (value of the stochastic solution).

## Results: one week of real Spanish prices (14 to 20 July 2025)

Prices are the Spanish day-ahead market prices for 14 to 20 July 2025 (hourly, local time),
retrieved through the Energy-Charts API. The weekend includes hours at zero or slightly
negative prices. PV is a clear-sky model of a 2 MWp array at Formentera's location, on the
local clock; demand is a stylised 6,000 m³/day summer profile; the desalination capacity is the
plant's public figure of 7,000 m³/day. All other parameters are assumptions listed in
`wef/config.py`.

| Week total | Baseline rule | Optimised |
|---|---|---|
| Energy cost | €9,510 | €7,878 (−17%) |
| Grid import | 95.8 MWh | 92.9 MWh |
| Share of water-system load met by PV | 42% | 48% |
| Share of energy used in solar hours | 42% | 52% |

* The saving is between 13% and 30% on every day of the week, with the largest share on the
  weekend, when midday prices fell to zero.
* Average width of the hourly flexibility band: about 870 kW (technical) and 710 kW
  (economic, +5% cost), against a peak load of about 1.2 MW.
* With 20 PV and demand scenarios per day, the stochastic plan lowers the expected cost by
  about €67 over the week (0.7%) compared with a plan built on the mean forecast. The tanks
  already absorb most forecast error in this setting, so the value of stochastic planning will
  depend on how full the tanks run in peak season, which needs real level data.

![schedule](results/schedule_and_flexibility.png)

The prices are real; the plant, tank and demand figures are not yet Formentera's. The results
show how the method works, not what the site can achieve. Swapping in measured data is what
[MEASUREMENT_PLAN.md](MEASUREMENT_PLAN.md) is for.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_demo.py --fetch 2025-07-14 2025-07-20   # download the same week of Spanish prices
python run_demo.py --illustrative                  # stylised price curve, no download
```

The price series itself is not stored here: Energy-Charts limits most bidding zones to private
and internal use, so `--fetch` downloads it on your machine. `wef/data.py` also has
`fetch_omie_day()` for OMIE's own files and `fetch_pvgis_hourly()` for PVGIS hourly PV output
at the site; those two follow the providers' public formats but have not been tested yet.

## Layout

```
wef/config.py   parameters and their sources
wef/data.py     clear-sky PV, demand profile, price loading and download (Energy-Charts, OMIE, PVGIS)
wef/lp.py       small LP builder on scipy's HiGHS solver
wef/model.py    baseline rule, optimised schedule, flexibility envelope, stochastic problem
run_demo.py     runs everything and writes results/
```

## Next steps

* Replace the clear-sky PV with measured PV or satellite irradiance for the same week.
* Replace assumed parameters with Formentera measurements (tank geometry, pump curves,
  RO train limits and specific energy).
* Several RO trains with on/off decisions (mixed-integer), flushing and minimum run times.
* Pressure limits at critical nodes from a hydraulic model (for example EPANET via WNTR).
* Joint scenarios of heat, visitors and PV (copulas) and an intraday MPC layer.

## Licence

MIT
