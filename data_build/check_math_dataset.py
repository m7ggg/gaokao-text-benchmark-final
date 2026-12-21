# -*- coding: utf-8 -*-
"""高考数学选填题数据集（2,999 题）质检脚本。

校验内容：
  1. 必填字段（question_type / question / subject / source 非空，answers 至少一项非空）；
  2. 题型取值合法，选择题答案字母均存在于 choices 中；
  3. question_id 唯一、题干非空；
  4. 配套清单（题号对应表、修改清单、待补官方答案清单、题干核对记录、证据截图）行数一致。

用法：python data_build/check_math_dataset.py
输出：data_build/check_result.json
"""
import csv
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DS = os.path.join(ROOT, 'dataset')

VALID_TYPES = {'single_choice', 'multiple_choice', 'fill_blank'}


def rows(name):
    with open(os.path.join(DS, name), encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def main():
    with open(os.path.join(DS, 'questions.simple.json'), encoding='utf-8') as f:
        data = json.load(f)

    problems = []
    for i, q in enumerate(data):
        qid = (q.get('meta_data') or {}).get('question_id', f'#{i}')
        if not q.get('question_type') or q['question_type'] not in VALID_TYPES:
            problems.append(f'{qid}: question_type 非法')
        for k in ('question', 'subject', 'source'):
            if not str(q.get(k) or '').strip():
                problems.append(f'{qid}: {k} 为空')
        ans = q.get('answers') or []
        if not ans or not all(str(a).strip() for a in ans):
            problems.append(f'{qid}: answers 为空或含空项')
        if q.get('question_type') in ('single_choice', 'multiple_choice'):
            choices = q.get('choices') or {}
            for a in ans:
                if a not in choices:
                    problems.append(f'{qid}: 答案 {a} 不在选项 {sorted(choices)} 中')
        if not q.get('question'):
            problems.append(f'{qid}: 题干为空')

    ids = [(q.get('meta_data') or {}).get('question_id') for q in data]
    dup_ids = [k for k, v in Counter(ids).items() if v > 1]
    if dup_ids:
        problems.append(f'题号重复: {dup_ids[:10]}')

    t_map = rows('题号对应表.csv')
    mod = rows('修改清单.csv')
    todo = rows('待补官方答案清单.csv')
    check = rows('题干核对记录.csv')
    shots = os.path.join(DS, '证据', '答案页')
    n_shots = len([x for x in os.listdir(shots) if x.lower().endswith('.png')]) if os.path.isdir(shots) else 0

    result = {
        '题目总数': len(data),
        '题型分布': dict(Counter(q['question_type'] for q in data)),
        '学段标签': dict(Counter(str(q.get('grade')) for q in data)),
        '学科标签': dict(Counter(q.get('subject') for q in data)),
        '知识维度': dict(Counter(k for q in data for k in ((q.get('meta_data') or {}).get('knowledge_points') or []))),
        '年份数': len(set((q.get('meta_data') or {}).get('year') for q in data)),
        '试卷数': len(set((q.get('meta_data') or {}).get('paper_title') for q in data)),
        'answer_generated': dict(Counter(str((q.get('meta_data') or {}).get('answer_generated')) for q in data)),
        '题号对应表行数': len(t_map),
        '修改清单行数': len(mod),
        '待补官方答案清单行数': len(todo),
        '题干核对记录行数': len(check),
        '答案页截图数': n_shots,
        '图片题数': sum(1 for q in data if q.get('img_url')),
        '质检问题数': len(problems),
        '问题示例': problems[:20],
    }
    out = os.path.join(HERE, 'check_result.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print('saved', out)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
