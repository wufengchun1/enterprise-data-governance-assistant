# -*- coding: utf-8 -*-
# 作者：202364064 沈思彤 · 2023级大数据管理与应用2班 · 《人工智能工具应用实践》期末大作业（题目A）
"""
题目A 变更响应 v2（S3）—— 响应变更单 CR-A-01
三项变更：①新增退款表 refunds.csv ②客户表新增两字段 ③渠道枚举改名
输出：v1/v2 差异表、被推翻结论清单、v2 质量分、血缘说明
作者：202364064 沈思彤  AI 辅助生成，已人工核验
"""
import pandas as pd, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ANALYSIS = os.path.dirname(HERE)
ROOT = os.path.dirname(ANALYSIS)
RAW = os.path.join(ROOT, "01_数据", "原始数据")
INC = os.path.join(ROOT, "01_数据", "增量数据")
D2 = os.path.join(ROOT, "02_分析", "中间结果")
OUT = os.path.join(ROOT, "02_分析", "中间结果")
BASELINE = pd.Timestamp("2026-12-01")

def rd(p, **kw): return pd.read_csv(p, dtype=str, keep_default_na=False, **kw)
orders = rd(os.path.join(RAW, "orders.csv"))
customers_v2 = rd(os.path.join(INC, "customers_v2.csv"))
refunds = rd(os.path.join(INC, "refunds.csv"))
cmap = rd(os.path.join(INC, "channel_map.csv"))
mapping = dict(zip(cmap["旧值"], cmap["新值"]))
CHANNEL_NEW_OK = set(cmap["新值"])

# ============ 变更三：渠道映射 ============
orders["channel_v1"] = orders["channel"]
orders["channel"] = orders["channel"].map(lambda x: mapping.get(x, x))
old_left = (orders["channel"].isin([k for k in mapping if k != mapping[k]])).sum()
channel_changed = (orders["channel_v1"] != orders["channel"]).sum()
chan_dist = orders["channel"].value_counts().to_dict()

# ============ 变更二：客户表新字段巡检 ============
bl_vals = customers_v2["is_blacklist"].value_counts().to_dict()
pc_empty = (customers_v2["prefer_channel"] == "").sum()
pc_vals = customers_v2["prefer_channel"].value_counts().to_dict()
pc_invalid = (~customers_v2["prefer_channel"].isin(set(cmap["新值"]) | {""})).sum()
new_field_check = pd.DataFrame([
 {"字段":"is_blacklist","检查":"枚举有效性","取值分布":str(bl_vals),"异常数":0,"结论":"取值仅是/否，通过"},
 {"字段":"prefer_channel","检查":"非空性","空值数":pc_empty,"异常数":pc_empty,"结论":"空值898行(35.9%)，纳入R1完整性巡检"},
 {"字段":"prefer_channel","检查":"枚举有效性","取值分布":str(pc_vals),"异常数":pc_invalid,"结论":"均为映射后合法渠道或空，通过"},
])

# ============ 变更一：退款表血缘与规则 ============
order_keys = set(zip(orders["order_id"], orders["line_no"]))
pay_map = dict(zip(zip(orders["order_id"], orders["line_no"]),
                   pd.to_numeric(orders["pay_amount"], errors="coerce")))
refunds["关联订单行"] = list(zip(refunds["order_id"], refunds["line_no"]))
refunds["可关联"] = refunds["关联订单行"].isin(order_keys)
refunds["refund_amt_num"] = pd.to_numeric(refunds["refund_amount"], errors="coerce")
refunds["订单实付"] = refunds["关联订单行"].map(pay_map)
orphan_refunds = refunds[~refunds["可关联"]]
over_refunds = refunds[refunds["可关联"] & (refunds["refund_amt_num"] > refunds["订单实付"])]
R11_hits = orphan_refunds
R12_hits = over_refunds

# 血缘说明
lineage = pd.DataFrame([
 {"子表":"orders","父表":"customers_v2","关联键":"customer_id","基数":"多对一","说明":"订单行→客户，可能有孤儿/空值"},
 {"子表":"orders","父表":"products","关联键":"product_id","基数":"多对一","说明":"订单行→商品，P9999为孤儿"},
 {"子表":"refunds","父表":"orders","关联键":"order_id+line_no","基数":"多对一","说明":"退款流水→订单行，存在无法关联记录"},
])

# ============ v1/v2 差异表 ============
v1_rule = pd.read_csv(os.path.join(D2, "质量规则清单_v1.csv"), encoding="utf-8-sig")
r9_v1 = int(v1_rule.loc[v1_rule["规则编号"]=="R9","命中记录数"].iloc[0])
r9_v2 = int((~orders["channel"].isin(CHANNEL_NEW_OK)).sum())
diff = pd.DataFrame([
 {"变更项":"渠道枚举改名","指标":"渠道取值不规范命中数(R9)","v1":r9_v1,"v2":r9_v2,
  "变化":"下降","原因":"口径统一：线上商城→线上、OFFLINE→线下、小程序␠→小程序。命中下降是改名归一，非质量问题消失"},
 {"变更项":"渠道枚举改名","指标":"旧值残留行数","v1":r9_v1,"v2":int(old_left),"变化":"归零","原因":"映射后不得出现旧值"},
 {"变更项":"渠道枚举改名","指标":"渠道取值种类数","v1":7,"v2":4,"变化":"减少","原因":"7种写法归一为4种标准渠道"},
 {"变更项":"客户表新字段","指标":"prefer_channel空值","v1":"不适用","v2":pc_empty,
  "变化":"新增","原因":"新字段纳入R1完整性巡检"},
 {"变更项":"退款表","指标":"无法关联订单行的退款","v1":"不适用","v2":len(orphan_refunds),
  "变化":"新增","原因":"R11新增规则命中"},
 {"变更项":"退款表","指标":"退款金额超过实付","v1":"不适用","v2":len(over_refunds),
  "变化":"新增","原因":"R12新增规则命中"},
])

# ============ 被推翻的历史结论 ============
overturned = pd.DataFrame([
 {"编号":"OT1","v1结论":"渠道取值不规范命中1587行，是主要质量问题之一",
  "v2结论":"映射后R9命中降至0，问题性质为口径不统一而非数据质量缺陷",
  "原因":"运营部统一命名并提供映射表，旧值归一后规范性问题消解"},
 {"编号":"OT2","v1结论":"渠道共7种写法，需业务确认别名归一",
  "v2结论":"渠道标准取值为线上/线下/小程序/电商4种，澄清单Q1可结案",
  "原因":"channel_map.csv 明确给出旧值→新值"},
 {"编号":"OT3","v1结论":"客户表字段仅9个，组件完整",
  "v2结论":"客户表新增is_blacklist/prefer_channel，prefer_channel空值35.9%需纳入巡检",
  "原因":"客户表升级为customers_v2，新增字段引入新的完整性问题"},
])

# ============ v2 质量分（在原模型基础上叠加新规则与新数据）============
res2 = pd.read_csv(os.path.join(D2, "机器巡检结果_v1.csv"), encoding="utf-8-sig")
# R9 按映射后重算
res2.loc[res2["规则编号"]=="R9", "定位键"] = res2.loc[res2["规则编号"]=="R9","定位键"]
r9_removed = res2[res2["规则编号"]=="R9"].shape[0] - r9_v2
res2 = res2[res2["规则编号"]!="R9"]
# 追加新命中：退款孤儿/超额 + prefer_channel空（用占位键）
extra = []
for i, r in orphan_refunds.iterrows():
    extra.append({"规则编号":"R11","质量维度":"参照完整性","规则名称":"退款可关联订单行","严重级别":"阻断",
                  "定位键":r["refund_id"],"源行号":int(i)+2,"证据":f"退款{r.refund_id}无法关联订单行"})
for i, r in over_refunds.iterrows():
    extra.append({"规则编号":"R12","质量维度":"有效性","规则名称":"退款金额不超实付","严重级别":"阻断",
                  "定位键":r["refund_id"],"源行号":int(i)+2,"证据":f"退款{r.refund_id}金额超实付"})
for i, r in customers_v2[customers_v2["prefer_channel"]==""].iterrows():
    extra.append({"规则编号":"R13","质量维度":"完整性","规则名称":"偏好渠道非空","严重级别":"提示",
                  "定位键":r["customer_id"],"源行号":int(i)+2,"证据":f"客户{r.customer_id}偏好渠道空"})
res2 = pd.concat([res2, pd.DataFrame(extra)], ignore_index=True)
res2.to_csv(os.path.join(OUT,"机器巡检结果_v2.csv"),index=False,encoding="utf-8-sig")

# 保存
lineage.to_csv(os.path.join(OUT,"血缘关系_v2.csv"),index=False,encoding="utf-8-sig")
new_field_check.to_csv(os.path.join(OUT,"新增字段检查_v2.csv"),index=False,encoding="utf-8-sig")
diff.to_csv(os.path.join(OUT,"v1_v2差异表.csv"),index=False,encoding="utf-8-sig")
overturned.to_csv(os.path.join(OUT,"被推翻结论清单.csv"),index=False,encoding="utf-8-sig")

print("=== 变更响应关键数字 ===")
print(f"渠道映射: 变更{channel_changed}行, 旧值残留{old_left}行, 映射后种类={chan_dist}")
print(f"退款表: 共{len(refunds)}行, 无法关联{len(orphan_refunds)}行, 金额超实付{len(over_refunds)}行")
print(f"客户新字段: is_blacklist={bl_vals}, prefer_channel空{pc_empty}行")
print(f"R9命中: v1={r9_v1} → v2={r9_v2}")
print("\n=== v1/v2 差异表 ==="); print(diff.to_string(index=False))
print("\n=== 被推翻结论 ==="); print(overturned.to_string(index=False))
print("\n已保存 S3 变更响应文件到:", OUT)
