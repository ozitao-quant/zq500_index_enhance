"""绘图模块（统一中文字体与配色）"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

import config

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = config.FIG_DPI
COLORS = {
    "research": "#1f4e79",
    "base": "#c00000",
    "bench": "#808080",
    "hs300": "#548235",
}


def _save(fig, name):
    path = config.FIG_DIR / f"{name}.png"
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"[fig] {path.name}")
    return path


def plot_nav(curves: dict, title="净值对比", name="01_nav_compare", log=False):
    fig, ax = plt.subplots(figsize=(9, 4.6))
    styles = {"研究模型": ("research", 1.8), "基准模型": ("base", 1.4),
              "中证500": ("bench", 1.2), "沪深300": ("hs300", 1.2)}
    for label, s in curves.items():
        c, lw = styles.get(label, ("#333333", 1.2))
        ax.plot(s.index, s.values, label=label, color=COLORS.get(c, c), lw=lw)
    if log:
        ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:.2f}"))
    ax.set_title(title, fontsize=12)
    ax.set_ylabel("累计净值")
    ax.grid(alpha=0.3, linestyle="--")
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    return _save(fig, name)


def plot_excess(nav, bench, title="超额收益净值", name="02_excess_nav"):
    ex = nav / bench.reindex(nav.index).ffill()
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.plot(ex.index, ex.values, color=COLORS["research"], lw=1.6)
    ax.axhline(1, color="grey", lw=0.8, ls="--")
    ax.set_title(title, fontsize=12)
    ax.set_ylabel("超额净值")
    ax.grid(alpha=0.3, ls="--")
    return _save(fig, name)


def plot_drawdown(nav, bench, name="03_drawdown"):
    dd = nav / nav.cummax() - 1
    ddb = bench.reindex(nav.index).ffill() / bench.reindex(nav.index).ffill().cummax() - 1
    fig, ax = plt.subplots(figsize=(9, 3.4))
    ax.fill_between(dd.index, dd.values, 0, color=COLORS["research"], alpha=0.35, label="研究模型")
    ax.plot(ddb.index, ddb.values, color=COLORS["bench"], lw=1.0, label="中证500")
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_title("回撤对比", fontsize=12)
    ax.grid(alpha=0.3, ls="--")
    ax.legend(frameon=False, fontsize=9)
    return _save(fig, name)


def plot_ic_bars(ic_df: pd.DataFrame, name="04_ic_bars"):
    """各因子 IC 均值柱状图 + 标签"""
    mean = ic_df.mean().sort_values()
    fig, ax = plt.subplots(figsize=(9, 4))
    cols = [COLORS["research"] if v > 0 else "#a03030" for v in mean.values]
    ax.barh(mean.index, mean.values, color=cols, alpha=0.85)
    for i, v in enumerate(mean.values):
        ax.text(v + (0.003 if v >= 0 else -0.003), i, f"{v:+.3f}",
                va="center", ha="left" if v >= 0 else "right", fontsize=9)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_title("各因子月度 IC 均值（秩相关）", fontsize=12)
    ax.grid(axis="x", alpha=0.3, ls="--")
    return _save(fig, name)


def plot_ic_series(ic_df: pd.DataFrame, name="05_ic_series"):
    fig, ax = plt.subplots(figsize=(9, 4))
    for col in ic_df.columns:
        ax.plot(ic_df.index, ic_df[col], lw=1.0, label=col, alpha=0.85)
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title("核心因子 IC 时序", fontsize=12)
    ax.grid(alpha=0.3, ls="--")
    ax.legend(ncol=5, fontsize=7.5, frameon=False, loc="lower left")
    return _save(fig, name)


def plot_group_nav(group_nav: pd.DataFrame, title="因子分组净值（G1=因子值最低）",
                   name="06_group_nav"):
    fig, ax = plt.subplots(figsize=(9, 4.4))
    cmap = plt.get_cmap("RdYlBu_r")
    for i, col in enumerate(group_nav.columns):
        ax.plot(group_nav.index, group_nav[col], lw=1.2,
                color=cmap(i / max(len(group_nav.columns) - 1, 1)), label=f"G{col + 1}")
    ax.set_title(title, fontsize=12)
    ax.grid(alpha=0.3, ls="--")
    ax.legend(ncol=5, fontsize=8, frameon=False, loc="upper left")
    return _save(fig, name)


def plot_bar_series(s: pd.Series, title, ylabel="", name="07_bar", pct=True):
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.bar(s.index.astype(str), s.values, color=COLORS["research"], alpha=0.85)
    if pct:
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_title(title, fontsize=12)
    ax.set_ylabel(ylabel)
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", fontsize=7.5)
    ax.grid(axis="y", alpha=0.3, ls="--")
    return _save(fig, name)


def plot_two_panel_bar(series_a: pd.Series, series_b: pd.Series, title, name,
                       label_a="样本内", label_b="样本外", pct=True):
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), sharey=True)
    for ax, s, lab, c in [(axes[0], series_a, label_a, COLORS["research"]),
                          (axes[1], series_b, label_b, "#c08000")]:
        ax.bar(s.index, s.values, color=c, alpha=0.85)
        ax.set_title(f"{title}（{lab}）", fontsize=10.5)
        if pct:
            ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
        ax.grid(axis="y", alpha=0.3, ls="--")
        plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8)
    return _save(fig, name)


def plot_scatter(x, y, title, xlabel, ylabel, name):
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    ax.scatter(x, y, s=14, alpha=0.7, color=COLORS["research"], edgecolors="none")
    if len(x) > 2:
        b = np.polyfit(np.asarray(x, float), np.asarray(y, float), 1)
        xs = np.linspace(min(x), max(x), 50)
        ax.plot(xs, np.polyval(b, xs), color=COLORS["base"], lw=1.2)
    ax.set_xlabel(xlabel, fontsize=9.5)
    ax.set_ylabel(ylabel, fontsize=9.5)
    ax.set_title(title, fontsize=11)
    ax.grid(alpha=0.3, ls="--")
    return _save(fig, name)


def plot_industry_exposure(port_w: pd.Series, bench_w: pd.Series, name="10_industry"):
    idx = bench_w.reindex(port_w.index).fillna(0).sort_values(ascending=False).index
    x = np.arange(len(idx))
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(x - 0.2, port_w.reindex(idx).fillna(0).values, 0.4, label="研究模型",
           color=COLORS["research"])
    ax.bar(x + 0.2, bench_w.reindex(idx).fillna(0).values, 0.4, label="中证500",
           color=COLORS["bench"])
    ax.set_xticks(x)
    ax.set_xticklabels(idx, rotation=45, ha="right", fontsize=8)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_title("行业权重分布对比（最近一期）", fontsize=11.5)
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.3, ls="--")
    return _save(fig, name)


def plot_annual_grouped(yearly: pd.DataFrame, name="07_annual"):
    """分年度收益分组柱状图"""
    cols = [c for c in ["研究模型", "基准模型", "中证500", "沪深300"] if c in yearly.columns]
    x = np.arange(len(yearly.index))
    width = 0.8 / max(len(cols), 1)
    fig, ax = plt.subplots(figsize=(9, 4))
    cmap = {"研究模型": COLORS["research"], "基准模型": COLORS["base"],
            "中证500": COLORS["bench"], "沪深300": COLORS["hs300"]}
    for i, c in enumerate(cols):
        ax.bar(x + i * width - 0.4 + width / 2, yearly[c].values, width, label=c,
               color=cmap.get(c, "#777777"))
    ax.set_xticks(x)
    ax.set_xticklabels([str(i) for i in yearly.index])
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.axhline(0, color="black", lw=0.8)
    ax.set_title("分年度收益率对比", fontsize=12)
    ax.legend(frameon=False, ncol=4, fontsize=9)
    ax.grid(axis="y", alpha=0.3, ls="--")
    return _save(fig, name)


def plot_heatmap(df: pd.DataFrame, title, name, cmap="RdBu_r"):
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    im = ax.imshow(df.values, cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(len(df.columns)))
    ax.set_xticklabels(df.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(df.index)))
    ax.set_yticklabels(df.index, fontsize=8)
    for i in range(df.shape[0]):
        for j in range(df.shape[1]):
            v = df.values[i, j]
            if np.isfinite(v):
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7,
                        color="white" if abs(v) > 0.6 else "black")
    fig.colorbar(im, ax=ax, shrink=0.8)
    ax.set_title(title, fontsize=11.5)
    return _save(fig, name)


def plot_attr_bars(summary: pd.DataFrame, name="08_attribution"):
    """因子收益贡献柱状图（年化）"""
    s = summary["年化贡献"].dropna()
    s = s[s.index != "组合总收益"]
    fig, ax = plt.subplots(figsize=(9, 4))
    cols = [COLORS["research"] if v > 0 else "#a03030" for v in s.values]
    ax.bar(s.index, s.values, color=cols, alpha=0.85)
    ax.axhline(0, color="black", lw=0.8)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_title("组合收益分解：各因子年化贡献", fontsize=12)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8.5)
    ax.grid(axis="y", alpha=0.3, ls="--")
    return _save(fig, name)


def plot_simple_bar(index, values, title, ylabel, name, pct=True, color=None):
    fig, ax = plt.subplots(figsize=(8.6, 3.6))
    ax.bar([str(i) for i in index], values, color=color or COLORS["research"], alpha=0.85)
    if pct:
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
    ax.set_title(title, fontsize=11.5)
    ax.set_ylabel(ylabel)
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8)
    ax.grid(axis="y", alpha=0.3, ls="--")
    return _save(fig, name)
