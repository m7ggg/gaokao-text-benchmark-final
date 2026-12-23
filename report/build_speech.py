# -*- coding: utf-8 -*-
"""生成简化版《期末汇报演讲稿》docx。"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def set_font(run, name='宋体', size=10.5, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.append(rFonts)
    rFonts.set(qn('w:eastAsia'), name)
    rFonts.set(qn('w:ascii'), name)
    rFonts.set(qn('w:hAnsi'), name)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)


def shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), hexcolor)
    tcPr.append(shd)


def add_para(doc, text, font='宋体', size=10.5, bold=False, color=None,
             align=None, space_before=2, space_after=2, line=1.5, indent=0):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    if indent:
        pf.first_line_indent = Cm(indent)
    r = p.add_run(text)
    set_font(r, font, size, bold, color)
    return p


def add_table(doc, header, rows, widths, font_size=9.5, header_color='E8EEF7'):
    t = doc.add_table(rows=1 + len(rows), cols=len(header))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(header):
        c = t.rows[0].cells[j]
        c.text = ''
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        set_font(r, '黑体', font_size, True)
        shade(c, header_color)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            c = t.rows[i + 1].cells[j]
            c.text = ''
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j == 0 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(v))
            set_font(r, '宋体', font_size)
    for row in t.rows:
        for j, w in enumerate(widths):
            row.cells[j].width = Cm(w)
    return t


SPEECH = [
    ('P1  封面', '张明奇', '约 20 秒',
     '各位老师、同学好。我们组的题目是《K12 文字题库大模型评测与深度分析》。我们评测了 6 个模型，还自己建了一个 2,999 道题的高考数学数据集。'
     '我是组长张明奇，下面由我们五位依次汇报。'),
    ('P2  目录', '张明奇', '约 15 秒',
     '汇报分五部分：先讲背景，再讲我们怎么建题、怎么判分，然后讲怎么跑起来，接着看成绩，最后是结论和不足。'),
    ('P3  背景与任务', '张明奇', '约 45 秒',
     '先说这个基准。9,996 道题里，单选 9,587 道，占了 95.9%，多选和填空加起来不到 5%。任务是评测 Qwen3.5 从 0.8B 到 27B，'
     '还要本地部署至少 5 个 7B 以上的开源模型。我们只有 8G 显存的 4060，装不下 27B，所以先把口径统一、把 6 个模型测完整。'
     '这里先记住一个词——宏平均，就是单选、多选、填空三个得分率取平均。它能避免总分被大量的单选题带偏。'),
    ('P4  数据集构建', '张明奇', '约 55 秒',
     '这是我们自己建的数据集，2,999 道高考数学选填题，来自 2010 到 2026 年的 659 套卷，单选 1,799、多选 600、填空 600，'
     '都是真题或模拟题，图片题全部删掉。清洗时把根号、分数等公式统一成试卷写法，顺手修了 88 道答案末尾的多余字符，补了 8 道残缺答案，'
     '删了 1 道题干不全的题。答案分两类：1,941 道能查到官方出处；剩下 1,058 道原网站没有答案，我们让大模型补全，'
     '明确标成“待核”并单独列清单，不冒充官方答案。每一题都留了原卷链接和题号，配套题号对应表、修改清单和 32 张答案页截图，随时能回原卷核对。'),
    ('P5  统一判分规则', '蒋欣冉', '约 45 秒',
     '我是蒋欣冉，负责判分。公平比较要守三条：题一样、问法一样、判法一样。题就是这 9,996 道，每题只给题干和选项，不告诉模型学科和难度。'
     '问法用同一个提示词，只让它回一个 JSON，并且统一关掉“思考”模式。判法上，单选选对得分；多选必须和标准答案完全一样才得分；'
     '填空把空格、大小写、括号统一后逐空比对。格式错、答非所问的记为“异常”，不算对也不算错，单独公布比例。'
     '最后成绩用三种题型的平均分，也就是宏平均来排。'),
    ('P6  评测程序', '白浩', '约 40 秒',
     '我是白浩，负责评测程序和本地部署。流程有五步：数据固定、统一提问、并发跑题、按规则判分、分维度统计。'
     '程序最多同时开 48 路，答完一题马上存一题，断了就从断点继续；只重跑失败的题。欠费、限流、超时属于平台问题，我们单独记，不算模型答错。'
     '每个模型每一轮都会生成一份 Predictions 文件，里面有 9,996 条逐题记录和一份汇总，别人拿到也能重新算分。'),
    ('P7  本地部署', '白浩', '约 40 秒',
     '本地部署我们用 Qwen3.5-0.8B，权重只有 1.75GB。踩了三个坑：第一，批量答题会串位，改成左填充就好了；'
     '第二，CPU 很慢，固定批大小 8、30 线程，跑完全部题大约 17 小时；第三，模型默认会先思考一大段，关掉后每题只回几个字。'
     '它的宏平均是 26.31 分，覆盖率 95.67%，还有 433 道格式异常；这只是证明本地能跑通，不和云端模型比高低。'),
    ('P8  总成绩', '马鲲鹏', '约 50 秒',
     '我是马鲲鹏，负责结果分析。这张表是 6 个模型的成绩，前五行是云端 API，最后一行是本地 0.8B。'
     '看总分：DeepSeek 89.17 最高，然后 Plus 86.66、27B 86.61、Flash 84.37、Max 82.92，0.8B 是 48.70。'
     '看宏平均：DeepSeek 62.63、27B 59.51、Plus 58.64、Flash 54.50、Max 51.37，0.8B 是 26.31。'
     '注意 Plus 和 27B 名次换了：总分 Plus 高 0.05 分，宏平均 27B 高 0.87 分。原因是单选占 95.9%，把总分抬高了 26 到 32 分。所以宏平均更能反映真实水平。'),
    ('P9  分题型看短板', '马鲲鹏', '约 35 秒',
     '分题型看更清楚。单选题，五个云端模型都在 85% 到 91%，差距最小；多选题只有 25% 到 46%，最好和最差差 21 分，是单选差距的三倍多；'
     '填空是 44% 到 51%，其中单空的数学题最难，只有 46% 到 50% 能对上。多选失分还有方向：弱的模型漏选多，强的模型多选多。'
     '只看一个总分，会把这些问题都平均掉。'),
    ('P10  填空判分误差', '蒋欣冉', '约 40 秒',
     '填空分数低，有一部分是判分的问题。我们查了 229 道单空数学题的标准答案，55 道、占 24% 有问题。最典型的是分数横线丢了：'
     '标准答案是三分之一，写成 13；28π/3 写成 28π3，模型怎么答都匹配不上。还有 √2 写成 √(2)，意思一样却被判错。'
     '大约 27% 到 29% 的单空错题属于这种情况。保守估计，填空被低估 3 到 4 分，宏平均被低估 1 到 1.5 分。正式成绩我们没改，只当误差说明。'),
    ('P11  学科与学段', '马鲲鹏', '约 30 秒',
     '学科差距比学段大。DeepSeek 在道法、地理、历史有 97% 到 99%，数学只有 76.83%，差了 22 分；只比单选题，数学仍然最低，说明不是题型造成的。'
     '学段上，初中比高中高 5 到 7 分，和越高年级越难的常识一致。所以知识类学科可以让模型答疑、自测；数学这类推理题，'
     '更适合让模型讲思路，不要直接拿答案判分。'),
    ('P12  规模与价格对比', '罗勋', '约 45 秒',
     '我是罗勋，负责对比和总结。开源模型里，Qwen3.5-27B 排第二，只比 DeepSeek 低 3.1 分，还高过同平台中档的 Plus。'
     '但新的旗舰不一定更强：Max 只有 51.37，比 Plus 低 7 分，说明版本比档位更重要。本地 0.8B 是同一系列最小的，参数比 27B 小 34 倍，只作验证。'
     '成本上，DeepSeek 跑完全部约 5 元，27B 关掉思考约 2.2 元；开着思考，3,536 题就花了约 17 元。'),
    ('P13  结论与建议', '罗勋', '约 35 秒',
     '三句话总结。第一，只看总分会被单选骗，云端五个模型的总分比宏平均高 26 到 32 分，以后主指标要用宏平均。'
     '第二，多选最能拉开差距，弱的模型多漏选，强的模型多选多。第三，填空被评分键拖低了 3 到 4 分，说明判分规则本身也会影响结论。'
     '对应三条建议：总分和宏平均一起报，多选单独报失分类型；补齐答案的等价写法，上线前自动扫描；公布覆盖率和异常率，把平台失败和模型答错分开。'),
    ('P14  不足与下一步', '罗勋', '约 25 秒',
     '最后说不足：电脑只有 8G 显存，7B 以上的模型没能在本地跑；商用模型只测了 DeepSeek 和通义三档；提示词也只固定了一套。'
     '下一步想租大显存的卡或做 4bit 量化，把 7B 到 9B 补上，多测几家商用模型，再比较不同问法的影响。'
     '感谢巫思杏老师和助教，感谢五位同学，欢迎批评指正。'),
]

DIVISION = [
    ('1', '张明奇（组长）\n20241120311', 'P1–P4', '约 2 分 15 秒', '背景任务、数据集构建、汇报开场'),
    ('2', '蒋欣冉\n20241120255', 'P5、P10', '约 1 分 25 秒', '统一判分规则、填空判分误差'),
    ('3', '白浩\n20241120308', 'P6–P7', '约 1 分 20 秒', '评测程序、本地部署'),
    ('4', '马鲲鹏\n20241120345', 'P8、P9、P11', '约 1 分 55 秒', '总成绩、分题型、学科与学段'),
    ('5', '罗勋\n20241120296', 'P12–P14', '约 1 分 45 秒', '对比分析、结论建议、不足与致谢'),
]

QA = [
    ('Qwen3.5-0.8B 为什么覆盖率只有 95.67%？',
     '它有 433 道异常答卷，其中 409 道格式不合规、24 道解析失败，主要是小模型不太会按模板输出，加上 CPU 速度慢、输出长度上限只设了 64，部分长答案被截断。'
     '按规则异常不判分、单独统计，所以覆盖率要和得分一起看。'),
    ('Qwen-Max 是旗舰，为什么反而不如 Plus？',
     '按本基准实测，Max 的单选、多选、填空三列都低于 Plus，多选只有 25.17。我们判断是版本差异比档位差异更大，选型要按实测，不能只看价格。'),
    ('填空只有 50%，是不是模型填空能力差？',
     '一部分是，但约 24% 的单空数学答案存在分式横线丢失、等价写法没收录的问题，27%–29% 的单空错题落在其中；保守估计低估 3–4 分，正式口径不改。'),
    ('为什么异常题不一直重试到 100%？',
     '格式不合规是模型自己输出错了，重试也不会变对；而欠费、限流、超时这类平台问题，我们全部续跑补齐了，两类是分开记录的。'),
    ('五个人分别做了什么？',
     '张明奇：数据构建与清洗，任组长；蒋欣冉：判分与评分键校验；白浩：评测执行与本地部署；马鲲鹏：结果统计与图表；'
     '罗勋：对比分析、报告与总结。五个人都参与数据集构建，Git 提交记录也按人对应。'),
]


def build(path):
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.4)
    sec.top_margin = sec.bottom_margin = Cm(2.2)

    add_para(doc, '《K12 文字题库大模型评测与深度分析》期末汇报演讲稿',
             '黑体', 16, True, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=4, line=1.2)
    add_para(doc, '配套汇报 PPT 14 页 · 全程约 8 分 40 秒 · 按 5 人分工分段',
             '宋体', 10, color='555555', align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8, line=1.2)

    add_para(doc, '一、分工与时间安排', '黑体', 12.5, True, color='1E4FA8', space_before=8, space_after=4)
    add_table(doc, ['序号', '姓名 / 学号', '负责 PPT 页', '时长', '负责内容'],
              DIVISION, [1.3, 4.6, 3.0, 2.6, 4.7], font_size=9.5)
    add_para(doc, '说明：每页讲稿只保留最核心的 2–4 句话，时间紧张时可以再删掉括号外的数字细节，但每页最后一句结论建议保留。',
             '宋体', 9, color='666666', space_before=4, space_after=8, line=1.3)

    add_para(doc, '二、逐页讲稿', '黑体', 12.5, True, color='1E4FA8', space_before=8, space_after=4)
    for title, who, dur, text in SPEECH:
        add_para(doc, f'{title}（{who}，{dur}）', '黑体', 11, True, space_before=8, space_after=2, line=1.3)
        add_para(doc, text, '宋体', 10.5, space_before=0, space_after=4, line=1.55)

    add_para(doc, '三、答辩备用问答', '黑体', 12.5, True, color='1E4FA8', space_before=12, space_after=4)
    add_table(doc, ['可能的提问', '建议回答（要点）'], QA, [5.2, 11.0], font_size=9.5)

    doc.save(path)
    print('saved', path)


if __name__ == '__main__':
    base = os.path.dirname(os.path.abspath(__file__))
    build(os.path.join(base, '期末汇报演讲稿.docx'))
