"""把文本保存到文件。可选接入图像或视频，只用它们的源文件名，不读取画面。"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime

from .kit_bridge import embed_kit_config

try:
    from . import native_picker
except Exception:
    native_picker = None

PLACEHOLDER = "请选择输出目录"
_LOG = "[TextFileSave]"

# 只沿着这些连线往上游找加载节点，避免误拿到别的输入上的文件名。
_MEDIA_LINK_KEYS = ("source", "image", "images", "video", "file")
_IMAGE_LOADERS = {"LoadImage": "image", "ImageLoad": "image"}
_VIDEO_LOADERS = {"LoadVideo": "file"}

_KIT_CONFIG = {
    "version": 1,
    "labels": {
        "text": "文本内容",
        "output_path": "输出路径",
        "file_name": "文件名",
        "file_extension": "保存格式",
        "source": "图像 / 视频",
        "文件路径": "文件路径",
    },
    "sections": [],
    "visibility": [],
    # 多行文本需要用户自己拉高，KIT 不把高度收回去。
    "size": {"height": "free"},
}


def sanitize_filename(name):
    """去掉扩展名里不该出现的字符，并清掉 Windows 不允许的结尾点与空格。"""
    cleaned = re.sub(r'[\\/:*?"<>|]', "_", str(name or ""))
    cleaned = cleaned.strip().rstrip(". ")
    return cleaned


def resolve_wildcards(template, counter_value=None):
    """解析成对的 %...%。序号占位在调用方单独处理，这里只替换日期和时间。"""
    if not template:
        return template

    now = datetime.now()
    wildcard_pattern = re.compile(r"%([^%]+)%")
    matches = list(wildcard_pattern.finditer(template))
    result = template
    offset = 0

    for match in matches:
        content = match.group(1)
        start = match.start() + offset
        end = match.end() + offset

        if content == "date":
            replacement = now.strftime("%Y-%m-%d")
        elif content == "time":
            replacement = now.strftime("%H-%M-%S")
        elif content.startswith("date:"):
            replacement = _format_date_time(content[5:], now)
        elif content.startswith("time:"):
            replacement = _format_time_only(content[5:], now)
        elif content.isdigit():
            digits = len(content)
            replacement = (
                str(counter_value).zfill(digits) if counter_value is not None else match.group(0)
            )
        else:
            replacement = match.group(0)

        result = result[:start] + replacement + result[end:]
        offset += len(replacement) - len(match.group(0))

    return result


def _format_date_time(fmt, now):
    fmt = fmt.replace("yyyy", now.strftime("%Y"))
    fmt = fmt.replace("yy", now.strftime("%y"))
    fmt = fmt.replace("MM", now.strftime("%m"))
    fmt = fmt.replace("dd", now.strftime("%d"))
    fmt = fmt.replace("hh", now.strftime("%H"))
    fmt = fmt.replace("mm", now.strftime("%M"))
    fmt = fmt.replace("ss", now.strftime("%S"))
    return fmt


def _format_time_only(fmt, now):
    fmt = fmt.replace("hh", now.strftime("%H"))
    fmt = fmt.replace("mm", now.strftime("%M"))
    fmt = fmt.replace("ss", now.strftime("%S"))
    return fmt


def find_highest_existing_number(directory, base_name, ext, digits=3):
    """目录里已有的最大序号。有前缀时匹配 前缀_001，没有前缀时匹配纯数字文件名。"""
    if not os.path.isdir(directory):
        return 0
    max_num = 0
    suffix = f".{ext}"
    for filename in os.listdir(directory):
        if not filename.endswith(suffix):
            continue
        name_part = filename[: -len(suffix)]
        if base_name:
            matched = re.match(
                r"^" + re.escape(base_name) + r"_(\d{" + str(digits) + r"})$",
                name_part,
            )
            if matched:
                max_num = max(max_num, int(matched.group(1)))
                continue
        matched = re.match(r"^(\d{" + str(digits) + r"})$", name_part)
        if matched:
            max_num = max(max_num, int(matched.group(1)))
    return max_num


def path_is_unset(path):
    text = str(path or "").strip().strip('"').strip("'")
    return (not text) or text == PLACEHOLDER


def media_filename(source):
    """从图像 tensor 或官方视频对象上取文件名。拿不到就返回 None，绝不解码视频。"""
    if source is None:
        return None
    if isinstance(source, (list, tuple)):
        for item in source:
            found = media_filename(item)
            if found:
                return found
        return None
    if isinstance(source, str):
        text = source.strip()
        return os.path.basename(text) if text else None

    attached = getattr(source, "filename", None)
    if isinstance(attached, str) and attached.strip():
        return os.path.basename(attached.strip())

    try:
        if hasattr(source, "dim") and callable(source.dim) and source.dim() == 4 and int(source.shape[0]) >= 1:
            attached = getattr(source[0], "filename", None)
            if isinstance(attached, str) and attached.strip():
                return os.path.basename(attached.strip())
    except Exception:
        pass

    # VideoFromFile 把路径存在这个私有属性上。不要调用 get_stream_source：
    # 基类的默认实现会把整段视频重新编码到内存。
    video_file = getattr(source, "_VideoFromFile__file", None)
    if isinstance(video_file, str) and video_file.strip():
        return os.path.basename(video_file.strip())
    return None


def _string_input(inputs, key):
    value = inputs.get(key)
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def trace_source_filename(prompt, unique_id):
    """沿 source 这根线找到 LoadImage / ImageLoad / LoadVideo 的文件名控件。"""
    if not isinstance(prompt, dict):
        return None
    current = prompt.get(str(unique_id)) or {}
    link = (current.get("inputs") or {}).get("source")
    if not isinstance(link, list) or len(link) < 2:
        return None
    return _find_loader_name(prompt, str(link[0]), set())


def _find_loader_name(prompt, node_id, visited):
    if node_id in visited:
        return None
    visited.add(node_id)
    node = prompt.get(node_id) or {}
    class_type = str(node.get("class_type") or "")
    inputs = node.get("inputs") or {}

    image_key = _IMAGE_LOADERS.get(class_type)
    if image_key:
        return _string_input(inputs, image_key)
    video_key = _VIDEO_LOADERS.get(class_type)
    if video_key:
        return _string_input(inputs, video_key)
    if class_type == "ImagesLoad":
        lines = [line.strip() for line in str(inputs.get("image_paths") or "").splitlines() if line.strip()]
        if len(lines) == 1:
            return lines[0]
        return None

    for key in _MEDIA_LINK_KEYS:
        value = inputs.get(key)
        if isinstance(value, list) and len(value) >= 2:
            found = _find_loader_name(prompt, str(value[0]), visited)
            if found:
                return found
    return None


def stem_from_filename(name):
    """取主文件名。子目录前缀先去掉，只留文件自己的名字。"""
    base_name = os.path.basename(str(name).replace("\\", "/"))
    base = sanitize_filename(os.path.splitext(base_name)[0])
    return base or None


def resolve_named_file(directory, base_name, extension):
    """用给定主文件名。同名已存在时追加 _001、_002。"""
    filepath = os.path.join(directory, f"{base_name}.{extension}")
    if not os.path.exists(filepath):
        return filepath
    index = 1
    while True:
        filepath = os.path.join(directory, f"{base_name}_{str(index).zfill(3)}.{extension}")
        if not os.path.exists(filepath):
            return filepath
        index += 1


def resolve_wildcard_name(directory, file_name, extension):
    """没有媒体文件名时，按文件名框里的通配符生成主文件名。"""
    counter_match = re.search(r"%(\d+)%", file_name or "")
    if counter_match:
        digits = len(counter_match.group(1))
        start_num = int(counter_match.group(1))
        before = file_name[: counter_match.start()]
        after = file_name[counter_match.end() :]
        prefix = sanitize_filename(resolve_wildcards(before))
        suffix = sanitize_filename(resolve_wildcards(after))
        next_counter = max(start_num, find_highest_existing_number(directory, prefix, extension, digits) + 1)
        counter_str = str(next_counter).zfill(digits)
        if prefix and suffix:
            return f"{prefix}_{counter_str}{suffix}"
        if prefix:
            return f"{prefix}_{counter_str}"
        if suffix:
            return f"{counter_str}{suffix}"
        return counter_str

    resolved = sanitize_filename(resolve_wildcards(file_name))
    if resolved:
        return resolved
    next_counter = max(find_highest_existing_number(directory, "", extension, 3) + 1, 1)
    return str(next_counter).zfill(3)


_ROUTES_READY = False


def _register_routes():
    global _ROUTES_READY
    if _ROUTES_READY:
        return
    try:
        from aiohttp import web
        from server import PromptServer

        routes = PromptServer.instance.routes
    except Exception:
        return

    @routes.post("/odinsam_text_file_save/pick_dir")
    async def pick_dir(request):
        """打开 Windows 原生选择文件夹窗口，返回绝对路径。"""
        if native_picker is None or not native_picker.available():
            return web.json_response({"ok": False, "error": "not_supported"})
        try:
            body = await request.json()
        except Exception:
            body = {}
        title = str(body.get("title") or "选择输出目录")
        initial = str(body.get("initial") or "")
        try:
            path = await native_picker.pick_folder_async(title, initial)
        except Exception as exc:
            return web.json_response({"ok": False, "error": str(exc)})
        if not path:
            return web.json_response({"ok": False, "error": "cancelled"})
        return web.json_response({"ok": True, "path": path})

    @routes.post("/odinsam_text_file_save/open_folder")
    async def open_folder(request):
        """用资源管理器打开输出目录。os.startfile 是标准库，不启子进程。"""
        try:
            body = await request.json()
        except Exception:
            body = {}
        folder = str(body.get("path") or "").strip()
        if not folder:
            return web.json_response({"ok": False, "error": "路径为空"})
        if not os.path.isdir(folder):
            return web.json_response({"ok": False, "error": "目录不存在"})
        try:
            if hasattr(os, "startfile"):
                os.startfile(folder)
                return web.json_response({"ok": True})
            return web.json_response({"ok": False, "error": "not_supported"})
        except Exception as exc:
            print(f"{_LOG} 打开文件夹失败: {exc}")
            return web.json_response({"ok": False, "error": str(exc)})

    _ROUTES_READY = True


_register_routes()


class TextFileSave:
    """保存一段文本。接上图像或视频时，用源文件的主文件名，不看画面内容。"""

    CATEGORY = "OdinSam/TextFileSave"
    SEARCH_ALIASES = ["odinsam", "text save", "save text", "文本保存", "保存文本"]
    FUNCTION = "save_text"
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("文件路径",)
    OUTPUT_NODE = True
    DESCRIPTION = embed_kit_config(
        "把文本保存成 txt 或 csv。"
        "输出目录可以点「选择输出目录」，也可以直接粘贴路径。"
        "文件名支持通配符：%date%、%time%、%date:yyyyMMdd%、%001%。"
        "可选接图像或官方视频，只为了取源文件名：接上后文件名框锁定，保存名用源文件主名，同名则追加 _001。"
        "图像优先读 tensor 上的 filename（多图加载会写上），否则沿连线找到 LoadImage / 图像加载。"
        "视频只读 LoadVideo 的文件路径，不解码、不抽帧。内存里生成的视频没有源文件名时，仍用文件名框。"
        "可选安装 OdinSamKit（最低>=0.2.60）获得中文标签。",
        _KIT_CONFIG,
    )

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"multiline": True, "default": ""}),
                "output_path": ("STRING", {"default": PLACEHOLDER}),
                "file_name": ("STRING", {"default": "%001%"}),
                "file_extension": (["txt", "csv"], {"default": "txt"}),
            },
            "optional": {
                # 逗号类型：图像和官方 VIDEO 都能接进来。
                "source": ("IMAGE,VIDEO",),
            },
            "hidden": {
                "prompt": "PROMPT",
                "unique_id": "UNIQUE_ID",
            },
        }

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return time.time()

    def save_text(
        self,
        text,
        output_path,
        file_name,
        file_extension,
        source=None,
        prompt=None,
        unique_id=None,
    ):
        if path_is_unset(output_path):
            print(f"{_LOG} 输出路径为空，请先选择或输入输出目录")
            return ("",)

        resolved_path = resolve_wildcards(str(output_path).strip().strip('"').strip("'"))
        if any(char in resolved_path for char in '*?"<>|'):
            print(f"{_LOG} 输出路径包含非法字符：{resolved_path}")
            return ("",)

        extension = file_extension if file_extension in ("txt", "csv") else "txt"
        try:
            os.makedirs(resolved_path, exist_ok=True)
        except Exception as exc:
            print(f"{_LOG} 无法创建目录 {resolved_path}：{exc}")
            return ("",)

        original_name = media_filename(source) or trace_source_filename(prompt, unique_id)
        stem = stem_from_filename(original_name) if original_name else None
        if stem:
            filepath = resolve_named_file(resolved_path, stem, extension)
        else:
            if source is not None and not original_name:
                print(f"{_LOG} 接了图像或视频，但没有源文件名，改用文件名框")
            resolved_name = resolve_wildcard_name(resolved_path, file_name, extension)
            if not resolved_name:
                print(f"{_LOG} 文件名为空")
                return ("",)
            filepath = os.path.join(resolved_path, f"{resolved_name}.{extension}")
            if not re.search(r"%(\d+)%", file_name or "") and os.path.exists(filepath):
                filepath = resolve_named_file(resolved_path, resolved_name, extension)

        return (self._write_file(text, filepath, extension),)

    def _write_file(self, text, filepath, extension):
        try:
            content = "" if text is None else str(text)
            with open(filepath, "w", encoding="utf-8", newline="" if extension == "csv" else None) as handle:
                if extension == "csv":
                    for line in content.split("\n"):
                        handle.write(f"{line.strip()}\n")
                else:
                    handle.write(content)
            print(f"{_LOG} 文件已保存：{filepath}")
            return filepath
        except Exception as exc:
            print(f"{_LOG} 保存失败：{exc}")
            return ""


NODE_CLASS_MAPPINGS = {"TextFileSave": TextFileSave}
NODE_DISPLAY_NAME_MAPPINGS = {"TextFileSave": "文本保存 (OdinSam)"}
