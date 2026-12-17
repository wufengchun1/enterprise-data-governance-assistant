# -*- coding: utf-8 -*-
# 作者：202364064 沈思彤 · 2023级大数据管理与应用2班 · 《人工智能工具应用实践》期末大作业（题目A）
"""
S1 人工问题台账生成脚本（AI 辅助草稿，须经人工逐行核对、署名后使用）
抽样命令与教师一致：orders.sample(n=40, random_state=20261015)
六类问题：空值 / 重复 / 孤儿外键 / 格式不一致 / 金额异常 / 时间倒挂
基准日 2026-12-01；金额容差 0.01 元（精确到分）
作者：202364064 沈思彤
"""
import pandas as pd, os, re, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ANALYSIS = os.path.dirname(HERE)
ROOT = os.path.dirname(ANALYSIS)
RAW = os.path.join(ROOT, "01_数据", "原始数据")
OUT = os.path.join(ROOT, "02_分析", "中间结果")
BASELINE = pd.Timestamp("2026-12-01")
# 渠道标准写法（按业务与数据说明：线上/线下/小程序/电商为准，其他为不统一写法）
CHANNEL_OK = {"线上", "线下", "小程序", "电商"}

def read(n):
    return pd.read_csv(os.path.join(RAW, n), dtype=str, keep_default_na=False)

orders, customers, products = read("orders.csv"), read("customers.csv"), read("products.csv")
cust_ids, prod_ids = set(customers.customer_id), set(products.product_id)

# 全表真重复：order_id+line_no 出现>1次
dup_mask = orders.duplicated(["order_id", "line_no"], keep=False)
dup_keys = set(zip(orders.loc[dup_mask, "order_id"], orders.loc[dup_mask, "line_no"]))

def parse_date(x):
    for f in ("%Y-%m-%d", "%Y.%m.%d", "%d/%m/%Y", "%Y/%m/%d", "%Y年%m月%d日"):
        try: return pd.to_datetime(x, format=f)
        except Exception: pass
    return None

def check(row):
    flags, ev = [], []
    # ① 空值：store_id 空且线上类渠道属正常，不计问题
    empties = [c for c in orders.columns if row[c] == ""]
    real_empty = [c for c in empties if not (c == "store_id" and row["channel"] not in ("线下", "OFFLINE"))]
    if real_empty:
        flags.append("空值"); ev.append("异常空字段:" + ",".join(real_empty))
    # ② 重复（order_id+line_no）
    if (row["order_id"], row["line_no"]) in dup_keys:
        flags.append("重复"); ev.append(f"order_id={row['order_id']},line_no={row['line_no']}全表重复")
    # ③ 孤儿外键
    orph = []
    if row["customer_id"] and row["customer_id"] not in cust_ids: orph.append("customer_id=" + row["customer_id"])
    if row["product_id"] and row["product_id"] not in prod_ids: orph.append("product_id=" + row["product_id"])
    if orph:
        flags.append("孤儿外键"); ev.append("主表无对应:" + ",".join(orph))
    # ④ 格式不一致：日期非YYYY-MM-DD，或渠道写法不统一（含尾空格/别名）
    odd_date = "" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["order_date"]) else "order_date=" + repr(row["order_date"])
    odd_chan = "" if row["channel"] in CHANNEL_OK else "channel=" + repr(row["channel"])
    fmt = [x for x in (odd_date, odd_chan) if x]
    if fmt:
        flags.append("格式不一致"); ev.append("非标准写法:" + ",".join(fmt))
    # ⑤ 金额异常：勾稽(容差0.01元) / 数量<=0 / 折扣越界 / 成本空或负
    amt = []
    q = pd.to_numeric(row["quantity"], errors="coerce")
    up = pd.to_numeric(row["unit_price"], errors="coerce")
    dr = pd.to_numeric(row["discount_rate"], errors="coerce")
    pay = pd.to_numeric(row["pay_amount"], errors="coerce")
    cost = row["cost_amount"]
    expect = round(up * q * (1 - dr), 2) if pd.notna(q) and pd.notna(up) and pd.notna(dr) else None
    if expect is not None and abs(pay - expect) > 0.01:
        amt.append(f"勾稽:实付{pay} vs 应收{expect}")
    if pd.notna(q) and q <= 0: amt.append("数量<=0")
    if pd.notna(dr) and not (0 <= dr <= 1): amt.append("折扣率越界")
    if cost == "": amt.append("成本空值")
    elif pd.to_numeric(cost, errors="coerce") is not None and pd.to_numeric(cost, errors="coerce") < 0: amt.append("成本为负")
    if amt:
        flags.append("金额异常"); ev.append(";".join(amt))
    # ⑥ 时间倒挂/未来日期
    od, cd = parse_date(row["order_date"]), parse_date(row["created_at"][:10])
    tm = []
    if od and cd and cd < od: tm.append(f"创建{cd.date()}早于下单{od.date()}")
    if od and od > BASELINE: tm.append(f"未来日期:下单{od.date()}>基准日")
    if tm:
        flags.append("时间倒挂"); ev.append(";".join(tm))
    return ("、".join(flags) if flags else "无"), ("；".join(ev) if ev else "六类均未命中")

# ---- 抽样40行台账 ----
s = orders.sample(n=40, random_state=20261015).copy()
s["源行号"] = s.index + 2           # CSV 物理行号（含表头）
recs = []
for i, (idx, r) in enumerate(s.iterrows(), 1):
    cat, ev = check(r)
    recs.append({"样本序号": i, "源行号": r["源行号"], "order_id": r["order_id"], "line_no": r["line_no"],
                 "order_date": r["order_date"], "customer_id": r["customer_id"], "product_id": r["product_id"],
                 "quantity": r["quantity"], "unit_price": r["unit_price"], "discount_rate": r["discount_rate"],
                 "pay_amount": r["pay_amount"], "cost_amount": r["cost_amount"], "channel": r["channel"],
                 "store_id": r["store_id"], "order_status": r["order_status"], "created_at": r["created_at"],
                 "问题类别": cat, "证据与判定依据": ev})
ledger = pd.DataFrame(recs)
ledger.to_csv(os.path.join(OUT, "40行人工问题台账_候选.csv"), index=False, encoding="utf-8-sig")

print("=== 抽样40行 问题分布 ===")
from collections import Counter
c = Counter()
for f in ledger["问题类别"]:
    for x in str(f).split("、"):
        if x and x != "无": c[x] += 1
for k, v in c.most_common(): print(f"  {k}: {v}")
print("  无问题行:", (ledger["问题类别"] == "无").sum())

# ---- 全表补证：抽样未命中的类别，另定位实例 ----
n = orders.copy()
for col in ["quantity", "unit_price", "discount_rate", "pay_amount", "cost_amount"]:
    n[col] = pd.to_numeric(n[col], errors="coerce")
exp = (n["unit_price"] * n["quantity"] * (1 - n["discount_rate"])).round(2)
d = pd.to_datetime(n["order_date"].str.replace(".", "-", regex=False).str.replace("/", "-", regex=False)
                   .str.replace("年", "-", regex=False).str.replace("月", "-", regex=False).str.replace("日", "", regex=False),
                   errors="coerce")
supp = {}
supp["金额异常(勾稽)"] = n.loc[(n["pay_amount"] - exp).abs() > 0.01,
    ["order_id","line_no","quantity","unit_price","discount_rate","pay_amount"]].head(3)
supp["时间倒挂(创建<下单)"] = n.loc[(pd.to_datetime(n["created_at"].str[:10]) <
    pd.to_datetime(n["order_date"].str.replace(".","-",regex=False), errors="coerce")),
    ["order_id","line_no","order_date","created_at"]].head(3)
supp["未来日期(>2026-12-01)"] = n.loc[d > BASELINE, ["order_id","line_no","order_date","created_at"]].head(3)
supp["渠道不统一写法"] = n.loc[~n["channel"].isin(CHANNEL_OK), ["order_id","line_no","channel"]].drop_duplicates("channel").head(5)
with pd.ExcelWriter(os.path.join(OUT, "全表补证_未命中类别实例.xlsx")) as w:
    for name, df_ in supp.items(): df_.to_excel(w, sheet_name=name[:28], index=False)
print("\n=== 全表补证实例（抽样未命中的类别）===")
for name, df_ in supp.items():
    print(f"\n-- {name} --"); print(df_.to_string(index=False))
print("\n已保存: 40行人工问题台账_候选.csv / 全表补证_未命中类别实例.xlsx")
