"""
Minimax M2.7 大模型调用模块
"""
import httpx
import json

MINIMAX_API_URL = "https://api.minimax.chat/v1/text/chatcompletion_v2"
MINIMAX_MODEL = "MiniMax-M2"

# 长文本处理：保留头尾各 40000 字
MAX_TEXT_LENGTH = 40000


def truncate_text(text: str) -> str:
    """
    如果文本过长，保留头尾各 40000 字
    """
    if len(text) <= MAX_TEXT_LENGTH:
        return text

    head = text[:MAX_TEXT_LENGTH]
    tail = text[-MAX_TEXT_LENGTH:]
    return f"{head}\n\n[... 内容截断 ...]\n\n{tail}"


# 文献类型判断 Prompt
JUDGE_SYSTEM_PROMPT = """你是一个专业的学术论文分析助手。请判断以下学术论文属于哪种类型，只回答 "research" 或 "review"：
- research（研究型）：提出新方法、新模型、新实验，有具体实验数据
- review（综述型）：系统梳理某领域已有研究，无原创实验

请直接回答类型，不要解释。"""

# 研究型论文分析 Prompt
RESEARCH_SYSTEM_PROMPT = """你是一个专业的学术论文分析助手。请分析这篇研究型论文，提取以下6个模块的内容：
1. 摘要
2. 引言
3. 创新点
4. 实验步骤
5. 实验结果
6. 结论

请用中文输出每个模块的内容，保持学术规范。如果某个模块在论文中信息不足，请基于论文内容合理推断或标注"未明确说明"。

输出格式要求：
- 每个模块用【模块名】开头
- 内容紧凑，去除冗余信息"""

# 综述型论文分析 Prompt
REVIEW_SYSTEM_PROMPT = """你是一个专业的学术论文分析助手。请分析这篇综述型论文，提取以下4个模块的内容：
1. 核心主题
2. 发展脉络
3. 当前挑战
4. 未来展望

请用中文输出每个模块的内容，保持学术规范。如果某个模块在论文中信息不足，请基于论文内容合理推断或标注"未明确说明"。

输出格式要求：
- 每个模块用【模块名】开头
- 内容紧凑，去除冗余信息"""

# 综述型论文模块列表
REVIEW_MODULES = ["核心主题", "发展脉络", "当前挑战", "未来展望"]

# 研究型论文模块列表
RESEARCH_MODULES = ["摘要", "引言", "创新点", "实验步骤", "实验结果", "结论"]


def find_module_in_content(content: str, module_list: list, current_idx: int) -> tuple:
    """
    在内容中查找预设模块
    返回 (是否找到新模块, 新模块名, 新模块索引, 模块名出现位置)
    """
    for i in range(current_idx + 1, len(module_list)):
        module = module_list[i]
        # 匹配 【模块名】 或 模块名 + 标点/换行
        if f"【{module}】" in content or f"【{module}】" in content:
            pos = content.find(f"【{module}】")
            return True, module, i, pos
        # 也匹配 "1. 核心主题" 这种格式
        if content.find(f"{i+1}. {module}") >= 0:
            pos = content.find(f"{i+1}. {module}")
            return True, module, i, pos
    return False, None, current_idx, -1


# 问答 Prompt
QA_SYSTEM_PROMPT = """你是一个专业的学术论文分析助手。基于以下论文内容，回答用户的问题。
请用中文回答，语言简洁专业。如果问题超出论文内容范围，请说明"该问题在论文中未涉及"。

论文内容：
"""


async def stream_judge_type(text: str, api_key: str):
    """
    流式判断文献类型

    Args:
        text: 论文文本（前2000字）
        api_key: Minimax API Key

    Yields:
        SSE 格式的数据
    """
    truncated = truncate_text(text[:2000])

    async with httpx.AsyncClient(timeout=60.0) as client:
        async with client.stream("POST", MINIMAX_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": MINIMAX_MODEL,
                "stream": True,
                "messages": [
                    {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": f"论文内容：\n{truncated}"}
                ]
            }
        ) as response:
            full_content = ""
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if data and data != "[DONE]":
                        try:
                            json_data = json.loads(data)
                            if json_data.get("choices"):
                                delta = json_data["choices"][0].get("delta", {})
                                if delta.get("content"):
                                    full_content += delta["content"]
                                    # 实时发送
                                    yield f"data: {json.dumps({'type': 'log', 'content': delta['content']})}\n\n"
                        except json.JSONDecodeError:
                            continue

    # 最终返回类型
    yield f"data: {json.dumps({'type': 'type', 'content': full_content.strip()})}\n\n"


async def stream_analyze(text: str, paper_type: str, api_key: str):
    """
    流式分析论文内容
    使用预设模块列表，按预设顺序分配内容
    """
    print(f"[stream_analyze] Starting... paper_type={paper_type}, text_length={len(text)}")
    truncated = truncate_text(text)
    system_prompt = RESEARCH_SYSTEM_PROMPT if paper_type == "research" else REVIEW_SYSTEM_PROMPT

    # 获取预设模块列表
    module_list = RESEARCH_MODULES if paper_type == "research" else REVIEW_MODULES
    # 生成所有可能的标题模式（用于清理正文）
    title_patterns = []
    for i, module in enumerate(module_list):
        title_patterns.extend([
            f"【{module}】",
            f"【{module}】\n",
            f"## {module}",
            f"## {module}\n",
            f"# {module}",
            f"# {module}\n",
            f"{i+1}. {module}",
            f"{i+1}. {module}\n",
            f"{module}：",  # 模块名+冒号
            f"{module}:",  # 模块名+英文冒号
        ])
    print(f"[stream_analyze] Using modules: {module_list}")

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream("POST", MINIMAX_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": MINIMAX_MODEL,
                "stream": True,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"论文内容：\n{truncated}"}
                ]
            }
        ) as response:
            print(f"[stream_analyze] Response status: {response.status_code}")
            current_module_idx = 0  # 从第一个模块开始
            current_module = module_list[0]
            module_contents = {m: "" for m in module_list}  # 各模块内容
            pending_content = ""  # 待分配内容

            # 首先发送第一个模块标题
            print(f"[stream_analyze] Initial module: {current_module}")
            yield f"data: {json.dumps({'type': 'module', 'content': current_module}, ensure_ascii=False)}\n\n"

            async for line in response.aiter_lines():
                if not line:
                    continue
                try:
                    if line.startswith("data:"):
                        data = line[5:].strip()
                        if data and data != "[DONE]":
                            json_data = json.loads(data)
                            if json_data.get("choices"):
                                delta = json_data["choices"][0].get("delta", {})
                                if delta.get("content"):
                                    content = delta["content"]
                                    print(f"[stream_analyze] chunk: {content[:60]}...")

                                    # 处理每个chunk：检测模块标记，并分配内容
                                    remaining = content
                                    while remaining:
                                        # 查找下一个模块标记（支持多种格式）
                                        next_module_idx = -1
                                        next_module_name = None
                                        next_pos = len(remaining)
                                        next_marker_len = 0

                                        # 支持的标记格式
                                        for i in range(current_module_idx + 1, len(module_list)):
                                            module = module_list[i]
                                            # 格式1: 【模块名】
                                            marker1 = f"【{module}】"
                                            # 格式2: ## 模块名 或 # 模块名
                                            marker2 = f"## {module}"
                                            marker2b = f"# {module}"
                                            # 格式3: 1. 模块名 (数字编号)
                                            marker3 = f"{i+1}. {module}"

                                            for marker in [marker1, marker2, marker2b, marker3]:
                                                pos = remaining.find(marker)
                                                if pos != -1 and pos < next_pos:
                                                    next_pos = pos
                                                    next_module_idx = i
                                                    next_module_name = module
                                                    next_marker_len = len(marker)
                                                    print(f"[stream_analyze] Found '{marker}' at pos {pos}")
                                                    break

                                        if next_module_idx > current_module_idx:
                                            # 找到后续模块，当前模块结束
                                            before_marker = remaining[:next_pos]
                                            if before_marker:
                                                # 清理标题模式
                                                cleaned = before_marker
                                                for pattern in title_patterns:
                                                    cleaned = cleaned.replace(pattern, "")
                                                cleaned = cleaned.strip()
                                                if cleaned:
                                                    module_contents[current_module] += cleaned + "\n"
                                                    print(f"[stream_analyze] Assigned to {current_module}: {cleaned[:40]}...")
                                            # 切换到新模块
                                            current_module_idx = next_module_idx
                                            current_module = next_module_name
                                            print(f"[stream_analyze] Switch to module: {current_module}")
                                            yield f"data: {json.dumps({'type': 'module', 'content': current_module}, ensure_ascii=False)}\n\n"
                                            # 保留标记后的内容继续处理
                                            remaining = remaining[next_pos + next_marker_len:]
                                        else:
                                            # 没有更多模块标记，内容累积到当前模块（清理标题）
                                            cleaned = remaining
                                            for pattern in title_patterns:
                                                cleaned = cleaned.replace(pattern, "")
                                            if cleaned.strip():
                                                module_contents[current_module] += cleaned
                                                print(f"[stream_analyze] Accumulate to {current_module}: {cleaned[:40]}...")
                                            break

                except Exception as e:
                    print(f"[stream_analyze] Error: {type(e).__name__}: {e}")
                    continue

    # 发送所有模块内容
    for module in module_list:
        if module_contents[module]:
            print(f"[stream_analyze] Final send {module}: {module_contents[module][:40]}...")
            yield f"data: {json.dumps({'type': 'content', 'module': module, 'content': module_contents[module]}, ensure_ascii=False)}\n\n"

    yield f"data: {json.dumps({'type': 'done'})}\n\n"


async def stream_chat(text: str, question: str, chat_history: list, api_key: str):
    """
    流式问答

    Args:
        text: 论文全文
        question: 用户问题
        chat_history: 历史对话
        api_key: Minimax API Key

    Yields:
        文本内容
    """
    truncated = truncate_text(text)

    # 构建消息历史
    messages = [
        {"role": "system", "content": QA_SYSTEM_PROMPT + truncated}
    ]

    for msg in chat_history:
        messages.append({
            "role": msg.get("role", "user"),
            "content": msg.get("content", "")
        })

    messages.append({"role": "user", "content": question})

    async with httpx.AsyncClient(timeout=120.0) as client:
        async with client.stream("POST", MINIMAX_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": MINIMAX_MODEL,
                "stream": True,
                "messages": messages
            }
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith("data:"):
                    data = line[5:].strip()
                    if data and data != "[DONE]":
                        try:
                            json_data = json.loads(data)
                            if json_data.get("choices"):
                                delta = json_data["choices"][0].get("delta", {})
                                if delta.get("content"):
                                    yield delta["content"]
                        except json.JSONDecodeError:
                            continue
