<div align="center">
  <h1>OdinSam TextFileSave（文本保存）</h1>
  <p>
    <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-yellow.svg"></a>
    <a href="pyproject.toml"><img alt="Version" src="https://img.shields.io/badge/version-0.1.0-blue.svg"></a>
    <a href="https://github.com/comfyanonymous/ComfyUI"><img alt="ComfyUI" src="https://img.shields.io/badge/ComfyUI-Custom%20Node-00b894.svg"></a>
    <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/Python-%3E%3D3.9-3776AB.svg"></a>
  </p>
  <p>
    <a href="README.md">English</a> ·
    <a href="README.zh-CN.md">中文</a>
  </p>
  <p>
    ComfyUI <b>文本保存节点</b>：把一段文字写成 <code>txt</code> 或 <code>csv</code>。
    可以接图像或官方视频，只为了沿用那个文件的名字，不读取画面，也不解码视频。
  </p>
  <p>
    <b>节点：</b> <code>TextFileSave</code> /
    文本保存 (OdinSam)<br>
    <b>分类：</b> <code>OdinSam/TextFileSave</code>
  </p>
</div>

## 功能

| 能力 | 说明 |
|------|------|
| 文本 | 多行字符串，按 UTF-8 写入 |
| 目录 | **选择输出目录** 打开 Windows 文件夹窗口，也可以直接粘贴路径。目录不存在时会创建 |
| 打开目录 | **打开输出目录** 用资源管理器打开当前输出目录 |
| 格式 | `txt` 或 `csv`（csv 每行一条，去掉首尾空白） |
| 文件名 | 没接图像/视频时使用。通配符：`%date%`、`%time%`、`%date:yyyyMMdd%`、`%001%` |
| 图像或视频 | 可选输入，类型 `IMAGE,VIDEO`。接上后文件名框锁定，保存名用源文件主名 |
| 重名 | 已有同名文件时写成 `名字_001`、`名字_002` |
| 输出 | 保存后的完整路径（`STRING`） |
| OdinSamKit | 可选，用于中文标签 |

`%time%` 用横线（`14-30-05`），避免 Windows 文件名里不能出现的冒号。

## 文件名从哪来

这个口只提供名字。

| 接进来的内容 | 采用的名字 |
|--------------|------------|
| 带 `.filename` 的图像 | 该文件名。多图加载会写上它 |
| `LoadImage` 或 OdinSam 图像加载 | 顺着连线读取加载节点上的文件控件 |
| 只载入一张图的多图加载 | tensor 上没有文件名时，用那一条路径 |
| 官方 `LoadVideo` / `VideoFromFile` | 视频文件路径。不解码、不抽帧 |
| 没有源文件的生成视频 | 退回文件名框 |

不接受 Video Helper Suite 的视频类型。这个口只接 ComfyUI 的 `IMAGE` 和 `VIDEO`。

## 与 OdinSamKit

**保存逻辑不依赖 KIT。** 未安装时，`web/text_file_save.js` 仍会加上两个按钮、锁定文件名框，并写上中文标签。

| 项 | 要求 |
|----|------|
| **最低 KIT 版本** | **OdinSamKit ≥ 0.2.60** |
| 探测 | 浏览器控制台：`window.OdinSamKit.version` |
| 关系 | **弱依赖 / 可选增强** |

嵌入配置只有 `labels`，另外 `size.height` 为 `free`，多行文本框的高度交给用户。

## 安装

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/odinGitGmail/ComfyUI-Odinsam-TextFileSave.git TextFileSave
# 可选 UI 增强
git clone <OdinSamKit 地址> OdinSamKit
```

重启 ComfyUI。节点菜单：**文本保存 (OdinSam)**（分类 `OdinSam/TextFileSave`）。

选择文件夹和「打开输出目录」只在 Windows 上可用。其它系统请把目录粘贴到输出路径。

## 最小连线

```text
[文本] → 文本内容
选择输出目录 → E:\out
[加载图像 或 加载视频] → 图像 / 视频
文件路径 → [预览或下游节点]
```

接了 `photo.png` 时，文件是 `E:\out\photo.txt`。
没接媒体、文件名为 `%001%` 时，文件是 `E:\out\001.txt`，下一次是 `002.txt`。

## 许可证

MIT
