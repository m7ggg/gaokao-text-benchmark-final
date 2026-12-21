# -*- coding: utf-8 -*-
"""绘制报告图 1：项目技术路线与评测流水线示意图。"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib import rcParams

rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
rcParams['axes.unicode_minus'] = False

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'results', 'figures', 'fig0_roadmap.png')

fig, ax = plt.subplots(figsize=(12.6, 4.1), dpi=220)
ax.set_xlim(0, 126); ax.set_ylim(0, 41); ax.axis('off')

C_TOP = '#2E5C8A'
C_MID = '#3E8E6E'
C_BOT = '#D98F2B'


def box(x, y, w, h, title, sub, color, sub2=None):
    b = FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.35,rounding_size=1.2',
                       linewidth=1.3, edgecolor=color, facecolor='white')
    ax.add_patch(b)
    ax.text(x + w / 2, y + h - 3.2, title, ha='center', va='center', fontsize=9.6,
            fontweight='bold', color=color)
    yy = y + h - 8.2
    for line in sub:
        ax.text(x + w / 2, yy, line, ha='center', va='center', fontsize=7.6, color='#222222')
        yy -= 4.6


def arrow(x1, y1, x2, y2, color='#666666', style='-|>', lw=1.3, ls='-'):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=11,
                                 linewidth=lw, color=color, linestyle=ls, shrinkA=0, shrinkB=0))


# 第一行：数据准备
box(1.5, 27.5, 18.5, 12, '① 数据集构建', ['本组：高考数学选填题', '2,999 题 / 659 套试卷', '答案溯源 + 证据链'], C_TOP)
box(24.5, 27.5, 18.5, 12, '② 班级共享基准', ['train/dev/test 各 10,000', '暂缓复核 4 题 → 9,996', '高中 6,262 / 初中 3,734'], C_TOP)
box(47.5, 27.5, 18.5, 12, '③ 输入与答案分离', ['test.json 仅 prompt', '评分键独立保管', '9,587 / 147 / 262'], C_TOP)
box(70.5, 27.5, 22.0, 12, '④ 盲测提示词', ['mt5-blind-v1（题型模板）', '只输出 {"prediction":[...]}', 'dev 调格式、test 冻结'], C_TOP)
box(96.0, 27.5, 28.5, 12, '⑤ 评测配置冻结', ['greedy / temperature=0 / max_tokens=96', '非思考模式（enable_thinking=false）', '模型版本随结果记录'], C_TOP)
for x in (20.0, 43.0, 66.0, 92.5):
    arrow(x + 0.4, 33.5, x + 3.9, 33.5)

# 第二行：评测与产出
box(1.5, 11.0, 22.0, 12, '⑥ 模型调用', ['云端 API：48 并发 + 重试', '本地：Qwen3.5-0.8B（CPU）', '逐题落盘 raw_*.jsonl'], C_MID)
box(28.5, 11.0, 22.0, 12, '⑦ 解析与判分', ['scoring.py', '单选 / 多选集合 / 填空规范', '异常五类单独统计'], C_MID)
box(55.5, 11.0, 22.0, 12, '⑧ 汇总指标', ['题型宏平均（主成绩）', '覆盖 / 异常率 / 学段学科桶', '逐题 Predictions 文件'], C_MID)
box(82.5, 11.0, 22.0, 12, '⑨ 分析与交付', ['analyze.py 汇总 + 图表', '报告 / PPT / 演讲稿', 'Git 按成员提交记录'], C_MID)
for x in (23.5, 50.5, 77.5):
    arrow(x + 0.4, 17.0, x + 4.5, 17.0)
# 从 ⑤ 到 ⑥ 的折线（虚线）
arrow(110.0, 27.0, 110.0, 24.0, color='#888888', ls=(0, (4, 2)))
ax.plot([110.0, 12.5], [24.0, 24.0], color='#888888', lw=1.3, linestyle=(0, (4, 2)))
arrow(12.5, 24.0, 12.5, 23.3, color='#888888', ls=(0, (4, 2)))

# 底部：支撑机制
b = FancyBboxPatch((1.5, 1.2), 123.0, 6.2), None
ax.add_patch(FancyBboxPatch((1.5, 1.2), 123.0, 6.2, boxstyle='round,pad=0.3,rounding_size=1.0',
                            linewidth=1.0, edgecolor=C_BOT, facecolor='#FDF3E3'))
ax.text(63.0, 4.3, '贯穿支撑：断点续跑（只跳过成功题，失败/异常题自动重试）  ·  配置冻结与版本记录  ·  统一判分口径（在线汇总与离线重算一致）  ·  Git 仓库按人员提交',
        ha='center', va='center', fontsize=8.6, color='#7A4A00')

plt.tight_layout(pad=0.2)
plt.savefig(OUT, bbox_inches='tight', facecolor='white')
print('saved', OUT)
