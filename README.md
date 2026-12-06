<div align="center">
  <h1>OdinSam TextFileSave</h1>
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
    ComfyUI <b>text file save</b>: write a string to <code>txt</code> or <code>csv</code>.
    Connect an image or an official video only to reuse that file's name.
    The picture and the frames are not read.
  </p>
  <p>
    <b>Node:</b> <code>TextFileSave</code> /
    文本保存 (OdinSam)<br>
    <b>Category:</b> <code>OdinSam/TextFileSave</code>
  </p>
</div>

## Features

| Feature | Notes |
|---------|--------|
| Text | Multiline string, saved as UTF-8 |
| Directory | **选择输出目录** opens the Windows folder dialog. You can also paste a path. Missing folders are created |
| Open folder | **打开输出目录** opens the saved folder in Explorer |
| Format | `txt` or `csv` (csv writes one stripped line per row) |
| Filename | Used when no media is connected. Tokens: `%date%`, `%time%`, `%date:yyyyMMdd%`, `%001%` |
| Image or video | Optional `IMAGE,VIDEO` input. When linked, the filename box locks and the save uses the source file stem |
| Name clash | An existing file becomes `name_001`, then `name_002` |
| Output | Full saved path (`STRING`) |
| OdinSamKit | Optional Chinese labels |

`%time%` uses hyphens (`14-30-05`), so the result is a legal Windows file name.

## Where the filename comes from

The media input is only a name source.

| Connected value | Name used |
|-----------------|-----------|
| Image tensor with `.filename` | That name. ImagesLoad writes it |
| `LoadImage` or OdinSam ImageLoad | The loader's file widget, followed through the link |
| ImagesLoad with exactly one path | That path, if the tensor has no filename |
| Official `LoadVideo` / `VideoFromFile` | The video file path. The video is not decoded |
| Generated video with no file | Falls back to the filename box |

Video Helper Suite's video type is not accepted. Only ComfyUI's `IMAGE` and `VIDEO` types connect to this socket.

## OdinSamKit

**Saving does not require KIT.** Without it, `web/text_file_save.js` still adds the two buttons, locks the filename box, and sets Chinese labels.

| Item | Requirement |
|------|-------------|
| **Minimum KIT version** | **OdinSamKit ≥ 0.2.60** |
| Check | Browser console: `window.OdinSamKit.version` |
| Relationship | **Weak / optional enhancement** |

Embedded config is `labels` only, plus `size.height: free` so the multiline box can stay tall.

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/odinGitGmail/ComfyUI-Odinsam-TextFileSave.git TextFileSave
# optional UI kit
git clone <OdinSamKit-repo> OdinSamKit
```

Restart ComfyUI. Node: **文本保存 (OdinSam)** under `OdinSam/TextFileSave`.

The folder dialog and **打开输出目录** are Windows-only. On other systems, paste the output directory.

## Minimal wiring

```text
[text] → 文本内容
选择输出目录 → E:\out
[Load Image or Load Video] → 图像 / 视频
文件路径 → [preview or next node]
```

With `photo.png` connected, the file is `E:\out\photo.txt`.
With nothing connected and filename `%001%`, the file is `E:\out\001.txt`, then `002.txt`.

## License

MIT
