# -*- coding: utf-8 -*-
"""把 speech.html 的最新讲稿与问答同步到 期末汇报演讲稿.docx（保留原版式）。

只改文字，不动段落/字体设置；P3、P12 这类含【可略】灰色文字的段落按 run 拆分替换。
用法：D:/python.exe report/patch_speech.py
"""
import html
import os
import re
import sys

from docx import Document

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, 'speech.html')
DOCX = os.path.join(HERE, '期末汇报演讲稿.docx')


def clean(s):
    s = re.sub(r'<[^>]+>', '', s)
    s = html.unescape(s).replace('\n', ' ').strip()
    return re.sub(r'\s+', ' ', s)


def main():
    src = open(HTML, encoding='utf-8').read()

    # 讲稿段落（按出现顺序）
    sayblocks = re.findall(r'<p class="say">(.*?)</p>', src, flags=re.S)
    # 保留【可略】拆分信息
    says = []
    for b in sayblocks:
        parts = re.split(r'(<span class="opt">.*?</span>)', b, flags=re.S)
        says.append([clean(x) for x in parts if clean(x)])
    heads = [clean(h) for h in re.findall(r'<h3>(.*?)</h3>', src, flags=re.S)]
    assert len(says) == 14 and len(heads) == 14, (len(says), len(heads))

    doc = Document(DOCX)
    ps = doc.paragraphs
    head_idx = [5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27, 29, 31]
    say_idx = [6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32]

    changed = 0
    for k, pi in enumerate(head_idx):
        p = ps[pi]
        if p.text.strip() != heads[k]:
            if len(p.runs) == 1:
                p.runs[0].text = heads[k]
            else:
                p.runs[0].text = heads[k]
                for r in p.runs[1:]:
                    r.text = ''
            changed += 1

    for k, pi in enumerate(say_idx):
        p = ps[pi]
        parts = says[k]
        if len(parts) == 1:
            if p.text.strip() != parts[0]:
                p.runs[0].text = parts[0]
                for r in p.runs[1:]:
                    r.text = ''
                changed += 1
        else:
            # 含【可略】的段落：主文 / 可略 / 主文 三段
            assert len(parts) == 3 and len(p.runs) == 3, (k, len(parts), len(p.runs))
            for r, t in zip(p.runs, parts):
                if r.text != t:
                    r.text = t
                    changed += 1

    # 顶部说明行
    meta = re.search(r'<p class="meta">(.*?)</p>', src, flags=re.S)
    if meta:
        t = clean(meta.group(1))
        if ps[1].text.strip() != t:
            ps[1].runs[0].text = t
            changed += 1

    # 分工表时长
    t0 = doc.tables[0]
    for row in t0.rows[1:]:
        name = row.cells[1].text
        if name.startswith('马鲲鹏'):
            row.cells[3].text = '2 分 25 秒'
        elif name.startswith('罗勋'):
            row.cells[3].text = '2 分 10 秒'

    # 问答表：按问题匹配更新
    qa = {}
    for m in re.finditer(r'<tr>\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*</tr>', src, flags=re.S):
        q, a = clean(m.group(1)), clean(m.group(2))
        if q and '为什么' in q or '是否' in q or '每人' in q:
            qa[q] = a
    # 第一条问题文字有变化：按位置对齐更稳
    t1 = doc.tables[1]
    qa_rows = [clean(m.group(1)) for m in re.finditer(r'<tbody>(.*?)</tbody>', src, flags=re.S)]
    # 直接取问答表的 5 行
    tbody = re.search(r'<h2>三、答辩备用问答.*?<tbody>(.*?)</tbody>', src, flags=re.S).group(1)
    rows = re.findall(r'<tr>(.*?)</tr>', tbody, flags=re.S)
    assert len(rows) == 5, len(rows)
    for i, tr in enumerate(rows, start=1):
        tds = re.findall(r'<td>(.*?)</td>', tr, flags=re.S)
        q, a = clean(tds[0]), clean(tds[1])
        row = t1.rows[i]
        if row.cells[0].text.strip() != q:
            row.cells[0].text = q
            changed += 1
        if row.cells[1].text.strip() != a:
            row.cells[1].text = a
            changed += 1

    doc.save(DOCX)
    print('changed blocks:', changed)


if __name__ == '__main__':
    main()
