# K12 文字题库大模型评测与深度分析

云南大学软件学院《人工智能实训（中级）》期末项目（组长：张明奇）

本项目对应课程期末报告的【任务 1】模型进阶评测以及分析（含加分项）：依托班级共享的 9,996 题
盲测基准，对 Qwen3.5 系列与商用闭源模型进行统一口径评测，并从题型、学段、学科、参数规模、
异常与成本六个维度做深度分析；同时交付本组构建的高考数学选填题评价数据集（2,999 题）。

## 一、目录结构

| 目录 | 内容 |
| --- | --- |
| `data/` | 班级共享基准（不入库）：`test_v1/` 原始题目、`mt5/` 盲测提示词与评分键 |
| `dataset/` | 本组构建的高考数学选填题数据集（2,999 题、题号对应表、修改清单、待补答案清单、证据材料） |
| `data_build/` | 数据质检脚本 `check_math_dataset.py` 与质检结果 `check_result.json` |
| `eval/` | 评测流水线：`run_eval.py`（API 并发评测）、`run_local.py`（本地部署推理）、`scoring.py`（判分）、`assemble.py`（交付文件组装） |
| `analysis/` | 汇总分析与图表：`analyze.py`、`key_quality.py`（评分键质量扫描） |
| `predictions/` | 每个模型每一轮的评分数据 `Predictions_<模型>_<轮次>.json`（不入库的是原始 `raw_*.jsonl`） |
| `results/` | 汇总表（CSV）与图表（PNG），供报告与汇报使用 |
| `report/` | 期末报告生成脚本与填好的报告 docx |
| `docs/` | 人员分工、汇报 PPT、逐页演讲稿 |

## 二、评测口径

- 评测范围：班级共享基准全部 9,996 题（单选 9,587 / 多选 147 / 填空 262），`split=test`
- 提示词：统一 `mt5-blind-v1`，三种题型共用同一盲测模板（不泄露答案、不追加学科提示）
- 解码：`temperature=0`（贪心），云端 `max_tokens=96`、统一关闭思考模式（`enable_thinking=false`）；本地 CPU 部署的 Qwen3.5-0.8B 因速度限制取 `max_new_tokens=64`
- 判分：单选准确率；多选按集合完全匹配（细分漏选 / 多选）；填空做规范化后按空位匹配；
  主指标为**题型宏平均**，辅助指标为总体准确率
- 异常：`invalid_format / parse_error / request_failed / missing_prediction / not_attempted`
  单列异常数，不计入有效作答；失败题在平台恢复后自动重跑

## 三、实验结果（以 `results/model_summary.csv` 为准）

| 模型 | 规模 / 类别 | 单选 | 多选 | 填空 | 题型宏平均 | 总体准确率 | 有效覆盖率 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3.5-Flash | 轻量 API | 86.26 | 33.33 | 43.89 | 54.50 | 84.37 | 99.98% |
| Qwen-Plus | 中档 API | 88.45 | 40.14 | 47.33 | 58.64 | 86.66 | 99.98% |
| Qwen3.5-27B | 开源权重（API 评测） | 88.35 | 42.86 | 47.33 | 59.51 | 86.61 | 99.96% |
| Qwen-Max | 旗舰 API | 84.87 | 25.17 | 44.06 | 51.37 | 82.92 | 99.94% |
| DeepSeek-Chat | 商用 API（加分项） | 90.88 | 46.26 | 50.76 | 62.63 | 89.17 | 99.98% |
| Qwen3.5-0.8B | 本地 CPU（本地部署组） | 50.10 | 13.28 | 15.54 | 26.31 | 48.70 | 95.67% |

## 四、复现方法

```bash
# 1) 云端模型（以 DeepSeek-Chat 为例，需在 eval/api_config.json 配置 key）
python eval/run_eval.py --model deepseek-chat --model-version "DeepSeek-Chat (API)" \
    --api-model deepseek-chat --backend deepseek --split test --run run-01 \
    --workers 8 --max-tokens 96

# 2) 本地小模型（以 Qwen3.5-0.8B 为例）
python eval/run_local.py --model qwen3.5-0.8b --model-version "Qwen3.5-0.8B (local, CPU)" \
    --model-path models/Qwen3.5-0.8B --run run-01 --batch 8 --threads 30

# 3) 汇总与图表
python analysis/analyze.py
python analysis/key_quality.py

# 4) 生成报告
python report/build_report.py
```

## 五、成员分工

见期末报告「项目成员及分工」页与 `docs/汇报PPT/汇报PPT.pptx`。五名成员均参与数据集构建子任务，并按模块承担评测、分析、文档工作；
Git 历史按人员拆分提交，`git log --format='%an %s'` 可见每个人的工作轨迹。

## 六、数据与代码说明

- 题目版权归原题库所有，本项目仅用于课程教学与研究，不对外分发原始题目。
- `eval/api_config.json` 保存本地 API 密钥，已加入 `.gitignore`，仓库内不含任何密钥。
- 交付物：`report/人工智能实训期末报告（大作业）-已填写.docx`、`docs/汇报PPT/汇报PPT.pptx`、`report/期末汇报演讲稿.docx`、`predictions/Predictions_*.json`（评分数据）。
