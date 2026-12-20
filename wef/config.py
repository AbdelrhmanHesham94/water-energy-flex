"""Default parameters.

Only the desalination capacity comes from a public source (Formentera RO plant,
7,000 m3/day after the 2016-2018 upgrade, per the concession holder's project page).
Everything else is an engineering assumption chosen to be plausible, and is meant
to be replaced by site measurements (see MEASUREMENT_PLAN.md).
"""

SITE = dict(name="Formentera (illustrative)", lat=38.70, lon=1.45)

RO = dict(
    q_max=7000 / 24,      # m3/h, plant capacity (public figure)
    q_min_frac=0.35,      # minimum production as share of q_max (membrane care, assumption)
    ramp_frac=0.25,       # max change per hour as share of q_max (assumption)
    sec=3.5,              # kWh/m3, specific energy of SWRO with energy recovery (assumption)
)

PRODUCT_TANK = dict(v_max=8000.0, v_min=800.0, v0=4000.0)        # m3 (assumption)
PUMP = dict(q_max=450.0, sec=0.45)                                 # m3/h, kWh/m3 (assumption)
SERVICE_TANK = dict(v_max=6000.0, v_min=1800.0, v0=3600.0)        # m3 (assumption)

DEMAND = dict(daily_m3=6000.0)   # summer day (assumption)
PV = dict(peak_kw=2000.0, losses=0.14, tilt_deg=30.0)  # plant serving the water assets (assumption)

STOCH = dict(n_scen=20, pv_cloud_sd=0.25, demand_sd=0.08, dev_penalty_mult=1.5, seed=7)
