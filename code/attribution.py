"""收益归因：多因子横截面回归分解

对每个调仓期：
    r_i = a + Σ_k b_k * z_ik + ε_i        （横截面回归，i 为股票）
组合收益 R_p = Σ_i w_i r_i = a + Σ_k b_k * E_pk + Σ_i w_i ε_i
其中 E_pk = Σ_i w_i z_ik 为组合的因子暴露，b_k * E_pk 即该因子的收益贡献。
"""
import numpy as np
import pandas as pd


def regress_cross_section(x: pd.DataFrame, y: pd.Series):
    """单期横截面回归，返回 {截距, 因子系数, 残差, R2}"""
    y = y.reindex(x.index)
    keep = x.notna().all(axis=1) & y.notna()
    x, y = x[keep], y[keep]
    if len(y) < len(x.columns) + 5:
        return None
    X = np.column_stack([np.ones(len(x)), x.values.astype(float)])
    beta, *_ = np.linalg.lstsq(X, y.values.astype(float), rcond=None)
    resid = y.values - X @ beta
    ss_tot = ((y.values - y.values.mean()) ** 2).sum()
    r2 = 1 - (resid ** 2).sum() / ss_tot if ss_tot else np.nan
    return {"alpha": beta[0],
            "beta": pd.Series(beta[1:], index=x.columns, dtype=float),
            "resid": pd.Series(resid, index=y.index),
            "r2": r2}


def build_exposure(panels: dict, factor_list, date) -> pd.DataFrame:
    cols = {}
    for f in factor_list:
        panel = panels[f]
        if date in panel.index:
            cols[f] = panel.loc[date]
    return pd.DataFrame(cols)


def portfolio_attribution(panels: dict, W: pd.DataFrame, fwd: pd.DataFrame,
                          universe: pd.DataFrame, factor_list) -> pd.DataFrame:
    """逐期分解组合收益"""
    rows = {}
    for dt in W.index:
        if dt not in fwd.index or dt not in universe.index:
            continue
        w = W.loc[dt].dropna()
        w = w[w > 0]
        if w.empty:
            continue
        z = build_exposure(panels, factor_list, dt)
        if z.empty:
            continue
        avail = universe.loc[dt].reindex(z.index).fillna(False)
        avail = avail[avail].index
        reg = regress_cross_section(z.loc[avail], fwd.loc[dt])
        if reg is None:
            continue
        exposure = (z.reindex(w.index).fillna(0) * w.values[:, None]).sum()
        contrib = reg["beta"] * exposure.reindex(reg["beta"].index)
        row = {"组合收益": float((fwd.loc[dt].reindex(w.index).fillna(0) * w).sum()),
               "截距项": reg["alpha"],
               "残差": float((reg["resid"].reindex(w.index).fillna(0) * w).sum()),
               "回归R2": reg["r2"]}
        for k, v in contrib.items():
            row[f"因子贡献_{k}"] = float(v)
        rows[dt] = pd.Series(row, dtype=float)
    return pd.DataFrame(rows).T.sort_index()


def summarize_attribution(attr: pd.DataFrame, ann_factor: int = 12) -> pd.DataFrame:
    """把逐期贡献转换为年化贡献，并计算占比"""
    cols = [c for c in attr.columns if c.startswith("因子贡献_")]
    total = attr["组合收益"].sum()
    summary = []
    for c in cols:
        summary.append({"来源": c.replace("因子贡献_", ""),
                        "年化贡献": attr[c].mean() * ann_factor,
                        "累计贡献": attr[c].sum(),
                        "占总收益比": attr[c].sum() / total if total else np.nan})
    for c, nm in [("截距项", "α(截距项)"), ("残差", "残差(特质收益)"),
                  ("组合收益", "组合总收益")]:
        summary.append({"来源": nm, "年化贡献": attr[c].mean() * ann_factor,
                        "累计贡献": attr[c].sum(),
                        "占总收益比": attr[c].sum() / total if total else np.nan})
    return pd.DataFrame(summary).set_index("来源")
