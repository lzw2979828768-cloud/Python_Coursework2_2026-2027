# 附加任务1：八组合规格复核记录

日期：2026-12-07。开发第2步已完成：补齐共享规格数据。本记录针对规格补齐；后续版本选择器及自动/手动选择已实现，GUI/CLI入口仍待接入，见[选择器说明](version_selector.md)。

## 数据和单位

资源文件：[qr_capacity_v1_v2.json](../qr_app/resources/qr_capacity_v1_v2.json)。限定单一Byte段、ISO-8859-1、无ECI。输入容量不等于数据码字数：数据码字还容纳模式位、长度位及终止/填充信息。

| 组合 | 输入容量/字节 | 数据码字 | 块数 | 每块数据码字 | 每块纠错码字 | 总码字 |
|---|---:|---:|---:|---:|---:|---:|
| V1/L | 17 | 19 | 1 | 19 | 7 | 26 |
| V1/M | 14 | 16 | 1 | 16 | 10 | 26 |
| V1/Q | 11 | 13 | 1 | 13 | 13 | 26 |
| V1/H | 7 | 9 | 1 | 9 | 17 | 26 |
| V2/L | 32 | 34 | 1 | 34 | 10 | 44 |
| V2/M | 26 | 28 | 1 | 28 | 16 | 44 |
| V2/Q | 20 | 22 | 1 | 22 | 22 | 44 |
| V2/H | 14 | 16 | 1 | 16 | 28 | 44 |

V1主体尺寸21×21，余数位0；V2主体尺寸25×25，余数位7。两版本Byte字符数指示符均为8位。矩阵尺寸不含静区，余数位不计入总码字。

八组合全部为单块。之前规划中“V2/Q、V2/H多块”是错误描述，已修正；既有RS测试夹具的单块数据正确，保持原样。

## 来源与复核方式

- [Thonky容量表](https://www.thonky.com/qr-code-tutorial/character-capacities)：本次在线读取并核对V1/V2的Byte列。
- [Thonky纠错表](https://www.thonky.com/qr-code-tutorial/error-correction-table)：本次在线读取并核对数据码字、每块纠错码字和块数。
- [数据编码](https://www.thonky.com/qr-code-tutorial/data-encoding)：字符数指示符。
- [最终消息结构](https://www.thonky.com/qr-code-tutorial/structure-final-message)：V1/V2余数位。
- [矩阵布局](https://www.thonky.com/qr-code-tutorial/module-placement-matrix)：版本与主体尺寸。

资源表保留schema_version 1.0与原字段结构，新增复核日期，清除已失效的旧规划章节来源。独立组员复核仍待完成，不能把本次工具核对写成组员确认。

## 验证

新增[test_capacity_resource.py](../tests/test_capacity_resource.py)：

1. 检查八组合无缺失/重复，与此前独立RS夹具的容量、码字和块数逐字段比较。
2. 将实际资源转换为EncodingPlan，验证现有模型约束；八组合均执行真实Byte编码，恰好容量通过、超出1字节得到CAPACITY_EXCEEDED。

回归命令（项目虚拟环境，QT_QPA_PLATFORM=offscreen）：

```text
python -X utf8 -m unittest discover -s tests -q
```

本次本机回归：241项测试全部通过（36.702秒，0失败、0错误）。这不是学校GitLab CI记录。此步骤不改变正式生成入口仍为V1/L的状态，也不代表任务1整体完成。
