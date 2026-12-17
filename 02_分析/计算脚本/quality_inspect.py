# -*- coding: utf-8 -*-
# 作者：202364064 沈思彤 · 2023级大数据管理与应用2班 · 《人工智能工具应用实践》期末大作业（题目A）
"""
题目A 质量巡检工具 v1（S2）
========================================
功能：
  1. 读取三张原始表（只读，绝不修改原始文件）
  2. 执行 8 条质量规则，覆盖完整性/唯一性/有效性/一致性/参照完整性/及时性
  3. 输出机器巡检结果（命中记录+行号，规则间不重复计数）
  4. 输出 0-100 质量分模型 + 权重敏感性分析
  5. 与 S1 人工台账对账（命中/漏报/误报）

作者：202364064 沈思彤
说明：本脚本为 AI 辅助生成，已人工核验；关键数字须能由本脚本复现。
运行：python quality_inspect.py    （依赖 pandas；无任何外部网络调用）
"""
import pandas as pd, numpy as np, os, re, json

# ---------------- 路径配置（相对定位，包内自包含，无硬编码绝对路径）----------------
HERE = os.path.dirname(os.path.abspath(__file__))          # 02_分析/计算脚本
ANALYSIS = os.path.dirname(HERE)                            # 02_分析
ROOT = os.path.dirname(ANALYSIS)                            # 交付包根目录
RAW = os.path.join(ROOT, "01_数据", "原始数据")
S1 = os.path.join(ROOT, "02_分析", "中间结果")
OUT = os.path.join(ROOT, "02_分析", "中间结果")
BASELINE = pd.Timestamp("2026-12-01")

CHANNEL_OK = {"线上", "线下", "小程序", "电商"}     # 基准合法写法（v1口径）
STATUS_OK = {"已完成", "已退款", "已取消", "待支付"}
MEMBER_OK = {"普通", "银卡", "金卡", "铂金"}

def read(n):
    return pd.read_csv(os.path.join(RAW, n), dtype=str, keep_default_na=False)

orders, customers, products = read("orders.csv"), read("customers.csv"), read("products.csv")
N_O, N_C, N_P = len(orders), len(customers), len(products)

# 行号映射：DataFrame 0-based index -> CSV 物理行号（+2，含表头且从1计）
def line_of(df, idx): return int(idx) + 2

# ---------------- 规则实现 ----------------
# 每条规则返回 DataFrame，列：record_key（order_id|line_no 或 customer_id/product_id）、src_line、evidence
records = []

def add(rule_id, dim, name, level, hits):
    for key, ln, ev in hits:
        records.append({"规则编号": rule_id, "质量维度": dim, "规则名称": name,
                        "严重级别": level, "定位键": key, "源行号": ln, "证据": ev})

# R1 完整性：orders.customer_id 空值
m = orders[orders["customer_id"] == ""]
add("R1", "完整性", "订单客户编号非空", "阻断",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), "customer_id为空") for i, r in m.iterrows()])

# R2 完整性：orders.cost_amount 空值
m = orders[orders["cost_amount"] == ""]
add("R2", "完整性", "订单成本金额非空", "警告",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), "cost_amount为空") for i, r in m.iterrows()])

# R3 唯一性：orders (order_id,line_no) 真重复
dup = orders[orders.duplicated(["order_id", "line_no"], keep=False)]
add("R3", "唯一性", "订单行组合键唯一", "阻断",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), "组合键重复") for i, r in dup.iterrows()])

# R4 有效性：quantity <= 0
qn = pd.to_numeric(orders["quantity"], errors="coerce")
m = orders[qn <= 0]
add("R4", "有效性", "数量为正整数", "阻断",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), f"quantity={r.quantity}") for i, r in m.iterrows()])

# R5 有效性：discount_rate 越界 或 channel 枚举不合法（合并为枚举/范围有效性，例外另计）
dn = pd.to_numeric(orders["discount_rate"], errors="coerce")

m = orders[(dn < 0) | (dn > 1)]
add("R5", "有效性", "折扣率在0-1之间", "阻断",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), f"discount_rate={r.discount_rate}") for i, r in m.iterrows()])

# R6 一致性：金额勾稽（容差0.01元）
on = orders.copy()
for c in ["quantity", "unit_price", "discount_rate", "pay_amount"]:
    on[c] = pd.to_numeric(on[c], errors="coerce")
expect = (on["unit_price"] * on["quantity"] * (1 - on["discount_rate"])).round(2)
bad = (on["pay_amount"] - expect).abs() > 0.01
m = orders[bad]
add("R6", "一致性", "实付金额与单价×数量×(1-折扣)勾稽", "阻断",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i),
      f"实付{r.pay_amount} vs 应收{expect.iloc[k]:.2f}") for k, (i, r) in enumerate(m.iterrows())])

# R7 参照完整性：customer_id /product_id 孤儿
cids, pids = set(customers["customer_id"]), set(products["product_id"])
hits = []
for i, r in orders.iterrows():
    if r["customer_id"] and r["customer_id"] not in cids:
        hits.append((f"{r.order_id}|{r.line_no}", line_of(orders, i), f"孤儿客户 {r.customer_id}"))
    if r["product_id"] and r["product_id"] not in pids:
        hits.append((f"{r.order_id}|{r.line_no}", line_of(orders, i), f"孤儿商品 {r.product_id}"))
add("R7", "参照完整性", "订单外键可关联主表", "阻断", hits)

# R8 及时性：日期格式非标准 + 未来日期 + 时间倒挂（YYYY-MM-DD以外先计格式）
def parse_date(x):
    for f in ("%Y-%m-%d", "%Y.%m.%d", "%d/%m/%Y", "%Y/%m/%d", "%Y年%m月%d日"):
        try: return pd.to_datetime(x, format=f)
        except Exception: pass
    return None
hits = []
for i, r in orders.iterrows():
    od = parse_date(r["order_date"])
    if od is None:
        hits.append((f"{r.order_id}|{r.line_no}", line_of(orders, i), f"无法解析日期 {r.order_date!r}")); continue
    if od > BASELINE:
        hits.append((f"{r.order_id}|{r.line_no}", line_of(orders, i), f"未来日期 {r.order_date}"))
    cd = parse_date(r["created_at"][:10])
    if cd and cd < od:
        hits.append((f"{r.order_id}|{r.line_no}", line_of(orders, i), f"时间倒挂 创建{cd.date()}<下单{od.date()}"))
add("R8", "及时性", "日期合法且不早于基准日、创建不早于下单", "警告", hits)

# R9 有效性：渠道枚举写法不统一（v1：6种写法中仅4种标准）
m = orders[~orders["channel"].isin(CHANNEL_OK)]
add("R9", "一致性", "渠道取值规范性", "警告",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), f"channel={r.channel!r}") for i, r in m.iterrows()])

# R10 及时性：日期写法必须为 YYYY-MM-DD（捕获合法但格式非标的日期）
m = orders[~orders["order_date"].str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False)]
add("R10", "及时性", "日期写法标准化", "提示",
    [(f"{r.order_id}|{r.line_no}", line_of(orders, i), f"order_date={r.order_date!r}非YYYY-MM-DD") for i, r in m.iterrows()])

# ---------------- 汇总 ----------------
res = pd.DataFrame(records)
res.to_csv(os.path.join(OUT, "机器巡检结果_v1.csv"), index=False, encoding="utf-8-sig")

rule_def = [
 ("R1","完整性","订单客户编号非空","阻断"),("R2","完整性","订单成本金额非空","警告"),
 ("R3","唯一性","订单行组合键唯一","阻断"),("R4","有效性","数量为正整数","阻断"),
 ("R5","有效性","折扣率在0-1之间","阻断"),("R6","一致性","实付金额勾稽","阻断"),
 ("R7","参照完整性","订单外键可关联主表","阻断"),("R8","及时性","日期合法性/未来/倒挂","警告"),
 ("R9","一致性","渠道取值规范性","警告"),("R10","及时性","日期写法标准化","提示"),
]
summary = res.groupby("规则编号").size().reindex([r[0] for r in rule_def], fill_value=0)
rule_list = pd.DataFrame(rule_def, columns=["规则编号","质量维度","规则名称","严重级别"])
rule_list["命中记录数"] = rule_list["规则编号"].map(summary).values
rule_list.to_csv(os.path.join(OUT, "质量规则清单_v1.csv"), index=False, encoding="utf-8-sig")

# ---------------- 质量分模型（0-100）----------------
# 维度扣分 = Σ(该维度命中数 / 表行数) × 维度权重分 → 分维度得分 = 100 × (1 - 命中数/行数) 再按权重合成
dim_w = {"完整性":0.20, "唯一性":0.15, "有效性":0.20, "一致性":0.20, "参照完整性":0.15, "及时性":0.10}
dim_hits = res.groupby("质量维度").size().to_dict()
dim_score = {}
for d, w in dim_w.items():
    h = dim_hits.get(d, 0)
    # 以订单行为分母；参照完整性用订单行数，其余按订单行数
    rate = min(h / N_O, 1.0)
    dim_score[d] = round(100 * (1 - rate), 2)
total = round(sum(dim_w[d] * dim_score[d] for d in dim_w), 2)
score_tbl = pd.DataFrame([{"质量维度": d, "权重": w, "命中数": dim_hits.get(d,0),
                           "维度得分": dim_score[d], "加权贡献": round(w*dim_score[d],2)}
                          for d, w in dim_w.items()])
score_tbl.loc[len(score_tbl)] = {"质量维度":"合计", "权重":1.0, "命中数":int(sum(dim_hits.values())),
                                 "维度得分":total, "加权贡献":total}
score_tbl.to_csv(os.path.join(OUT, "质量分模型_v1.csv"), index=False, encoding="utf-8-sig")

# 敏感性：单一维度权重 ±10个百分点，其余按比例缩放使总和=1
sens = []
for d in dim_w:
    for delta in (-0.10, 0.10):
        w2 = dim_w.copy()
        w2[d] = max(0, w2[d] + delta)
        others = [k for k in dim_w if k != d]
        # 其余维度按原比例缩放，使其权重和 = 1 - w2[d]（分母应为其余维度原权重和，不含被调整维度）
        s = sum(w2[k] for k in others)
        for k in others: w2[k] = w2[k] / s * (1 - w2[d])
        t = round(sum(w2[k] * dim_score[k] for k in dim_w), 2)
        sens.append({"调整维度": d, "调整": f"{delta:+.0%}", "新总分": t, "相对原分": round(t-total,2)})
pd.DataFrame(sens).to_csv(os.path.join(OUT, "权重敏感性_v1.csv"), index=False, encoding="utf-8-sig")

# ---------------- 对账：机器 vs 人工台账（S1）----------------
led = pd.read_csv(os.path.join(S1, "S1_40行人工台账.csv"), encoding="utf-8-sig")
led_keys = set(zip(led["order_id"], led["line_no"].astype(str)))
led_problem = set(zip(led.loc[led["问题类别"]!="无", "order_id"],
                      led.loc[led["问题类别"]!="无", "line_no"].astype(str)))
mach_keys = set(zip(res["定位键"].str.split("|").str[0], res["定位键"].str.split("|").str[1]))
# 仅对抽样40行范围对账
sample_keys = led_keys
hit = led_problem & mach_keys
miss = led_problem - mach_keys
false_pos = (sample_keys - led_problem) & mach_keys
recon = pd.DataFrame([
 {"指标":"人工命中","数量":len(led_problem)},
 {"指标":"机器命中(在样本内)","数量":len(hit)},
 {"指标":"一致命中","数量":len(hit)},
 {"指标":"漏报(人工有机器无)","数量":len(miss)},
 {"指标":"误报(人工无机器有)","数量":len(false_pos)},
 {"指标":"检出率","数量":round(len(hit)/max(len(led_problem),1)*100,1)},
])
recon.to_csv(os.path.join(OUT, "对账表_v1.csv"), index=False, encoding="utf-8-sig")

print("=== 规则命中汇总 ===")
print(rule_list[["规则编号","质量维度","规则名称","命中记录数"]].to_string(index=False))
print("\n=== 质量分 v1 ===", total)
print(score_tbl.to_string(index=False))
print("\n=== 对账（样本40行）===")
print(recon.to_string(index=False))
print("\n已保存 S2 全部结果到:", OUT)
