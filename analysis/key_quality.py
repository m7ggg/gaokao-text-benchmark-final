# -*- coding: utf-8 -*-
"""评估评分键（canonical_prediction）自身质量对填空题判分的影响。

输出 results/fill_key_quality.csv 与若干统计，供报告第 5 章引用。
"""
import collections
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, 'data')

keys = {str(x['id']): x for x in json.load(open(os.path.join(DATA, 'mt5', '评分键', 'test.json'), encoding='utf-8'))}
meta = {str(x['id']): x for x in json.load(open(os.path.join(DATA, 'test_v1', 'test.json'), encoding='utf-8'))}
fb = {k: v for k, v in keys.items() if v['question_type'] == 'fill_blank' and len(v['canonical_prediction']) == 1}


def issues(ans):
    a = ans[0]
    out = []
    if '\\' in a:
        out.append('LaTeX残留')
    if '\u200b' in a:
        out.append('零宽字符')
    if re.fullmatch(r'\d{2,4}', a):
        out.append('纯数字串(疑似分数线丢失)')
    if re.fullmatch(r'-\d{2,4}', a):
        out.append('负号数字串(疑似分数线丢失)')
    if re.fullmatch(r'[\[\(]?\d+,\d+[\)\]]?', a):
        out.append('区间型(疑似分数丢失)')
    return out


cnt = collections.Counter()
flagged = {}
for k, v in fb.items():
    iss = issues(v['canonical_prediction'])
    if iss:
        flagged[k] = iss
        for x in iss:
            cnt[x] += 1

print('单空填空', len(fb), '评分键可疑', len(flagged))
print(cnt)

rows = []
for m in ['qwen3.5-flash', 'qwen-plus', 'deepseek-chat']:
    p = os.path.join(ROOT, 'predictions', f'Predictions_{m}_run-01.json')
    if not os.path.exists(p):
        continue
    d = json.load(open(p, encoding='utf-8'))
    w = [x for x in d['predictions'] if str(x['id']) in fb and x.get('score') == 0]
    wf = [x for x in w if str(x['id']) in flagged]
    rows.append([m, len(w), len(wf), round(100 * len(wf) / max(1, len(w)), 1)])
    print(m, '单空错', len(w), '其中评分键可疑', len(wf), rows[-1][3], '%')

os.makedirs(os.path.join(ROOT, 'results'), exist_ok=True)
with open(os.path.join(ROOT, 'results', 'fill_key_quality.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.writer(f)
    w.writerow(['模型', '单空错题数', '其中评分键存疑', '占比(%)'])
    w.writerows(rows)
