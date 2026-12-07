# 验诈局 · 反诈情景模拟训练

用大模型扮演「模拟骗子」，让学生在完全虚构的场景里练习识别诈骗信号。每局结束自动生成逐句复盘：证据高亮、四维评分和可执行的改进建议。

> 线上演示：<https://anti-fraud-training-ndgtnatr2nb57qmcpszuwj.streamlit.app/>（无需登录；建议用无痕窗口打开）

## 功能

- **训练大厅**：3 类诈骗（冒充客服退款 / 兼职刷单 / 冒充老师收费）× 基础、进阶两档难度，按场景 JSON 自动出现。
- **情景对话**：多轮对话、轮次上限、失败可重试；可随时返回大厅或重新开始。
- **复盘报告**：总分与四维评分（风险识别 30 / 安全应对 40 / 响应效率 20 / 场景完成 10）、风险等级、逐句证据高亮、3 条改进建议、再练一次。
- **成长报告**：训练局数、平均分 / 最高分、四维雷达、薄弱场景、两条建议、趋势图、首局 vs 最新一局对比、CSV 导出。
- **历史记录**：最近 5 次训练，一键跳回复盘。
- **知识库 / 排行榜**：知识库内置 12 张速记卡，覆盖 6 类骗局，支持搜索与类别筛选；排行榜默认关闭，开启后只显示匿名昵称、最高分与最短用时。

## 目录结构

```
app.py                  Streamlit 页面入口（训练大厅 / 情景对话 / 复盘报告 / 成长报告 / 历史记录 / 知识库 / 排行榜）
core/scenarios.py       场景加载、难度分组、角色 Prompt 组装
core/formatting.py      对话转义与证据高亮
core/report.py          复盘计算辅助（证据索引、风险等级、建议）
core/analysis.py        四维评分
core/judge.py           风险标签判定
core/llm.py             LLM 调用（超时与重试）
core/db.py              SQLite 数据访问
data/scenarios.json     6 条场景（v2 格式，见 data/scenarios.schema.json）
prompts/                角色与判定 Prompt
scripts/                初始化、备份、重置、出包与校验脚本
docs/                   交付文档（content_changelog.md、content_sources.md、demo_sessions.csv 等）
tests/                  单元测试与 20 条 gold 测试集
```

## 本地运行

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env      # 填入 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
python -m scripts.init_db        # 建表
streamlit run app.py
```

## 测试

```powershell
python -m pytest -q
```

`tests/gold.jsonl` 是 20 条 Gold 测试对话（期望标签），`tests/test_report.py` 会跑通「标签 → 评分 → 风险等级 → 建议」链路。

## 场景数据

`data/scenarios.json` 为 v2 容器格式：

```json
{"schema_version": 2, "scenarios": [{"id": "...", "scam_type": "冒充客服退款", "difficulty": "basic", ...}]}
```

同一 `scam_type` 下新增一条不同 `difficulty` 的变体，训练大厅会自动多出一个难度选项；`max_turns` 基础为 10、进阶为 12。
角色 Prompt 优先读取 `prompts/scammer_v1.md`，缺失时自动回落到 `prompts/scammer_v0.1.md`。
`data/scenarios_d4_supplement.json` 里的 `red_flags_structured` 会并入场景，在复盘页「本场景的结构化风险点」里展示；文件缺失时自动跳过。

## 演示（D5）

- 主题在 .streamlit/config.toml：主色 #0F766E、白底、侧栏 17rem；1366×768 投影下不出现横向滚动。
- 深链接：?page=复盘报告 直接打开指定页面，?u=... 指定访客身份。
- 演示账号：?u=d3a000000001（昵称「游客-d3a000」，含 2 条已结束的训练记录）。
- 一键重置：python scripts/reset_demo.py --yes，30 秒内恢复成固定的 2 条演示数据。
- 5 步演示路径与兜底话术见 docs/demo_path.md。

## 备份与恢复

```powershell
python scripts/backup_db.py                              # 备份到 backup/app_YYYYMMDD.db
python scripts/backup_db.py --list                       # 查看已有备份
python scripts/backup_db.py --restore backup/app_20261207.db
```

恢复前先停掉 `streamlit`，避免写入冲突；`--restore` 会先把当前库备份成 `backup/pre_restore_YYYYMMDD_HHMMSS.db`，再覆盖。

不依赖脚本时，也可以手动恢复：

```powershell
Copy-Item data/app.db data/app.db.bak
Copy-Item backup/app_20261207.db data/app.db
Remove-Item data/app.db-wal, data/app.db-shm -ErrorAction SilentlyContinue
```

`data/app.db` 是本地/云端实例的 SQLite 库；Cloud 重启会重置，演示前用 `python scripts/reset_demo.py --yes` 恢复 2 条固定数据。仓库内的 `docs/demo_sessions.csv` 是这 2 条演示记录的离线留档（不含真实用户）。

## 维护

```powershell
python -m scripts.cleanup_legacy_users        # 预览要清理的旧昵称账号（训练用户等）
python -m scripts.cleanup_legacy_users --yes  # 确认删除
```

访客昵称（`游客-xxxxxx`）、演示账号（`演示用户…`）与用于排行榜的匿名昵称都会被保留。

## 常见问题

**先看侧边栏「环境自检」**（收起状态，点开即可）：四个变量分别显示「✅ 来自环境变量 / ✅ 来自Secrets / ❌ 未配置」，不用猜配置有没有生效。

云端（Streamlit Community Cloud）配置 Secrets 的完整步骤：

1. 打开 <https://share.streamlit.io>，找到你的 app，点右侧 `⋮` → **Settings** → **Secrets**；
2. 按 TOML 格式粘贴（值要加英文引号，不要写成 `[section]` 表）：

```toml
LLM_API_KEY = "sk-你的key"
LLM_BASE_URL = "https://api.deepseek.com/v1"
LLM_MODEL = "deepseek-chat"
```

3. 点 **Save**，应用会自动重启（约 1 分钟）；重启后侧边栏应显示三项「✅ 来自Secrets」。

> 程序会按 `LLM_API_KEY`、`OPENAI_API_KEY`、`DEEPSEEK_API_KEY`，以及 `[llm]` 子表里的 `api_key` 等常见写法自动识别，所以名字不是死板的；但 `LLM_BASE_URL` 一定要带 `/v1`。

**页面一直提示「对方暂时没有回应」**：点开提示下方的「错误详情（排查用）」看真实异常，或到 Streamlit Cloud 的「Manage app → 终端输出」看日志。

- `502 / 503`：多半是代理或网关问题。程序默认直连，**不会**自动使用 Windows 系统代理（Clash 等）；如果你确实需要代理，在 `.env` 里设 `LLM_PROXY=http://127.0.0.1:7897`（或你的代理地址）再重启。
- `401 / 403`：`LLM_API_KEY` 无效或无权访问该模型。
- 「缺少环境变量」：先看侧边栏自检——若显示「❌ 未配置」，就是 Secrets 没保存/没重启生效；若显示「✅ 来自Secrets」却仍报错，说明代码读到的不是同一份配置，reboot 一次再试。
- 超时：换网络或减小 `core/llm.py` 里的 `REQUEST_TIMEOUT`。

改过 `core/` 下的代码后：本地要重启 `streamlit run app.py`；云端 push 到应用连接的分支后会自动重新部署（约 1—3 分钟）。

## 免责声明

本项目只用于反诈教育训练，场景、人物与对话均为虚构，不含任何真实诈骗方法。如已遭遇诈骗，请立即拨打 110 或联系银行官方客服。
