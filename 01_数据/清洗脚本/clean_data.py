#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""订单清洗：按 (order_id,line_no) 去重，保留原 CSV 行号与空值标记。202364064 沈思彤"""
import csv, os, argparse
ap = argparse.ArgumentParser(); ap.add_argument("--raw", required=True); ap.add_argument("--out", required=True)
a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
with open(os.path.join(a.raw, "orders.csv"), encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
seen = set(); kept = []; dropped = []
for i, r in enumerate(rows, start=2):
    k = (r["order_id"], r["line_no"])
    if k in seen:
        dropped.append([i, r["order_id"], r["line_no"], r["order_date"], r["pay_amount"], "组合键重复，保留首条"])
    else:
        seen.add(k); rr = dict(r); rr["_line"] = i
        rr["cost_missing"] = (r["cost_amount"].strip() == "")
        rr["cust_missing"] = (r["customer_id"].strip() == "")
        kept.append(rr)
with open(os.path.join(a.out, "清洗后订单.csv"), "w", encoding="utf-8-sig", newline="") as f:
    cols = ["order_id","line_no","order_date","customer_id","product_id","quantity","unit_price","discount_rate","pay_amount","cost_amount","channel","store_id","order_status","created_at","成本空","客户编号空","原CSV行号"]
    w = csv.writer(f); w.writerow(cols)
    for r in kept:
        w.writerow([r.get(c,"") for c in ["order_id","line_no","order_date","customer_id","product_id","quantity","unit_price","discount_rate","pay_amount","cost_amount","channel","store_id","order_status","created_at"]] +
                   ["是" if r["cost_missing"] else "否", "是" if r["cust_missing"] else "否", r["_line"]])
with open(os.path.join(a.out, "清洗删除记录.csv"), "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f); w.writerow(["CSV行号","order_id","line_no","order_date","pay_amount","删除原因"]); w.writerows(dropped)
print("清洗完成:", len(rows), "->", len(kept), "删除", len(dropped))
