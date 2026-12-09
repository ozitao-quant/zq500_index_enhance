"""稳健性检验与扩展分析"""
import numpy as np
import pandas as pd

import config
import backtest as bt


def weight_for_date(w_ts: pd.DataFrame, date, factor_list):
    if w_ts is not None and date in w_ts.index and w_ts.loc[date].notna().any():
        row = w_ts.loc[date].reindex(factor_list).fillna(0)
        if row.abs().sum() > 0:
            return row
    return pd.Series(1.0 / len(factor_list), index=factor_list)


def build_weights_generic(panels, factor_list, w_ts, rebal_dates, universe,
                          industry, n_hold, cap_ratio, cols):
    W = pd.DataFrame(index=rebal_dates, columns=cols, dtype=float)
    for dt in rebal_dates:
        if dt not in panels[factor_list[0]].index or dt not in universe.index:
            continue
        w_row = weight_for_date(w_ts, dt, factor_list)
        score = bt.composite_score(panels, w_row, factor_list, dt)
        score = score.where(universe.loc[dt]).dropna()
        if score.empty:
            continue
        port = bt.select_portfolio(score, industry, n_hold, cap_ratio,
                                   weight_power=config.SCORE_WEIGHT_POWER)
        W.loc[dt, port.index] = port.values
    return W.dropna(how="all")


def quarterly_dates(rebal_dates):
    """从月度调仓日中筛出季末（3/6/9/12 月）"""
    return pd.DatetimeIndex([d for d in rebal_dates if d.month in (3, 6, 9, 12)])


def run_robustness(cache: dict) -> pd.DataFrame:
    panels = cache["panels"]
    universe = cache["universe"]
    ret1 = cache["ret1"]
    industry = cache["industry"]
    rebal = cache["rebal_dates"]
    close = cache["close"]
    bench_nav, bench_ret = cache["bench_nav"], cache["bench_ret"]
    dates = cache["bt_dates"]
    w_ts = cache["w_ts"]
    cols = close.columns

    rows = {}

    def record(name, kind, value, perf, extra=None):
        rows.setdefault(name, {})[value] = {
            "类别": kind,
            "年化收益": perf.get("年化收益率"),
            "超额年化": perf.get("超额年化收益"),
            "信息比率": perf.get("信息比率"),
            "最大回撤": perf.get("最大回撤"),
        }
        if extra:
            rows[name][value].update(extra)

    def run(factor_list, n_hold, cost, rd=None, wts=w_ts):
        rd = rebal if rd is None else rd
        W = build_weights_generic(panels, factor_list, wts, rd, universe,
                                  industry, n_hold, config.IND_CAP_RATIO, cols)
        res = bt.simulate(W, ret1, dates, cost)
        return res, bt.performance(res["nav"], res["ret"], bench_nav, bench_ret), W

    # ---- 1. 交易成本敏感性 ----
    for c, lab in [(0.0, "0（不计成本）"), (0.0015, "0.15%"),
                   (0.0030, "0.30%（基准情形）"), (0.0060, "0.60%")]:
        res, perf, _ = run(config.RESEARCH_FACTORS, config.N_HOLD, c)
        record("交易成本敏感性", "成本", lab, perf)

    # ---- 2. 持股数量 ----
    for n in [50, 80, 100, 150]:
        _, perf, _ = run(config.RESEARCH_FACTORS, n, config.COST_RATE)
        record("持股数量", "参数", f"{n} 只", perf)

    # ---- 3. 权重方案 ----
    _, perf, _ = run(config.RESEARCH_FACTORS, config.N_HOLD, config.COST_RATE, wts=None)
    record("权重方案", "参数", "因子等权（静态）", perf)
    _, perf, _ = run(config.RESEARCH_FACTORS, config.N_HOLD, config.COST_RATE)
    record("权重方案", "参数", "ICIR 正值归一（默认）", perf)

    # ---- 4. 调仓频率 ----
    rd_q = quarterly_dates(rebal)
    _, perf, _ = run(config.RESEARCH_FACTORS, config.N_HOLD, config.COST_RATE, rd=rd_q)
    record("调仓频率", "参数", "季度调仓", perf)
    _, perf, _ = run(config.RESEARCH_FACTORS, config.N_HOLD, config.COST_RATE)
    record("调仓频率", "参数", "月度调仓（默认）", perf)

    # ---- 5. 单因子剔除（边际贡献）----
    base_ex = cache["perf"].loc["研究模型", "超额年化收益"]
    for f in config.RESEARCH_FACTORS:
        fl = [x for x in config.RESEARCH_FACTORS if x != f]
        _, perf, _ = run(fl, config.N_HOLD, config.COST_RATE)
        record("单因子剔除", "因子", f"剔除 {f}", perf,
               extra={"边际超额贡献": base_ex - perf.get("超额年化收益", np.nan)})

    # ---- 6. 子区间 ----
    for lab, (s, e) in {"2021-2023": ("2021-01-01", "2023-12-31"),
                        "2024-2026": ("2024-01-01", "2026-11-30")}.items():
        sub = pd.DatetimeIndex([d for d in rebal
                                if s <= d.strftime("%Y-%m-%d") <= e])
        if len(sub) < 6:
            continue
        d_sub = dates[(dates >= pd.Timestamp(s)) & (dates <= pd.Timestamp(e))]
        bn = bench_nav.reindex(d_sub).ffill()
        bn = bn / bn.iloc[0]
        br = bn.pct_change().fillna(0)
        W = build_weights_generic(panels, config.RESEARCH_FACTORS, w_ts, sub,
                                  universe, industry, config.N_HOLD,
                                  config.IND_CAP_RATIO, cols)
        res = bt.simulate(W, ret1, dates, config.COST_RATE)
        perf = bt.performance(res["nav"].reindex(d_sub), res["ret"].reindex(d_sub), bn, br)
        record("子区间", "区间", lab, perf)

    out = []
    for name, d in rows.items():
        for value, stats in d.items():
            out.append({"检验项": name, "设定": value, **stats})
    return pd.DataFrame(out)
