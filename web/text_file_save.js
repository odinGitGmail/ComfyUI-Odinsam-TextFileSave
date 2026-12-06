/**
 * 文本保存：选择输出目录、打开输出目录。
 * 接上图像或视频后锁定文件名框，保存名改由后端取源文件名。
 */
import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const NODE_TYPE = "TextFileSave";
const PLACEHOLDER = "请选择输出目录";
const SOURCE_INPUT = "source";
const SOURCE_LABEL = "图像 / 视频";

const WIDGET_LABELS = {
    text: "文本内容",
    output_path: "输出路径",
    file_name: "文件名",
    file_extension: "保存格式",
};

function findWidget(node, name) {
    return (node.widgets || []).find((widget) => widget?.name === name) || null;
}

function toast(severity, summary, detail) {
    try {
        app?.extensionManager?.toast?.add({ severity, summary, detail, life: 4000 });
    } catch (_) {
        /* 没有 toast 时只靠按钮行为本身 */
    }
}

function currentPath(node) {
    const widget = findWidget(node, "output_path");
    const value = String(widget?.value || "").trim();
    if (!value || value === PLACEHOLDER) return "";
    return value;
}

function dirOf(path) {
    const text = String(path || "").replace(/[\\/]+$/, "");
    const index = Math.max(text.lastIndexOf("\\"), text.lastIndexOf("/"));
    return index > 0 ? text.slice(0, index) : "";
}

function applyLabels(node) {
    const source = (node.inputs || []).find((input) => input?.name === SOURCE_INPUT);
    if (source && (!source.label || source.label === SOURCE_INPUT)) source.label = SOURCE_LABEL;
    for (const [name, label] of Object.entries(WIDGET_LABELS)) {
        const widget = findWidget(node, name);
        if (widget && (!widget.label || widget.label === name)) widget.label = label;
    }
}

function mediaLinked(node) {
    return (node.inputs || []).some(
        (input) => input?.name === SOURCE_INPUT && input.link != null
    );
}

function setFileNameLocked(node, locked) {
    const widget = findWidget(node, "file_name");
    if (!widget) return;
    widget.disabled = locked;
    const element = widget.inputEl || widget.element;
    if (element) {
        element.disabled = locked;
        element.style.opacity = locked ? "0.45" : "";
    }
}

app.registerExtension({
    name: "OdinSam.TextFileSave",

    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== NODE_TYPE) return;

        const onCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const created = onCreated?.apply(this, arguments);
            const node = this;
            if (node.widgets?.some((widget) => widget?.name === "选择输出目录")) {
                return created;
            }

            const applyPicked = (path) => {
                const widget = findWidget(node, "output_path");
                if (!widget) return;
                widget.value = path;
                if (widget.inputEl) widget.inputEl.value = path;
                if (widget.element && "value" in widget.element) widget.element.value = path;
                widget.callback?.(path);
                node.setDirtyCanvas?.(true, true);
            };

            const pickButton = node.addWidget("button", "选择输出目录", "", async () => {
                try {
                    const response = await api.fetchApi("/odinsam_text_file_save/pick_dir", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            title: "选择输出目录",
                            initial: dirOf(currentPath(node)),
                        }),
                    });
                    const data = await response.json().catch(() => ({}));
                    if (response.ok && data?.ok && data.path) {
                        applyPicked(data.path);
                        return;
                    }
                    if (data?.error === "cancelled") return;
                    if (data?.error === "not_supported") {
                        toast("warn", "无法打开文件夹窗口", "请直接把目录粘贴到输出路径");
                        return;
                    }
                    toast("warn", "选择目录失败", data?.error || "未知错误");
                } catch (error) {
                    toast("error", "选择目录失败", String(error));
                }
            });
            pickButton.serialize = false;

            const openButton = node.addWidget("button", "打开输出目录", "", async () => {
                const path = currentPath(node);
                if (!path) {
                    toast("warn", "输出路径为空", "请先选择或输入输出目录");
                    return;
                }
                try {
                    const response = await api.fetchApi("/odinsam_text_file_save/open_folder", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ path }),
                    });
                    const data = await response.json().catch(() => ({}));
                    if (data?.ok) {
                        toast("success", "已打开输出目录", path);
                        return;
                    }
                    toast("warn", "打开失败", data?.error || "目录不存在或不可访问");
                } catch (error) {
                    toast("error", "打开失败", String(error));
                }
            });
            openButton.serialize = false;

            const widgets = node.widgets;
            const remove = (widget) => {
                const index = widgets.indexOf(widget);
                if (index !== -1) widgets.splice(index, 1);
            };
            remove(pickButton);
            remove(openButton);
            const indexOf = (name) => widgets.findIndex((widget) => widget?.name === name);
            const textIndex = indexOf("text");
            if (textIndex !== -1) widgets.splice(textIndex + 1, 0, pickButton);
            const extensionIndex = indexOf("file_extension");
            if (extensionIndex !== -1) widgets.splice(extensionIndex + 1, 0, openButton);

            const syncLock = () => {
                applyLabels(node);
                setFileNameLocked(node, mediaLinked(node));
                node.setDirtyCanvas?.(true, true);
            };
            node.__tfsSyncFileName = syncLock;
            syncLock();

            const onConnectionsChange = node.onConnectionsChange;
            node.onConnectionsChange = function (type, slot, connected, link, ioSlot) {
                const result = onConnectionsChange?.apply(this, arguments);
                if (type === 1 && node.inputs?.[slot]?.name === SOURCE_INPUT) syncLock();
                return result;
            };
            return created;
        };

        const onConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function () {
            const result = onConfigure?.apply(this, arguments);
            this.__tfsSyncFileName?.();
            return result;
        };
    },
});
