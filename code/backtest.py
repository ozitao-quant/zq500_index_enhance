"""组合构建与回测引擎"""
import numpy as np
import pandas as pd


def composite_score(panels: dict, weights: pd.Series, factors: list, date) -> pd.Series:
    """给定一个截面的因子 z 值，按权重合成综合打分"""
    parts = []
    total_w = 0.0
    for f in factors:
        panel = panels[f]
        if date not in panel.index:
            continue
        z = panel.loc[date]
        w = weights.get(f, 0.0)
        if not np.isfinite(w) or w == 0:
            continue
        parts.append(z * w)
        total_w += abs(w)
    if not parts:
        return pd.Series(dtype=float)
    stacked = pd.concat(parts, axis=1)
    min_cnt = max(1, int(np.ceil(len(parts) * 0.6)))
    score = stacked.sum(axis=1, min_count=min_cnt)
    return score / (total_w if total_w else 1.0)


def select_portfolio(score: pd.Series, industry: pd.Series, n_hold: int,
                     cap_ratio: float, weight_power: float = 1.0) -> pd.Series:
    """行业约束下的选股：按打分从高到低，单一行业最多持有该行业可投池的 cap_ratio

    weight_power > 1 时按名次幂次加权（越靠前权重越高），1 为等权。
    """
    s = score.dropna().sort_values(ascending=False)
    if s.empty:
        return pd.Series(dtype=float)
    ind = industry.reindex(s.index)
    pool_count = ind.value_counts()
    cap = (pool_count * cap_ratio).apply(lambda x: max(1, int(round(x))))
    picked, cnt = [], {}
    for code in s.index:
        g = ind.get(code, "未知")
        if cnt.get(g, 0) >= cap.get(g, 1):
            continue
        picked.append(code)
        cnt[g] = cnt.get(g, 0) + 1
        if len(picked) >= n_hold:
            break
    if not picked:
        return pd.Series(dtype=float)
    n = len(picked)
    if weight_power == 1.0 or n == 1:
        w = np.repeat(1.0 / n, n)
    else:
        rank_w = np.arange(n, 0, -1, dtype=float) ** weight_power
        w = rank_w / rank_w.sum()
    return pd.Series(w, index=picked)


def simulate(weights_by_date: pd.DataFrame, ret1: pd.DataFrame, dates: pd.DatetimeIndex,
             cost_rate: float) -> dict:
    """按调仓日目标权重模拟日频净值，权重在两次调仓之间自然漂移"""
    w = pd.Series(dtype=float)
    nav, port_ret, turnover_series, cost_series = [], [], [], []
    rebal = weights_by_date.reindex(columns=weights_by_date.columns)
    for dt in dates:
        r = ret1.loc[dt] if dt in ret1.index else None
        if dt in rebal.index:
            new_w = rebal.loc[dt].dropna()
            new_w = new_w[new_w != 0]
            if len(new_w):
                cols = w.index.union(new_w.index)
                turn = 0.5 * (new_w.reindex(cols).fillna(0) - w.reindex(cols).fillna(0)).abs().sum()
                w = new_w
            else:
                turn = 0.0
        else:
            turn = 0.0
        if r is None or w.empty:
            port_ret.append(0.0)
            turnover_series.append(turn)
            cost_series.append(turn * cost_rate)
            nav.append(nav[-1] if nav else 1.0)
            continue
        rr = r.reindex(w.index).fillna(0.0)
        gross = float((w * rr).sum())
        cost = turn * cost_rate
        net = gross - cost
        port_ret.append(net)
        turnover_series.append(turn)
        cost_series.append(cost)
        nav.append((nav[-1] if nav else 1.0) * (1 + net))
        # 权重漂移
        if abs(1 + gross) > 1e-8:
            w = w * (1 + rr) / (1 + gross)
            w = w[w > 1e-6]
    return {
        "nav": pd.Series(nav, index=dates),
        "ret": pd.Series(port_ret, index=dates),
        "turnover": pd.Series(turnover_series, index=dates),
        "cost": pd.Series(cost_series, index=dates),
    }


def performance(nav: pd.Series, ret: pd.Series, bench_nav: pd.Series = None,
                bench_ret: pd.Series = None, freq: int = 252) -> dict:
    """回测指标"""
    n = len(ret)
    ann_ret = nav.iloc[-1] ** (freq / max(n, 1)) - 1
    ann_vol = ret.std(ddof=1) * np.sqrt(freq)
    sharpe = (ret.mean() * freq) / ann_vol if ann_vol else np.nan
    mdd = (nav / nav.cummax() - 1).min()
    out = {"年化收益率": ann_ret, "年化波动率": ann_vol, "夏普比率": sharpe,
           "最大回撤": mdd, "累计收益率": nav.iloc[-1] - 1, "交易日数": n}
    if bench_nav is not None:
        ex_nav = nav / bench_nav.reindex(nav.index).ffill()
        ex_ret = ret - bench_ret.reindex(ret.index).fillna(0)
        n_ex = len(ex_ret)
        out["超额年化收益"] = ex_nav.iloc[-1] ** (freq / max(n_ex, 1)) - 1
        out["超额年化波动(跟踪误差)"] = ex_ret.std(ddof=1) * np.sqrt(freq)
        out["信息比率"] = (ex_ret.mean() * freq) / out["超额年化波动(跟踪误差)"] \
            if out["超额年化波动(跟踪误差)"] else np.nan
        out["超额最大回撤"] = (ex_nav / ex_nav.cummax() - 1).min()
        mp = (1 + ret).resample("ME").prod() - 1
        mb = (1 + bench_ret.reindex(ret.index).fillna(0)).resample("ME").prod() - 1
        out["月度超额胜率"] = (mp - mb > 0).mean()
        out["月度超额均值"] = (mp - mb).mean()
    return out
