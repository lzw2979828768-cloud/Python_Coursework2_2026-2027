# 开发指南

## 代码结构

| 位置 | 职责 |
|---|---|
| `main_gui.py`、`main_cli.py` | 桌面和命令行入口 |
| `qr_app/models.py`、`errors.py` | 请求、结果、编码方案和错误类型 |
| `qr_app/service.py`、`tracing.py` | 组织生成流程、收集步骤、记录结果 |
| `qr_app/core/` | 字节编码、Reed–Solomon 纠错、矩阵布局、格式信息和固定掩码 |
| `qr_app/extensions/` | 版本和掩码选择、步骤讲解、外观、滤镜和导出验证 |
| `qr_app/resources/` | 版本容量和纠错分块参数 |
| `qr_app/presentation/` | PyQt5 窗口、命令行适配、绘图和导出 |
| `qr_app/reading.py` | 使用 zxing-cpp 在本地识别图片 |
| `qr_app/usage_log.py`、`usage_stats.py` | CSV 读写和统计 |
| `scripts/` | 环境诊断、二维码预览和导航动效检查 |
| `tests/` | 单元测试、界面测试、集成测试和独立参考数据 |

## 一次生成请求如何执行

两个入口把用户选项转换为 `QRRequest`，交给 `QRService.generate_qr()`。

1. 严格编码为 ISO-8859-1 字节。无法编码时返回 `UNSUPPORTED_CHARACTER`。版本选择器读取 [容量表](../qr_app/resources/qr_capacity_v1_v2.json)，在锁定条件下依次考虑 L、M、Q、H，同一等级优先小版本。没有可用组合时返回 `CAPACITY_EXCEEDED`。
2. 写入字节模式标识、长度、数据和终止位，对齐并填充码字。按分块参数计算纠错码字，再排列最终比特流。
3. 矩阵构建器放置功能图案并保留格式信息位置，按顺序填入数据。自动掩码模式为每个候选矩阵写入对应格式信息，再计算连续同色、同色方块、类似定位图案和深色比例四项罚分。总分相同时取较小编号。
4. `QRResult` 返回矩阵、实际参数、候选得分和已采集的步骤。界面切页、调整外观和保存图片复用该结果。输入变化后，界面标记旧结果，直到重新生成。
5. 桌面入口注入 `GenerationLog`，按请求 ID 去重。写日志失败时保留生成结果。样式导出后由 `validate_styled_png` 读回文件，与原文比对。

命令行省略版本、纠错和掩码选项时使用 V1、L、掩码 0。仅指定掩码时仍使用 V1、L。指定版本或纠错时，另一项未指定即自动选择，掩码也默认自动选择。

命令行退出码为 0 成功或主动退出，1 输入内容不符合生成条件，2 参数错误或交互输入中断，3 读写失败，4 请求契约或内部错误，130 用户中断。导出失败时应单独查看生成结果。

## 验证修改

在项目根目录安装完整桌面依赖后运行。Windows x64、Python 3.13.9 的依赖快照见 [requirements-gui-lock.txt](../requirements-gui-lock.txt)。

```powershell
.\.venv\Scripts\python.exe scripts/check_gui_environment.py
.\.venv\Scripts\python.exe main_gui.py --offscreen
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -v
```

修改编码或布局时，先对照 [独立参考向量](../tests/fixtures/README.md) 检查码字和矩阵，再用识别器读回 PNG。修改界面时检查 560 × 400 紧凑窗口和常规窗口，覆盖切页、失败后重试、过期结果和保存操作。使用临时文件测试日志，避免写入真实历史。

## 后续开发建议

- **中文支持**。先定义 UTF-8 与 ECI 策略，再同步修改容量预估、编码、步骤说明和导出读回测试。
- **更多版本**。扩展容量表时一起验证多块交织、校正图案位置、余数位及 V7 起的版本信息。为新版本增加独立参考矩阵。
- **隐私控制**。考虑提供关闭历史、仅保存统计元数据和清空历史的选项，并验证旧 CSV 的兼容性。

上述三项尚未实现。编码原理可参考 [Thonky QR Code Tutorial](https://www.thonky.com/qr-code-tutorial/)。
