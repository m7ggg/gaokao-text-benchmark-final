# -*- coding: utf-8 -*-
"""统一评分逻辑（严格按《文字题库模型评测要求》实现）。

主指标：题型宏平均 = (单选准确率 + 多选完全匹配率 + 填空规范化完全匹配率) / 3
"""
import json
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), 'data')


def load_split(split='test'):
    """返回 prompts(dict id->prompt), keys(list), meta(dict id->meta)。"""
    prompts = {}
    for x in json.load(open(os.path.join(DATA, 'mt5', f'{split}.json'), encoding='utf-8')):
        prompts[str(x['id'])] = x['prompt']
    keys = json.load(open(os.path.join(DATA, 'mt5', '评分键', f'{split}.json'), encoding='utf-8'))
    meta = {}
    for x in json.load(open(os.path.join(DATA, 'test_v1', f'{split}.json'), encoding='utf-8')):
        meta[str(x['id'])] = x
    return prompts, keys, meta


def norm_text(s):
    """填空题规范化：全半角统一、去首尾与内部空白、统一乘号/除号写法。"""
    if s is None:
        return ''
    s = str(s)
    s = unicodedata.normalize('NFKC', s)
    s = s.replace('（', '(').replace('）', ')')
    s = re.sub(r'\s+', '', s)
    s = s.replace('，', ',').replace('；', ';').replace('：', ':')
    s = s.strip('。.;；')
    return s.lower()


def parse_prediction(raw, qtype):
    """从模型输出里解析 {"prediction": [...]}。返回 (pred_list, error_reason)。"""
    if raw is None:
        return None, 'request_failed'
    if isinstance(raw, dict):  # 已经是解析好的
        obj = raw
    else:
        text = str(raw).strip()
        if not text:
            return None, 'parse_error'
        # 去掉代码块围栏
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text).strip()
        obj = None
        try:
            obj = json.loads(text)
        except Exception:
            m = re.search(r'\{[^{}]*"prediction"[^{}]*\}', text, re.S)
            if m:
                try:
                    obj = json.loads(m.group(0))
                except Exception:
                    obj = None
        if obj is None:
            return None, 'parse_error'
    if not isinstance(obj, dict) or 'prediction' not in obj:
        return None, 'invalid_format'
    pred = obj['prediction']
    if qtype == 'fill_blank':
        if isinstance(pred, str):
            pred = [pred]
        if not isinstance(pred, list):
            return None, 'invalid_format'
        return [str(p) for p in pred], None
    # 选择题
    if isinstance(pred, str):
        pred = [pred]
    if not isinstance(pred, list) or not pred:
        return None, 'invalid_format'
    out = []
    for p in pred:
        p = str(p).strip().upper()
        p = re.sub(r'^[\(\[]?([A-D])[\)\]\.、]?$', r'\1', p)
        if p not in ('A', 'B', 'C', 'D'):
            return None, 'invalid_format'
        out.append(p)
    if qtype == 'single_choice' and len(set(out)) != 1:
        # 单选给了多个不同选项：取第一个视为无效格式
        return None, 'invalid_format'
    return list(dict.fromkeys(out)), None


def score_one(key, pred, error):
    """按题型判分。返回 (score, loss_reason)。score ∈ {0,1,None}。"""
    qtype = key['question_type']
    if error is not None or pred is None:
        return None, error or 'missing_prediction'
    if qtype == 'single_choice':
        gold = set(key['canonical_prediction'])
        return (1, None) if set(pred) == gold else (0, 'incorrect')
    if qtype == 'multiple_choice':
        gold = set(key['canonical_prediction'])
        got = set(pred)
        if got == gold:
            return 1, None
        if got < gold:
            return 0, 'missing_options'
        if got > gold:
            return 0, 'extra_options'
        return 0, 'missing_and_extra_options'
    # fill_blank
    acc = key.get('accepted_per_blank') or [key['canonical_prediction']]
    if len(pred) != len(acc):
        return 0, 'incorrect'
    for p, allowed in zip(pred, acc):
        if norm_text(p) not in {norm_text(a) for a in allowed}:
            return 0, 'incorrect'
    return 1, None


ANOMALY_REASONS = ('missing_prediction', 'not_attempted', 'request_failed',
                   'parse_error', 'invalid_format')


def summarize(keys, results, meta):
    """results: dict id -> {'score','loss_reason'}。返回符合规范的 summary。"""
    def blank():
        return {'expected': 0, 'attempted': 0, 'valid': 0, 'correct': 0,
                'incorrect': 0, 'anomalies': 0, 'accuracy': None}
    by_type = {t: blank() for t in ('single_choice', 'multiple_choice', 'fill_blank')}
    by_reason = {}
    by_stage, by_subject = {}, {}
    total = {'expected': 0, 'attempted': 0, 'valid': 0, 'correct': 0, 'incorrect': 0, 'anomalies': 0}
    for k in keys:
        qid = str(k['id'])
        t = k['question_type']
        r = results.get(qid, {'score': None, 'loss_reason': 'not_attempted'})
        sc, reason = r.get('score'), r.get('loss_reason')
        bt = by_type[t]
        bt['expected'] += 1
        total['expected'] += 1
        attempted = reason not in ('not_attempted',)
        if attempted:
            bt['attempted'] += 1
            total['attempted'] += 1
        if sc is None:
            bt['anomalies'] += 1
            total['anomalies'] += 1
            by_reason[reason] = by_reason.get(reason, 0) + 1
        else:
            bt['valid'] += 1
            total['valid'] += 1
            if sc == 1:
                bt['correct'] += 1
                total['correct'] += 1
            else:
                bt['incorrect'] += 1
                total['incorrect'] += 1
        m = meta.get(qid, {})
        for bucket, field in ((by_stage, m.get('school_stage')), (by_subject, m.get('subject'))):
            key2 = str(field)
            d = bucket.setdefault(key2, {'expected': 0, 'valid': 0, 'correct': 0})
            d['expected'] += 1
            if sc is not None:
                d['valid'] += 1
                d['correct'] += 1 if sc == 1 else 0
    for bt in by_type.values():
        bt['accuracy'] = round(bt['correct'] / bt['valid'], 6) if bt['valid'] else None
    accs = [by_type[t]['accuracy'] for t in by_type if by_type[t]['accuracy'] is not None]
    macro = round(sum(accs) / len(accs), 6) if accs else None
    overall = round(total['correct'] / total['valid'], 6) if total['valid'] else None
    for bucket in (by_stage, by_subject):
        for d in bucket.values():
            d['accuracy'] = round(d['correct'] / d['valid'], 6) if d['valid'] else None
    summary = {
        'expected': total['expected'],
        'attempted': total['attempted'],
        'valid': total['valid'],
        'correct': total['correct'],
        'incorrect': total['incorrect'],
        'anomalies': total['anomalies'],
        'coverage': round(total['valid'] / total['expected'], 6) if total['expected'] else None,
        'anomaly_rate': round(total['anomalies'] / total['expected'], 6) if total['expected'] else None,
        'accuracy': overall,
        'macro_by_type': macro,
        'by_type': by_type,
        'anomaly_by_reason': by_reason,
        'by_stage': by_stage,
        'by_subject': by_subject,
    }
    return summary
