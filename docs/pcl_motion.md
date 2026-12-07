# PCL 风格导航与页面动画

2026-12-08，AI 辅助实现。视觉参考为用户提供的 `pcl2按钮交互演示.mp4`，未复制 PCL 源码，也未将用户原视频加入仓库。

## 运行与效果

正常使用 `启动项目.bat` 或 `python main_gui.py`，动效默认开启。

- 导航悬停、按下、选中及取消选中：背景、文字、图标和位置标记平滑过渡，约 160 ms。
- 页面：约 280 ms，旧内容先淡出，新内容从下方 18 逻辑像素处缓动进入。两个页面的文字不交叠。
- 手动折叠侧栏：72 ↔ 216 逻辑像素，约 220 ms；反向点击从当前宽度接续。过渡中使用图标，展开完成后显示名称，避免挤压文字。
- 自动窄窗口适配立即执行，避免窗口调整和折叠动画相互竞争。

[MP4 演示](validation/pcl_motion_20261208/demo.mp4)

![原生窗口动效预览](validation/pcl_motion_20261208/demo.gif)

GIF 为 16 fps 压缩预览，MP4 为 24 fps 帧序列，不代表应用本身的刷新率。演示输入仅为公开虚构地址 `https://example.org`；录制只捕获脚本自己的 Qt 窗口，不捕获桌面。实际录制时间与尺寸见下方环境记录。

## 行为与实现边界

仍使用 PyQt5。生成、保存、清空等操作按钮沿用已有按压/回弹；本轮重点实现视频展示的导航与页面联动，未新增业务功能或改变栏目位置。

`navigation.py` 保留原生 QToolButton 的信号、键盘和无障碍属性，只自绘圆角表面、文字、图标及焦点；测量和绘制使用同一字体。动画打断后从当前颜色/宽度继续，不排队。

`motion.py` 的 AnimatedTabs 保留 QTabWidget 接口。真实页面和导航状态立即切换，临时图片图层负责显示过渡，不重新构造页面、不重新生成二维码、不改变 matplotlib 的绘制或导出。进入页面后的首次键盘、鼠标或滚轮操作会立即移除图层，让真实控件响应；缩放窗口、关闭窗口也会取消过渡并释放图片。快速导航只保留最新目标。

`python main_gui.py --reduced-motion` 可同时关闭按钮、导航、页面和折叠动画。没有新建设置栏目或增加第三方依赖。

## 验证记录

- 全量 `python -m unittest discover -s tests`：**268 项通过**，见 [回归输出](validation/pcl_motion_20261208/regression.txt)。
- 调整页面淡出/淡入衔接后，`python -m unittest tests.test_motion tests.test_soft_ui`：**10 项通过**，见 [最终动效回归](validation/pcl_motion_20261208/final_motion_tests.txt)。
- 新增六项动效行为测试：快速连续导航保留生成结果；过渡中输入立即生效；键盘切页和帮助锚点不等待动画；折叠中反向展开；减少动效立即停止过渡；缩放/关闭取消未执行帧。
- Windows 原生 Qt 5.15.2，1100×740 逻辑窗口，实际 DPR **1.0 和 2.0** 分别录制并检查连续画面。确认文字没有交叠、导航选中条与焦点可见、返回生成页结果与保存状态保持。记录：[100%](validation/pcl_motion_20261208/native_100.json)、[200%](validation/pcl_motion_20261208/native_200.json)。这不是跨平台或帧率性能验收。

重现独立窗口录制（目标目录必须尚不存在）：

```powershell
.\.venv\Scripts\python.exe scripts/preview_navigation_motion.py --output outputs/motion-check
```

脚本生成 PNG 帧和实际时间记录，PNG 编码在交互序列结束后执行，以减少录制对动画的影响。应用运行不依赖录制脚本或 ffmpeg；文档演示由帧序列离线编码。
