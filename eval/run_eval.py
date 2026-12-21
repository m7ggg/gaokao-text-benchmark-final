# -*- coding: utf-8 -*-
"""统一评测入口：读 mt5 盲测 prompt → 调模型 → 解析 → 判分 → 输出 Predictions_<model>_<run>.json

用法：
  python run_eval.py --model qwen3.5-27b --api-model qwen3.5-27b --backend dashscope --run run-01 --workers 4
  python run_eval.py --model qwen3.5-9b --api-model Qwen3.5-9B --backend vllm --base http://127.0.0.1:8000/v1 --run run-01
断点续跑：已写进 raw_<model>_<run>.jsonl 的 id 自动跳过。
"""
import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import scoring  # noqa

PRED_DIR = os.path.join(ROOT, 'predictions')
API_CFG = os.environ.get('API_CFG', os.path.join(
    os.path.dirname(os.path.dirname(HERE)), 'gaokao_select_benchmark', 'eval', 'api_config.json'))

DASH_BASE = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
DEEPSEEK_BASE = 'https://api.deepseek.com/v1'


def load_key(backend):
    cfg = json.load(open(API_CFG, encoding='utf-8'))
    if backend == 'dashscope':
        return cfg['dashscope']
    if backend == 'deepseek':
        return cfg['deepseek']
    if backend == 'vllm':
        return 'EMPTY'
    return os.environ.get('MODEL_API_KEY', '')


def call_api(base, key, model, prompt, max_tokens=96, timeout=90, enable_thinking=False):
    payload = {
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0,
        'max_tokens': max_tokens,
        'stream': False,
    }
    if enable_thinking is False:
        # Qwen3.5 系列思考模式会先输出大段推理，与「只输出 JSON」的盲测口径不一致；
        # DashScope 兼容模式通过 enable_thinking=false 关闭（不支持的模型会忽略该字段）。
        payload['enable_thinking'] = False
    body = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(base.rstrip('/') + '/chat/completions', data=body,
                                 headers={'Authorization': 'Bearer ' + key,
                                          'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode('utf-8'))
    return d['choices'][0]['message'].get('content') or ''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True, help='model_id (输出文件名用)')
    ap.add_argument('--model-version', default='')
    ap.add_argument('--api-model', default='', help='接口里的模型名，默认同 --model')
    ap.add_argument('--backend', default='dashscope', choices=['dashscope', 'deepseek', 'vllm', 'openai'])
    ap.add_argument('--base', default='', help='OpenAI 兼容 base_url（vllm/openai 用）')
    ap.add_argument('--run', default='run-01')
    ap.add_argument('--split', default='test')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--max-tokens', type=int, default=96)
    ap.add_argument('--prompt-version', default='mt5-blind-v1')
    ap.add_argument('--decoding', default='greedy')
    ap.add_argument('--thinking', action='store_true', help='开启思考模式（默认关闭，统一按非思考模式评测）')
    args = ap.parse_args()

    api_model = args.api_model or args.model
    base = args.base or {'dashscope': DASH_BASE, 'deepseek': DEEPSEEK_BASE}.get(args.backend, '')
    key = load_key(args.backend)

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
    # 只有成功作答（error 为空且有原始输出）才视为已完成；失败/异常的题下次运行会自动重试
    # 只有平台侧失败/无输出的题需要重跑；invalid_format 是模型本身输出了不合规内容，重跑结果不会变，不再重复请求
    def _need_retry(r):
        e = r.get('error')
        if e is None:
            return not r.get('raw')
        return e != 'invalid_format'
    todo = [q for q in ids if q not in done or _need_retry(done[q])]
    print(f'[eval] {args.model}/{args.run} split={args.split} 总 {len(ids)} 已完成 {len(done)} 待跑 {len(todo)}', flush=True)

    lock = threading.Lock()
    fout = open(raw_path, 'a', encoding='utf-8')
    stats = {'ok': 0, 'fail': 0}

    def work(qid):
        prompt = prompts[qid]
        raw, err = None, None
        for attempt in range(4):
            try:
                raw = call_api(base, key, api_model, prompt, args.max_tokens,
                               enable_thinking=args.thinking)
                err = None
                break
            except urllib.error.HTTPError as e:
                code = e.code
                try:
                    msg = e.read().decode('utf-8', 'ignore')[:200]
                except Exception:
                    msg = ''
                if code in (429, 500, 502, 503, 504):
                    time.sleep(2 + attempt * 3)
                    err = f'http_{code}'
                    continue
                err = f'http_{code}:{msg[:60]}'
                break
            except Exception as e:
                time.sleep(1 + attempt * 2)
                err = 'exc:' + str(e)[:60]
        if raw is None:
            rec = {'id': qid, 'raw': None, 'error': 'request_failed', 'err_detail': err}
        else:
            pred, perr = scoring.parse_prediction(raw, keymap[qid]['question_type'])
            rec = {'id': qid, 'raw': raw, 'pred': pred, 'error': perr, 'err_detail': err}
        with lock:
            fout.write(json.dumps(rec, ensure_ascii=False) + '\n')
            fout.flush()
            done[qid] = rec
            stats['fail' if rec.get('error') else 'ok'] += 1
            n = stats['ok'] + stats['fail']
            if n % 200 == 0:
                print(f'[eval] 进度 {n}/{len(todo)} ok={stats["ok"]} fail={stats["fail"]}', flush=True)

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        list(ex.map(work, todo))
    fout.close()
    print(f'[eval] 推理完成 {time.time()-t0:.1f}s ok={stats["ok"]} fail={stats["fail"]}', flush=True)

    # 组装正式交付文件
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
    if args.limit:
        summary['note'] = f'部分评测：前 {args.limit} 题'
    out = {
        'model_id': args.model,
        'model_version': args.model_version or api_model,
        'run_id': args.run,
        'split': args.split,
        'config': {
            'prompt_version': args.prompt_version,
            'decoding': args.decoding,
            'temperature': 0,
            'max_tokens': args.max_tokens,
            'backend': args.backend,
            'api_model': api_model,
            'workers': args.workers,
            'enable_thinking': bool(args.thinking),
        },
        'summary': summary,
        'predictions': predictions,
    }
    out_path = os.path.join(PRED_DIR, f'Predictions_{args.model}_{args.run}.json')
    json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'[eval] 输出 {out_path}', flush=True)
    print('[eval] 汇总: macro={} acc={} coverage={} by_type={}'.format(
        summary['macro_by_type'], summary['accuracy'], summary['coverage'],
        {k: v['accuracy'] for k, v in summary['by_type'].items()}), flush=True)


if __name__ == '__main__':
    main()
