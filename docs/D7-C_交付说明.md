# D7-C 交付说明：数据清理、README 与导出

> 目标：交付一个干净、能重建、无隐私的数据环境。
> 日期：2026-12-06　分支：`feat/c-data`（D7-C 部分）

## 一、交付物清单

| 交付物 | 位置 | 说明 |
| --- | --- | --- |
| 干净数据库 | `data/app.db` | 仅 1 个演示账号 `?u=d3a000000001`（游客-d3a000），2 条已结束、已出分的训练记录，12 条消息，2 份复盘；`*.db` 已被 `.gitignore` 排除，交付方式是脚本重建而不是提交二进制 |
| README | `README.md` | 新增「5 步跑起来」「备份与恢复（SQLite）」「数据清理、导出与隐私扫描」「依赖版本」四节 |
| 固定依赖 | `requirements.txt` | 6 个包全部 `==` 固定，见第四节 |
| 演示 CSV | `data/exports/demo_sessions.csv`、`data/exports/demo_messages.csv` | 2 行会话、12 行消息，UTF-8 BOM，Excel 直接可开 |
| 隐私脱敏 | `core/privacy.py` + `app.py`/`core/llm.py`/`core/judge.py` 接入 | 手机号/身份证/邮箱/银行卡/Key 五类掩码 |
| 清理/导出/扫描脚本 | `scripts/d7_clean_db.py`、`d7_export_csv.py`、`d7_pii_scan.py` | 均可重复执行，清理脚本默认只预览 |
| 单测 | `tests/test_privacy.py` | 6 条脱敏用例；全量 111 passed |

## 二、验收证据

**1）干净 DB + 重置可用**

```
python scripts/reset_demo.py --yes --rebuild   # 重建演示数据
python scripts/d7_clean_db.py                  # 预览清理结果
```

- 重建后统计：`users=1, sessions=2, messages=12, analyses=2`，两条记录 96 分 / 86 分，平均分 91.0、平均用时 3.1 分钟。
- `d7_clean_db.py` 预览输出「待删除 0 个」，说明库里只有演示账号。
- `scripts/init_db.py` 已改为**默认不删数据**（`python -m scripts.init_db` 只补表/索引），删库必须显式 `--rebuild`，避免新同学第一步就把现场数据删掉。

**2）无隐私数据**

```
python scripts/d7_pii_scan.py
```

输出：`结论：通过（无真实个人信息、无泄露 Key）`。扫描范围 = 数据库 5 个字段（users.nickname、messages.content、analyses.result_json/error_message 等）+ 仓库内 `.md/.json/.py/.toml/.csv/.log` 文本。命中退出码 1，可直接挂 CI。

**3）新环境 10 分钟跑起来（实测）**

| 步骤 | 结果 |
| --- | --- |
| `python -m venv` + `pip install -r requirements.txt`（清华镜像，全新空 venv） | 成功安装 51 个包（streamlit 1.68.0 / openai 3.63.0 / pandas 3.1.2 / plotly 7.2.0 / pytest 9.2.0 等），约 6 分钟 |
| 全新 venv 跑 `python -m pytest -q` | `111 passed in 18.00s` |
| 干净目录 `git clone` → `python -m scripts.init_db` → `reset_demo.py --yes --rebuild` | 成功，生成演示库 |
| `streamlit run app.py`（离线环境变量，无外网） | `/_stcore/health` 返回 200 `ok`，首页 200 |

**4）图表/数字一致性（D6 遗留的核对项）**

D6 最终数字取自 `data/app.db`（`scripts/d6_effect_report.py` 直接读库），本次清理后库中仍保留 2 条 demo 记录，与 `docs/D6-C_最终数字表.md` 的「小样本探索」口径一致。

## 三、备份与恢复

```powershell
python scripts/backup_db.py                                   # backup/app_YYYYMMDD.db，自动 PRAGMA integrity_check
python scripts/backup_db.py --restore backup/app_20261206.db  # 恢复前自动另存 pre_restore_时间戳.db
```

手动三步（不依赖脚本）：复制 `data\app.db` → 覆盖回来 → 删除残留 `app.db-wal` / `app.db-shm`。完整命令已写进 README「备份与恢复（SQLite）」。

## 四、依赖版本

见 `requirements.txt` 与 README「依赖版本」表：streamlit 1.68.0、openai 3.63.0、python-dotenv 1.2.4、plotly 7.2.0、pandas 3.1.2、pytest 9.2.0。

## 五、已知限制

- 本机没有 GitHub 凭据，`git push` 仍失败（`Invalid username or token`），D7 改动只在本地提交。
- `data/exports/*.csv` 是演示数据导出；真实内测导出前应先跑 `d7_pii_scan.py`。
- `use_container_width` 在 Streamlit 1.68 已有弃用提示（不影响运行），留给后续统一替换为 `width=`。
