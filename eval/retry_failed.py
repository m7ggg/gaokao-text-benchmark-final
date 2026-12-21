# -*- coding: utf-8 -*-
"""补跑 raw 中 request_failed 的题（用于 27B 最后 4 道 429 题）。"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'eval'))
import scoring  # noqa

cfg = json.load(open('C:/Users/奇桑/WorkBuddy/2026-10-20-23-36-26/gaokao_select_benchmark/eval/api_config.json', encoding='utf-8'))
key = cfg['dashscope']
base = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
model = sys.argv[1] if len(sys.argv) > 1 else 'qwen3.5-27b'
raw_path = os.path.join(ROOT, 'predictions', f'raw_{model}_run-01.jsonl')

prompts, keys, meta = scoring.load_split('test')
keymap = {str(k['id']): k for k in keys}
rows = [json.loads(l) for l in open(raw_path, encoding='utf-8')]
latest = {r['id']: r for r in rows}
todo = [k for k, v in latest.items() if v.get('error') == 'request_failed']
print('todo', todo)

out = open(raw_path, 'a', encoding='utf-8')
for qid in todo:
    body = json.dumps({'model': model, 'messages': [{'role': 'user', 'content': prompts[qid]}],
                       'max_tokens': 96, 'temperature': 0, 'enable_thinking': False}).encode()
    req = urllib.request.Request(base + '/chat/completions', data=body,
                                 headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
    raw = None
    for att in range(5):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                d = json.loads(r.read().decode())
                raw = d['choices'][0]['message'].get('content') or ''
                break
        except urllib.error.HTTPError as e:
            print(qid, 'HTTP', e.code)
            time.sleep(5 + att * 5)
        except Exception as e:
            print(qid, 'ERR', e)
            time.sleep(3)
    if raw is None:
        print(qid, 'still failed')
        continue
    qtype = keymap[qid]['question_type']
    pred, perr = scoring.parse_prediction(raw, qtype)
    rec = {'id': qid, 'raw': raw, 'pred': pred, 'error': perr, 'err_detail': None}
    out.write(json.dumps(rec, ensure_ascii=False) + '\n')
    out.flush()
    print(qid, 'ok', raw[:60])
out.close()
