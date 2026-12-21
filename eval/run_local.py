# -*- coding: utf-8 -*-
"""本地部署模型评测：transformers 直接加载本地权重，按 mt5 盲测 prompt 批量贪心生成。

与 run_eval.py 保持同一 prompt、同一解析/判分口径；输出 raw_<model>_<run>.jsonl，
完成后调用 assemble.assemble 生成正式交付文件。

示例：
  .venv/Scripts/python.exe run_local.py --model qwen3.5-0.8b --model-path ../models/Qwen--Qwen3.5-0.8B/snapshots/master \
      --run run-01 --batch 16 --threads 30 --dtype float32
"""
import argparse
import json
import os
import sys
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import scoring  # noqa
from assemble import assemble  # noqa

PRED_DIR = os.path.join(ROOT, 'predictions')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--model-version', default='')
    ap.add_argument('--model-path', required=True)
    ap.add_argument('--run', default='run-01')
    ap.add_argument('--split', default='test')
    ap.add_argument('--batch', type=int, default=16)
    ap.add_argument('--max-new-tokens', type=int, default=64)
    ap.add_argument('--threads', type=int, default=30)
    ap.add_argument('--dtype', default='float32', choices=['float32', 'bfloat16'])
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()

    torch.set_num_threads(args.threads)
    prompts, keys, meta = scoring.load_split(args.split)
    ids = [str(k['id']) for k in keys]
    if args.limit:
        ids = ids[:args.limit]
    keymap = {str(k['id']): k for k in keys}

    os.makedirs(PRED_DIR, exist_ok=True)
    raw_path = os.path.join(PRED_DIR, f'raw_{args.model}_{args.run}.jsonl')
    done = {}
    if os.path.exists(raw_path):
        for line in open(raw_path, encoding='utf-8', errors='ignore'):
            try:
                r = json.loads(line)
                done[str(r['id'])] = r
            except Exception:
                pass
    todo = [q for q in ids if q not in done or done[q].get('error') or not done[q].get('raw')]
    print(f'[local] {args.model}/{args.run} 总 {len(ids)} 已完成 {len(ids)-len(todo)} 待跑 {len(todo)}', flush=True)

    dtype = torch.float32 if args.dtype == 'float32' else torch.bfloat16
    tok = AutoTokenizer.from_pretrained(args.model_path, trust_remote_code=True)
    tok.padding_side = 'left'
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model_path, dtype=dtype, trust_remote_code=True)
    model.eval()
    print(f'[local] loaded {args.model_path} dtype={args.dtype} threads={args.threads}', flush=True)

    fout = open(raw_path, 'a', encoding='utf-8')
    t0 = time.time()
    ok = fail = 0
    for i in range(0, len(todo), args.batch):
        chunk = todo[i:i + args.batch]
        texts = []
        for qid in chunk:
            msgs = [{'role': 'user', 'content': prompts[qid]}]
            texts.append(tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True,
                                                 enable_thinking=False))
        enc = tok(texts, return_tensors='pt', padding=True, truncation=True, max_length=2048)
        with torch.no_grad():
            out = model.generate(**enc, max_new_tokens=args.max_new_tokens, do_sample=False,
                                 pad_token_id=tok.pad_token_id or tok.eos_token_id)
        gen = out[:, enc['input_ids'].shape[1]:]
        raws = tok.batch_decode(gen, skip_special_tokens=True)
        for qid, raw in zip(chunk, raws):
            raw = (raw or '').strip()
            pred, perr = scoring.parse_prediction(raw, keymap[qid]['question_type'])
            rec = {'id': qid, 'raw': raw, 'pred': pred, 'error': perr, 'err_detail': None}
            fout.write(json.dumps(rec, ensure_ascii=False) + '\n')
            if perr:
                fail += 1
            else:
                ok += 1
        fout.flush()
        n = min(i + args.batch, len(todo))
        if n % (args.batch * 10) < args.batch:
            el = time.time() - t0
            print(f'[local] 进度 {n}/{len(todo)} ok={ok} fail={fail} {el:.0f}s {n/max(el,1):.2f} 题/秒', flush=True)
    fout.close()
    el = time.time() - t0
    print(f'[local] 推理完成 {el:.0f}s ok={ok} fail={fail} 速率 {len(todo)/max(el,1):.2f} 题/秒', flush=True)

    cfg = {'prompt_version': 'mt5-blind-v1', 'decoding': 'greedy', 'temperature': 0,
           'max_tokens': args.max_new_tokens, 'backend': 'local-transformers',
           'model_path': args.model_path, 'dtype': args.dtype, 'batch': args.batch,
           'threads': args.threads}
    p, s = assemble(args.model, args.model_version or args.model, args.run, args.split, cfg, args.limit)
    print(f'[local] 输出 {p}', flush=True)
    print('[local] 汇总: macro={} acc={} coverage={} by_type={}'.format(
        s['macro_by_type'], s['accuracy'], s['coverage'],
        {k: v['accuracy'] for k, v in s['by_type'].items()}), flush=True)


if __name__ == '__main__':
    main()
