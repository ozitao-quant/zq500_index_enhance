# -*- coding: utf-8 -*-
"""无数据依赖的逻辑自检：用合成数据验证回测引擎、归因、选股、指标"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd

import backtest as bt
import attribution as at
import analysis as an


def make_synth(n=200, t=180, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2021-01-01", periods=t)
    codes = [f"c{i:03d}" for i in range(n)]
    ret1 = pd.DataFrame(rng.normal(0, 0.02, (t, n)), index=dates, columns=codes)
    close = (1 + ret1).cumprod()
    return dates, codes, close, ret1


def test_select():
    dates, codes, close, ret1 = make_synth()
    score = pd.Series(np.random.randn(len(codes)), index=codes)
    ind = pd.Series(np.repeat(["A", "B", "C", "D"], len(codes) // 4 + 1)[:len(codes)], index=codes)
    w = bt.select_portfolio(score, ind, 40, 0.15)
    assert len(w) <= 40 and abs(w.sum() - 1) < 1e-9
    print("select_portfolio OK, 持股", len(w), "行业分布", ind.reindex(w.index).value_counts().to_dict())


def test_simulate():
    dates, codes, close, ret1 = make_synth()
    rebal = pd.DatetimeIndex([dates[i] for i in range(0, len(dates), 21)])
    W = pd.DataFrame(0.0, index=rebal, columns=codes)
    for d in rebal:
        W.loc[d, codes[:30]] = 1 / 30
    res = bt.simulate(W, ret1, dates, 0.003)
    assert res["nav"].iloc[-1] > 0
    print("simulate OK: nav", round(res["nav"].iloc[-1], 4),
          "换手", round(res["turnover"].sum(), 2))


def test_performance():
    dates, codes, close, ret1 = make_synth()
    bench_nav = (1 + ret1.mean(axis=1)).cumprod()
    bench_ret = bench_nav.pct_change().fillna(0)
    nav = (1 + ret1.iloc[:, :30].mean(axis=1)).cumprod()
    perf = bt.performance(nav, nav.pct_change().fillna(0), bench_nav, bench_ret)
    print("performance OK:", {k: round(v, 4) for k, v in perf.items()})


def test_ic_and_weights():
    dates, codes, close, ret1 = make_synth()
    f = pd.DataFrame(np.random.randn(24, len(codes)),
                     index=pd.date_range("2022-01-01", periods=24, freq="ME"), columns=codes)
    r = pd.DataFrame(np.random.randn(24, len(codes)), index=f.index, columns=codes)
    ic = an.ic_series(f, r)
    print("IC OK:", round(ic.mean(), 4), "期数", len(ic))
    w = an.icir_weights(pd.DataFrame({"F1": ic, "F2": ic * 0.5}))
    print("ICIR weights OK:", w.notna().sum().to_dict())


def test_attribution():
    dates, codes, close, ret1 = make_synth()
    idx = pd.date_range("2022-01-01", periods=12, freq="ME")
    panels = {k: pd.DataFrame(np.random.randn(12, len(codes)), index=idx, columns=codes)
              for k in ["F1", "F2"]}
    W = pd.DataFrame(0.0, index=idx, columns=codes)
    for d in idx:
        W.loc[d, codes[:30]] = 1 / 30
    fwd = pd.DataFrame(np.random.randn(12, len(codes)) * 0.05, index=idx, columns=codes)
    uni = pd.DataFrame(True, index=idx, columns=codes)
    attr = at.portfolio_attribution(panels, W, fwd, uni, ["F1", "F2"])
    print("attribution OK:\n", attr.round(4).head(3))
    print(at.summarize_attribution(attr).round(4))


if __name__ == "__main__":
    test_select()
    test_simulate()
    test_performance()
    test_ic_and_weights()
    test_attribution()
    print("\nALL SMOKE TESTS PASSED")
