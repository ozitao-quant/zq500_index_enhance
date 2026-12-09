"""因子有效性检验：截面 IC / ICIR / 分组回测"""
import numpy as np
import pandas as pd


def _align(f: pd.DataFrame, r: pd.DataFrame, mask: pd.DataFrame = None):
    common_idx = f.index.intersection(r.index)
    common_col = f.columns.intersection(r.columns)
    f = f.loc[common_idx, common_col]
    r = r.loc[common_idx, common_col]
    if mask is not None:
        m = mask.reindex(index=common_idx, columns=common_col).fillna(False)
        f = f.where(m)
        r = r.where(m)
    return f, r


def ic_series(f: pd.DataFrame, r: pd.DataFrame, mask=None, method="spearman") -> pd.Series:
    """逐期截面 IC（因子值与下期收益的秩相关系数）"""
    f, r = _align(f, r, mask)
    out = {}
    for dt in f.index:
        x, y = f.loc[dt], r.loc[dt]
        ok = x.notna() & y.notna()
        if ok.sum() < 20:
            continue
        out[dt] = x[ok].corr(y[ok], method=method)
    return pd.Series(out).sort_index()


def ic_summary(ic: pd.Series) -> dict:
    if ic.empty:
        return {}
    mean = ic.mean()
    std = ic.std(ddof=1)
    return {
        "IC均值": mean,
        "IC标准差": std,
        "ICIR": mean / std if std else np.nan,
        "IC>0占比": (ic > 0).mean(),
        "t值": mean / std * np.sqrt(len(ic)) if std else np.nan,
        "样本期数": len(ic),
    }


def group_backtest(f: pd.DataFrame, r: pd.DataFrame, mask=None, n_groups=10):
    """按因子值分组，等权持有，返回各组逐期收益"""
    f, r = _align(f, r, mask)
    rows = {}
    for dt in f.index:
        x, y = f.loc[dt], r.loc[dt]
        ok = x.notna() & y.notna()
        if ok.sum() < n_groups * 5:
            continue
        x, y = x[ok], y[ok]
        q = pd.qcut(x.rank(method="first"), n_groups, labels=False)
        rows[dt] = y.groupby(q).mean()
    return pd.DataFrame(rows).T.sort_index()


def long_short(group_ret: pd.DataFrame, high=9, low=0) -> pd.Series:
    return group_ret[high] - group_ret[low]


def icir_weights(ic_matrix: pd.DataFrame, lookback: int = 12, min_periods: int = 6,
                 positive_only: bool = True) -> pd.DataFrame:
    """滚动 ICIR 动态加权：第 t 期权重只用截至 t-1 期的 IC（避免未来函数）

    positive_only=True 时，负 ICIR 因子权重置零后归一：
    负权重等价于对因子反向暴露，在因子有效性衰减时容易放大噪声，
    只做多正 ICIR 因子可提高权重稳定性。
    """
    mean = ic_matrix.rolling(lookback, min_periods=min_periods).mean().shift(1)
    std = ic_matrix.rolling(lookback, min_periods=min_periods).std().shift(1)
    raw = mean / std.replace(0, np.nan)
    raw = raw.clip(-3, 3)                      # 抑制极端权重
    if positive_only:
        raw = raw.clip(lower=0)
        w = raw.div(raw.sum(axis=1).replace(0, np.nan), axis=0)
    else:
        w = raw.div(raw.abs().sum(axis=1).replace(0, np.nan), axis=0)
    return w