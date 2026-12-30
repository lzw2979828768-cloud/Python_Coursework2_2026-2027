# QR Generator

一款在本地生成、设计和识别二维码的桌面应用，也支持从命令行生成矩阵和导出编码步骤。

## 启动

在 Windows 上使用 Python 3.13。首次安装时，在项目根目录打开 PowerShell，执行以下命令。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-gui.txt
.\.venv\Scripts\python.exe main_gui.py
```

以后双击 [start_project.bat](start_project.bat) 即可启动。把 PNG 或 JPG 文件拖到该脚本上，可直接进入识别页。只使用命令行生成矩阵时，安装 `requirements.txt` 即可。

## 从生成到验证

1. 在 **Generate QR** 输入短文本，例如 `https://example.org`。将版本设为 Auto，让软件选择可容纳该网址的版本。
2. 在 **Appearance** 选择高对比度、低眩光或打印预设，也可以自定义背景和边框。修改原文后请重新生成，再导出 PNG。
3. 用 **Read QR** 打开导出的图片，核对识别内容。用于印刷时，还应在实际尺寸和光照下用手机试扫。

按 `Ctrl+K` 快速切换页面，按 `F1` 打开帮助。**Step Guide** 展示编码过程，**Mask Analysis** 比较八种掩码，**Statistics** 汇总本地生成记录。启动时添加 `--reduced-motion` 可以关闭动效。

## 支持范围

当前生成器使用 ISO-8859-1 字节模式，支持英文、数字及部分西欧字符。中文和 emoji 暂时无法生成。空格和换行也占容量。

| 版本 | 矩阵大小 | L | M | Q | H |
|---|---|---:|---:|---:|---:|
| V1 | 21 × 21 | 17 | 14 | 11 | 7 |
| V2 | 25 × 25 | 32 | 26 | 20 | 14 |

表中数值为最大输入字节数。纠错等级从 L 到 H 逐步提高，可容纳的内容随之减少。自动纠错优先选择能容纳内容的最低等级。需要更高纠错能力时，请手动指定等级。

## 命令行

```powershell
.\.venv\Scripts\python.exe main_cli.py --text "https://example.org" --version auto --ecc M --mask auto
.\.venv\Scripts\python.exe main_cli.py --text "hello" --show-steps --steps-out hello.txt
.\.venv\Scripts\python.exe main_cli.py --help
```

省略输入参数会显示交互菜单。多行输入用单独一行 `:end` 结束。使用 `--stdin` 可读取完整的 UTF-8 输入流，包括末尾换行，生成时仍需符合上面的字符限制。步骤文件默认禁止覆盖。

## 隐私

**桌面版会将提交的原文以明文写入 `data/usage/generations.csv`，包括失败的生成尝试。** 请勿输入密码或密钥。命令行默认不写使用记录，但步骤报告含原文。分享报告或二维码前，请检查其中的内容。识别陌生二维码后，请先核对网址再访问。

[开发指南](docs/development.md) · [测试数据来源](tests/fixtures/README.md)
