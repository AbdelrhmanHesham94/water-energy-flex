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

## Results of the bundled example

Illustrative summer day: stylised Iberian price curve with a solar dip (not market data),
clear-sky PV of a 2 MWp array at Formentera's latitude, 6,000 m³/day of demand and the
plant's public capacity of 7,000 m³/day. Other parameters are assumptions listed in
`wef/config.py`.

| | Baseline rule | Optimised |
|---|---|---|
| Energy cost of the day | €1,426 | €1,130 (−21%) |
| Grid import | 13.6 MWh | 12.2 MWh |
| Share of water-system load met by PV | 43% | 48% |
| Share of energy used in solar hours | 43% | 51% |

* Average width of the flexibility band: about 870 kW (technical) and 710 kW (economic, +5% cost),
  against a peak load of about 1.2 MW.
* With 20 scenarios, the stochastic plan lowers the expected cost by only about €6 (0.4%)
  compared with the mean-forecast plan. In this setting the tanks already absorb most of the
  forecast error, which is itself a useful finding: the value of stochastic planning will
  depend on how full the tanks run in peak season, which needs real level data.

![schedule](results/schedule_and_flexibility.png)

These numbers come from assumed parameters and an illustrative price curve. They show how
the method works, not what Formentera can achieve.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_demo.py                     # bundled illustrative day
python run_demo.py --omie 20250715     # real OMIE Spanish day-ahead prices for that date
```

`wef/data.py` also has `fetch_pvgis_hourly()` for PVGIS hourly PV output at the site.
The OMIE and PVGIS download functions follow the providers' public file and API formats
but were not tested from the machine where the example was produced.

## Layout

```
wef/config.py   parameters and their sources
wef/data.py     clear-sky PV, demand and price profiles, OMIE and PVGIS download
wef/lp.py       small LP builder on scipy's HiGHS solver
wef/model.py    baseline rule, optimised schedule, flexibility envelope, stochastic problem
run_demo.py     runs everything and writes results/
```

## Next steps

* Replace assumed parameters with Formentera measurements (tank geometry, pump curves,
  RO train limits and specific energy).
* Several RO trains with on/off decisions (mixed-integer), flushing and minimum run times.
* Pressure limits at critical nodes from a hydraulic model (for example EPANET via WNTR).
* Joint scenarios of heat, visitors and PV (copulas) and an intraday MPC layer.

## Licence

MIT
