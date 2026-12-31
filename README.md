# LabReport Kit · 实验报告生成与校验

[![Verify](https://github.com/zcxc77777-beep/LabReport-Kit/actions/workflows/verify.yml/badge.svg)](https://github.com/zcxc77777-beep/LabReport-Kit/actions)

把实验记录整理成可编辑的 Word 报告，并核对打包后的结果表是否与输入一致。演示使用虚构的二分查找样例，包含首尾元素、空数组和目标缺失等情况。

## 快速开始

使用 Python 3.11 或 3.12，建议在虚拟环境中执行。

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python report.py build sample.json
python report.py check output/bundle.zip
```

构建会在 `output/` 生成 `report.docx` 和 `bundle.zip`。可传入 `--out` 更改目录。再次构建会替换同名输出文件。生成和验证无需安装 Microsoft Word。

## 结果如何核对

1. [输入样例](sample.json) 中的每行依次是用例名称、数组描述、检索目标、预期下标、实际下标。程序读取已有观测值，不代替实验执行。
2. 使用 python-docx 生成四个章节与结果表。将任意实际下标改成错误值再构建，文档会标注「不符」。打包成功不代表实验结果正确。
3. 压缩包只含结果 JSON、Word 文档和摘要清单。校验时在内存中检查文件列表、内容摘要、章节顺序及表格行列。摘要用于发现意外变更，不提供签名认证。
4. [8 项测试](test_report.py) 包含重复用例、缺失字段、错误类型、多余文件、内容变更和结果表不一致。仅处理自己生成的可信文件。

## 输出示例

<img src="preview.png" alt="使用虚构数据生成的二分查找报告" width="630">

## Scope

This AI-assisted public edition demonstrates structured input, DOCX generation, ZIP packaging and consistency checks. It does not include student data, course templates, private reports or screenshots. A failed observation stays visible in the table.
