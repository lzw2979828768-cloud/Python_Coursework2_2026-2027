# 生成日志与 Statistics 页面

日期：2026-12-20。状态：在现有 main（含 E01/E02/E06）基础上，于 ZhangTaocheng 分支新增；桌面端作为第五个栏目接入 PCL 风格界面。

## 1. 功能

- 桌面端每次点击 `Generate`（包括失败）都会追加一行到本地 CSV，并由 `Statistics` 页面汇总展示。
- `Statistics` 展示：提交总数、成功率、平均字节数、常用掩码、最近 14 天的每日提交柱状图、掩码分布图、最近 8 条记录。
- 日志写入失败只产生 `LogState.FAILED` 和结果警告，不改变二维码生成结果；CLI 不写日志。
- 替换已保存日志时，先写同目录临时文件，再用 `os.replace` 原子替换；按 `request_id` 去重。

## 2. 文件职责

| 文件 | 职责 |
|---|---|
| [usage_log.py](../qr_app/usage_log.py) | `GenerationLog`：CSV 读取、去重、行拼接、原子写入；`default_log_path()` 指向 `data/usage/generations.csv` |
| [usage_stats.py](../qr_app/usage_stats.py) | `summarize()`：用 pandas 计算 `UsageSummary`，不依赖 Qt |
| [stats_panel.py](../qr_app/presentation/stats_panel.py) | `StatsPanel`：KPI 卡片、两张 matplotlib 图表、最近记录表、Refresh 与空/错误状态 |
| [service.py](../qr_app/service.py) | `QRService`：`UsageLogger` 注入点；在请求流程结束后调用 `append_attempt` 一次 |
| [gui.py](../qr_app/presentation/gui.py) | 启动时创建 `GenerationLog`，装配 version、mask 选择和日志记录器 |
| [main_window.py](../qr_app/presentation/main_window.py) | 加入 Statistics 页签与页面列表；切到该页时刷新并回到顶部 |
| [theme.py](../qr_app/presentation/theme.py) | `statCard`、`statValue`、`recentGenerations`、`refreshStatsButton` 样式 |
| [test_usage_log.py](../tests/test_usage_log.py) | CSV 去重、版本/纠错记录、统计汇总和 Statistics 页面交互测试 |

## 3. CSV 字段

`data/usage/generations.csv` 的列顺序固定为：

`timestamp, request_id, source, success, text, characters, bytes, version, ecc_level, mask_id, penalty_total, error_code`

- 文本列按 UTF-8 保存，读取时按字符串处理，保留原始输入（可能含逗号、换行等）。
- 时间统一以 UTC ISO 字符串记录；统计时再转换到本机时区并按天聚合。
- 失败记录的 `bytes`/`version`/`ecc_level`/`mask_id`/`penalty_total` 可以为空；`error_code` 记录失败原因。
- 日志目录 `data/usage/` 被 `.gitignore` 忽略。

## 4. 写入与汇总

1. `QRService.generate_qr()` 返回业务结果（成功或失败）后调用一次 `_log_once()`。
2. `GenerationLog.append_attempt()` 读取已有 CSV（缺列或损坏时返回失败状态而不抛给界面），检查 `request_id` 是否重复，合并新行后原子写回。
3. 如果日志写入失败，`QRResult.logging_status.state` 变为 `FAILED`，`warnings` 增加提示；二维码和保存能力不受影响。
4. `Statistics` 页面通过 `usage_stats.summarize()` 读取 CSV，生成 `UsageSummary`；读取损坏文件会显示错误提示，而不是误报“没有记录”。

## 5. 使用与验证

```powershell
# 在项目根目录创建环境并安装依赖
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-gui.txt

# 启动
启动项目.bat
# 或
.\.venv\Scripts\python.exe -X utf8 main_gui.py
```

测试：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_usage_log tests.test_reading -v
```

全量回归（含现有 E01/E02/E06 与日志/统计测试）：**284 项通过**。

## 6. 隐私

日志包含提交的原始文本；它只保存在本机，不随源码提交，也不会被 CLI 写入。删除 `data/usage/generations.csv` 即可清空历史，下一次生成会重新创建该文件。
