"""OLS with Newey-West (HAC) standard errors in plain numpy."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class OLSResult:
    names: list[str]
    coef: np.ndarray
    se: np.ndarray
    t: np.ndarray
    p: np.ndarray
    r2: float
    adj_r2: float
    n: int
    resid: np.ndarray
    fitted: np.ndarray
    index: list

    def table(self):
        return pd.DataFrame({"coef": self.coef, "hac_se": self.se, "t": self.t, "p_value": self.p},
                            index=self.names)

    def predict(self, row):
        return float(sum(self.coef[i] * (1.0 if n == "const" else row[n]) for i, n in enumerate(self.names)))


def ols_hac(y, X, lags=4):
    """y on [const, X]. Newey-West covariance with Bartlett weights and `lags` lags."""
    Xc = np.column_stack([np.ones(len(X)), X.to_numpy(float)])
    yv = y.to_numpy(float)
    n, k = Xc.shape
    XtX_inv = np.linalg.inv(Xc.T @ Xc)
    beta = XtX_inv @ Xc.T @ yv
    fitted = Xc @ beta
    e = yv - fitted
    # Newey-West meat
    u = Xc * e[:, None]
    S = u.T @ u
    for L in range(1, lags + 1):
        w = 1 - L / (lags + 1)
        G = u[L:].T @ u[:-L]
        S += w * (G + G.T)
    cov = XtX_inv @ S @ XtX_inv * n / (n - k)     # small-sample scaling
    se = np.sqrt(np.diag(cov))
    t = beta / se
    p = 2 * stats.t.sf(np.abs(t), df=n - k)
    ss_res = float(e @ e)
    ss_tot = float(((yv - yv.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot
    adj = 1 - (1 - r2) * (n - 1) / (n - k)
    return OLSResult(["const", *X.columns], beta, se, t, p, r2, adj, n, e, fitted, list(y.index))


def build_dataset(pcl, macro):
    df = pcl.set_index("fiscal_quarter")[["pcl_ratio"]].join(macro, how="inner")
    df["pcl_bps"] = df["pcl_ratio"] * 10_000             # annualized basis points, as the banks report it
    df["pcl_bps_lag1"] = df["pcl_bps"].shift(1)
    fy = df.index.str[2:6].astype(int)
    df["ifrs9"] = (fy >= 2018).astype(float)            # IFRS 9 (forward-looking provisions) from FY2018
    return df


FEATURES = ["d_unemployment_4q", "hpi_growth_4q", "ifrs9"]


def fit(df, features=FEATURES):
    d = df.dropna(subset=["pcl_bps", *features])
    return ols_hac(d["pcl_bps"], d[features])
