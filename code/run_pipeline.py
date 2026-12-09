"""主流程：数据 → 因子 → 检验 → 组合 → 回测 → 归因 → 稳健性 → 图表

运行: python run_pipeline.py
"""
import os
import sys
import time
import pickle

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import data_loader as dl
import factors as fx
import preprocess as pp
import analysis as an
import backtest as bt
import plots as pl

pd.set_option("display.width", 200)


# ----------------------------- 辅助 -----------------------------
def get_rebalance_dates(calendar: pd.DatetimeIndex, freq=config.REBAL_FREQ) -> pd.DatetimeIndex:
    s = pd.Series(calendar, index=calendar)
    if freq == "W":
        key = [s.index.isocalendar().year, s.index.isocalendar().week]
    elif freq == "2W":
        key = [s.index.isocalendar().year, (s.index.isocalendar().week - 1) // 2]
    elif freq == "Q":
        key = [s.index.year, s.index.quarter]
    else:
        key = [s.index.year, s.index.month]
    return pd.DatetimeIndex(s.groupby(key).max().values)


def fmt_pct(x, n=2):
    return f"{x * 100:.{n}f}%"


# ----------------------------- 主流程 -----------------------------
def main(debug=False, offline=False):
    t0 = time.time()
    if not offline:
        dl.login()

    # 1. 交易日历（用中证500指数）
    idx500 = dl.get_index_daily("sh.000905")
    idx300 = dl.get_index_daily("sh.000300")
    cal = pd.DatetimeIndex(pd.to_datetime(idx500["date"]))
    cal = cal[(cal >= pd.Timestamp(config.DATA_START)) & (cal <= pd.Timestamp(config.DATA_END))]
    print(f"[calendar] {len(cal)} 交易日  {cal[0].date()} ~ {cal[-1].date()}")

    rebal_dates = get_rebalance_dates(cal)
    rebal_dates = rebal_dates[rebal_dates >= pd.Timestamp(config.BT_START)]
    print(f"[rebalance] {len(rebal_dates)} 个调仓日: {rebal_dates[0].date()} ... {rebal_dates[-1].date()}")

    # 2. 成分股快照
    if offline:
        snap_dir = config.DATA_DIR / "constituents"
        cons = pd.concat([pd.read_csv(fp, dtype={"code": str})
                          for fp in sorted(snap_dir.glob("*.csv"))],
                         ignore_index=True)
    else:
        cons = dl.get_constituents([d.strftime("%Y-%m-%d") for d in rebal_dates])
    cons["snap_date"] = pd.to_datetime(cons["snap_date"])
    print(f"[constituents] 覆盖 {cons['snap_date'].nunique()} 期, 股票池累计 {cons['code'].nunique()} 只")

    # 3. 下载日线（离线模式只读本地缓存）
    codes = sorted(cons["code"].unique())
    if offline:
        frames = []
        for c in codes:
            fp = config.CACHE_DIR / f"{c.replace('.', '_')}.csv"
            if fp.exists() and fp.stat().st_size > 200:
                frames.append(pd.read_csv(fp, dtype={"code": str}))
        panel = pd.concat(frames, ignore_index=True)
        panel = panel.drop_duplicates(subset=["date", "code"], keep="first")
        for col in ["close", "preclose", "volume", "amount", "turn", "pctChg",
                    "peTTM", "pbMRQ", "psTTM", "tradestatus", "isST"]:
            panel[col] = pd.to_numeric(panel[col], errors="coerce")
    else:
        panel = dl.download_daily(codes)
    print(f"[panel] {panel.shape}, 股票 {panel['code'].nunique()}")

    try:
        basic = dl.get_stock_basic()
    except Exception as e:
        print(f"[warn] 基础信息缺失，跳过次新股过滤: {e}")
        basic = None
    try:
        industry_df = dl.get_industry()
        industry = industry_df.set_index("code")["industry"]
    except Exception as e:
        print(f"[warn] 行业分类缺失，中性化与行业上限退化为占位: {e}")
        industry = pd.Series("未分类", index=codes, dtype=object)
    if basic is not None:
        ipo_map = basic.set_index("code")["ipoDate"]
    else:
        ipo_map = pd.Series(pd.NaT, index=codes, dtype="datetime64[ns]")
    cap_ratio = 1.0 if industry.nunique() <= 1 else config.IND_CAP_RATIO

    # 4. 矩阵与因子
    mats = fx.build_matrices(panel)
    fdict = fx.compute_factors(mats)
    close = mats["close"]
    float_mv = fdict["float_mv"]
    ret1 = fdict["ret1"]

    # 5. 可交易过滤 + 成分股约束
    elig = fx.eligible_mask(mats, ipo_map)
    cons_mask = pd.DataFrame(False, index=close.index, columns=close.columns)
    for d, g in cons.groupby("snap_date"):
        if d in cons_mask.index:
            cols = [c for c in g["code"] if c in cons_mask.columns]
            cons_mask.loc[d, cols] = True
    universe = elig & cons_mask
    print(f"[universe] 平均每期可投股票 {universe.sum(axis=1).loc[rebal_dates].mean():.0f} 只")

    fwd = fx.forward_returns(close, rebal_dates)

    # 6. 因子预处理
    size_panel = fdict["SIZE"]
    panels = {}
    for name in config.FACTORS:
        raw = fdict[name].reindex(rebal_dates)
        raw = raw.where(universe.reindex(rebal_dates))
        panels[name] = pp.preprocess_panel(raw, industry, size=None, neutralize_industry=True)
    # 规模因子不做行业中性化（行业天然分布）
    size_raw = fdict["SIZE"].reindex(rebal_dates).where(universe.reindex(rebal_dates))
    panels["SIZE"] = pp.zscore(pp.mad_winsorize(size_raw))

    # 7. 因子有效性检验
    ic_tab, ic_summary_tab = {}, {}
    for name in config.FACTORS:
        ic = an.ic_series(panels[name], fwd, universe.reindex(rebal_dates))
        ic_tab[name] = ic
        ic_summary_tab[name] = an.ic_summary(ic)
    ic_df = pd.DataFrame(ic_tab)
    ic_sum = pd.DataFrame(ic_summary_tab).T
    ic_sum.index.name = "因子"
    ic_sum.to_csv(config.TAB_DIR / "table_factor_ic.csv", encoding="utf-8-sig")
    print("\n===== 因子 IC 检验 =====")
    print(ic_sum.round(4))

    # 8. 因子权重
    if config.WEIGHT_SCHEME.startswith("icir"):
        w_ts = an.icir_weights(ic_df, lookback=config.IC_LOOKBACK,
                               positive_only=(config.WEIGHT_SCHEME == "icir_pos"))
    else:
        w_ts = pd.DataFrame(1.0, index=rebal_dates, columns=list(config.FACTORS))

    def weight_for(date, factor_list):
        if date in w_ts.index and w_ts.loc[date].notna().any():
            row = w_ts.loc[date].reindex(factor_list).fillna(0)
            if row.abs().sum() > 0:
                return row
        return pd.Series(1.0 / len(factor_list), index=factor_list)

    # 9. 组合构建
    def build_weights(factor_list, n_hold, cap_ratio):
        W = pd.DataFrame(index=rebal_dates, columns=close.columns, dtype=float)
        hold_cnt = {}
        for dt in rebal_dates:
            w_row = weight_for(dt, factor_list)
            score = bt.composite_score(panels, w_row, factor_list, dt)
            score = score.where(universe.loc[dt]).dropna()
            if score.empty:
                continue
            port = bt.select_portfolio(score, industry, n_hold, cap_ratio,
                                       weight_power=config.SCORE_WEIGHT_POWER)
            W.loc[dt, port.index] = port.values
            hold_cnt[dt] = len(port)
        return W.dropna(how="all")

    W_research = build_weights(config.RESEARCH_FACTORS, config.N_HOLD, cap_ratio)
    W_base = build_weights(config.BASE_FACTORS, config.N_HOLD, cap_ratio)
    print(f"[portfolio] 研究模型平均持股 {W_research.notna().sum(axis=1).mean():.0f} 只")

    # 10. 回测
    bt_dates = cal[cal >= pd.Timestamp(config.BT_START)]
    res_r = bt.simulate(W_research, ret1, bt_dates, config.COST_RATE)
    res_b = bt.simulate(W_base, ret1, bt_dates, config.COST_RATE)

    bench_nav = (idx500.set_index(pd.to_datetime(idx500["date"]))["close"]
                 .reindex(bt_dates).ffill())
    bench_nav = bench_nav / bench_nav.iloc[0]
    bench_ret = bench_nav.pct_change().fillna(0)
    hs300_nav = (idx300.set_index(pd.to_datetime(idx300["date"]))["close"]
                 .reindex(bt_dates).ffill())
    hs300_nav = hs300_nav / hs300_nav.iloc[0]

    perf_r = bt.performance(res_r["nav"], res_r["ret"], bench_nav, bench_ret)
    perf_b = bt.performance(res_b["nav"], res_b["ret"], bench_nav, bench_ret)
    perf_bench = bt.performance(bench_nav, bench_ret)
    perf = pd.DataFrame({"研究模型": perf_r, "基准模型": perf_b, "中证500": perf_bench}).T
    perf.index.name = "组合"
    perf.to_csv(config.TAB_DIR / "table_performance.csv", encoding="utf-8-sig")
    print("\n===== 全样本回测绩效 =====")
    print(perf.round(4).to_string())

    # 11. 分年度收益
    def annual_ret(nav):
        return nav.groupby(nav.index.year).apply(lambda s: s.iloc[-1] / s.iloc[0] - 1)

    yearly = pd.DataFrame({
        "研究模型": annual_ret(res_r["nav"]),
        "基准模型": annual_ret(res_b["nav"]),
        "中证500": annual_ret(bench_nav),
        "沪深300": annual_ret(hs300_nav),
    })
    yearly["研究模型超额"] = yearly["研究模型"] - yearly["中证500"]
    yearly.to_csv(config.TAB_DIR / "table_annual.csv", encoding="utf-8-sig")
    print("\n===== 分年度收益 =====")
    print(yearly.round(4))

    # 12. 保存中间结果
    cache = {
        "nav_r": res_r["nav"], "nav_b": res_b["nav"], "ret_r": res_r["ret"],
        "ret_b": res_b["ret"], "bench_nav": bench_nav, "hs300_nav": hs300_nav,
        "bench_ret": bench_ret,
        "turnover": res_r["turnover"], "cost": res_r["cost"],
        "panels": panels, "W_research": W_research, "W_base": W_base,
        "fwd": fwd, "universe": universe.reindex(rebal_dates),
        "industry": industry, "float_mv": float_mv, "ret1": ret1,
        "close": close, "rebal_dates": rebal_dates, "bt_dates": bt_dates,
        "cal": cal, "ic_df": ic_df, "w_ts": w_ts,
        "perf": perf, "yearly": yearly, "ic_sum": ic_sum,
        "amount": mats["amount"], "pe": mats["peTTM"], "pb": mats["pbMRQ"],
    }
    out_name = "results_debug.pkl" if debug else "results.pkl"
    with open(config.OUT_DIR / out_name, "wb") as f:
        pickle.dump(cache, f)
    print(f"\n[done] 主流程耗时 {time.time() - t0:.0f}s, 结果已存 output/{out_name}")
    if not offline:
        dl.logout()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug", action="store_true", help="输出 results_debug.pkl")
    ap.add_argument("--offline", action="store_true", help="不联网，只读本地缓存")
    args = ap.parse_args()
    main(debug=args.debug, offline=args.offline)
