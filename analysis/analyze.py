# -*- coding: utf-8 -*-
"""汇总 predictions/ 下各模型的正式评测结果，生成：
  results/model_summary.csv      模型总览（宏平均 / 分题型 / 覆盖 / 异常）
  results/type_detail.csv        分题型应测/有效/正确/异常/得分率
  results/stage_subject.csv      分学段、分学科准确率
  results/loss_reasons.csv       多选失分与异常原因分布
  results/figures/*.png          报告与汇报用图

用法：python analysis/analyze.py
"""
import csv
import glob
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import rcParams

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PRED = os.path.join(ROOT, 'predictions')
OUT = os.path.join(ROOT, 'results')
FIG = os.path.join(OUT, 'figures')
os.makedirs(FIG, exist_ok=True)

rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei']
rcParams['axes.unicode_minus'] = False

# 正式参评模型（顺序即图表顺序：开源 Qwen3.5 梯度在前，商用闭源在后）
MODELS = [
    ('qwen3.5-0.8b', 'Qwen3.5-0.8B', '0.8B'),
    ('qwen3.5-2b', 'Qwen3.5-2B', '2B'),
    ('qwen3.5-4b', 'Qwen3.5-4B', '4B'),
    ('qwen3.5-9b', 'Qwen3.5-9B', '9B'),
    ('qwen3.5-27b', 'Qwen3.5-27B', '27B'),
    ('qwen3.5-flash', 'Qwen3.5-Flash', 'Flash'),
    ('qwen-plus', 'Qwen-Plus', 'Plus'),
    ('qwen-max', 'Qwen-Max', 'Max'),
    ('deepseek-chat', 'DeepSeek-Chat', 'DeepSeek'),
]
TYPES = [('single_choice', '单选'), ('multiple_choice', '多选'), ('fill_blank', '填空')]
SKIP = ('conc', 'smoke', 'speedtest')


def load_runs():
    runs = {}
    for p in sorted(glob.glob(os.path.join(PRED, 'Predictions_*.json'))):
        name = os.path.basename(p)
        if any(s in name for s in SKIP):
            continue
        d = json.load(open(p, encoding='utf-8'))
        if d.get('summary', {}).get('note'):
            continue  # 跳过 --limit 的小样本试跑
        m = d.get('model_id')
        # 同一 model_id 有多份时取覆盖最全的一份
        if m not in runs or d['summary']['valid'] > runs[m]['summary']['valid']:
            runs[m] = d
    return runs


def pct(x):
    return '' if x is None else round(100 * x, 2)


def main():
    runs = load_runs()
    order = [m for m, _, _ in MODELS if m in runs]
    disp = {m: n for m, n, _ in MODELS}
    short = {m: s for m, _, s in MODELS}

    # 1) 总览
    rows = []
    for m in order:
        s = runs[m]['summary']
        row = {'model': m, 'name': disp[m],
               'macro_by_type': pct(s['macro_by_type']),
               'accuracy': pct(s['accuracy']),
               'coverage': pct(s['coverage']),
               'anomaly_rate': pct(s['anomaly_rate']),
               'expected': s['expected'], 'valid': s['valid'],
               'correct': s['correct'], 'anomalies': s['anomalies'],
               'model_version': runs[m].get('model_version', ''),
               'run_id': runs[m].get('run_id', '')}
        for t, tn in TYPES:
            row[t] = pct(s['by_type'][t]['accuracy'])
        rows.append(row)
    with open(os.path.join(OUT, 'model_summary.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    # 2) 分题型明细
    with open(os.path.join(OUT, 'type_detail.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['模型', '题型', '应测', '有效', '正确', '答错', '异常', '得分率(%)'])
        for m in order:
            for t, tn in TYPES:
                b = runs[m]['summary']['by_type'][t]
                w.writerow([disp[m], tn, b['expected'], b['valid'], b['correct'],
                            b['incorrect'], b['anomalies'], pct(b['accuracy'])])

    # 3) 学段 / 学科
    with open(os.path.join(OUT, 'stage_subject.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['模型', '维度', '取值', '应测', '有效', '正确', '准确率(%)'])
        for m in order:
            s = runs[m]['summary']
            for dim, key in (('学段', 'by_stage'), ('学科', 'by_subject')):
                for k, v in sorted(s.get(key, {}).items(), key=lambda kv: -kv[1]['expected']):
                    w.writerow([disp[m], dim, k, v['expected'], v['valid'], v['correct'], pct(v['accuracy'])])

    # 4) 失分与异常原因
    with open(os.path.join(OUT, 'loss_reasons.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['模型', 'loss_reason', '题数'])
        for m in order:
            cnt = {}
            for p in runs[m]['predictions']:
                r = p.get('loss_reason')
                if r:
                    cnt[r] = cnt.get(r, 0) + 1
            for k, v in sorted(cnt.items(), key=lambda kv: -kv[1]):
                w.writerow([disp[m], k, v])

    # ---------- 图 ----------
    ok = [m for m in order if runs[m]['summary']['coverage'] and runs[m]['summary']['coverage'] > 0.99]
    xs = [disp[m] for m in order]
    colors = {'single_choice': '#2E5C8A', 'multiple_choice': '#D98F2B', 'fill_blank': '#3E8E6E'}

    # 图1：各模型题型宏平均
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=200)
    vals = [runs[m]['summary']['macro_by_type'] or 0 for m in order]
    bars = ax.bar(xs, [v * 100 for v in vals], color='#2E5C8A', width=0.6)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, f'{v*100:.1f}',
                ha='center', va='bottom', fontsize=9)
    ax.set_ylim(0, 100); ax.set_ylabel('题型宏平均（%）')
    ax.set_title('各模型题型宏平均得分（9,996 题统一基准）', fontsize=12)
    ax.spines[['top', 'right']].set_visible(False)
    ax.tick_params(axis='x', labelsize=9)
    plt.tight_layout(); plt.savefig(os.path.join(FIG, 'fig1_macro_by_model.png')); plt.close()

    # 图2：分题型得分率
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
    import numpy as np
    n = len(order); w = 0.26
    for i, (t, tn) in enumerate(TYPES):
        vs = [(runs[m]['summary']['by_type'][t]['accuracy'] or 0) * 100 for m in order]
        ax.bar(np.arange(n) + (i - 1) * w, vs, width=w, label=tn, color=colors[t])
        for j, v in enumerate(vs):
            ax.text(j + (i - 1) * w, v + 0.8, f'{v:.0f}', ha='center', va='bottom', fontsize=7)
    ax.set_xticks(np.arange(n)); ax.set_xticklabels(xs, fontsize=9)
    ax.set_ylim(0, 105); ax.set_ylabel('得分率（%）')
    ax.set_title('分题型得分率对比', fontsize=12)
    ax.legend(frameon=False, ncol=3, loc='upper left', fontsize=9)
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout(); plt.savefig(os.path.join(FIG, 'fig2_by_type.png')); plt.close()

    # 图3：Qwen3.5 参数量梯度（只要有 27B 与 0.8B 就画）
    grad = [(s, disp[m]) for m, n, s in MODELS if m in ok and s not in ('Flash', 'Plus', 'Max', 'DeepSeek')]
    if len(grad) >= 2:
        fig, ax = plt.subplots(figsize=(7.2, 4.0), dpi=200)
        gx = [g[0] for g in grad]
        for t, tn in TYPES:
            ax.plot(gx, [(runs[d[0] if False else [k for k, dd in disp.items() if dd == g[1]][0]]['summary']['by_type'][t]['accuracy'] or 0) * 100 for g in grad],
                    marker='o', label=tn, color=colors[t], linewidth=1.8, markersize=5)
        ax.plot(gx, [(runs[[k for k, dd in disp.items() if dd == g[1]][0]]['summary']['macro_by_type'] or 0) * 100 for g in grad],
                marker='s', label='题型宏平均', color='#333333', linewidth=2.2, linestyle='--')
        ax.set_ylabel('得分率（%）'); ax.set_ylim(0, 100)
        ax.set_title('Qwen3.5 参数量梯度上的得分变化', fontsize=12)
        ax.legend(frameon=False, fontsize=9); ax.grid(axis='y', alpha=0.25)
        ax.spines[['top', 'right']].set_visible(False)
        plt.tight_layout(); plt.savefig(os.path.join(FIG, 'fig3_scale_gradient.png')); plt.close()

    # 图4：DeepSeek 与 27B 的学段/学科对比（取覆盖>99%的模型中最强两个，按学科）
    base = ok[-2:] if len(ok) >= 2 else ok
    if base:
        subj_order = sorted(runs[base[-1]]['summary']['by_subject'].keys(),
                            key=lambda k: runs[base[-1]]['summary']['by_subject'][k]['expected'], reverse=True)
        fig, ax = plt.subplots(figsize=(9.6, 4.0), dpi=200)
        n2 = len(subj_order); w = 0.8 / max(len(base), 1)
        for i, m in enumerate(base):
            vs = [(runs[m]['summary']['by_subject'][k]['accuracy'] or 0) * 100 for k in subj_order]
            ax.bar(np.arange(n2) + (i - (len(base) - 1) / 2) * w, vs, width=w, label=disp[m],
                   color='#2E5C8A' if i == 0 else '#3E8E6E')
            for j, v in enumerate(vs):
                ax.text(j + (i - (len(base) - 1) / 2) * w, v + 0.8, f'{v:.0f}', ha='center', va='bottom', fontsize=6.5)
        ax.set_xticks(np.arange(n2)); ax.set_xticklabels(subj_order, fontsize=9)
        ax.set_ylim(0, 108); ax.set_ylabel('准确率（%）')
        ax.set_title('分学科准确率对比', fontsize=12)
        ax.legend(frameon=False, fontsize=9, loc='upper left', bbox_to_anchor=(1.0, 1.0))
        ax.spines[['top', 'right']].set_visible(False)
        plt.tight_layout(); plt.savefig(os.path.join(FIG, 'fig4_by_subject.png')); plt.close()

    # 图5：多选失分类型 + 异常
    fig, ax = plt.subplots(figsize=(8.4, 3.6), dpi=200)
    reasons = ['missing_options', 'extra_options', 'missing_and_extra_options', 'invalid_format', 'parse_error', 'request_failed']
    labels = ['漏选', '多选', '漏选且多选', '格式不合规', '解析失败', '请求失败']
    import numpy as np
    bot = np.zeros(len(order))
    cs = ['#2E5C8A', '#D98F2B', '#3E8E6E', '#9C6ADE', '#C0504D', '#888888']
    for r, lb, c in zip(reasons, labels, cs):
        vs = []
        for m in order:
            vs.append(sum(1 for p in runs[m]['predictions'] if p.get('loss_reason') == r))
        if sum(vs) == 0:
            continue
        ax.bar(xs, vs, bottom=bot, label=lb, color=c, width=0.55)
        for j, v in enumerate(vs):
            if v >= 10:
                ax.text(j, bot[j] + v / 2, str(v), ha='center', va='center', fontsize=8, color='white')
        bot += np.array(vs)
    ax.set_ylabel('题数'); ax.set_title('失分原因与异常类型分布', fontsize=12)
    ax.legend(frameon=False, fontsize=8, ncol=3)
    ax.spines[['top', 'right']].set_visible(False)
    plt.tight_layout(); plt.savefig(os.path.join(FIG, 'fig5_loss_reasons.png')); plt.close()

    # 控制台摘要
    print('模型数：', len(order))
    for r in rows:
        print(f"{r['name']:>16} 宏平均 {r['macro_by_type']}  单选 {r['single_choice']}  多选 {r['multiple_choice']}  填空 {r['fill_blank']}  覆盖 {r['coverage']}")
    print('输出目录：', OUT)


if __name__ == '__main__':
    main()
