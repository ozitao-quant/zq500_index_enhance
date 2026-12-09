"""因子预处理：MAD 去极值 → 标准化 → 行业中性化"""
import numpy as np
import pandas as pd


def mad_winsorize(df: pd.DataFrame, k: float = 5.0) -> pd.DataFrame:
    """绝对中位差去极值，逐期（行）处理"""
    med = df.median(axis=1)
    mad = (df.sub(med, axis=0)).abs().median(axis=1)
    scale = 1.4826 * mad
    lo = med - k * scale
    hi = med + k * scale
    return df.clip(lower=lo, upper=hi, axis=0)


def zscore(df: pd.DataFrame) -> pd.DataFrame:
    """截面 z-score 标准化"""
    mu = df.mean(axis=1)
    sd = df.std(axis=1, ddof=0)
    return df.sub(mu, axis=0).div(sd.replace(0, np.nan), axis=0)


def industry_neutralize(df: pd.DataFrame, industry: pd.Series) -> pd.DataFrame:
    """行业中性化：行业内去均值后再全截面标准化，等价于对行业哑变量回归取残差"""
    ind = industry.reindex(df.columns)
    out = pd.DataFrame(index=df.index, columns=df.columns, dtype=float)
    for dt in df.index:
        row = df.loc[dt]
        grp = row.groupby(ind)
        resid = row - grp.transform("mean")
        sd = resid.std(ddof=0)
        out.loc[dt] = resid / sd if sd and not np.isnan(sd) else resid
    return out


def size_neutralize(df: pd.DataFrame, size: pd.DataFrame) -> pd.DataFrame:
    """市值中性化：对 ln(市值) 做截面回归取残差（可选步骤，用于剥离规模暴露）"""
    out = pd.DataFrame(index=df.index, columns=df.columns, dtype=float)
    for dt in df.index:
        y = df.loc[dt].astype(float)
        x = size.loc[dt].astype(float) if dt in size.index else None
        if x is None:
            out.loc[dt] = y
            continue
        mask = y.notna() & x.notna()
        if mask.sum() < 10:
            out.loc[dt] = y
            continue
        xx = np.column_stack([np.ones(mask.sum()), x[mask].values])
        beta, *_ = np.linalg.lstsq(xx, y[mask].values, rcond=None)
        resid = y.copy()
        resid[mask] = y[mask].values - xx @ beta
        out.loc[dt] = resid
    return out


def preprocess_panel(factor_df: pd.DataFrame, industry: pd.Series,
                     size: pd.DataFrame = None, neutralize_industry=True):
    """完整预处理流水线"""
    df = mad_winsorize(factor_df)
    df = zscore(df)
    if neutralize_industry:
        df = industry_neutralize(df, industry)
    if size is not None:
        df = size_neutralize(df, size)
        df = zscore(df)
    return df
