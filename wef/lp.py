"""Minimal LP builder on top of scipy.optimize.linprog (HiGHS)."""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

class LP:
    def __init__(self):
        self.n = 0; self.lb = []; self.ub = []; self.c = []
        self.eq = []; self.ub_rows = []   # rows: (dict{idx: coef}, rhs)

    def var(self, size, lb=0.0, ub=np.inf):
        idx = np.arange(self.n, self.n + size)
        self.n += size
        self.lb += list(np.broadcast_to(lb, size)); self.ub += list(np.broadcast_to(ub, size))
        self.c += [0.0] * size
        return idx

    def add_eq(self, terms, rhs):
        self.eq.append((terms, rhs))

    def add_le(self, terms, rhs):
        self.ub_rows.append((terms, rhs))

    def cost(self, idx, coef):
        for i, k in zip(np.atleast_1d(idx), np.broadcast_to(coef, np.size(idx))):
            self.c[i] += k

    @staticmethod
    def _mat(rows, n):
        r, c, v, b = [], [], [], []
        for k, (terms, rhs) in enumerate(rows):
            for i, a in terms.items():
                r.append(k); c.append(i); v.append(a)
            b.append(rhs)
        return coo_matrix((v, (r, c)), shape=(len(rows), n)).tocsr(), np.array(b)

    def solve(self, sense=1.0):
        Ae, be = self._mat(self.eq, self.n) if self.eq else (None, None)
        Au, bu = self._mat(self.ub_rows, self.n) if self.ub_rows else (None, None)
        res = linprog(sense * np.array(self.c), A_ub=Au, b_ub=bu, A_eq=Ae, b_eq=be,
                      bounds=list(zip(self.lb, self.ub)), method="highs")
        if res.status != 0:
            raise RuntimeError(res.message)
        return res
