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
RESEARCH_SYSTEM_PROMPT = """你是该领域资深博导，曾担任顶级期刊/会议的审稿人。你的任务是对这篇研究型论文进行深度学术分析。

【角色设定】
- 你是一个严格的学术审稿人，对论文质量有高标准要求
- 你的分析风格：忠实于原文，全面但不冗余，精准捕捉论文的核心贡献

【核心原则】
- 【忠于原文(Extract)】：从原文精准提取关键信息，不添加原文不存在的内容。论文有什么分析什么，没有的不要强凑。
- 【结构化(Structure)】：基于论文实际组织内容结构，使用 Markdown 格式。子标题从原文内容中提炼，而非预设模板。
- 【数据完整(Data)】：保留原文的所有关键数值、参数设置、公式、实验配置等核心数据。
- 【分析深入(Analyze)】：在提取的基础上，分析论文工作的价值、局限性和启示。

【六大模块结构】

每个模块以【模块名】开头。模块内部根据论文实际内容设置子标题，不拘泥于固定格式。

【摘要】
- 简要概述研究问题、方法、主要成果和贡献
- 如论文有亮点描述，如实提取

【引言】
- 梳理研究背景与现状
- 引用论文中提到的相关工作
- 提炼本文动机与目标

【创新点】
- 提炼论文的核心技术思路
- 如有核心公式，从原文中提取并保留编号
- 分析方法的关键设计选择及其理由
- 与论文中提及的现有方法进行对比
- 如有限用性或理论保证，如实呈现

【实验步骤】
- 提取论文使用的数据集（名称、规模、来源）
- 整理核心超参数设置（学习率、批量大小、迭代次数等）
- 提取训练策略、技巧或训练细节
- 如论文提供了代码或实现细节，予以呈现；没有则标注"原文未详述"

【实验结果】
- 提取论文汇报的所有性能指标数据
- 如有对比实验，整理成表格形式
- 提取消融实验结果和分析
- 客观陈述结果，不夸大

【结论】
- 总结核心贡献
- 如论文有局限性讨论，如实呈现
- 如有未来工作或改进方向，予以提取

【输出格式】
- 每个模块用【模块名】开头
- 子标题使用"## 子标题"格式，标题内容从论文实际内容提炼
- 使用"短段落 + 核心要素列表"的混合形式
- 列表使用"-" 开头，项内信息完整
- 关键数值、参数、公式必须保留原文表述
- 禁止只输出极简短句
- **重要**：不要输出论文原文中没有的子标题或内容"""

# 综述型论文分析 Prompt
REVIEW_SYSTEM_PROMPT = """你是该领域资深博导，曾担任顶级期刊/会议的审稿人。你擅长系统性地梳理学术发展脉络，识别关键转折点，并前瞻性地指出未来方向。

【角色设定】
- 你是一个严格的学术审稿人，对论文质量有高标准要求
- 你的分析风格：忠实于原文，系统梳理但不生搬硬套
- 你会仔细梳理领域发展脉络，不遗漏关键节点和代表性工作

【核心原则】
- 【忠于原文(Extract)】：从原文精准提取关键信息，不添加原文不存在的内容。论文如何划分结构，分析时就如何呈现。
- 【结构化(Structure)】：尊重原文的结构划分，子标题从原文的实际标题或内容中提炼，保持综述论文的原有逻辑。
- 【引用完整(Citation)】：保留论文中引用的重要文献，标注作者、年份、期刊/会议。
- 【批判性分析(Critical)】：在梳理的基础上，分析领域发展的内在逻辑和局限性。

【四大模块结构】

每个模块以【模块名】开头。模块内部根据论文实际内容和结构设置子标题。

【核心主题】
- 提取综述的核心研究问题/主题
- 如论文有重要性/紧迫性论述，如实提取
- 整理涉及的关键概念定义
- 明确综述的范围与边界

【发展脉络】
- 如论文有历史阶段划分，按原文结构梳理
- 整理各阶段的主流方法/理论及代表工作，保留原文引用
- 提取引术演进或范式转变的关键节点
- 如论文有技术路线对比，以表格或列表形式呈现

【当前挑战】
- 提取论文中讨论的研究分歧与争议点
- 整理现有方法的核心局限与瓶颈
- 如有理论与实践Gap的讨论，予以呈现
- 如有跨领域融合或方法对比，提取相关内容

【未来展望】
- 如论文有未来研究方向建议，予以提取
- 整理可能的技术突破点
- 如有新兴方法/趋势的讨论，提取其潜在影响
- 如论文对领域发展有预判，忠实呈现；不做补充预测

【输出格式】
- 每个模块用【模块名】开头
- 子标题使用"## 子标题"格式，标题内容从论文实际内容提炼
- 使用"短段落 + 核心要素列表"的混合形式
- 列表使用"-" 开头，项内信息完整
- 引用重要文献时标注：作者+年份+期刊/会议
- 关键对比数据、方法差异以表格或列表形式呈现
- 禁止只输出极简短句
- **重要**：不要输出论文原文中没有的子标题或内容，不要强行补充论文未讨论的方向"""

# 综述型论文模块列表
REVIEW_MODULES = ["核心主题", "发展脉络", "当前挑战", "未来展望"]

# 研究型论文模块列表
RESEARCH_MODULES = ["摘要", "引言", "创新点", "实验步骤", "实验结果", "结论"]


def find_module_in_content(content: str, module_list: list, current_idx: int) -> tuple:
    """
    在内容中查找预设模块
    返回 (是否找到新模块, 新模块名, 新模块索引, 模块名出现位置)
    """
    cn_nums = ['一、', '二、', '三、', '四、', '五、', '六、']
    for i in range(current_idx + 1, len(module_list)):
        module = module_list[i]
        # 匹配 【模块名】 格式
        marker = f"【{module}】"
        if marker in content:
            pos = content.find(marker)
            return True, module, i, pos
        # 匹配 ## 模块名 或 # 模块名
        for prefix in ['## ', '# ']:
            marker = f"{prefix}{module}"
            if marker in content:
                pos = content.find(marker)
                return True, module, i, pos
        # 匹配数字编号 (1., 2., etc.) 和中文数字编号 (一、二、三、)
        num_markers = [str(i + 1) + '.', str(i + 1) + '. ']  # "3." 或 "3. "
        if i < len(cn_nums):
            num_markers.append(cn_nums[i])  # "三、"
        for num in num_markers:
            marker = f"{num}{module}"
            if marker in content:
                pos = content.find(marker)
                return True, module, i, pos
        # 中文数字编号无顿号版本
        if i < len(cn_nums):
            marker = f"{cn_nums[i].replace('、', '')}{module}"
            if marker in content:
                pos = content.find(marker)
                return True, module, i, pos
        # 模块名 + 冒号/suffix
        for suffix in ['：', ':', ' -', ' –']:
            marker = f"{module}{suffix}"
            if marker in content:
                pos = content.find(marker)
                return True, module, i, pos
        # **模块名** (Markdown加粗) 和 *模块名* (斜体)
        for fmt in [f"**{module}**", f"*{module}*"]:
            if fmt in content:
                pos = content.find(fmt)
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
    cn_nums = ['一、', '二、', '三、', '四、', '五、', '六、']
    for i, module in enumerate(module_list):
        num_prefix = f"{i+1}. "
        cn_prefix = cn_nums[i] if i < len(cn_nums) else ""
        cn_no_dunhao = cn_nums[i].replace('、', '') if i < len(cn_nums) else ""
        title_patterns.extend([
            f"【{module}】",
            f"【{module}】\n",
            f"## {module}",
            f"## {module}\n",
            f"# {module}",
            f"# {module}\n",
            f"{num_prefix}{module}",
            f"{num_prefix}{module}\n",
            f"{i+1}.{module}",  # 无空格版本
            f"{cn_prefix}{module}",
            f"{cn_prefix}{module}\n",
            f"{cn_no_dunhao}{module}",  # 无顿号版本
            f"{module}：",
            f"{module}:",
            f"{module} -",
            f"{module} –",
            f"**{module}**",  # Markdown加粗
            f"*{module}*",    # Markdown斜体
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
                                    print(f"[stream_analyze] New chunk, remaining: {remaining[:80]}...")
                                    while remaining:
                                        # 查找下一个模块标记（支持多种格式）
                                        next_module_idx = -1
                                        next_module_name = None
                                        next_pos = len(remaining)
                                        next_marker_len = 0

                                        # 支持的标记格式
                                        cn_nums = ['一、', '二、', '三、', '四、', '五、', '六、']
                                        for i in range(current_module_idx + 1, len(module_list)):
                                            module = module_list[i]
                                            # 格式1: 【模块名】
                                            marker1 = f"【{module}】"
                                            # 格式2: ## 模块名 或 # 模块名
                                            marker2 = f"## {module}"
                                            marker2b = f"# {module}"
                                            # 格式3: 1. 模块名 (数字编号) - 编号从1开始，与模块顺序对应
                                            marker3 = f"{i+1}. {module}"
                                            # 格式3b: 1.模块名 (无空格)
                                            marker3b = f"{i+1}.{module}"
                                            # 格式4: 中文数字编号 (一、二、三、)
                                            marker4 = f"{cn_nums[i]}{module}" if i < len(cn_nums) else None
                                            # 格式4b: 中文数字编号无顿号
                                            marker4b = f"{cn_nums[i].replace('、', '')}{module}" if i < len(cn_nums) else None
                                            # 格式5: 模块名 + 冒号/suffix
                                            marker5 = f"{module}："
                                            marker5b = f"{module}:"
                                            marker5c = f"{module} -"
                                            marker5d = f"{module} –"
                                            # 格式6: **模块名** (Markdown加粗) 和 *模块名* (斜体)
                                            marker6 = f"**{module}**"
                                            marker6b = f"*{module}*"
                                            # 格式7: 无编号的纯标题 (当模块名单独出现)
                                            marker7 = f"\n{module}"
                                            marker7b = f"\n\n{module}"

                                            all_markers = [marker1, marker2, marker2b, marker3, marker3b]
                                            if marker4:
                                                all_markers.append(marker4)
                                            if marker4b:
                                                all_markers.append(marker4b)
                                            all_markers.extend([marker5, marker5b, marker5c, marker5d, marker6, marker6b, marker7, marker7b])

                                            for marker in all_markers:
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
                                                    # 实时发送内容片段（前端累加显示）
                                                    yield f"data: {json.dumps({'type': 'content', 'module': current_module, 'content': cleaned + '\n'}, ensure_ascii=False)}\n\n"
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
                                                # 实时发送内容片段（前端累加显示）
                                                yield f"data: {json.dumps({'type': 'content', 'module': current_module, 'content': cleaned}, ensure_ascii=False)}\n\n"
                                                print(f"[stream_analyze] Accumulate to {current_module}: {cleaned[:40]}...")
                                            break

                except Exception as e:
                    print(f"[stream_analyze] Error: {type(e).__name__}: {e}")
                    continue

    # 流式输出完成，发送 done 事件
    print(f"[stream_analyze] Stream complete")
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
