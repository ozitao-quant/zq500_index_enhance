"""因子构建模块

全部因子由 baostock 日线字段直接计算，不引入任何未来信息：
    估值类: EP=1/PE_TTM, BP=1/PB_MRQ, SP=1/PS_TTM
    质量类: ROE=PB/PE (由估值字段反推, 无需额外财报接口), DROE=ROE 同比变化
    量价类: REV 20日反转, MOM 120日动量, VOL 60日波动率, TURN 20日平均换手率
    规模类: SIZE=ln(流通市值), 流通市值由 成交额/换手率 近似估计
"""
import numpy as np
import pandas as pd


def build_matrices(panel: pd.DataFrame) -> dict:
    """把长表转成 date×code 的宽表矩阵"""
    panel = panel.copy()
    panel["date"] = pd.to_datetime(panel["date"])
    mats = {}
    for col in ["close", "preclose", "volume", "amount", "turn", "pctChg",
                "peTTM", "pbMRQ", "psTTM", "tradestatus", "isST"]:
        mats[col] = panel.pivot(index="date", columns="code", values=col).sort_index()
    for col in ["peTTM", "pbMRQ", "psTTM"]:
        mats[col] = mats[col].replace(0, np.nan)
    mats["close"] = mats["close"].replace(0, np.nan)
    return mats


def compute_factors(mats: dict) -> dict:
    """计算全部因子的宽表（不包含截面标准化）"""
    close, amount, turn = mats["close"], mats["amount"], mats["turn"]
    pe, pb, ps = mats["peTTM"], mats["pbMRQ"], mats["psTTM"]

    ret1 = close.pct_change()
    f = {}
    # ---- 估值 ----
    f["EP"] = 1.0 / pe
    f["BP"] = 1.0 / pb
    f["SP"] = 1.0 / ps
    # ---- 质量 ----
    roe = pb / pe                       # ROE_TTM = EPS_TTM / BPS
    f["ROE"] = roe
    f["DROE"] = roe - roe.shift(252)    # 同比（252 个交易日）
    # ---- 量价 ----
    f["REV"] = -(close / close.shift(20) - 1.0)
    f["MOM"] = close / close.shift(120) - 1.0
    f["VOL"] = -ret1.rolling(60, min_periods=40).std()
    f["TURN"] = -turn.rolling(20, min_periods=15).mean()
    # ---- 规模：流通市值 ≈ 成交额 / 换手率 ----
    float_mv = amount / (turn / 100.0)
    float_mv = float_mv.where(turn > 0.01)
    float_mv = float_mv.rolling(20, min_periods=10).median()
    f["SIZE"] = -np.log(float_mv.replace([0], np.nan))
    f["float_mv"] = float_mv
    f["ret1"] = ret1
    return f


def eligible_mask(mats: dict, ipo_map: pd.Series, min_list_days: int = None) -> pd.DataFrame:
    """可交易股票池过滤：正常交易、非 ST、上市满 6 个月"""
    import config
    min_list_days = min_list_days or config.MIN_LIST_DAYS
    trade_ok = mats["tradestatus"].fillna(0).eq(1)
    not_st = mats["isST"].fillna(0).eq(0)
    dates, codes = mats["close"].index, mats["close"].columns
    ipo = pd.to_datetime(ipo_map.reindex(codes), errors="coerce")
    limit = (pd.Series(dates, index=dates) - pd.Timedelta(days=min_list_days)).values[:, None]
    ipo_v = ipo.values[None, :]
    with np.errstate(invalid="ignore"):
        listed = limit >= ipo_v
    listed = np.where(pd.isna(ipo_v), True, listed).astype(bool)
    listed = pd.DataFrame(listed, index=dates, columns=codes)
    return trade_ok & not_st & listed


def forward_returns(close: pd.DataFrame, rebal_dates) -> pd.DataFrame:
    """调仓日之间的前瞻收益（持有期收益），最后一天为 NaN"""
    pos = {d: i for i, d in enumerate(close.index)}
    idx = [pos[d] for d in rebal_dates if d in pos]
    nxt = idx[1:] + [None]
    out = {}
    for cur, nxt_i in zip(idx, nxt):
        if nxt_i is None:
            out[close.index[cur]] = pd.Series(np.nan, index=close.columns)
        else:
            out[close.index[cur]] = (close.iloc[nxt_i] / close.iloc[cur] - 1.0)    
    return pd.DataFrame(out).T
