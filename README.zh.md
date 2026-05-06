# Offline Image Click Workflow

<!-- README-I18N:START -->

[English](./README.md) | **简体中文**

<!-- README-I18N:END -->

一个用于固定流程自动化的 Codex skill：基于本地截图、模板图和 OpenCV 匹配，让代理按图定位目标、生成可审查的调试图，并在缺素材时明确索要下一张模板。

它只关注平台无关的找图层：截图、模板匹配、调试标注和点击点决策。具体运行时由你的项目自行接入。

## 适用场景

- 你要自动化一个固定 App、固定设备或固定页面路径
- 你想使用离线图片匹配流程，而不是在线视觉服务
- 用户可以随着开发推进逐步提供模板图
- 每个关键匹配判断都需要留下可审查的调试截图
- 缺素材或素材不匹配时，需要清楚知道下一步该补哪张图

## 核心约定

推荐项目结构：

```text
project/
  templates/
    flow-name/
      search_entry.png
      confirm_button.png
      page_marker.png
  debug/
    20260506_143210/
      01-open_search.png
      02-click_result.png
```

`templates/` 存源模板图。`debug/<timestamp>/` 存一次运行的标注截图。

每张 debug 图片都应是整屏截图叠加标注：

- 匹配成功：红色方框、中心点、中心坐标、模板文件名、匹配分数
- 匹配失败：写明 `未找到 xxx`、最佳分数、阈值
- 低于阈值的候选不画红框
- 不输出 `opened_xxx`、`done_xxx` 这类普通状态截图

## 素材图原则

- 紧贴目标视觉元素裁剪
- 优先使用目标环境的真实截图
- 小图标遇到复杂背景时，从当前整屏截图里重新裁剪
- 页面确认素材优先选择页面唯一且稳定的视觉元素
- 不靠盲目降低阈值弥补素材不准

> [!TIP]
> 降阈值前先看 `best_score` 落在哪里。如果最佳候选不在目标位置，继续降阈值很容易误点。

## 快速开始

把 skill 安装到 Codex skills 目录：

```bash
mkdir -p ~/.codex/skills
cp -R offline-image-click-workflow ~/.codex/skills/
```

安装匹配器模板推荐依赖：

```bash
pip install opencv-python numpy Pillow
```

从 `references/python_matcher_template.py` 起步，接入你项目自己的截图和点击运行时。

典型步骤：

1. 截取整屏
2. 在限定区域匹配模板
3. 保存带标注的 debug 图
4. 使用匹配中心点点击或断言
5. 等待下一张页面标记模板出现

## 文件说明

```text
offline-image-click-workflow/
  SKILL.md
  README.md
  README.zh.md
  references/
    python_matcher_template.py
    template_request_checklist.md
```

- `SKILL.md`：Codex 使用 skill 时加载的核心说明
- `references/python_matcher_template.py`：可复用的 Python 匹配器模板
- `references/template_request_checklist.md`：索要模板图时使用的检查清单

## 示例提示

```text
使用 offline-image-click-workflow，把这个固定流程改成截图找图点击。
素材图放在 templates/demo/。
debug 每次运行一个时间目录。
找不到素材时停下来告诉我下一张该补什么图。
```

## 推荐实践

- 一次只推进到下一个缺素材点
- 失败时保留可审查的标注截图
- 尽量限制搜索区域
- 页面跳转必须用页面标记模板确认
- 关键入口和提交按钮避免低置信度兜底点击
