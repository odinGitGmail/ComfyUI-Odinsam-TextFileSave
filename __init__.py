"""TextFileSave — 把文本保存成文件，文件名可取自图像或视频。"""

from .nodes import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

# 选择目录、打开目录、接上媒体后锁定文件名：web/text_file_save.js
# 中文标签写在 DESCRIPTION 的 OdinSamKit 配置里
WEB_DIRECTORY = "./web"

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
