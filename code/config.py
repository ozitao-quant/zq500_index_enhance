"""全局参数配置 —— 中证500指数增强多因子策略"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "daily"
OUT_DIR = ROOT / "output"
FIG_DIR = OUT_DIR / "figures"
TAB_DIR = OUT_DIR / "tables"
for _p in (DATA_DIR, CACHE_DIR, OUT_DIR, FIG_DIR, TAB_DIR):
    _p.mkdir(parents=True, exist_ok=True)

# ---------------- 时间区间 ----------------
DATA_START = "2020-01-01"     # 数据下载起点（预留因子预热窗口）
DATA_END = "2026-11-30"       # 数据终点
BT_START = "2021-01-01"       # 样本内回测起点
OOS_START = "2026-01-01"      # 样本外（模拟实盘）起点

# ---------------- 标的与基准 ----------------
BENCH_CODE = "sh.000905"      # 中证500
UNIVERSE_INDEX = "zz500"

# ---------------- 交易与组合参数 ----------------
REBAL_FREQ = "M"              # 月度调仓，可选 W / 2W / M / Q
N_HOLD = 150                  # 研究模型持股数量
IND_CAP_RATIO = 0.25          # 单一行业最多持有该行业成分股的比例
COST_RATE = 0.0030            # 单边综合交易成本（佣金+印花税+冲击成本）
WARMUP_DAYS = 260             # 因子预热交易日
MIN_LIST_DAYS = 180           # 剔除上市不满 6 个月的新股（自然日）

# ---------------- 因子定义 ----------------
# 方向: 1 表示数值越大越看多, -1 表示越小越看多
FACTORS = {
    "EP":     {"dir": 1,  "desc": "盈利收益率 1/PE_TTM", "cat": "估值"},
    "BP":     {"dir": 1,  "desc": "账面市值比 1/PB_MRQ", "cat": "估值"},
    "SP":     {"dir": 1,  "desc": "营收市值比 1/PS_TTM", "cat": "估值"},
    "ROE":    {"dir": 1,  "desc": "ROE_TTM = PB/PE", "cat": "质量"},
    "DROE":   {"dir": 1,  "desc": "ROE 同比变化", "cat": "质量"},
    "REV":    {"dir": -1, "desc": "20 日反转", "cat": "量价"},
    "MOM":    {"dir": 1,  "desc": "120 日动量", "cat": "量价"},
    "VOL":    {"dir": -1, "desc": "60 日波动率", "cat": "量价"},
    "TURN":   {"dir": -1, "desc": "20 日平均换手率", "cat": "量价"},
    "SIZE":   {"dir": -1, "desc": "对数流通市值", "cat": "规模"},
}

# 基准模型（市值 + 估值）与研究模型的因子构成
# 研究模型的因子由样本内 IC 显著性检验（|t| ≥ 1.5 且方向为正）筛出，
# 候选池为下方 CANDIDATE_FACTORS 的 10 个因子
BASE_FACTORS = ["SIZE", "EP", "BP"]
CANDIDATE_FACTORS = ["SIZE", "EP", "BP", "SP", "ROE", "DROE", "REV", "MOM", "VOL", "TURN"]
RESEARCH_FACTORS = ["SIZE", "EP", "BP", "SP", "VOL", "TURN"]
SCREEN_T_THRESHOLD = 1.5       # 因子进入研究模型的 t 值门槛

# 因子权重方案: equal / icir / icir_pos / ic
WEIGHT_SCHEME = "icir_pos"     # 只对正 ICIR 因子赋权并归一，避免负权重反向下注
IC_LOOKBACK = 12              # ICIR 权重使用过去 12 个月 IC
SCORE_WEIGHT_POWER = 2.0      # 组合内按综合打分的名次幂次加权（1.0 为等权）

# ---------------- 绘图 ----------------
FIG_DPI = 150
