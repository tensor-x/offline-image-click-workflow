# Offline Image Click Workflow

<!-- README-I18N:START -->

**English** | [简体中文](./README.zh.md)

<!-- README-I18N:END -->

A Codex skill for fixed-path automation workflows based on local screenshots, template images, and OpenCV matching.

It focuses on the platform-neutral image matching layer: screenshots, template matching, debug annotations, and click point decisions. Your project provides the actual runtime integration.

## When To Use

- You are automating a fixed workflow on a known app, device, or screen path
- You want an offline image matching workflow instead of online vision services
- The user can provide template images incrementally as development reaches each missing step
- You need reviewable debug screenshots for every important matching decision
- You want clear failure output when a required template is missing or mismatched

## Core Convention

Recommended project layout:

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

`templates/` stores source template images. `debug/<timestamp>/` stores one run of annotated screenshots.

Each debug image should be a full screenshot with annotations:

- Match: red bounding box, center point, center coordinates, template filename, and score
- No match: `未找到 xxx`, best score, and threshold
- No red box for below-threshold candidates
- No generic status screenshots such as `opened_xxx` or `done_xxx`

## Template Image Guidelines

- Crop tightly around the visual target
- Prefer real screenshots from the target environment
- For small icons on complex backgrounds, crop the icon from the current full screenshot
- Use page-unique and stable visual elements for page assertions
- Do not lower thresholds blindly to compensate for poor templates

> [!TIP]
> Before lowering a threshold, inspect where `best_score` lands. If the best candidate is not on the target, lowering the threshold will likely cause a wrong click.

## Quick Start

Install the skill into your Codex skills directory:

```bash
mkdir -p ~/.codex/skills
cp -R offline-image-click-workflow ~/.codex/skills/
```

Install the recommended Python dependencies for the bundled matcher template:

```bash
pip install opencv-python numpy Pillow
```

Use `references/python_matcher_template.py` as a starting point and connect it to your own screenshot and click runtime.

A typical step looks like this:

1. Capture a full screenshot
2. Match a template inside a constrained region
3. Save an annotated debug image
4. Click or assert using the matched center point
5. Wait for the next page marker template

## Files

```text
offline-image-click-workflow/
  SKILL.md
  README.md
  README.zh.md
  references/
    python_matcher_template.py
    template_request_checklist.md
```

- `SKILL.md`: core instructions loaded by Codex when the skill is used
- `references/python_matcher_template.py`: reusable Python matcher template
- `references/template_request_checklist.md`: checklist for requesting template images

## Example Prompt

```text
Use offline-image-click-workflow to convert this fixed workflow into screenshot-based image matching.
Put templates under templates/demo/.
Create one timestamped debug directory per run.
When a template is missing, stop and tell me exactly what image to provide next.
```

## Recommended Practices

- Advance only to the next missing template
- Keep every failure reviewable with an annotated screenshot
- Constrain search regions whenever possible
- Confirm page transitions with page marker templates
- Avoid low-confidence fallback clicks for important entries or submit buttons
