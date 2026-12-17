# -*- coding: utf-8 -*-
# 作者：202364064 沈思彤 · 2023级大数据管理与应用2班 · 《人工智能工具应用实践》期末大作业（题目A）
"""生成报告所需两张图（纯SVG，无第三方依赖，中文正常，分辨率达标）"""
import os
OUT = r"C:\Users\86189\WorkBuddy\2026-12-16-20-35-40\期末大作业交付包\我的作业_A\05_图表"

# 图1 按质量维度的得分对比（v1）
dims = ["完整性","唯一性","有效性","一致性","参照完整性","及时性"]
scores = [90.97,98.08,96.41,91.81,96.95,95.12]
colors = ["#3b82f6","#06b6d4","#8b5cf6","#f59e0b","#10b981","#6366f1"]
W,H = 1300,620
x0,y0,bw,bh = 160,90,1080,420
s1=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
s1+='<rect width="100%" height="100%" fill="#ffffff"/>'
s1+='<text x="650" y="44" text-anchor="middle" font-family="SimHei,Microsoft YaHei,sans-serif" font-size="26" font-weight="bold">图1 按质量维度的得分对比（v1，总分94.60）</text>'
# 网格 0-100
for val in range(0,101,20):
    yy=y0+bh-bh*val/100
    s1+=f'<line x1="{x0}" y1="{yy:.1f}" x2="{x0+bw}" y2="{yy:.1f}" stroke="#e5e7eb" stroke-width="1"/>'
    s1+=f'<text x="{x0-12}" y="{yy+5:.1f}" text-anchor="end" font-family="sans-serif" font-size="14" fill="#6b7280">{val}</text>'
s1+=f'<text x="24" y="{y0+bh/2:.1f}" font-family="SimHei,sans-serif" font-size="16" transform="rotate(-90 24 {y0+bh/2:.1f})" text-anchor="middle">得分（分）</text>'
n=len(dims); gap=bw/n; bar=gap*0.55
for i,(d,sc) in enumerate(zip(dims,scores)):
    cx=x0+gap*i+gap/2
    hgt=bh*sc/100
    xx=cx-bar/2; yy=y0+bh-hgt
    s1+=f'<rect x="{xx:.1f}" y="{yy:.1f}" width="{bar:.1f}" height="{hgt:.1f}" fill="{colors[i]}"/>'
    s1+=f'<text x="{cx:.1f}" y="{yy-8:.1f}" text-anchor="middle" font-family="sans-serif" font-size="15" font-weight="bold" fill="#111827">{sc}</text>'
    s1+=f'<text x="{cx:.1f}" y="{y0+bh+26:.1f}" text-anchor="middle" font-family="SimHei,sans-serif" font-size="15" fill="#374151">{d}</text>'
s1+=f'<text x="{x0}" y="{y0+bh+64:.1f}" font-family="SimHei,sans-serif" font-size="14" fill="#6b7280">图注：完整性(90.97)与一致性(91.81)得分最低，是主要失分维度；及时性最高(95.12)。维度权重见质量分模型表。</text>'
s1+=f'<text x="{x0}" y="{H-14}" font-family="SimHei,sans-serif" font-size="13" fill="#9ca3af">数据来源：质量分模型_v1.csv；口径：维度得分=100×(1−该维度命中数/订单行数)，n=25997</text>'
s1+='</svg>'
open(os.path.join(OUT,"图1_按质量维度得分对比.svg"),"w",encoding="utf-8").write(s1)

# 图2 按表的记录数与问题数对比（双系列，记录数用对数刻度）
tables=["orders","customers","products"]
recs=[25997,2500,400]
probs=[6707,2290,2]
import math
lrec=[math.log10(r+1) for r in recs]; lmax=max(lrec)
W,H=1300,620
x0,y0,bw,bh=170,90,1060,420
s2=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
s2+='<rect width="100%" height="100%" fill="#ffffff"/>'
s2+='<text x="650" y="44" text-anchor="middle" font-family="SimHei,Microsoft YaHei,sans-serif" font-size="26" font-weight="bold">图2 按表的记录数与问题数对比</text>'
# 图例
s2+='<rect x="880" y="66" width="18" height="14" fill="#3b82f6"/><text x="906" y="78" font-family="SimHei,sans-serif" font-size="14" fill="#374151">记录数</text>'
s2+='<rect x="1010" y="66" width="18" height="14" fill="#ef4444"/><text x="1036" y="78" font-family="SimHei,sans-serif" font-size="14" fill="#374151">问题数</text>'
for val in range(0,5):
    yy=y0+bh-bh*val/4.5
    s2+=f'<line x1="{x0}" y1="{yy:.1f}" x2="{x0+bw}" y2="{yy:.1f}" stroke="#e5e7eb" stroke-width="1"/>'
    s2+=f'<text x="{x0-12}" y="{yy+5:.1f}" text-anchor="end" font-family="sans-serif" font-size="13" fill="#6b7280">10^{val}</text>'
gap=bw/3; bar=gap*0.3
for i,(t,r,pb) in enumerate(zip(tables,recs,probs)):
    cx=x0+gap*i+gap/2
    hr=bh*lrec[i]/4.5; xr=cx-bar-4
    s2+=f'<rect x="{xr:.1f}" y="{y0+bh-hr:.1f}" width="{bar:.1f}" height="{hr:.1f}" fill="#3b82f6"/>'
    s2+=f'<text x="{xr+bar/2:.1f}" y="{y0+bh-hr-8:.1f}" text-anchor="middle" font-family="sans-serif" font-size="14" font-weight="bold" fill="#1d4ed8">{r}</text>'
    hp=bh*math.log10(pb+1)/4.5; xp=cx+4
    hh=max(hp,3)
    s2+=f'<rect x="{xp:.1f}" y="{y0+bh-hh:.1f}" width="{bar:.1f}" height="{hh:.1f}" fill="#ef4444"/>'
    s2+=f'<text x="{xp+bar/2:.1f}" y="{y0+bh-hh-8:.1f}" text-anchor="middle" font-family="sans-serif" font-size="14" font-weight="bold" fill="#b91c1c">{pb}</text>'
    s2+=f'<text x="{cx:.1f}" y="{y0+bh+26:.1f}" text-anchor="middle" font-family="sans-serif" font-size="15" fill="#374151">{t}</text>'
s2+=f'<text x="{x0}" y="{y0+bh+64:.1f}" font-family="SimHei,sans-serif" font-size="14" fill="#6b7280">图注：orders 问题记录数6707（占25.8%）；customers 2290（91.6%，主因日期格式与联系信息缺失）；products 仅2。</text>'
s2+=f'<text x="{x0}" y="{y0+bh+90:.1f}" font-family="SimHei,sans-serif" font-size="14" fill="#6b7280">纵轴为对数刻度(log10)以兼顾数量级差异；问题数按记录去重统计，口径见06_过程。</text>'
s2+=f'<text x="{x0}" y="{H-14}" font-family="SimHei,sans-serif" font-size="13" fill="#9ca3af">数据来源：机器巡检结果_v1.csv、customers/products 字段核验；基准日2026-12-01</text>'
s2+='</svg>'
open(os.path.join(OUT,"图2_按表记录数与问题数对比.svg"),"w",encoding="utf-8").write(s2)
print("生成两张SVG图:",os.listdir(OUT))
