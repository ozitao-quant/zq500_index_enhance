# -*- coding: utf-8 -*-
"""补齐剩余日线：每次查询放进子线程，超时即放弃该股，避免整轮卡死。"""
import os
import socket
import sys
import threading
import time

import baostock as bs
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

socket.setdefaulttimeout(25)

FIELDS = "date,code,close,preclose,volume,amount,turn,tradestatus,pctChg,peTTM,pbMRQ,psTTM,isST"
DAILY = config.DATA_DIR / "daily"


def fetch(code, timeout=45):
    result = {}

    def work():
        try:
            rs = bs.query_history_k_data_plus(
                code, FIELDS, start_date=config.DATA_START, end_date=config.DATA_END,
                frequency="d", adjustflag="2")
            rows = []
            while rs.next():
                rows.append(rs.get_row_data())
            result["df"] = pd.DataFrame(rows, columns=rs.fields)
        except Exception as e:                       # noqa: BLE001
            result["err"] = repr(e)

    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(timeout)
    if t.is_alive():
        return None, "timeout"
    if "err" in result:
        return None, result["err"]
    return result.get("df"), None


def main():
    zz = pd.read_csv(config.DATA_DIR / "zz500_constituents.csv", dtype=str)
    codes = sorted(zz["code"].unique())
    out = DAILY / f"{codes[0].replace('.', '_')}.csv"
    missing = [c for c in codes
               if not (DAILY / f"{c.replace('.', '_')}.csv").exists()]
    print(f"总计 {len(codes)} 只，缺失 {len(missing)} 只", flush=True)
    if not missing:
        return

    bs.login()
    ok = fail = 0
    t0 = time.time()
    for i, code in enumerate(missing, 1):
        df, err = fetch(code)
        if df is not None and len(df) > 0:
            df.to_csv(DAILY / f"{code.replace('.', '_')}.csv", index=False)
            ok += 1
        else:
            fail += 1
            print(f"  跳过 {code}: {err}", flush=True)
        if i % 20 == 0:
            el = time.time() - t0
            print(f"[{i}/{len(missing)}] ok={ok} fail={fail} "
                  f"{el / 60:.1f} 分钟", flush=True)
        if ok and ok % 40 == 0:
            try:
                bs.logout()
                bs.login()
            except Exception:                        # noqa: BLE001
                pass
    print(f"完成：新增 {ok}，失败 {fail}", flush=True)
    try:
        bs.logout()
    except Exception:                                # noqa: BLE001
        pass


if __name__ == "__main__":
    main()
