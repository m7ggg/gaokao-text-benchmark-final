# -*- coding: utf-8 -*-
"""生成汇报 PPT 用的流水线示意图（大字版，5 步）。"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import rcParams

rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
rcParams['axes.unicode_minus'] = False

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'docs', '汇报PPT', 'assets', 'fig_pipeline.png')

C_MAIN = '#1E4FA8'
C_LIGHT = '#E8EFF8'
C_TEXT = '#1A2230'

steps = [
    ('01', '数据冻结', ['9,996 题 test', '输入与评分键分离']),
    ('02', '盲测提示词', ['mt5-blind-v1', '只输出 JSON']),
    ('03', '并发调用', ['8–48 路并发', '逐题落盘 · 断点续跑']),
    ('04', '规范化判分', ['单选 / 多选集合', '填空 · 异常五类']),
    ('05', '分层分析', ['题型宏平均', '学段 / 学科 / 成本']),
]

fig, ax = plt.subplots(figsize=(11.6, 3.15), dpi=200)
ax.set_xlim(0, 118.2); ax.set_ylim(0, 31.5); ax.axis('off')

w, h = 19.6, 20.0
gap = 4.6
x0 = 1.2
for i, (num, title, subs) in enumerate(steps):
    x = x0 + i * (w + gap)
    ax.add_patch(FancyBboxPatch((x, 6.0), w, h, boxstyle='round,pad=0.5,rounding_size=1.6',
                                linewidth=1.6, edgecolor=C_MAIN, facecolor='white'))
    ax.add_patch(FancyBboxPatch((x, 6.0), w, 4.6, boxstyle='round,pad=0.5,rounding_size=1.6',
                                linewidth=0, facecolor=C_MAIN))
    ax.text(x + 1.8, 8.3, num, ha='left', va='center', fontsize=13, fontweight='bold', color='white')
    ax.text(x + 5.4, 8.3, title, ha='left', va='center', fontsize=15.5, fontweight='bold', color='white')
    yy = 19.3
    for s in subs:
        ax.text(x + w / 2, yy, s, ha='center', va='center', fontsize=12.5, color=C_TEXT)
        yy -= 5.2
    if i < len(steps) - 1:
        ax.add_patch(FancyArrowPatch((x + w + 0.4, 16.0), (x + w + gap - 0.2, 16.0),
                                     arrowstyle='-|>', mutation_scale=16, linewidth=1.8, color='#6B7280'))

ax.text(59.0, 2.2, '贯穿：口径冻结（提示词 / 解码 / 判分版本）· 逐题可复核 · 每模型每轮一份 Predictions 文件',
        ha='center', va='center', fontsize=11.5, color='#4A5568')

plt.tight_layout(pad=0.15)
plt.savefig(OUT, bbox_inches='tight', facecolor='white')
print('saved', os.path.abspath(OUT))
