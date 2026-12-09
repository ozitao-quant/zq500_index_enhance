"""数据获取模块：基于 baostock 下载中证500成分股、日线行情、行业分类

数据字段说明（baostock 日线）:
    date 交易日, code 代码, close 收盘价(前复权), preclose 前收,
    volume 成交量, amount 成交额(元), turn 换手率(%),
    tradestatus 交易状态(1正常/0停牌), pctChg 涨跌幅(%),
    peTTM 滚动市盈率, pbMRQ 市净率, psTTM 滚动市销率, isST ST标记
"""
import time
from pathlib import Path

import baostock as bs
import pandas as pd

import config

DAILY_FIELDS = ("date,code,close,preclose,volume,amount,turn,tradestatus,"
                "pctChg,peTTM,pbMRQ,psTTM,isST")


def login():
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"baostock 登录失败: {lg.error_code} {lg.error_msg}")


def logout():
    bs.logout()


def _to_frame(rs):
    rows = []
    while rs.error_code == "0" and rs.next():
        rows.append(rs.get_row_data())
    return pd.DataFrame(rows, columns=rs.fields)


def get_constituents(dates, cache_path=None):
    """按给定日期列表获取中证500历史成分股，返回 DataFrame[snap_date, code]

    按期落盘（data/constituents/<date>.csv），中断后可断点续传。
    """
    cache_path = Path(cache_path or (config.DATA_DIR / "zz500_constituents.csv"))
    snap_dir = config.DATA_DIR / "constituents"
    snap_dir.mkdir(parents=True, exist_ok=True)
    for d in dates:
        fp = snap_dir / f"{d}.csv"
        if fp.exists() and fp.stat().st_size > 0:
            continue
        df = _to_frame(bs.query_zz500_stocks(date=d))
        if df.empty:
            print(f"[warn] {d} 无成分股返回")
            continue
        df[["code"]].assign(snap_date=d).to_csv(fp, index=False, encoding="utf-8-sig")
        print(f"[constituents] {d}: {len(df)} 只", flush=True)
    frames = [pd.read_csv(fp, dtype={"code": str})
              for fp in sorted(snap_dir.glob("*.csv"))]
    out = pd.concat(frames, ignore_index=True)
    out.to_csv(cache_path, index=False, encoding="utf-8-sig")
    return out


def _query_retry(fn, tries=4, wait=2.0):
    """带重登重试的查询封装：baostock 长时间批量请求会被服务端断开"""
    last = None
    for i in range(tries):
        try:
            rs = fn()
            if rs.error_code == "0":
                return rs
            last = RuntimeError(f"{rs.error_code} {rs.error_msg}")
        except Exception as e:      # 网络层异常（WinError 10054 等）
            last = e
        time.sleep(wait)
        try:
            bs.logout()
            login()
        except Exception:
            pass
    raise RuntimeError(f"查询失败: {last}")


def get_stock_basic(cache_path=None):
    """全部股票基础信息（含上市日期），用于剔除次新股"""
    cache_path = cache_path or (config.DATA_DIR / "stock_basic_v2.csv")
    if Path(cache_path).exists() and cache_path.stat().st_size > 1000:
        df = pd.read_csv(cache_path, dtype={"code": str})
        if "ipoDate" in df.columns and len(df) > 100:
            return df
    df = _to_frame(_query_retry(bs.query_stock_basic))
    if df.empty or "ipoDate" not in df.columns or len(df) < 100:
        raise RuntimeError(f"query_stock_basic 返回异常: shape={df.shape}")
    df.to_csv(cache_path, index=False, encoding="utf-8-sig")
    return df


def get_industry(cache_path=None):
    """行业分类（申万一级行业名称）"""
    cache_path = cache_path or (config.DATA_DIR / "stock_industry_v2.csv")
    if Path(cache_path).exists() and cache_path.stat().st_size > 1000:
        df = pd.read_csv(cache_path, dtype={"code": str})
        if "industry" in df.columns and len(df) > 100:
            return df
    rs = _query_retry(bs.query_stock_industry, tries=6, wait=3.0)
    df = _to_frame(rs)
    if df.empty or "industry" not in df.columns or len(df) < 100:
        raise RuntimeError(f"query_stock_industry 返回异常: shape={df.shape}")
    df = df[["code", "code_name", "industry"]].dropna(subset=["industry"])
    df.to_csv(cache_path, index=False, encoding="utf-8-sig")
    return df


def download_daily(codes, start=config.DATA_START, end=config.DATA_END, cache_dir=None):
    """逐只股票下载日线（前复权），本地缓存 csv，返回合并后的长表"""
    cache_dir = Path(cache_dir or config.CACHE_DIR)
    cache_dir.mkdir(parents=True, exist_ok=True)
    missing = []
    for i, code in enumerate(codes, 1):
        fp = cache_dir / f"{code.replace('.', '_')}.csv"
        if fp.exists():
            continue
        missing.append(code)
    print(f"[daily] 待下载 {len(missing)} / 共 {len(codes)} 只")
    t0 = time.time()
    for i, code in enumerate(missing, 1):
        fp = cache_dir / f"{code.replace('.', '_')}.csv"
        # 服务端对高频请求会主动断开，每 25 只重新登录一次并轻微限速
        if i > 1 and i % 25 == 1:
            try:
                bs.logout()
                login()
            except Exception:
                pass
        ok = False
        for attempt in range(3):
            try:
                rs = bs.query_history_k_data_plus(
                    code, DAILY_FIELDS, start_date=start, end_date=end,
                    frequency="d", adjustflag="2")
                if rs.error_code != "0":
                    raise RuntimeError(rs.error_msg)
                df = _to_frame(rs)
                if df.empty:
                    raise RuntimeError("empty result")
                df.to_csv(fp, index=False, encoding="utf-8-sig")
                ok = True
                break
            except Exception as e:
                if attempt == 2:
                    print(f"[warn] {code} 下载失败: {e}", flush=True)
                else:
                    time.sleep(2 + attempt * 2)
                    try:
                        bs.logout()
                        login()
                    except Exception:
                        pass
        time.sleep(0.15)
        if i % 50 == 0 or i == len(missing):
            el = time.time() - t0
            print(f"[daily] {i}/{len(missing)}  elapsed={el:.0f}s "
                  f"eta={el / i * (len(missing) - i):.0f}s", flush=True)
    frames = []
    for code in codes:
        fp = cache_dir / f"{code.replace('.', '_')}.csv"
        if fp.exists():
            frames.append(pd.read_csv(fp, dtype={"code": str}))
    panel = pd.concat(frames, ignore_index=True)
    for col in ["close", "preclose", "volume", "amount", "turn", "pctChg",
                "peTTM", "pbMRQ", "psTTM", "tradestatus", "isST"]:
        panel[col] = pd.to_numeric(panel[col], errors="coerce")
    return panel


def get_index_daily(code=config.BENCH_CODE, start=config.DATA_START,
                    end=config.DATA_END, cache_path=None):
    """指数日线（不复权）"""
    cache_path = cache_path or (config.DATA_DIR / f"index_{code.replace('.', '_')}.csv")
    if Path(cache_path).exists():
        df = pd.read_csv(cache_path)
    else:
        rs = bs.query_history_k_data_plus(
            code, "date,code,close,preclose,pctChg", start_date=start,
            end_date=end, frequency="d", adjustflag="3")
        df = _to_frame(rs)
        df.to_csv(cache_path, index=False, encoding="utf-8-sig")
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    return df
