"""Desalination + product tank + distribution pump + service tank, hourly over one day.

Equation (1) of the essay is the tank balance; equation (2) is the two-stage
stochastic day-ahead problem solved in `stochastic_day_ahead`.
"""
import numpy as np
from .lp import LP

T = 24

def _water_block(lp, cfg, demand, add_terms=None):
    """Add RO, pump and tank variables/constraints. Returns dict of index arrays and power terms."""
    ro, pt, pu, st = cfg["RO"], cfg["PRODUCT_TANK"], cfg["PUMP"], cfg["SERVICE_TANK"]
    q_ro = lp.var(T, ro["q_min_frac"] * ro["q_max"], ro["q_max"])
    q_p = lp.var(T, 0.0, pu["q_max"])
    v1 = lp.var(T + 1, pt["v_min"], pt["v_max"])
    v2 = lp.var(T + 1, st["v_min"], st["v_max"])
    lp.add_eq({v1[0]: 1}, pt["v0"]); lp.add_eq({v2[0]: 1}, st["v0"])
    for t in range(T):
        # equation (1): V_{k,t+1} = V_{k,t} + dt (Q_in - Q_out), dt = 1 h
        lp.add_eq({v1[t + 1]: 1, v1[t]: -1, q_ro[t]: -1, q_p[t]: 1}, 0.0)
        lp.add_eq({v2[t + 1]: 1, v2[t]: -1, q_p[t]: -1}, -demand[t])
        if t > 0:
            r = ro["ramp_frac"] * ro["q_max"]
            lp.add_le({q_ro[t]: 1, q_ro[t - 1]: -1}, r)
            lp.add_le({q_ro[t - 1]: 1, q_ro[t]: -1}, r)
    # end the day with at least the starting volumes (no borrowing from tomorrow)
    lp.add_le({v1[T]: -1}, -pt["v0"]); lp.add_le({v2[T]: -1}, -st["v0"])
    power = [{q_ro[t]: ro["sec"], q_p[t]: pu["sec"]} for t in range(T)]  # kW
    return dict(q_ro=q_ro, q_p=q_p, v1=v1, v2=v2), power

def _import_block(lp, power, pv):
    """g_t >= P_t - PV_t, g_t >= 0 (grid import, kW). Surplus PV is not paid."""
    g = lp.var(T, 0.0)
    for t in range(T):
        terms = {k: v for k, v in power[t].items()}
        terms[g[t]] = -1.0
        lp.add_le(terms, pv[t])            # g >= P - PV
        cap = {k: -v for k, v in power[t].items()}
        cap[g[t]] = 1.0
        lp.add_le(cap, 0.0)                # g <= P (no export, no dumping at negative prices)
    return g

def deterministic(cfg, price, pv, demand, cost_cap=None, objective=None):
    """Cheapest schedule. With `objective=(t, sense)` it instead max/min-imises water power in hour t
    (flexibility envelope), optionally with total cost <= cost_cap."""
    lp = LP()
    w, power = _water_block(lp, cfg, demand)
    g = _import_block(lp, power, pv)
    if cost_cap is not None:
        lp.add_le({g[t]: price[t] / 1000 for t in range(T)}, cost_cap)
    sense = 1.0
    if objective is None:
        lp.cost(g, price / 1000)
    else:
        t0, sense = objective
        for i, a in power[t0].items():
            lp.cost(i, a)
    res = lp.solve(sense)
    x = res.x
    P = np.array([sum(a * x[i] for i, a in power[t].items()) for t in range(T)])
    out = {k: x[v] for k, v in w.items()}
    out.update(P=P, g=x[g], cost=float(np.dot(price / 1000, x[g])))
    return out

def baseline_rule(cfg, price, pv, demand):
    """Operator-style rule: RO runs flat at the mean demand rate, the pump follows demand."""
    pv = np.asarray(pv)
    ro = cfg["RO"]
    q_ro = np.full(T, max(demand.mean(), ro["q_min_frac"] * ro["q_max"]))
    q_p = demand.copy()
    v1 = cfg["PRODUCT_TANK"]["v0"] + np.concatenate([[0], np.cumsum(q_ro - q_p)])
    P = ro["sec"] * q_ro + cfg["PUMP"]["sec"] * q_p
    g = np.maximum(P - pv, 0)
    return dict(q_ro=q_ro, q_p=q_p, v1=v1, P=P, g=g, cost=float(np.dot(price / 1000, g)))

def flexibility_envelope(cfg, price, pv, demand, eps=None):
    """Hourly band [P_min, P_max] the water system can deliver while meeting all limits.
    eps=None gives the technical interval; eps=0.05 keeps total cost within 5% of the optimum
    (economic interval), following the interval idea of Wu et al. (2024)."""
    cap = None
    if eps is not None:
        cap = deterministic(cfg, price, pv, demand)["cost"] * (1 + eps)
    lo, hi = np.zeros(T), np.zeros(T)
    for t in range(T):
        lo[t] = deterministic(cfg, price, pv, demand, cap, (t, 1.0))["P"][t]
        hi[t] = deterministic(cfg, price, pv, demand, cap, (t, -1.0))["P"][t]
    return lo, hi

def scenarios(cfg, pv_clear, demand_mean):
    s = cfg["STOCH"]; rng = np.random.default_rng(s["seed"])
    n = s["n_scen"]
    cloud = np.clip(1 - np.abs(rng.normal(0, s["pv_cloud_sd"], size=(n, 1)))
                    - np.abs(rng.normal(0, 0.1, size=(n, T))), 0.05, 1.0)
    pv = pv_clear[None, :] * cloud
    dem = demand_mean[None, :] * (1 + rng.normal(0, s["demand_sd"], size=(n, 1)))
    return pv, dem, np.full(n, 1.0 / n)

def stochastic_day_ahead(cfg, price, pv_s, dem_s, prob, fixed_pda=None):
    """Equation (2): min sum_t c_t P^DA_t + sum_s pi_s sum_t lambda_t |P_{s,t} - P^DA_t|.
    P^DA is the first-stage grid schedule; water operation is the second-stage recourse."""
    # imbalance penalty above the energy price, so committing in advance is worth it
    lam = cfg["STOCH"]["dev_penalty_mult"] * np.abs(price) + 10.0
    lp = LP()
    pda = lp.var(T, 0.0)
    if fixed_pda is not None:
        for t in range(T):
            lp.add_eq({pda[t]: 1}, fixed_pda[t])
    lp.cost(pda, price / 1000)
    dev_terms = []
    for s in range(len(prob)):
        w, power = _water_block(lp, cfg, dem_s[s])
        g = _import_block(lp, power, pv_s[s])
        dp, dm = lp.var(T, 0.0), lp.var(T, 0.0)
        for t in range(T):
            lp.add_eq({g[t]: 1, pda[t]: -1, dp[t]: -1, dm[t]: 1}, 0.0)
        lp.cost(dp, prob[s] * lam / 1000); lp.cost(dm, prob[s] * lam / 1000)
        dev_terms.append((dp, dm))
    res = lp.solve()
    x = res.x
    exp_dev = sum(prob[s] * (x[dp] + x[dm]).sum() for s, (dp, dm) in enumerate(dev_terms))
    return dict(pda=x[pda], objective=float(res.fun), exp_abs_dev_kwh=float(exp_dev))
