# -*- coding: utf-8 -*-
"""第 2 步：生成报告所需的全部分析结果、表格与图表

    python step2_report_assets.py
"""
import os
import sys
import json
import pickle

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
import analysis as an
import attribution as at
import robustness as rb
import plots as pl


def load_cache(debug=False):
    name = "results_debug.pkl" if debug else "results.pkl"
    with open(config.OUT_DIR / name, "rb") as f:
        return pickle.load(f)


def factor_corr(panels: dict, factors: list) -> pd.DataFrame:
    """因子截面相关系数（各期平均）"""
    mats = []
    for dt in panels[factors[0]].index:
        df = pd.DataFrame({f: panels[f].loc[dt] for f in factors})
        c = df.corr(method="spearman")
        mats.append(c.values)
    avg = np.nanmean(np.array(mats, dtype=float), axis=0)
    return pd.DataFrame(avg, index=factors, columns=factors)


def group_navs(panels, fwd, universe, factor, n_groups=10):
    gr = an.group_backtest(panels[factor], fwd, universe, n_groups=n_groups)
    nav = (1 + gr).cumprod()
    return gr, nav


def capacity_estimate(W: pd.DataFrame, amount: pd.DataFrame, part_rate=0.20):
    """容量估算：假设单只个股单次调仓不超过其 20 日日均成交额的 part_rate

    同时给出 5% 的严格口径，作为压力情形对照。
    """
    last = W.index[-1]
    w = W.loc[last].dropna()
    adv = amount.rolling(20, min_periods=10).mean().loc[last].reindex(w.index)
    cap_each = adv * part_rate / w
    cap_strict = (adv * 0.05 / w).min() / 1e8
    return {"估算规模上限(亿元)": float(cap_each.min() / 1e8),
            "严格口径规模上限(亿元)": float(cap_strict),
            "瓶颈个股": cap_each.idxmin(),
            "瓶颈个股权重": float(w.loc[cap_each.idxmin()]),
            "瓶颈个股日均成交额(亿元)": float(adv.loc[cap_each.idxmin()] / 1e8),
            "持仓数": int(len(w)),
            "前十大权重合计": float(w.nlargest(10).sum())}


def main(debug=False):
    cache = load_cache(debug)
    panels, W, fwd = cache["panels"], cache["W_research"], cache["fwd"]
    universe, industry = cache["universe"], cache["industry"]
    close, amount = cache["close"], cache["amount"]
    factors = config.RESEARCH_FACTORS

    # ---------- 1. 收益归因 ----------
    attr = at.portfolio_attribution(panels, W, fwd, universe, factors)
    attr.to_csv(config.TAB_DIR / "table_attribution_detail.csv", encoding="utf-8-sig")
    attr_sum = at.summarize_attribution(attr)
    attr_sum.to_csv(config.TAB_DIR / "table_attribution.csv", encoding="utf-8-sig")
    print("\n===== 收益归因（年化） =====")
    print(attr_sum.round(4).to_string())
    pl.plot_attr_bars(attr_sum)

    # ---------- 2. 稳健性 ----------
    rob = rb.run_robustness(cache)
    rob.to_csv(config.TAB_DIR / "table_robustness.csv", index=False, encoding="utf-8-sig")
    print("\n===== 稳健性检验 =====")
    print(rob.round(4).to_string())

    # ---------- 3. 因子相关性 ----------
    corr = factor_corr(panels, factors)
    corr.to_csv(config.TAB_DIR / "table_factor_corr.csv", encoding="utf-8-sig")
    pl.plot_heatmap(corr, "核心因子截面相关性（各期 Spearman 均值）", "12_factor_corr")

    # ---------- 4. 分组回测 ----------
    gi = {}
    for f in ["EP", "ROE", "REV", "VOL"]:
        gr, nav = group_navs(panels, fwd, universe, f)
        gi[f] = {"group_ret": gr, "group_nav": nav}
        gr.to_csv(config.TAB_DIR / f"table_group_ret_{f}.csv", encoding="utf-8-sig")
    pl.plot_group_nav(gi["EP"]["group_nav"], "EP 因子十分组净值（G1=EP最低）", "06_group_ep")
    pl.plot_group_nav(gi["ROE"]["group_nav"], "ROE 因子十分组净值", "06b_group_roe")

    # ---------- 5. 净值 / 超额 / 回撤 ----------
    curves = {"研究模型": cache["nav_r"], "基准模型": cache["nav_b"],
              "中证500": cache["bench_nav"], "沪深300": cache["hs300_nav"]}
    pl.plot_nav(curves, "净值对比（2021-01 至 2026-11，含双边 0.3% 成本）", "01_nav_compare")
    pl.plot_excess(cache["nav_r"], cache["bench_nav"],
                   "研究模型相对中证500的超额净值", "02_excess_nav")
    pl.plot_drawdown(cache["nav_r"], cache["bench_nav"])
    pl.plot_ic_bars(cache["ic_df"])
    pl.plot_ic_series(cache["ic_df"].reindex(columns=["EP", "BP", "ROE", "DROE", "REV", "VOL"]))
    pl.plot_annual_grouped(cache["yearly"])

    # ---------- 6. 换手与成本 ----------
    turn = cache["turnover"]
    m_turn = turn.resample("ME").sum()
    pl.plot_simple_bar(m_turn.index.strftime("%Y-%m"), m_turn.values,
                       "月度单边换手率", "换手率", "11_turnover", pct=True,
                       color="#7f7f7f")
    ann_turn = turn.groupby(turn.index.year).sum()
    print("\n===== 年度换手 =====")
    print(ann_turn.round(3).to_string())

    # ---------- 7. 行业暴露 ----------
    last = W.index[-1]
    port_w = W.loc[last].dropna()
    port_ind = industry.reindex(port_w.index)
    port_by_ind = port_w.groupby(port_ind).sum()
    mv = cache["float_mv"].loc[last]
    bench_univ = universe.loc[last]
    bench_codes = bench_univ[bench_univ].index
    bench_w = mv.reindex(bench_codes).dropna()
    bench_w = bench_w / bench_w.sum()
    bench_by_ind = bench_w.groupby(industry.reindex(bench_w.index)).sum()
    ind_tab = pd.DataFrame({"研究模型": port_by_ind, "中证500(市值加权近似)": bench_by_ind}).fillna(0)
    ind_tab["超低配"] = ind_tab["研究模型"] - ind_tab["中证500(市值加权近似)"]
    ind_tab.to_csv(config.TAB_DIR / "table_industry_exposure.csv", encoding="utf-8-sig")
    pl.plot_industry_exposure(port_by_ind, bench_by_ind)

    # ---------- 8. 最新持仓与容量 ----------
    hold = pd.DataFrame({"代码": port_w.index, "权重": port_w.values})
    hold["行业"] = industry.reindex(hold["代码"]).values
    hold = hold.sort_values("权重", ascending=False)
    hold.to_csv(config.TAB_DIR / "table_holdings_latest.csv", index=False, encoding="utf-8-sig")
    cap = capacity_estimate(W, amount)
    print("\n===== 容量估算 =====")
    print(cap)
    pd.Series(cap).to_csv(config.TAB_DIR / "table_capacity.csv", encoding="utf-8-sig")

    # ---------- 9. 样本内外拆分 ----------
    oos_start = pd.Timestamp(config.OOS_START)
    is_nav, oos_nav = cache["nav_r"][cache["nav_r"].index < oos_start], cache["nav_r"][cache["nav_r"].index >= oos_start]
    b_is = cache["bench_nav"][cache["bench_nav"].index < oos_start]
    b_oos = cache["bench_nav"][cache["bench_nav"].index >= oos_start]

    def sub_perf(nav, bnav):
        b = bnav.reindex(nav.index).ffill()
        b = b / b.iloc[0]
        nav = nav / nav.iloc[0]
        r, br = nav.pct_change().fillna(0), b.pct_change().fillna(0)
        return {"收益": nav.iloc[-1] - 1, "超额": (nav / b).iloc[-1] - 1,
                "最大回撤": (nav / nav.cummax() - 1).min()}

    split = pd.DataFrame({"样本内(2021-2025)": sub_perf(is_nav, b_is),
                          "样本外(2026)": sub_perf(oos_nav, b_oos)}).T
    split.to_csv(config.TAB_DIR / "table_inout_sample.csv", encoding="utf-8-sig")
    print("\n===== 样本内外 =====")
    print(split.round(4).to_string())

    # ---------- 10. 产品要素 ----------
    fee = {"管理费率(年)": 0.0080, "托管费率(年)": 0.0015,
           "申购费": 0.0012, "赎回费(持有<1年)": 0.005}
    ann_turn_all = float(turn.sum() / (len(turn) / 252))
    cost_drag = ann_turn_all * config.COST_RATE
    fee_total = fee["管理费率(年)"] + fee["托管费率(年)"]
    product = {
        "年化单边换手率": ann_turn_all,
        "交易成本拖累(年化)": cost_drag,
        "管理+托管费(年化)": fee_total,
        "费后超额(年化)": cache["perf"].loc["研究模型", "超额年化收益"] - fee_total,
        "跟踪误差(年化)": cache["perf"].loc["研究模型", "超额年化波动(跟踪误差)"],
        "信息比率": cache["perf"].loc["研究模型", "信息比率"],
    }
    product.update({k: v for k, v in cap.items()})
    pd.Series(product).to_csv(config.TAB_DIR / "table_product.csv", encoding="utf-8-sig")
    print("\n===== 产品要素 =====")
    for k, v in product.items():
        print(f"  {k}: {v}")

    # ---------- 11. 汇总给报告用的关键数字 ----------
    def f4(x):
        try:
            return round(float(x), 4)
        except Exception:
            return x

    key = {
        "perf": {k: {kk: f4(vv) for kk, vv in v.items()} for k, v in cache["perf"].T.items()},
        "yearly": {str(k): {kk: f4(vv) for kk, vv in v.items()}
                   for k, v in cache["yearly"].T.items()},
        "ic": {k: {kk: f4(vv) for kk, vv in v.items()} for k, v in cache["ic_sum"].T.items()},
        "attr": {k: f4(v) for k, v in attr_sum["年化贡献"].items()},
        "attr_ratio": {k: f4(v) for k, v in attr_sum["占总收益比"].items()},
        "product": {k: f4(v) for k, v in product.items()},
        "split": {k: {kk: f4(vv) for kk, vv in v.items()} for k, v in split.T.items()},
        "annual_turnover": {str(k): f4(v) for k, v in ann_turn.items()},
        "ind_table": {k: {kk: f4(vv) for kk, vv in v.items()}
                      for k, v in ind_tab.T.items()},
        "robust": rob.round(4).to_dict("records"),
        "holdings": hold.head(20).round(4).to_dict("records"),
        "n_hold_avg": f4(W.notna().sum(axis=1).mean()),
        "period": [str(cache["nav_r"].index[0].date()), str(cache["nav_r"].index[-1].date())],
    }
    with open(config.OUT_DIR / "report_assets.pkl", "wb") as f:
        pickle.dump({"key": key, "attr": attr, "attr_sum": attr_sum, "rob": rob,
                     "corr": corr, "groups": gi, "industry": ind_tab}, f)
    with open(config.OUT_DIR / "key_numbers.json", "w", encoding="utf-8") as f:
        json.dump(key, f, ensure_ascii=False, indent=2)
    print("\n[step2] 完成，图表与表格已输出到 output/")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--debug", action="store_true")
    main(debug=ap.parse_args().debug)
