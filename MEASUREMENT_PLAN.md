# Measurement plan for the UDG1 flexibility model (Formentera)

Goal: know, hour by hour, how much electricity the desalination plant, the pumping
stations and the tanks can shift without risking supply, pressure or water quality,
and check that a shift offered to the grid is actually delivered.

## Core variables (needed in year 1)

| # | Variable | Model symbol | Where | Interval | Likely source |
|---|---|---|---|---|---|
| 1 | Tank levels, converted to volume with tank geometry | V(k,t) | product and service tanks | 1–5 min | probably already in SCADA |
| 2 | RO train status, permeate flow, feed pressure, recovery | u, Q_RO | each RO train | 1 min | plant control system |
| 3 | Electrical power of each RO train (high-pressure pump, boosters, energy recovery) | P_RO, specific energy | plant motor control centre | 1 min | new power meters if not logged per train |
| 4 | Pumping station status, flow, head and electrical power | Q_p, P_p | each distribution pumping station | 1 min | flow likely logged; power meters may be new |
| 5 | Pressure at critical nodes (highest and furthest points) | p_n | 3–5 nodes | 5 min | new LoRaWAN pressure loggers |
| 6 | Network inflow and district meter flows (demand) | D(t) | network entry points and districts | 15 min | utility meters |
| 7 | Free chlorine, conductivity and temperature at tank outlets (residence time limits) | quality constraint | tank outlets | 15 min | partly online, partly manual samples |
| 8 | Seawater temperature and salinity at the intake | affects specific energy | RO intake | 15 min | plant instruments |
| 9 | PV output, or irradiance and module temperature | PV(t) | PV plants near the water assets, or one pyranometer | 15 min | plant operator or a new pyranometer |
| 10 | Day-ahead and intraday prices for Spain | c(t) | public market data | 15 min | OMIE (public) |

## Context data (for scenarios and stress tests)

| Variable | Use | Interval | Likely source |
|---|---|---|---|
| Air temperature, humidity, cloud cover | demand and PV forecasts | hourly | weather service |
| Visitor numbers (ferry arrivals, hotel occupancy) | summer demand peaks | daily | island council and port data |
| Island electrical load at the connection point | grid stress hours | 15 min | grid operator, if shared |

## One-off information from the operator (manual)

* Tank geometry and minimum safety volumes.
* Pump curves and efficiency at the operating points used today.
* RO limits: minimum load per train, ramp rate, start-up and flushing procedures, minimum run and stop times, membrane cleaning schedule.
* Current operating rules and the reasons behind them.
* Maintenance and outage logs for the last 2–3 years.

## How the data would be used

1. Months 1–6: build the tank balances and the RO and pump energy models from variables 1–4 and the manual data; check them against one month of logs.
2. Months 6–12: add demand and PV forecasts (6, 9 and context data) and compute the hourly flexibility envelope.
3. Year 2: add pressure and quality limits (5, 7) so the envelope stays deliverable, then test day-ahead plans and an intraday MPC against live data.

Where variables 3 and 5 are missing today, they are the measurements I would ask to add first:
per-train power and critical-node pressure decide how much flexibility is real.
