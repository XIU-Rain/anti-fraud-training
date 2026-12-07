# D7-A 群公告（提交完成）

> 复制到群里发，三处空格按实际情况填。

---

【验诈局 · v1.1 已出包（待平台提交）】

各位，提交包已出、tag 已打，信息如下：

- 版本：`v1.1`（文档更新：公网部署验证；tag 已推 GitHub，commit 见包里 `RELEASE.txt`）
- 提交包：`验诈局_反诈教育_队长XIU-Rain_20261207_v1.1.zip`
- 校验：包旁 `.sha256`；`certutil -hashfile <包名>.zip SHA256` 能对上
- 备份位置：
  1. 本地：`C:\Users\35719\Desktop\program\_release\`
  2. D 盘：`D:\yanzhaju\backup\`
  3. 网盘/U 盘：________（待上传，传完补这句）
- 回执：________（平台提交后截图，存 `_release/回执/`）
- 紧急联系人：________（姓名 + 电话）

【还没做完、需要人认领的 3 件事】

1. 线上链接已部署：<https://anti-fraud-training-ndgtnatr2nb57qmcpszuwj.streamlit.app/>，匿名无登录可打开；还缺无痕截图（手机 4G + 对话/复盘页），统一放 `_release/回执/公网验证_20261207/`。
2. 录屏 MP4 还没录，断网演示先用本地 `streamlit run app.py` 兜底。
3. B 的内容 changelog、C 的固定依赖 + 演示 CSV，赛后第一周补。

【今天起规则】

- `v1.1` 之后不再合功能；只修 P0，改完必须重跑 `python -m pytest -q` 和 `python scripts/verify_release.py --tag v1.1`。
- 谁改内容，谁跑 `python scripts/check_content_claims.py`，别把绝对化表述带回去。
- 密钥只在 `.env` / Secrets，别进群、别进截图、别进提交包。

感谢这一周，先睡一觉，赛后第一周见。
