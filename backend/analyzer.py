"""
Minimax M2.7 大模型调用模块
"""
import httpx
import json
import asyncio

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
        try:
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
                            except json.JSONDecodeError:
                                continue

                yield f"data: {json.dumps({'type': 'type', 'content': full_content.strip()})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"


async def stream_analyze(text: str, paper_type: str, api_key: str):
    """
    流式分析论文内容

    Args:
        text: 论文全文
        paper_type: 文献类型 (research/review)
        api_key: Minimax API Key

    Yields:
        SSE 格式的数据
    """
    truncated = truncate_text(text)
    system_prompt = RESEARCH_SYSTEM_PROMPT if paper_type == "research" else REVIEW_SYSTEM_PROMPT

    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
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
                current_module = None
                module_content = ""

                async for line in response.aiter_lines():
                    if line.startswith("data:"):
                        data = line[5:].strip()
                        if data and data != "[DONE]":
                            try:
                                json_data = json.loads(data)
                                if json_data.get("choices"):
                                    delta = json_data["choices"][0].get("delta", {})
                                    if delta.get("content"):
                                        content = delta["content"]

                                        # 检测模块标题
                                        if content.startswith("【") and "】" in content:
                                            # 发送之前的模块内容
                                            if current_module and module_content:
                                                yield f"data: {json.dumps({'type': 'content', 'module': current_module, 'content': module_content})}\n\n"

                                            # 解析新模块
                                            start = content.index("【")
                                            end = content.index("】")
                                            current_module = content[start+1:end]
                                            module_content = content[end+1:]

                                            yield f"data: {json.dumps({'type': 'module', 'content': current_module})}\n\n"
                                        else:
                                            module_content += content

                            except json.JSONDecodeError:
                                continue

                # 发送最后一个模块
                if current_module and module_content:
                    yield f"data: {json.dumps({'type': 'content', 'module': current_module, 'content': module_content})}\n\n"

                yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"


async def stream_chat(text: str, question: str, chat_history: list, api_key: str):
    """
    流式问答

    Args:
        text: 论文全文
        question: 用户问题
        chat_history: 历史对话
        api_key: Minimax API Key

    Yields:
        SSE 格式的数据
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
        try:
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

        except Exception as e:
            yield f"错误：{str(e)}"
