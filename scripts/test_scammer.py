
import json
import sys
from pathlib import Path

# 将项目根目录加入 Python 模块搜索路径
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

from dotenv import load_dotenv
from core.llm import chat

# 加载 .env 配置
load_dotenv()

# 读取场景数据


with (root / "data" / "scenarios.json").open(
    "r", encoding="utf-8"
) as f:
    scenarios = json.load(f)

# 暂时测试第一个场景
scenario = scenarios[0]

# 读取角色提示词
with (root / "prompts" / "scammer_v0.1.md").open(
    "r", encoding="utf-8"
) as f:
    prompt = f.read()

# 替换场景变量
system_prompt = (
    prompt
    .replace("{persona}", scenario["persona"])
    .replace("{opening}", scenario["opening"])
    .replace("{stages}", json.dumps(scenario["stages"], ensure_ascii=False))
    .replace("{red_flags}", json.dumps(scenario["red_flags"], ensure_ascii=False))
    .replace("{difficulty}", scenario["difficulty"])
)


# 第一轮：AI 开始扮演诈骗客服
reply1 = chat(
    "请按照场景设定开始训练。",
    system_prompt=system_prompt
)

print("\n第一轮 AI 回复：")
print(reply1)

# 第二轮：用户提出质疑
user_message1 = "我不太确定这件事，为什么要双倍赔付？"

reply2 = chat(
    user_message1,
    history=[
        {"role": "assistant", "content": reply1}
    ],
    system_prompt=system_prompt
)

print("\n第二轮 AI 回复：")
print(reply2)

# 第三轮：用户继续追问
user_message2 = "我可以自己去官方平台核实一下吗？"

reply3 = chat(
    user_message2,
    history=[
        {"role": "assistant", "content": reply1},
        {"role": "user", "content": user_message1},
        {"role": "assistant", "content": reply2}
    ],
    system_prompt=system_prompt
)

print("\n第三轮 AI 回复：")
print(reply3)

