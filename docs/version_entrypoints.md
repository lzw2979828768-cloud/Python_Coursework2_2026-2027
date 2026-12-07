# E01：CLI与GUI入口接入记录

日期：2026-12-07。实现为AI协助，修改点在CLI请求构造、GUI启动装配、生成页设置/状态、容量错误展示与Information说明中。未代填学生姓名/学号。

本次完成四项：CLI参数；GUI版本/ECC选择及容量提示；错误与旧结果处理；两个入口和既有功能联测。

## CLI

在项目根目录运行：

```powershell
# 无扩展参数：原V1/L/Mask0行为
.\.venv\Scripts\python.exe main_cli.py --text "known"
# 18字节，全自动：V2/L，自动掩码
.\.venv\Scripts\python.exe main_cli.py --text "abcdefghijklmnopqr" --version auto --ecc auto
# 手动V2/Q，手动掩码3
.\.venv\Scripts\python.exe main_cli.py --text "known" --version 2 --ecc Q --mask 3
# 18字节固定V1/L：容量不足，退出码1
.\.venv\Scripts\python.exe main_cli.py --text "abcdefghijklmnopqr" --version 1 --ecc L
# 15字节固定H：V1/V2均不足，退出码1，不会降低ECC
.\.venv\Scripts\python.exe main_cli.py --text "abcdefghijklmno" --ecc H
```

只传--mask保持V1/L；出现--version或--ecc后，未指定的另一项及mask默认auto。--version仅接受auto/1/2，--ecc仅接受auto/L/M/Q/H；非法参数退出码2且不提交。标准输出包含Actual plan、容量、实际掩码与输入字节数；错误包含容量限制及建议。原stdin、菜单与报告导出继续使用同一流程。

## GUI

运行`main_gui.py`或原启动脚本。Generate QR新增：

- Mode：Extended默认允许选择；Baseline固定V1/L/Mask0并锁定版本/ECC。
- Version：Auto、1、2。ECC：Auto、L、M、Q、H。
- 实时字节数、当前可选容量范围；悬停容量说明可查看每个候选组合的容量。实际生成后报告所选版本、ECC、容量、字节数与矩阵尺寸。
- Auto按最低可用ECC，再按最小版本选择。手动值不被覆盖；更高ECC会减少输入容量，不代表任何场景均能扫描。

返回Extended会恢复Auto/Auto及自动掩码，不自动生成。正式GUI沿用原隐藏手动mask控件的安排，手动mask仍可从CLI使用。若注入的服务没有version_ecc能力，版本/ECC控件隐藏且禁用。

修改文本、模式、版本、ECC或mask后，结果与Mask Analysis标记为旧请求；Save PNG禁用，实际结果说明仍显示旧请求参数。草稿完全恢复原提交值时可重新保存同一有效结果。生成失败清空图像与候选结果，保留可修改的草稿；生成和保存期间控件锁定。

## 验证

[test_version_entrypoints.py](../tests/test_version_entrypoints.py)覆盖：真实CLI参数/退出码、旧默认兼容、CLI与GUI相同矩阵、设置修改不生成、旧图禁止保存、失败清理、基础模式锁定、生成/保存期间锁定，以及八组合满容量输入经GUI生成→PNG保存→Read QR页面回读文本/ECC。

复用既有CLI、GUI、掩码、读取、Information和PNG测试。本次Qt offscreen全套回归：261项全部通过，耗时40.690秒，无失败、错误或跳过。最后的窄窗口间距修正后，入口专项10项再次全部通过（4.875秒），包括下拉框不重叠与无横向溢出检查。`main_gui.py --offscreen --close-after-ms 500`启动并正常退出。

实际Qt窗口截图检查1240×820与480×720：桌面可见Generate与Save PNG；窄窗口纵向滚动，横向无溢出。检查图片使用虚构字母文本，保存在忽略的`outputs/e01_validation/`，不是个人演示或手机扫码证据。

剩余课程事项：真实手机/教学机房、学校GitLab lint/test、个人作者与演示材料；E03分步教学仍需同伴交付。这些不由本次本机联测代替。
