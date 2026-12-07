# E01版本与纠错等级选择器

日期：2026-12-07。实现文件：[version_selector.py](../qr_app/extensions/version_selector.py)；测试：[test_version_selector.py](../tests/test_version_selector.py)。本次为AI协助实现，未代填学生作者信息。

## 调用方式

```python
from qr_app.extensions.version_selector import get_candidate_plans, select_version

plan = select_version(18, "auto", "auto", "extended")
assert (plan.version, plan.ecc_level, plan.capacity_bytes) == (2, "L", 32)

# 固定H等级、版本自动：供界面列出允许的容量7和14字节。
candidates = get_candidate_plans("auto", "H")
```

选择器直接读取已复核的包资源，不在模块中重复容量常数。每次读取都会通过EncodingPlan校验，并检查八组合完整、唯一；输入资源顺序不影响选择。返回值及分块配置不可变。

自动顺序为ECC从L、M、Q到H，再按版本1、2。先按手动值筛选候选，再取首个容量足够的计划。全自动17字节选V1/L，18字节选V2/L；固定H时15字节报错，不能降级；固定版本2时短输入也保持版本2。

`get_candidate_plans(version="auto", ecc_level="auto", mode="extended")`提供容量查询，不需要输入文本。完全手动时只返回一个计划；包含Auto时返回允许的计划列表。

## 错误与边界

- byte_length必须为非负整数，不接受bool、浮点数或字符串。0可用于选择/容量查询；空文本由QRService按既有EMPTY_INPUT规则拒绝。
- 版本只接受整数1/2或auto，ECC只接受L/M/Q/H或auto，不自动转换大小写。
- baseline必须明确传1/L；冲突为MODE_PARAMETER_CONFLICT，非法值为INVALID_OPTION。
- 没有可容纳候选时为CAPACITY_EXCEEDED，details包含实际byte_length及当前约束下最大capacity_bytes；不截断输入、不改变锁定值。
- 损坏或缺失的规格属于配置错误，交给服务转换为内部错误，不伪装成用户容量不足。

## 与服务配合

```python
from qr_app.extensions.mask_selector import select_mask
from qr_app.models import QRRequest
from qr_app.service import QRService

service = QRService(version_selector=select_version, mask_selector=select_mask)
result = service.generate_qr(QRRequest(
    "abcdefghijklmnopqr", mode="extended",
    version="auto", ecc_level="auto", mask_id="auto",
))
assert result.generation_success
assert result.plan.version == 2
```

现有服务无需修改即可注入选择器。测试覆盖八组合真实生成、八掩码结果、plan.selected轨迹及基础矩阵兼容。此处展示的是Python调用；正式GUI/CLI现已加入版本/ECC控件和参数，详见[入口接入记录](version_entrypoints.md)。

## 验证与下一步

新增10项测试覆盖容量边界、全自动与部分自动、枚举、非法参数、不可变查询结果、资源重排/损坏及真实服务集成。本次Qt offscreen环境下运行`python -X utf8 -m unittest discover -s tests -q`：251项全部通过，耗时34.835秒。

GUI/CLI装配、容量与警告展示、旧结果保护及PNG回读已完成，下一步是手机/机房与正式课程验收。本机测试不代替学校GitLab CI或个人演示证据。
