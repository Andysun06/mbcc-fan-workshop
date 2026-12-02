# 无期迷途玩家助手

面向《无期迷途》玩家的 [Agent Skill](https://agentskills.io/specification)。可查询游戏资料、根据账号配置给建议，也能用文字和立绘生成二创 PNG。

## 安装

下载本仓库，把仓库根目录放进宿主的技能目录，目录名改为 `mbcc-fan-workshop`。入口是 [SKILL.md](SKILL.md)，`scripts/` 和 `references/` 请一并保留。宿主支持指定 GitHub 仓库安装时，可直接选择本仓库根目录。更新时拉取或替换整个目录。

查排期和机制需要联网，读截图需要图像输入，填写计算站配置需要可交互的浏览器。PNG 渲染需要 Python 3.10+、Pillow 与 Playwright Chromium，或宿主提供可上传和下载的浏览器。依赖和调用参数见[工坊用法](references/render.md)。

## 能做什么

- **查公告、活动与 UP 池**，按区服核对公告和生效时间，区分正在开放、已官宣待开与社区预测。详见[实时查询](references/live.md)。
- **抽卡与跨池规划**，用当前池规则、有效保底、预算和后续目标比较本体与不同枷锁。逐抽概率可核实时计算达成率。详见[抽数与跨池预算](references/pulls.md)。
- **配队、养成与技能推荐**，结合玩家截图、进度和资源，比较可上场阵容、练度投入与停手档。详见[战斗分析](references/combat.md)和[养成规划](references/progression.md)。
- **攻略核验与估号**，核对攻略的适用版本和养成条件。需要估值时使用指定工具。详见[攻略核验](references/guides.md)和[站点与署名](references/sources.md)。
- **二创制图**，使用四个工坊制作角色前瞻、禁闭者档案、角色重构和档案前瞻，输出 PNG 与可编辑工程。详见[工坊用法](references/render.md)。

涉及游戏现状、机制或建议时，每次作答都按玩家区服核对最新适用的资料。答复标明核对时间、来源和页面可见的日期或版本。新调整已官宣、尚未生效时，单列计划生效时间。玩家的当前阵容、进度和预算决定具体建议。

二创平台由今朝残阳制作，游戏版权归 AISNO Games。第三方工具、WIKI 与社区内容按实际使用注明作者和页面。详见[站点和署名](references/sources.md)。
