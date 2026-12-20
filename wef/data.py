"""Input profiles.

* clear_sky_pv(): physics-based clear-sky PV output (no download needed).
* illustrative_prices(): a stylised summer Iberian day-ahead price curve, for the demo only.
* demand_profile(): a stylised diurnal water demand.
* fetch_omie_day() / fetch_pvgis_hourly(): real data, run on a machine with internet access.
"""
import math
import numpy as np

def clear_sky_pv(lat, lon, day_of_year, peak_kw, losses=0.14, tilt_deg=30.0):
    """Hourly PV power (kW) for a south-facing array under clear sky, hours 0..23 local solar time."""
    out = np.zeros(24)
    decl = math.radians(23.45) * math.sin(2 * math.pi * (284 + day_of_year) / 365)
    phi, beta = math.radians(lat), math.radians(tilt_deg)
    for h in range(24):
        omega = math.radians(15 * (h + 0.5 - 12))
        cosz = math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.cos(omega)
        if cosz <= 0:
            continue
        am = 1 / (cosz + 0.50572 * (96.07995 - math.degrees(math.acos(cosz))) ** -1.6364)
        dni = 1361 * 0.7 ** (am ** 0.678)                       # Meinel clear-sky beam
        dhi = 0.1 * dni
        # incidence on a south-facing tilted plane
        cos_inc = (math.sin(decl) * math.sin(phi - beta)
                   + math.cos(decl) * math.cos(omega) * math.cos(phi - beta))
        poa = max(cos_inc, 0) * dni + dhi * (1 + math.cos(beta)) / 2
        out[h] = peak_kw * poa / 1000 * (1 - losses)
    return out

def illustrative_prices():
    """EUR/MWh, stylised summer day with a solar dip (NOT market data)."""
    return np.array([95, 88, 84, 82, 82, 86, 98, 105, 80, 45, 22, 12,
                     8, 8, 10, 18, 40, 80, 120, 145, 150, 135, 118, 104], dtype=float)

def demand_profile(daily_m3):
    shape = np.array([0.55, 0.45, 0.40, 0.40, 0.45, 0.65, 1.00, 1.35, 1.45, 1.35, 1.25, 1.20,
                      1.20, 1.10, 1.00, 0.95, 1.00, 1.15, 1.35, 1.50, 1.45, 1.25, 0.95, 0.75])
    return daily_m3 * shape / shape.sum()

def fetch_omie_day(yyyymmdd, zone="es"):
    """Download OMIE day-ahead marginal prices (EUR/MWh) and return 24 hourly means.
    Handles both hourly files and the 15-minute files used since late 2025."""
    import requests
    url = ("https://www.omie.es/es/file-download?parents%5B0%5D=marginalpdbc"
           f"&filename=marginalpdbc_{yyyymmdd}.1")
    txt = requests.get(url, timeout=30).text
    rows = [r.split(";") for r in txt.splitlines() if r[:4].isdigit()]
    col = 5 if zone == "es" else 4
    vals = np.array([float(r[col]) for r in rows])
    return vals.reshape(24, -1).mean(axis=1)

def fetch_pvgis_hourly(lat, lon, year, peak_kw, tilt_deg=30.0, losses=14):
    """PVGIS hourly PV output (kW) for one year as a pandas Series indexed by UTC time."""
    import requests, pandas as pd
    url = "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc"
    p = dict(lat=lat, lon=lon, startyear=year, endyear=year, pvcalculation=1,
             peakpower=peak_kw, loss=losses, angle=tilt_deg, aspect=0, outputformat="json")
    js = requests.get(url, params=p, timeout=60).json()
    df = pd.DataFrame(js["outputs"]["hourly"])
    df.index = pd.to_datetime(df["time"], format="%Y%m%d:%H%M")
    return df["P"] / 1000.0
