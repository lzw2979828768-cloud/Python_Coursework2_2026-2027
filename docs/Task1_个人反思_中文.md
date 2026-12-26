# Task 1 · 二维码版本与纠错等级选择

## 代码摘要

| 项目 | 内容 |
| --- | --- |
| 学号 | [填写八位学号] |
| 分支 | `lzw` |
| 模块 | [`qr_app/extensions/version_selector.py`](../qr_app/extensions/version_selector.py) |
| 核心函数 | `select_version()`, `get_candidate_plans()` |
| 合并记录 | [c7e09c6](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/commit/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e) |

## 设计与集成
选择器读取版本 1、2 与 L、M、Q、H 四个纠错等级的八种容量配置。它先筛选符合手动设置的组合，再按纠错等级从 L 到 H、同等级下版本从小到大的顺序，返回第一个能容纳输入的方案。因此，全自动模式优先选择较低的纠错等级。需要更强纠错能力时，用户可锁定等级。

命令行和桌面界面共用 `QRService`。扩展模式下，服务将输入字节数、版本、纠错等级和模式传给选择器。服务检查返回的 `EncodingPlan` 是否保留手动选项，再交给后续编码步骤。基础模式固定使用 V1/L。

## 调用示例
```python
from qr_app.extensions.version_selector import select_version
plan = select_version(18, "auto", "auto", "extended")
```

V1/L 最多容纳 17 字节。输入 18 字节时，返回 V2/L，容量为 32 字节。

## Python 惯用写法
```python
capacity = max(p.capacity_bytes for p in candidates)
```

生成器表达式逐项提供候选容量，`max()` 直接求最大值，无需临时列表或手动更新最大值。这里的候选方案已经过筛选，所以报错信息能准确反映用户当前设置下的容量上限。

## 个人反思

### 开发经历

测试时，我把版本设为自动，纠错等级固定为 H。输入 14 个 ASCII 字符时，程序生成了 V2/H。多加一个字符后，程序却返回 `CAPACITY_EXCEEDED`。我记得版本 2 最多能容纳 32 字节，第一反应是检查代码里有没有把 `<=` 写成 `<`。

我保持输入不变，只把纠错等级改成自动。程序这次选了更小的 V1/L。这个结果让我重新查看容量表。原来我记住的 32 字节是 V2/L 的上限。调用 `get_candidate_plans("auto", "H")` 后，我看到两个候选方案的容量分别是 7 和 14 字节。程序在 14 字节时仍能成功，说明比较条件正确。第 15 个字节确实超出了 H 级的容量。

### 学习收获

我以前习惯用“能否生成图片”判断测试是否通过。这次我意识到，如果程序为了生成图片而擅自降低纠错等级，即使二维码可以扫描，也违背了用户的选择。测试还要检查程序保留了哪些设置，以及报错时给出的容量上限是否准确。

### 改进思考

下次我会先列出每个容量上限前后一字节及恰好达到上限时的预期结果。界面已能提示超限，我还想让它说明调整设置的代价。例如，15 字节改用自动模式会选中 V1/L，用户可以据此决定是缩短输入以保留 H，还是接受较低的纠错等级。

## 演示与测试

![锁定 H，14 字节恰好达到 V2/H 的容量上限。](task1/14-H.png)

**图 1**　锁定 H，14 字节恰好达到 V2/H 的容量上限。

![增加一个字节后，程序保留 H，清空预览并禁用保存。](task1/15-H.png)

**图 2**　增加一个字节后，程序保留 H，清空预览并禁用保存。

![保持 15 字节不变，仅将 ECC 改为自动，程序选中 V1/L。](task1/15-auto.png)

**图 3**　保持 15 字节不变，仅将 ECC 改为自动，程序选中 V1/L。

### 测试记录

本地运行 `test_version*.py`，21 项测试全部通过。

- [命令行与桌面生成相同矩阵](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/blob/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e/tests/test_version_entrypoints.py#L96)
- [修改设置后禁止导出旧结果](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/blob/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e/tests/test_version_entrypoints.py#L126)
- [超限后清除旧图并保留手动选项](https://csgitlab.reading.ac.uk/cs2ppnu/group-01/cs2pp-cw2-group-01/-/blob/c7e09c6236a2ba407c9b1d007a1b2278eec3b00e/tests/test_version_entrypoints.py#L172)
