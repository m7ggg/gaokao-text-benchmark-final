# -*- coding: utf-8 -*-
"""由 raw_<model>_<run>.jsonl 组装正式交付文件 Predictions_<model>_<run>.json。

只读已有原始输出，不调用任何模型；与 run_eval.py 的汇总口径完全一致。
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import scoring  # noqa

PRED_DIR = os.path.join(ROOT, 'predictions')


def assemble(model, model_version, run_id, split, config, limit=0):
    prompts, keys, meta = scoring.load_split(split)
    ids = [str(k['id']) for k in keys]
    if limit:
        ids = ids[:limit]
    keymap = {str(k['id']): k for k in keys}

    raw_path = os.path.join(PRED_DIR, f'raw_{model}_{run_id}.jsonl')
    done = {}
    if os.path.exists(raw_path):
        for line in open(raw_path, encoding='utf-8', errors='ignore'):
            try:
                r = json.loads(line)
                done[str(r['id'])] = r
            except Exception:
                pass

    results = {}
    predictions = []
    for qid in ids:
        k = keymap[qid]
        rec = done.get(qid)
        if rec is None:
            sc, reason, pred = None, 'not_attempted', None
        else:
            pred = rec.get('pred')
            sc, reason = scoring.score_one(k, pred, rec.get('error'))
        results[qid] = {'score': sc, 'loss_reason': reason}
        predictions.append({'id': qid, 'prediction': pred, 'score': sc, 'loss_reason': reason})

    summary = scoring.summarize([keymap[q] for q in ids], results, meta)
    if limit:
        summary['note'] = f'部分评测：前 {limit} 题'
    out = {
        'model_id': model,
        'model_version': model_version,
        'run_id': run_id,
        'split': split,
        'config': config,
        'summary': summary,
        'predictions': predictions,
    }
    out_path = os.path.join(PRED_DIR, f'Predictions_{model}_{run_id}.json')
    json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return out_path, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--model-version', default='')
    ap.add_argument('--run', default='run-01')
    ap.add_argument('--split', default='test')
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()
    p, s = assemble(args.model, args.model_version or args.model, args.run, args.split,
                    {'note': 'assembled from raw jsonl'}, args.limit)
    print(p)
    print('macro={} acc={} coverage={} by_type={}'.format(
        s['macro_by_type'], s['accuracy'], s['coverage'],
        {k: v['accuracy'] for k, v in s['by_type'].items()}))


if __name__ == '__main__':
    main()
