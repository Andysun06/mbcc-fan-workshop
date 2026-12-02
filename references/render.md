# 调用四个工坊

运行环境需要 Python 3.10 或更新版本。首次在可安装依赖的环境中执行 `python -m pip install "playwright>=1.48" "Pillow>=9.1"` 与 `python -m playwright install chromium`。执行入口为 `python <技能目录>/scripts/render.py 制作.json --portrait 立绘.png --output 成品.png`。立绘支持 PNG、JPEG、WebP。可选 `--project 工程.json` 保留可导入工坊的工程，可选 `--platform-root 路径` 使用该仓库已构建的 `apps/<工坊>/deploy` 离线渲染。输入 JSON 用 UTF-8。输出路径应是当前任务有写权限的新文件。

通用字段为 `workshop`、必填的 `name`、可选的 `nameEn`、`code`、六位十六进制色 `accent`、`scale`（1、1.5、2，默认 1）。可选 `art` 用 `x`、`y`、`scale` 调整立绘，坐标按海报像素，正值方向向右、向下。适用位置以导出图为准。

| 工坊 | 额外字段 |
| --- | --- |
| `preview` | `cv`、`profession`、`faction`、`trait`、`mania`、`dossier`、`danger`（狂、危、普）、`shackleTitle`、`shackleDesc`。 `skills` 包含 `name`、`tag`、`desc`。 `attackRange` 用等宽字符串数组描述普攻格，`.` 为未覆盖，`#` 为覆盖，`@` 为站位，例如 `["....",".@##","...."]` |
| `profile` | `height`，`entries` 包含 `title`、`body`。可以加长 `pageHeight` |
| `reconstruction` | `titleCn`、`titleEn` 可选，提供自定义标题时启用可编辑底板。 `stages` 按阶段排列，每阶段包含 `skills`，技能有 `name`、`desc`、可选 `cost`。最多四个阶段 |
| `archive` | `gender`、`birthplace`、`birthday`、`height`、`camp`、`ability`、`event`，`entries` 包含 `title`、`body`、可选 `redacted`。可以单设条目颜色 `entryAccent`，或加长 `pageHeight` |

例如，制作一张角色档案前瞻图。

```json
{
  "workshop": "archive",
  "name": "回声",
  "nameEn": "ECHO",
  "code": "OC-017",
  "accent": "#5b9ac6",
  "ability": "回收旧城区残留的声音",
  "entries": [
    {"title": "调查记录", "body": "她只在雨夜出门，在街角收集消失的声音。"},
    {"title": "交接记录", "redacted": true}
  ]
}
```

`redacted` 仅绘制遮挡效果。脚本会清空该条目正文后再写入工程。整张图都应按预期受众检查。

若宿主提供浏览器上传和下载能力，可用 [前瞻](https://mbcc-preview.pages.dev/)、[档案](https://mbcc-character-profile.pages.dev/)、[重构](https://mbcc-reconstruction.pages.dev/) 或 [档案前瞻](https://mbcc-archive.pages.dev/) 的原生控件，填写基本信息并上传立绘，再点击「导出 PNG」。请清理该模板中的示例内容，核对预览和实际下载的文件。若要避免使用已有浏览器存档，使用新的浏览器会话。
