# PCL2 风格界面重构记录

2026-12-08 新增[导航与页面动画](pcl_motion.md)，本页保留静态主题改造记录。

日期：2026-12-07。此次为 AI 辅助展示层重构，基于本地 `pcl2-gui-design` 技能的视觉原则独立适配；不是 PCL 官方界面或源码移植。依赖继续使用 PyQt5，没有新增运行库。

## 视觉与代码

蓝色顶栏、白色侧栏、浅色内容背景和白色卡片构成窗口；导航选中项使用浅蓝底、蓝色图标及位置标记，保留独立键盘焦点。卡片圆角为 14、导航项为 10、按钮及输入框为 8 逻辑像素。统一 Microsoft YaHei UI 字体、主次按钮、状态提示和掩码推荐样式。

- `presentation/main_window.py`：窗口外壳、顶栏和原有页面装配。
- `presentation/theme.py`：共享视觉令牌和样式，包括读取页、说明页和掩码卡片。
- `presentation/navigation.py`、`icons.py`：侧栏位置标记、选中图标和折叠状态。
- `presentation/controls.py`：从 Information 原有实现提取共享 `RoundedComboBox`，用于 Mode、Version、ECC、掩码及说明章节。保留 QComboBox 的模型、信号、键盘和禁用行为，透明弹层消除原生矩形底色。
- `presentation/generation_panel.py`：复用公共下拉框，调整卡片留白与输入区域高度，保留完整文字输入及滚动。

![生成界面](validation/pcl_ui_20261207/generate.png)

## 功能范围

保留 Generate QR、Read QR、Information、Mask Analysis 的原有顺序和能力开关。基础 V1/L/Mask0、扩展 V1/V2 与 L/M/Q/H、自动掩码、八候选评分、读取图片/拖入/复制、PNG 保存及覆盖保护、输入校验、错误与安全说明、F1、折叠侧栏和减少动效参数均沿用原有行为。

正式 GUI 原本隐藏手动掩码选择，本次也不新增该入口；CLI 及独立面板原有手动掩码能力保留。没有增加账户、设置页、下载、日志或新的扩展。编码核心、服务、解码器、matplotlib 二维码绘制和导出代码未改动；黑白模块及静区保持原实现。

## 验证

- Python 3.13.9，Windows，PyQt5 5.15.11 / Qt 5.15.2。
- `python -m unittest discover -s tests`：262 项通过，见 [完整回归](validation/pcl_ui_20261207/regression.txt)。新增真实下拉键盘操作检查：Esc 取消不改变结果，Enter 提交一次，参数变化使旧结果不可保存，不触发重新生成。
- 最后调整生成卡片间距和输入区域高度后，`python -m unittest tests.test_soft_ui tests.test_version_entrypoints tests.test_jelly_button`：24 项通过，见 [最终布局回归](validation/pcl_ui_20261207/final_layout.txt)。原动画像素测试从识别黑色按钮改为识别蓝色按钮，仍检查真实收缩、回弹、固定布局及单次提交。
- 原生 `QT_QPA_PLATFORM=windows` 实际渲染并查看四页与说明下拉弹层；实际 DPR 为 1.0、1.5、2.0。100%/150% 窗口为 1240×820；200% 被桌面可用区域限制为 1240×785。最小尺寸检查为 480×400，生成页无水平溢出，说明页返回按钮和章节选择可达。最后间距调整在 100% 和 200% 重新渲染，150% 为调整前记录。
- 使用公开虚构输入 `https://example.org` 生成并保存 PNG，再由 Read QR 读取，各缩放下回读文本完全一致。截图无真实个人数据，见 [环境与回读记录](validation/pcl_ui_20261207/render_environment.json)。

![四个栏目](validation/pcl_ui_20261207/pages.png)

该检查不替代真实手机扫码、学校机房环境及最终课程验收。文件选择器继续使用 Windows 原生对话框；未增加一套自绘文件浏览器。此前课程验收待办仍按现有项目规划保留。
