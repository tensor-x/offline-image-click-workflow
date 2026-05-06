# 素材图索要清单

向用户索要模板素材图时使用这个清单。

## 必要信息

1. 文件名。
2. 用途：`click` 或 `assert`。
3. 是否可以点击素材中心点。
4. 是否存在多个视觉状态。

## 好的素材图

1. 小而唯一的图标，不带多余背景。
2. 按钮文字加完整按钮外观。
3. 只有进入成功后才出现的页面唯一标记。

## 不好的素材图

1. 包含多个无关控件的大块截图。
2. 很多页面都会出现的通用输入框。
3. 从网络复制、不是目标环境真实 UI 的图片。

## 命名约定

1. `search_entry.png`
2. `result_card.png`
3. `page_marker.png`
4. `confirm_button.png`
5. `confirm_button__selected.png`

## 增量索图话术

1. "现在缺的是进入结果页后的唯一小程序入口图，请截这个入口本身，保存为 `templates/<flow>/result_card.png`。"
2. "当前还缺真正进入页面后的标记图，请截只有这个页面才有的标题或按钮，保存为 `templates/<flow>/page_marker.png`。"
3. "按钮有亮态和灰态两种，请分别补两张图，命名为 `submit.png` 和 `submit__disabled.png`。"
