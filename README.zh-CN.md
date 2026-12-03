# Case Delta

[English](README.md)

Case Delta 逐题对比两次评测，支持自己的 JSONL 和 lm-evaluation-harness 逐样本日志。可以在浏览器里使用，也可以用 Python 命令行。

**[下载离线浏览器版](https://github.com/echo666939/case-delta/releases/latest/download/case-delta.html)**，用现代浏览器打开文件，选择两份本地日志，或点击 **Open example** 试用。工具会识别格式，列出两次运行共有的过滤器和二元指标。**Save HTML report** 导出计数、文件名和变化题号，原始日志留在本机。

SWE-bench Verified 上，同样搭配 OpenHands，Qwen3-Coder-480B 总共多解了 90 题，却漏掉了 30B 已经解出的 11 题，其中 8 题来自 Django。可以直接在 GitHub 查看[11 道退步题和 101 道新增解答](examples/swebench/cases.md)，或[用官方记录复现](examples/swebench/)。

## 先看一次真实比较

在公开的 MMLU-ProX 英文计算机科学评测中，Aya Expanse 8B 与 32B 分别答对 145/410 和 203/410 题。总分提高了 14.15 个百分点，但仍有 **34 道原先答对的题变错**，另有 92 道从错变对。[数据与复现方法](case_delta_data/README.md)

[下载交互报告](https://github.com/echo666939/case-delta/releases/download/v0.4.1/aya-comparison.html)后用浏览器打开，即可按题号搜索、筛选和翻页。习惯命令行的用户可以下载[单文件程序](https://github.com/echo666939/case-delta/releases/download/v0.4.1/case-delta.pyz)，用 Python 3.10+ 运行。

```shell
python case-delta.pyz --demo --format html -o report.html
```

## 直接读取 lm-eval 日志

对同一任务的两份 `samples_*.jsonl` 指定逐题二元指标。如果文件含多个过滤器，用 `--filter` 选择同一种。工具会对齐 `doc_id` 并比对各自记录的 `doc_hash`，报告仅列题号和结果。[上游日志参数](https://github.com/EleutherAI/lm-evaluation-harness/blob/main/docs/interface.md)

```shell
python case-delta.pyz baseline.jsonl candidate.jsonl --metric exact_match --filter custom-extract --format html -o report.html
```

两版模型都答对了 50% 的题，答对的是同一批吗？Case Delta 把两次实验按题目 ID 对齐，列出从错变对、从对变错的题目。如果输入的题目集合不同，它会指出差异，方便你先检查漏测或抽样问题。

## 跑一个例子

在 Python 3.10 或更高版本中，从仓库根目录运行：

```shell
python case_delta.py examples/baseline.jsonl examples/candidate.jsonl
```

示例是四个虚构的 CSV 测试用例。新版修好了带引号的逗号，却弄坏了转义引号。只看总分会错过这次回归。

| 结果 | 示例输出 |
| --- | --- |
| 基线 → 新版 | 2/4 → 2/4 |
| 从失败变为通过 | `csv/quoted-comma` |
| 从通过变为失败 | `csv/escaped-quote` |
| 两次都通过 / 两次都失败 | 1 / 1 |

一次实际验证使用了 [python-unidiff 的路径解析修复](https://github.com/matiasb/python-unidiff/pull/161)。用 Git 分别为 `plain.txt` 和 `a b/c.txt` 生成修改记录，再交给修复前后的解析器。Case Delta 从两份结果中找出了唯一变化的用例 `a b/c.txt`，通过数从 1/2 变为 2/2。

## 用自己的实验结果

如果题库也在更新，同一题号的参考答案或评分要求可能已经改变。我们核对了 AggieFlow 的两次公开评测，21 道从错变对的题里有 11 道改过定义。示例会列出改题，并为下一次评测生成可以直接比较的题号清单。[复现这两次评测](examples/aggieflow/)

每次实验导出一个 UTF-8 JSONL 文件，每行一条结果。工具只需要两个字段：

```json
{"id":"math/001","passed":true}
{"id":"math/002","passed":false}
```

- `id` 是唯一的、可打印的非空白字符串。两份文件使用同一组 ID，行顺序可以不同。
- `passed` 是 JSON 布尔值，由你的评测程序给出。可以保留耗时、模型名等其他字段，它们不参与比较。
- 支持空行、Windows 换行和 UTF-8 BOM。空数据集、重复 ID、非法记录和题目集合不匹配都会返回输入错误。

把 Markdown 报告写入文件，或导出完整 JSON 供其他程序读取：

```shell
python case_delta.py baseline.jsonl candidate.jsonl > report.md
python case_delta.py baseline.jsonl candidate.jsonl --format json > changes.json
```

Markdown 默认分别列出前 20 个修复和回归的 ID，可用 `--limit 50` 调整。JSON 始终包含完整列表，按 ID 排序。`delta_pp` 表示新版通过率减去基线通过率的**百分点**差值。

## 在 CI 中使用

在离线浏览器版打开一次比较，点 **Protect cases**，勾选下次必须继续通过的题，再点 **Save protection file**，将清单保存到项目的 `eval/protected-cases.json`。

下次选择两份新日志，展开 **Check a saved protection file**，载入上次的清单。报告会列出受保护题目的通过数和失败题号，两次都失败的题也会显示。导出的 HTML 保留这次检查结果。命令行也能执行同一检查：

```shell
python case-delta.pyz baseline.jsonl candidate.jsonl --protect eval/protected-cases.json
```

清单里的题只要在候选版本中失败，检查就会失败，包括基线也答错的题。其他退步题仍会出现在报告里。缺少受保护的题会报告输入错误。lm-eval 清单会校验题目哈希、指标和过滤器。原生 JSONL 依靠同一套评测里的稳定题号。内置演示导出的清单适用于 `--demo`。[两个 Django 用例的完整示范](examples/swebench/#protect-a-fixed-case-on-the-next-run)

工作流生成两份结果后，加入以下步骤即可在 GitHub Actions 的 Job Summary 中查看报告。运行器需已提供 Python 3.10+；比较 lm-eval 日志时可以设置 `metric` 和 `filter`。

```yaml
- uses: echo666939/case-delta@v0.4.1
  with:
    baseline: results/baseline.jsonl
    candidate: results/candidate.jsonl
    protect: eval/protected-cases.json
```

```shell
python case_delta.py baseline.jsonl candidate.jsonl --fail-on-regression
```

| 退出码 | 含义 |
| --- | --- |
| `0` | 比较成功 |
| `1` | 候选版本有受保护用例失败，或启用的全量回归检查发现退步 |
| `2` | 参数、文件或数据有误。诊断写入标准错误 |

## 开发与许可

如果在自己的项目试用，可以[记录使用结果或反馈接入问题](https://github.com/echo666939/case-delta/issues/new?template=project-run.yml)。提供公开运行链接或简短说明即可，下次使用可更新同一条记录。

运行 `python -m unittest discover -s tests -v` 可执行测试。测试覆盖命令行、输入校验、Unicode 以及四道题在两次实验中的全部 256 种结果组合。

软件采用 [MIT](LICENSE)，演示数据采用 [CC BY 4.0](case_delta_data/README.md)。
