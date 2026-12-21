# -*- coding: utf-8 -*-
"""以课程模板为底稿生成填好的期末报告：填写封面、个人成绩表、分工表，追加目录与正文。

用法：D:/python.exe report/build_report.py
产出：report/人工智能实训期末报告（大作业）-第X组.docx（并调用 Word 更新目录域）
"""
import copy
import csv
import glob
import json
import os
import re
import sys

import docx
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, Cm, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from content import SECTIONS  # noqa
from content_tail import SECTIONS_TAIL  # noqa

TEMPLATE = os.path.join(HERE, 'template_latest.docx')
OUT_DOCX = os.path.join(HERE, '人工智能实训期末报告（大作业）-已填写.docx')

MEMBERS = [
    ('20241120311', '张明奇'),
    ('20241120255', '蒋欣冉'),
    ('20241120308', '白浩'),
    ('20241120345', '马鲲鹏'),
    ('20241120296', '罗勋'),
]

# 分工表工作内容（严格沿用模板四条句式；每人均含数据集构建子任务）
DUTIES = [
    (24, [
        '1. 担任组长职务，组织管理小组成员。',
        '2. 承担了题干去重与清洗规则、盲测提示词构建算法的开发（同学彼此间不重复）。',
        '3. 承担了数据集构建与质量校验模块的开发（同学彼此间不重复）。',
        '4. 完成了实验报告的选题背景、数据集构建部分的撰写（同学彼此间不重复）。',
    ]),
    (19, [
        '2. 承担了答案规范化匹配、多选集合判分算法的开发（同学彼此间不重复）。',
        '3. 承担了评分键校验与自动判分模块的开发（同学彼此间不重复）。',
        '4. 完成了实验报告的评测方案与判分规则部分的撰写（同学彼此间不重复）。',
    ]),
    (19, [
        '2. 承担了本地模型部署与分批推理调优算法的开发（同学彼此间不重复）。',
        '3. 承担了多模型评测执行与断点续跑模块的开发（同学彼此间不重复）。',
        '4. 完成了实验报告的系统实现与算力方案部分的撰写（同学彼此间不重复）。',
    ]),
    (19, [
        '2. 承担了学段学科分层统计与模型对比分析算法的开发（同学彼此间不重复）。',
        '3. 承担了学段学科标注校验与图表可视化模块的开发（同学彼此间不重复）。',
        '4. 完成了实验报告的结果分析部分的撰写（同学彼此间不重复）。',
    ]),
    (19, [
        '2. 承担了异常样本归因与错误类型分析算法的开发（同学彼此间不重复）。',
        '3. 承担了交付文件组装与抽检复核模块的开发（同学彼此间不重复）。',
        '4. 完成了实验报告的深度分析、总结与汇报材料部分的撰写（同学彼此间不重复）。',
    ]),
]

# ---------------- 结果数据 ----------------
MODEL_DISP = [
    ('qwen3.5-0.8b', 'Qwen3.5-0.8B'),
    ('qwen3.5-27b', 'Qwen3.5-27B'),
    ('qwen3.5-flash', 'Qwen3.5-Flash'),
    ('qwen-plus', 'Qwen-Plus'),
    ('qwen-max', 'Qwen-Max'),
    ('deepseek-chat', 'DeepSeek-Chat'),
]


def load_runs():
    runs = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'predictions', 'Predictions_*.json'))):
        name = os.path.basename(p)
        if any(s in name for s in ('conc', 'smoke', 'speedtest')):
            continue
        d = json.load(open(p, encoding='utf-8'))
        if d.get('summary', {}).get('note'):
            continue  # 跳过 --limit 的小样本试跑
        m = d.get('model_id')
        if m not in runs or d['summary']['valid'] > runs[m]['summary']['valid']:
            runs[m] = d
    return runs


def p1(x):
    return '—' if x is None else f'{100 * x:.1f}'


def p2(x):
    return '—' if x is None else f'{100 * x:.2f}'


# ---------------- 明细分析辅助（填空空位数、学科控题型） ----------------
_CACHE = {}


def load_meta():
    if 'meta' not in _CACHE:
        rows = json.load(open(os.path.join(ROOT, 'data', 'test_v1', 'test.json'), encoding='utf-8'))
        _CACHE['meta'] = {str(x['id']): x for x in rows}
    return _CACHE['meta']


def load_keys():
    if 'keys' not in _CACHE:
        rows = json.load(open(os.path.join(ROOT, 'data', 'mt5', '评分键', 'test.json'), encoding='utf-8'))
        _CACHE['keys'] = {str(x['id']): x for x in rows}
    return _CACHE['keys']


_PH = re.compile(r'@m:([\w.\-]+):(\w+)@')


def fmt_text(text, runs):
    """把正文中的 @m:<model_id>:<field>@ 占位符替换为当前结果。"""
    def repl(m):
        mid, field = m.group(1), m.group(2)
        d = runs.get(mid)
        if not d:
            return '—'
        s = d['summary']
        bt = s['by_type']
        mp = {'acc': s['accuracy'], 'macro': s['macro_by_type'], 'cov': s['coverage'],
              'valid': s['valid'], 'expected': s['expected'],
              'single': bt['single_choice']['accuracy'],
              'multi': bt['multiple_choice']['accuracy'],
              'fill': bt['fill_blank']['accuracy']}
        v = mp.get(field)
        if v is None:
            return '—'
        if field in ('valid', 'expected'):
            return f'{v:,}'
        return f'{100 * v:.2f}'
    return _PH.sub(repl, text)


# ---------------- 文档工具 ----------------
def set_run_font(run, size=12, bold=False, east='宋体', ascii_font='Times New Roman', color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = ascii_font
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    rfonts.set(qn('w:ascii'), ascii_font)
    rfonts.set(qn('w:hAnsi'), ascii_font)
    rfonts.set(qn('w:eastAsia'), east)
    if color:
        run.font.color.rgb = color


def set_para_body(p, size=12, first_indent=True):
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    if first_indent:
        pf.first_line_indent = Pt(size * 2)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for r in p.runs:
        set_run_font(r, size=size)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hexcolor)
    tcPr.append(shd)


def add_caption(doc, text, before=True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = before
    r = p.add_run(text)
    set_run_font(r, size=10.5, bold=True, east='黑体', ascii_font='黑体')
    return p


def add_body_p(doc, text, indent=True):
    p = doc.add_paragraph()
    r = p.add_run(text)
    set_para_body(p, 12, first_indent=indent)
    return p


def add_heading(doc, text, level):
    p = doc.add_paragraph(style=f'Heading {level}')
    r = p.add_run(text)
    sizes = {1: 16, 2: 14, 3: 12}
    set_run_font(r, size=sizes[level], bold=True, east='黑体', ascii_font='黑体', color=RGBColor(0, 0, 0))
    pf = p.paragraph_format
    pf.space_before = Pt(14 if level == 1 else 10)
    pf.space_after = Pt(8 if level == 1 else 6)
    pf.line_spacing = 1.5
    pf.keep_with_next = True
    pf.first_line_indent = Pt(0)
    # 清除主题色，保持黑色
    return p


def add_table(doc, spec):
    add_caption(doc, spec['title'], before=True)
    header, rows = spec['header'], spec['rows']
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    fs = spec.get('font', 10.5)
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]
        c.text = ''
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(h))
        set_run_font(r, size=fs, bold=True, east='黑体', ascii_font='黑体')
        shade(c, 'DCE6F1')
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.rows[i + 1].cells[j]
            c.text = ''
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run('' if v is None else str(v))
            set_run_font(r, size=fs)
    # 行内不跨页断开；表头行在跨页时自动重复
    for idx, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement('w:cantSplit')
        trPr.append(cs)
        if idx == 0:
            th = OxmlElement('w:tblHeader')
            trPr.append(th)
    if spec.get('widths'):
        for row in t.rows:
            for j, w in enumerate(spec['widths']):
                row.cells[j].width = Cm(w)
    # 表后留一点空
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(0)
    sp.paragraph_format.line_spacing = 1.0
    r = sp.add_run('')
    set_run_font(r, size=6)
    return t


def add_figure(doc, fname, caption, width_cm):
    path = os.path.join(ROOT, 'results', 'figures', fname)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(path, width=Cm(width_cm))
    cp = add_caption(doc, caption, before=False)
    cp.paragraph_format.space_after = Pt(8)


def add_toc(doc):
    p = doc.add_paragraph()
    r = p.add_run()
    fld = OxmlElement('w:fldChar'); fld.set(qn('w:fldCharType'), 'begin')
    instr = OxmlElement('w:instrText'); instr.set(qn('xml:space'), 'preserve')
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    sep = OxmlElement('w:fldChar'); sep.set(qn('w:fldCharType'), 'separate')
    t = OxmlElement('w:t'); t.text = '（在 Word 中右键“更新域”可刷新目录）'
    end = OxmlElement('w:fldChar'); end.set(qn('w:fldCharType'), 'end')
    r._r.append(fld); r._r.append(instr); r._r.append(sep); r._r.append(t); r._r.append(end)


def page_break(doc):
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)


# ---------------- 表格定义 ----------------
def build_tables(runs):
    T = {}

    T['T1_MATH'] = {
        'title': '表 1  本组高考数学选填题数据集统计',
        'header': ['统计项', '数值 / 说明'],
        'widths': [4.6, 10.9],
        'rows': [
            ['题目总数', '2,999 道（按题干去重后）'],
            ['覆盖试卷', '659 套（2010–2026 年，共 17 个年份）'],
            ['题型结构', '单项选择 1,799 道 / 多项选择 600 道 / 填空题 600 道'],
            ['学段 / 学科', '高中（grade=10）/ 数学'],
            ['知识维度', '函数与导数 683、几何与代数 684、概率与统计 683、集合与常用逻辑 578、综合 359、其他 12'],
            ['数据来源', '出卷网题库 2,640 道（高考模拟 / 复习卷）+ GAOKAO-Bench 高考真题 359 道'],
            ['答案来源', '官方答案 1,941 道（出卷网 answer_text 1,582 + GAOKAO-Bench 359）；大模型补全并标记 1,058 道'],
            ['题目真实性', '全部为真实高考真题与省市模拟题；图片题 0 道（已剔除）'],
            ['题号对应表', '2,999 行（题号、试卷名、原卷题号、答案页链接、答案来源、证据状态、原卷链接等）'],
            ['修改清单', '2,999 条（答案规范化、答案补全、题干清洗与符号转换、残缺题剔除）'],
            ['证据材料', '答案页截图 32 张、逐题答案链接清单 2,999 条、题干核对记录 40 条'],
            ['字段校验', '必填字段、选项键、答案合法性、题号唯一性全部通过'],
        ],
    }

    T['T2_BASE'] = {
        'title': '表 2  班级共享统一评测基准（9,996 题）的构成',
        'header': ['维度', '类别', '题数', '占比（%）'],
        'widths': [2.2, 4.2, 2.2, 2.2],
        'rows': [
            ['题型', '单项选择', '9,587', '95.92'],
            ['题型', '多项选择', '147', '1.47'],
            ['题型', '填空题', '262', '2.62'],
            ['学段', '高中', '6,262', '62.65'],
            ['学段', '初中', '3,734', '37.35'],
            ['学科', '数学', '3,088', '30.89'],
            ['学科', '历史', '2,204', '22.05'],
            ['学科', '化学', '1,486', '14.87'],
            ['学科', '生物', '1,093', '10.93'],
            ['学科', '英语', '837', '8.37'],
            ['学科', '物理', '595', '5.95'],
            ['学科', '道德与法治', '488', '4.88'],
            ['学科', '地理', '205', '2.05'],
        ],
    }

    T['T3_PROMPT'] = {
        'title': '表 3  统一盲测提示词 mt5-blind-v1 的三种题型模板（节选）',
        'header': ['题型', '提示词要点（模板原文节选）'],
        'widths': [2.6, 12.9],
        'rows': [
            ['单项选择题\nsingle_choice',
             '开头统一为“你正在完成一道题。根据题目作答，只输出一个合法 JSON 对象，不要解释或输出代码块。”；'
             '“题型：单项选择题（single_choice）”；“prediction 必须是只含一个合法选项键的字符串数组，例如 {"prediction":["A"]}。”；'
             '随后依次给出“题目：”“选项：A～D”“输出 JSON：”。'],
            ['多项选择题\nmultiple_choice',
             '“题型：多项选择题（multiple_choice）”；“prediction 必须是合法选项键组成的字符串数组，不得重复，按选项键排序，例如 {"prediction":["A","C"]}。”'],
            ['填空题\nfill_blank',
             '“题型：填空题（fill_blank）”；“空位数：k。”；“prediction 必须是字符串数组，每空一个字符串，按题面次序填写。分数、公式和带单位的答案也使用字符串。”；'
             '“输出结构示例（数组长度以本题空位数为准）：{"prediction":["第1空答案"]}”；随后给出“题目：”与“输出 JSON：”。'],
        ],
        'font': 9.5,
    }

    T['T4_SCORING'] = {
        'title': '表 4  单题判分规则与失分原因编码',
        'header': ['题型 / 状态', '有效输出要求', '得分规则', 'loss_reason 编码'],
        'widths': [2.4, 4.0, 5.0, 4.1],
        'rows': [
            ['单项选择题', '仅含 1 个合法选项键（A–D）', '与标准选项集合相同得 1 分，否则 0 分', 'incorrect'],
            ['多项选择题', '合法选项键组成的数组，不重复', '与标准答案按集合比较：全选对 1 分；漏选、多选或两者都有均 0 分',
             'missing_options / extra_options / missing_and_extra_options'],
            ['填空题', '字符串数组，长度与空位数一致', '逐空做规范化（NFKC、去空白、统一标点括号、小写）后与评分键备选写法匹配，所有空都正确得 1 分，否则 0 分',
             'incorrect'],
            ['异常（不判分）', '无有效输出，prediction 与 score 为 null', '不计入有效作答，单独计入异常数', 'missing_prediction / not_attempted / request_failed / parse_error / invalid_format'],
        ],
        'font': 9.5,
    }

    # 成本表：从各 Predictions 配置读取后端与并发
    cost_rows = []
    info = {
        'qwen3.5-0.8b': ('本机部署：transformers 5.27.1 / CPU fp32', 'batch 8，30 线程，max_new_tokens=64', '本地算力，无 API 费用'),
        'qwen3.5-27b': ('阿里云百炼 DashScope API', '48 并发，max_tokens=96，非思考模式', '按 token 计费（约 3–8 元/全量轮）'),
        'qwen3.5-flash': ('阿里云百炼 DashScope API', '32 并发，max_tokens=96，关闭思考模式', '按 token 计费（元级以下）'),
        'qwen-plus': ('阿里云百炼 DashScope API', '16 并发，max_tokens=96', '按 token 计费（约 1–2 元/全量轮）'),
        'qwen-max': ('阿里云百炼 DashScope API', '16 并发，max_tokens=96', '按 token 计费（约 3–4 元/全量轮）'),
        'deepseek-chat': ('DeepSeek 官方 API', '2 路并发，max_tokens=96', '按 token 计费（约 0.4 元/1,000 题）'),
    }
    for mid, name in MODEL_DISP:
        if mid not in runs:
            continue
        s = runs[mid]['summary']
        backend, cfg, money = info.get(mid, ('', '', ''))
        cost_rows.append([name, backend, cfg, f"{p2(s['coverage'])}%（{s['valid']:,}/{s['expected']:,}）", money])
    T['T5_COST'] = {
        'title': '表 5  各模型评测的后端配置与计费方式',
        'header': ['模型', '后端 / 部署方式', '推理配置', '有效覆盖率', '费用说明'],
        'widths': [2.4, 4.4, 4.2, 2.4, 2.4],
        'rows': cost_rows,
        'font': 9,
    }

    # ---------- 第 5 章：主结果表 ----------
    scale = {
        'qwen3.5-0.8b': '0.8B / 本地部署',
        'qwen3.5-2b': '2B / 本地部署',
        'qwen3.5-4b': '4B / 本地部署',
        'qwen3.5-9b': '9B / 本地部署',
        'qwen3.5-27b': '27B / 开源权重（API）',
        'qwen3.5-flash': '闭源·轻量 / API',
        'qwen-plus': '闭源·中档 / API',
        'qwen-max': '闭源·旗舰 / API',
        'deepseek-chat': '商用闭源 / API',
    }
    main_rows = []
    for mid, name in MODEL_DISP:
        if mid not in runs:
            continue
        s = runs[mid]['summary']
        bt = s['by_type']
        main_rows.append([
            name, scale.get(mid, ''), p2(bt['single_choice']['accuracy']), p2(bt['multiple_choice']['accuracy']),
            p2(bt['fill_blank']['accuracy']), p2(s['macro_by_type']), p2(s['accuracy']), p2(s['coverage']),
        ])
    T['T6_MAIN'] = {
        'title': '表 6  各模型在 9,996 题统一基准上的评测结果（%）',
        'header': ['模型', '规模 / 类别', '单选准确率', '多选完全匹配', '填空匹配率', '题型宏平均', '总体准确率', '有效覆盖率'],
        'widths': [2.5, 3.0, 1.7, 1.9, 1.7, 1.8, 1.7, 1.7],
        'rows': main_rows,
        'font': 9,
    }

    # ---------- 多选失分结构 ----------
    qtypes = {str(x['id']): x['question_type'] for x in
              json.load(open(os.path.join(ROOT, 'data', 'mt5', 'test.json'), encoding='utf-8'))}
    multi_rows = []
    for mid, name in MODEL_DISP:
        if mid not in runs:
            continue
        s = runs[mid]['summary']
        cnt = {}
        for p in runs[mid]['predictions']:
            if qtypes.get(str(p['id'])) != 'multiple_choice':
                continue
            cnt[p.get('loss_reason')] = cnt.get(p.get('loss_reason'), 0) + 1
        b = s['by_type']['multiple_choice']
        multi_rows.append([
            name, b['valid'], b['correct'], p2(b['accuracy']),
            cnt.get('missing_options', 0) + cnt.get('missing_and_extra_options', 0),
            cnt.get('extra_options', 0) + cnt.get('missing_and_extra_options', 0),
            cnt.get('missing_and_extra_options', 0),
        ])
    T['T7_MULTI'] = {
        'title': '表 7  多项选择题失分结构（题数；漏选 / 多选两列均含“漏选且多选”）',
        'header': ['模型', '有效', '全对', '完全匹配率(%)', '涉及漏选', '涉及多选', '其中漏选且多选'],
        'widths': [2.8, 1.6, 1.6, 2.6, 2.2, 2.2, 2.5],
        'rows': multi_rows,
        'font': 9,
    }

    # ---------- 学科 × 模型 ----------
    subj_order = ['数学', '历史', '化学', '生物', '英语', '物理', '道德与法治', '地理']
    models_present = [(mid, name) for mid, name in MODEL_DISP if mid in runs]
    subj_rows = []
    for subj in subj_order:
        row = [subj]
        n = None
        for mid, _ in models_present:
            v = runs[mid]['summary'].get('by_subject', {}).get(subj)
            if v:
                n = v['expected']
        row.append(n if n is not None else '—')
        for mid, _ in models_present:
            v = runs[mid]['summary'].get('by_subject', {}).get(subj)
            row.append(p1(v['accuracy']) if v and v['valid'] else '—')
        if n is not None:
            subj_rows.append(row)
    T['T8_SUBJECT'] = {
        'title': '表 8  分学科准确率（%，按题量降序）',
        'header': ['学科', '题数'] + [name.replace('Qwen3.5-', 'Q3.5-').replace('DeepSeek-Chat', 'DeepSeek') for _, name in models_present],
        'widths': ([2.2, 1.6] + [max(1.5, 12.5 / max(1, len(models_present)))] * len(models_present)),
        'rows': subj_rows,
        'font': 8.5,
    }

    # ---------- 填空：空位数 × 正确率 ----------
    keys = load_keys()
    blank_cnt = {}
    for k, v in keys.items():
        if v['question_type'] == 'fill_blank':
            blank_cnt[k] = len(v['canonical_prediction'])
    fb_rows = []
    for nb, label in ((1, '1 空'), (2, '2 空'), (3, '3 空及以上')):
        ids = [k for k, c in blank_cnt.items() if (c == nb if nb < 3 else c >= 3)]
        id_set = set(ids)
        row = [label, len(ids)]
        for mid, _ in models_present:
            ok = tot = 0
            for p in runs[mid]['predictions']:
                if str(p['id']) in id_set and p.get('score') is not None:
                    tot += 1
                    ok += p['score']
            row.append(f'{100 * ok / tot:.1f}' if tot else '—')
        fb_rows.append(row)
    T['T9_FILL'] = {
        'title': '表 9  填空题按空位数的匹配率（%）',
        'header': ['空位数', '题数'] + [name.replace('Qwen3.5-', 'Q3.5-').replace('DeepSeek-Chat', 'DeepSeek') for _, name in models_present],
        'widths': ([2.2, 1.6] + [max(1.5, 12.5 / max(1, len(models_present)))] * len(models_present)),
        'rows': fb_rows,
        'font': 8.5,
    }

    # ---------- 异常类型 ----------
    anom_rows = []
    for mid, name in MODEL_DISP:
        if mid not in runs:
            continue
        s = runs[mid]['summary']
        ab = s.get('anomaly_by_reason', {})
        anom_rows.append([name, s['anomalies'], p2(s['anomaly_rate'])]
                         + [ab.get(k, 0) for k in ('invalid_format', 'parse_error', 'request_failed', 'missing_prediction', 'not_attempted')])
    T['T10_ANOM'] = {
        'title': '表 10  异常答卷类型分布（题数）',
        'header': ['模型', '异常总数', '异常率(%)', '格式不合规', '无法解析', '请求失败', '缺答题', '未尝试'],
        'widths': [2.8, 1.6, 1.8, 2.0, 1.8, 1.8, 1.6, 1.6],
        'rows': anom_rows,
        'font': 9,
    }
    return T


# ---------------- 主流程 ----------------
def fill_template(doc):
    ps = doc.paragraphs
    title = 'K12文字题库大模型评测与深度分析'
    for idx, label, val in ((10, '题    目:', title), (11, '组    长:', '张明奇'), (13, '电子邮件:', '1227326502@qq.com')):
        p = ps[idx]
        # 去掉模板里残留的旧邮箱超链接，再替换最后一个空白占位 run
        for hy in p._p.findall(qn('w:hyperlink')):
            p._p.remove(hy)
        p.runs[-1].text = val

    # 模板自带的“期末报告个人成绩考核表”是 Heading 1，避免它进入目录
    for p in doc.paragraphs:
        if p.text.strip() == '期末报告个人成绩考核表':
            pPr = p._p.get_or_add_pPr()
            ol = OxmlElement('w:outlineLvl')
            ol.set(qn('w:val'), '9')
            pPr.append(ol)

    # 个人成绩表：补足 5 行
    t = doc.tables[0]
    while len(t.rows) < 1 + len(MEMBERS):
        t._tbl.append(copy.deepcopy(t.rows[-1]._tr))
    for i, (sid, name) in enumerate(MEMBERS):
        row = t.rows[i + 1]
        cells = row.cells
        set_cell_text(cells[0], str(i + 1), 14, bold=True)
        set_cell_text(cells[1], sid, 14, bold=True)
        set_cell_text(cells[2], name, 14, bold=True)
        set_cell_text(cells[3], '', 14)
        set_cell_text(cells[4], '', 14)

    # 分工表：补足 5 行
    t = doc.tables[1]
    while len(t.rows) < 1 + len(MEMBERS):
        t._tbl.append(copy.deepcopy(t.rows[-1]._tr))
    for i, ((sid, name), (pct, lines)) in enumerate(zip(MEMBERS, DUTIES)):
        cells = t.rows[i + 1].cells
        set_cell_text(cells[0], str(i + 1), 10.5, bold=False, center=True)
        set_cell_text(cells[1], sid, 10.5, center=True)
        set_cell_text(cells[2], name, 10.5, center=True)
        set_cell_paragraphs(cells[3], lines, 9.5)
        set_cell_text(cells[4], f'{pct}%', 10.5, center=True)

    # 去掉分工表与下一张考核表之间的空段落，避免 Word 里多出一整页空白
    nxt = t._tbl.getnext()
    removed = 0
    while nxt is not None and nxt.tag == qn('w:p'):
        txt = ''.join(nxt.itertext()).strip()
        has_break = nxt.findall('.//' + qn('w:br'))
        if txt or has_break:
            break
        nxt2 = nxt.getnext()
        nxt.getparent().remove(nxt)
        nxt = nxt2
        removed += 1
    print('removed blank paragraphs after duty table:', removed)


def set_cell_text(cell, text, size=10.5, bold=False, center=True):
    cell.text = ''
    p = cell.paragraphs[0]
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(str(text))
    set_run_font(r, size=size, bold=bold)


def set_cell_paragraphs(cell, lines, size=9.5):
    # 保留第一个段落，清理其余
    tc = cell._tc
    for p in list(cell.paragraphs)[1:]:
        p._p.getparent().remove(p._p)
    first = cell.paragraphs[0]
    first.text = ''
    for i, line in enumerate(lines):
        p = first if i == 0 else cell.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(line)
        set_run_font(r, size=size)


def append_body(doc):
    # 目录页
    page_break(doc)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('目    录')
    set_run_font(r, size=16, bold=True, east='黑体', ascii_font='黑体')
    p.paragraph_format.space_after = Pt(12)
    add_toc(doc)
    page_break(doc)

    runs = load_runs()
    tables = build_tables(runs)
    first_h1 = True
    for block in list(SECTIONS) + list(SECTIONS_TAIL):
        kind = block[0]
        if kind == 'h1':
            add_heading(doc, block[1], 1)
        elif kind == 'h2':
            add_heading(doc, block[1], 2)
        elif kind == 'h3':
            add_heading(doc, block[1], 3)
        elif kind == 'p':
            txt = block[1](runs) if callable(block[1]) else fmt_text(block[1], runs)
            add_body_p(doc, txt, indent=True)
        elif kind == 'p0':
            txt = block[1](runs) if callable(block[1]) else fmt_text(block[1], runs)
            add_body_p(doc, txt, indent=False)
        elif kind == 'table':
            add_table(doc, tables[block[1]])
        elif kind == 'fig':
            fname, cap, w = block[1]
            add_figure(doc, fname, cap, w)
        else:
            raise ValueError(kind)


def ensure_heading_styles(doc):
    """模板只有 Heading 1，这里补齐 Heading 2/3（带大纲级别，供目录域识别）。"""
    from docx.enum.style import WD_STYLE_TYPE
    for lvl in (2, 3):
        name = f'Heading {lvl}'
        try:
            doc.styles[name]
        except KeyError:
            st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = doc.styles['Heading 1']
            pPr = st.element.get_or_add_pPr()
            ol = OxmlElement('w:outlineLvl')
            ol.set(qn('w:val'), str(lvl - 1))
            pPr.append(ol)


def main():
    doc = Document(TEMPLATE)
    ensure_heading_styles(doc)
    fill_template(doc)
    append_body(doc)
    doc.save(OUT_DOCX)
    print('saved', OUT_DOCX)


if __name__ == '__main__':
    main()
