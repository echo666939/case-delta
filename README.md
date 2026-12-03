# Case Delta

Compare two benchmark runs by case ID and see which cases changed, even when the overall pass rate stays the same. Case Delta reads local JSONL files and writes Markdown or JSON. It uses only the Python standard library.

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

```shell
python case_delta.py baseline.jsonl candidate.jsonl --fail-on-regression
```

| 退出码 | 含义 |
| --- | --- |
| `0` | 比较成功 |
| `1` | 启用了 `--fail-on-regression`，且至少一个原先通过的用例退步。即使总分上升也会触发 |
| `2` | 参数、文件或数据有误。诊断写入标准错误 |

## 开发与许可

运行 `python -m unittest discover -s tests -v` 可执行测试。测试覆盖命令行、输入校验、Unicode 以及四道题在两次实验中的全部 256 种结果组合。

[MIT License](LICENSE)
