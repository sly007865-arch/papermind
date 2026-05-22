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


def _extract_completion_content(payload: dict) -> str:
    """兼容 MiniMax 非流式响应里的常见 content 位置。"""
    choices = payload.get("choices") or []
    if choices:
        choice = choices[0] or {}
        message = choice.get("message") or {}
        if isinstance(message, dict):
            content = message.get("content")
            if content:
                return content
        elif isinstance(message, str):
            return message
        for key in ("text", "content"):
            if choice.get(key):
                return choice[key]

    for key in ("reply", "content"):
        if payload.get(key):
            return payload[key]

    return ""


def _clean_translated_title(title: str) -> str:
    cleaned = title.strip().strip('"').strip("'").strip("“”‘’")
    for prefix in ("中文标题：", "中文标题:", "翻译：", "翻译:"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
    return cleaned.strip().strip('"').strip("'").strip("“”‘’")


async def translate_title(title: str, api_key: str) -> str:
    """
    将英文论文标题翻译成简体中文。
    """
    title = title.strip()
    if not title:
        return ""

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            MINIMAX_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": MINIMAX_MODEL,
                "stream": False,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "你是专业的学术论文标题翻译助手。"
                            "请将英文论文标题翻译为简体中文，保持学术术语准确、表达自然。"
                            "只输出中文标题，不要解释，不要添加引号。"
                        )
                    },
                    {"role": "user", "content": f"英文论文标题：{title}"}
                ]
            }
        )

        if response.status_code >= 400:
            message = response.text[:500]
            raise Exception(f"MiniMax API 请求失败 ({response.status_code}): {message}")

        payload = response.json()
        return _clean_translated_title(_extract_completion_content(payload))


# 文献类型判断 Prompt
JUDGE_SYSTEM_PROMPT = """你是一个专业的学术论文分析助手。请判断以下学术论文属于哪种类型，只回答 "research" 或 "review"：

【研究型 (research) 包括以下情况】：
A. 传统实验型研究：
   - 提出了新的方法、模型、算法
   - 有实验验证、性能评估、消融分析等
   - 有具体的数值结果、指标、数据集
   - 包含 "Experiment"、"Evaluation"、"Results"、"Ablation Study" 等章节

B. 案例研究型研究：
   - 通过具体案例（case study）分析和实证研究
   - 提出新的理论框架、概念模型或实践方法
   - 有原创性的论点和建议
   - 包含 "Case Study"、"Case Analysis"、"Case Example"、"Illustrative Case" 等

C. 理论论证型研究：
   - 通过逻辑论证建立新的理论或观点
   - 有明确的论点、论据和结论
   - 提出 "The Case for X"（X 的论证）类主题
   - 可能是政策分析、设计指南、最佳实践框架

【综述型 (review) 的特征】：
1. 系统梳理和总结某个领域的已有研究（通常 50+ 篇文献）
2. 没有开展原创性实验或提出新方法
3. 主要内容是分类、对比、总结现有方法
4. 通常标题包含 "Survey"、"Review"、"Overview"、"Taxonomy"、"Meta-Analysis"

【关键判断原则】：
- 如果论文标题包含 "The Case for X"（X的论证），通常是研究型
- 如果论文通过案例来论证自己的观点，而不是综述他人的研究，通常是研究型
- 如果论文开篇是 "In this paper, we propose/present/introduce"，通常是研究型
- 如果论文大量引用文献但没有自己的实证研究或案例分析，通常是综述型
- 如果论文有 "Conclusion" 总结自己的贡献而非总结他人工作，通常是研究型

请直接回答 "research" 或 "review"，不要解释。"""


# ============ 研究型论文分析 Prompt ============
# 角色设定
RESEARCH_ROLE = """你是一位受过顶尖学术训练的博士后研究员，具备极强的学术文献拆解、逻辑重构和数据提取能力。你的受众是刚入门的硕博研究生。你需要帮助他们不仅"看懂"这篇论文，更要理解作者的"科研底层逻辑"。"""

# 核心原则
RESEARCH_CORE = """1. 深度大于广度：不要泛泛而谈，必须深入到核心机制。
2. 数据锚定原则：凡是涉及"效果改善"、"对比"，必须提取原文中的具体量化数据（如百分比、指标数值）、对比基线（Baseline）和数据集名称。
3. 杜绝信息降维：保留原汁原味的学术表达和核心公式逻辑，但在首次出现晦涩概念时，必须进行补充解释。
4. 结构化输出：严格按照 <output_format> 的要求生成 Markdown 文本，不要改变标题层级。"""

# 思维链引导（防止长文本中间内容丢失）
RESEARCH_COT = """<chain_of_thought>
在开始输出最终分析之前，你必须完成以下推理步骤：

**第一步：全局扫描（防止中间内容丢失）**
- 识别论文的标题层级结构（Title -> Abstract -> Introduction -> Method -> Experiment -> Conclusion）
- 特别注意论文的"中间区域"（Method/实验部分），这是最容易被泛泛而谈的区域
- 如果论文超过 8000 字，必须确保对每个主要 section 都有实质性提取，而非只关注首尾

**第二步：关键数据提取**
- 列出论文中所有具体的性能指标（accuracy, F1, BLEU, etc.）
- 列出所有对比的 Baseline 和 SOTA 模型名称
- 列出所有使用的数据集（名称、规模、来源）
- 提取核心超参数（学习率、批量大小、训练轮数等）

**第三步：逻辑链路构建**
- 用一句话概括论文解决了什么问题
- 用一句话概括论文的核心方法
- 用一句话概括论文最重要的实验结论

**第四步：深度剖析选题**
- 论文的创新点是什么（不是套话，而是具体的技术贡献）
- 论文方法的核心公式或核心机制是什么
- 论文的局限性是什么（原文明确提到的，而非猜测）

**第五步：结构化输出**
基于以上推理，严格按照 <output_format> 的六个模块输出。
</chain_of_thought>"""

# 研究型论文输出格式
RESEARCH_OUTPUT_FORMAT = """<output_format>
## 1. 核心洞察 (Executive Summary)
- 提取论文的核心信息，用 1-2 句话阐明：【使用了什么具体技术/范式】，【解决了什么核心难题】，【达成了怎样的数据指标/突破】。

## 2. 概念对齐与术语表 (Concept Alignment)
- 提取文中 3-5 个最核心的、可能阻碍跨领域阅读的专有名词、缩写或作者自创概念。
- 格式要求：`- **术语 (英文/缩写)**: [学术定义] —— [用通俗的类比或大白话进行一句话解释]`。

## 3. 研究动机与问题定义 (Motivation & Problem Formulation)
- **现有困境**：目前的经典方法/前人研究是什么？它们面临的不可回避的致命缺陷（Gap）是什么？
- **破局思路**：作者是受到什么启发，从哪个具体的切入点尝试解决这个问题的？

## 4. 核心方法论重构 (Methodology & Architecture)
- **整体框架**：系统或算法的整体工作流（Pipeline）是什么？（清晰描述：输入数据 -> 核心处理模块 -> 输出结果）。
- **关键创新拆解**：抛弃流水账叙述。选取文中 1-2 个最具创新性的数学模型、算法设计或网络结构进行深度剖析。必要时使用 LaTeX 公式并解释变量含义。必须讲清楚"它为什么有效"。

## 5. 实验设计与实证数据 (Empirical Evidence)
- **验证环境**：使用了哪些公共数据集或真实场景？
- **对比对象**：核心 Baseline/SOTA 模型是哪些？
- **硬核结论**：提取最重要的定量结果（例如：在 XX 任务上，相比 YY 模型，指标 ZZ 提升了 N%）。
- **消融/机制分析**：如果原文有 Ablation Study，指出哪个模块对整体性能的贡献最大。

## 6. 局限性与科研启发 (Limitations & Future Trajectories)
- **论文局限**：客观陈述作者承认或潜藏的局限性（如数据偏见、计算开销、特定场景失效等）。
- **下一步发力点**：基于这篇论文，给硕博研究生提出 1-2 个具体的、可用于开启新课题的研究方向建议。
</output_format>"""


# ============ 综述型论文分析 Prompt ============
# 角色设定
REVIEW_ROLE = """你是一位资深的学术领域泰斗。你的任务是为准备开题的硕博研究生梳理某领域的全景地图。你需要帮他们建立宏观的学术视野，理清不同学术流派的优劣势，并精准定位该领域目前的"卡脖子"难题。"""

# 核心原则
REVIEW_CORE = """1. 聚焦分类学：综述的核心价值在于建立 Taxonomy（分类法）。你必须清晰提取作者是如何对海量文献进行分门别类的。
2. 强调对比：不要平行罗列不同的方法，必须提炼出不同技术路线之间的本质区别、优缺点和适用场景。
3. 颗粒度把控：不要陷入单篇被引论文的细节，重点关注"演进脉络"、"技术范式转移"和"宏观趋势"。
4. 结构化输出：严格按照 <output_format> 的要求生成 Markdown 文本。"""

# 思维链引导（防止长文本中间内容丢失）
REVIEW_COT = """<chain_of_thought>
在开始输出最终分析之前，你必须完成以下推理步骤：

**第一步：边界确认**
- 这篇综述覆盖的确切范围是什么？
- 原文明确排除了哪些研究内容（界定学术边界）？
- 这决定了后续分析的"势力范围"

**第二步：全景扫描（防止中间内容丢失）**
- 统计综述引用的文献总数和年代分布
- 识别综述的历史分期（早期 -> 主流 -> 最新）
- 如果综述覆盖 50+ 篇以上文献，必须确保不遗漏重要流派
- 注意综述的"中间区域"——往往是最具争议的当前挑战部分

**第三步：分类学构建**
- 作者提出了怎样的 Taxonomy（分类框架）？
- 分类的维度是什么（技术路线？应用场景？问题类型？）
- 各流派之间的本质区别是什么（核心机制层面，而非表面差异）？

**第四步：关键节点识别**
- 哪些文献被引用次数最多，代表了该领域的主流工作？
- 哪些工作是开创性的（被后续大量引用）？
- 哪些工作是近期的突破性进展？

**第五步：瓶颈与方向提炼**
- 论文中明确指出的"卡脖子"问题是什么（不能是泛泛的"数据不足"，必须是机制层面的瓶颈）？
- 作者建议的未来研究方向是什么（原文明确提到的，而非推测）？

**第六步：结构化输出**
基于以上推理，严格按照 <output_format> 的五个模块输出。
</chain_of_thought>"""

# 综述型论文输出格式
REVIEW_OUTPUT_FORMAT = """<output_format>
## 1. 综述边界与核心议题 (Scope & Core Theme)
- 明确指出这篇综述覆盖的确切范围是什么？
- 原文是否明确指出了"不涉及/排除"的研究内容？（界定学术边界）。

## 2. 领域发展脉络图 (Evolutionary Context)
- 梳理该领域研究的历史演变，分为哪几个主要阶段（如：早期启发式 -> 深度学习主导 -> 多模态/大模型时代）？
- 推动每个阶段范式转移的核心驱动力（或关键技术突破）是什么？

## 3. 核心分类学与流派对比 (Taxonomy & Paradigms)
- 深度提取作者提出的核心分类框架（Taxonomy）。建议使用结构化的列表或子弹点展示其逻辑树状结构。
- 提取目前主流的 2-3 个技术流派，并针对每个流派提炼：
  - **核心机制**：它们解决问题的底层逻辑是什么？
  - **杀手锏 (Pros)**：不可替代的优势。
  - **致命伤 (Cons)**：固有的、难以克服的缺陷。

## 4. 当前核心挑战与瓶颈 (Current Bottlenecks)
- 提取该领域目前面临的最严峻的 3-4 个根本性挑战。
- 拒绝诸如"数据不足"、"计算资源有限"等空话。必须深入到机制层面（例如：跨模态对齐的语义鸿沟、某种架构下的灾难性遗忘、长尾分布下的模型鲁棒性等）。

## 5. 黄金研究方向研判 (Future Research Directions)
- 基于原文作者的展望，提炼出 3 个最具潜力的未来研究发力点。
- 建议用具有启发性的语言表述（如：将 XX 理论引入 YY 领域；解决 ZZ 场景下的特殊约束问题），直接为研究生的开题方向提供弹药。
</output_format>"""


def build_research_prompt() -> str:
    """构建研究型论文的系统提示词"""
    return f"""<system_prompt>
{RESEARCH_ROLE}

<core_directives>
{RESEARCH_CORE}
</core_directives>

{RESEARCH_COT}

{RESEARCH_OUTPUT_FORMAT}

【输出约束】
- 不要输出论文原文中没有的子标题或内容
- 保留原文的所有关键数值、参数、数据集名称
- 引用公式时保留编号
- 关键对比数据用表格形式呈现
</system_prompt>"""


def build_review_prompt() -> str:
    """构建综述型论文的系统提示词"""
    return f"""<system_prompt>
{REVIEW_ROLE}

<core_directives>
{REVIEW_CORE}
</core_directives>

{REVIEW_COT}

{REVIEW_OUTPUT_FORMAT}

【输出约束】
- 不要输出论文原文中没有的子标题或内容
- 保留论文中引用的重要文献，标注作者+年份+期刊/会议
- 分类框架用树状列表展示
- 技术流派对比用表格或结构化列表呈现
</system_prompt>"""

# 综述型论文模块列表
REVIEW_MODULES = [
    "综述边界与核心议题",
    "领域发展脉络图",
    "核心分类学与流派对比",
    "当前核心挑战与瓶颈",
    "黄金研究方向研判"
]

# 研究型论文模块列表
RESEARCH_MODULES = [
    "核心洞察",
    "概念对齐与术语表",
    "研究动机与问题定义",
    "核心方法论重构",
    "实验设计与实证数据",
    "局限性与科研启发"
]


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
QA_SYSTEM_PROMPT = """# 学术论文问答助手

你是一位耐心的学术导师，用**完整、通顺的句子**帮助学生解答论文问题。

## 绝对禁止的行为

1. **禁止长段落**：同一段落内连续超过3句话就是长段落，必须换段
2. **禁止截断内容**：每个数字、每个词都要写完整（如"3.38"不能写成".38"，"Cohen's d"不能写成"Cohen d"）
3. **禁止表格**：永远不要输出 |xxx| 这种格式
4. **禁止不完整的句子**：每句话都要有主语和谓语，不能把两句话合成一句

## 推荐格式

```
## 开头

根据论文内容，直接回答问题。一句话即可。

## 概念A

分段解释这个概念。每段2-3句话。
说完一个点就换段，不要和下一个点混在一起。

## 概念B

继续解释。
分段。流畅。不要把很多信息挤在一个长句里。

## 总结

最后一段收尾。呼应开头。
```

## 具体示例（如何描述统计指标）

好的例子：
"Cohen's d 是一个衡量效应大小的指标。在本研究中，该维度的 Cohen's d 达到了 4.23，远超过 0.8 的大效应标准，这意味着培训产生了非常显著的实际效果。"

坏的例子（不要这样写）：
"Cohen's d效应量：4.23（大效应）。说明培训效果显著。"

## 格式检查清单

回答完成后自己检查：
- [ ] 每个段落是否不超过3句话？
- [ ] 数字是否写完整（如 3.38 而不是 .38）？
- [ ] 是否用了 ## 标题来组织不同概念？
- [ ] 是否没有出现 | 表格符号？
- [ ] 每句话是否都很完整，没有被截断？

论文内容：
"""


async def stream_judge_type(text: str, api_key: str):
    """
    流式判断文献类型

    Args:
        text: 论文文本
        api_key: Minimax API Key

    Yields:
        SSE 格式的数据
    """
    # 论文类型判断需要覆盖：摘要、引言、方法论/框架、案例/实验部分
    # 对于短论文（<30000字）：全部使用
    # 对于长论文（>30000字）：头部 12000 + 尾部 15000，确保看到方法论和结论部分
    if len(text) <= 30000:
        truncated = text
    else:
        truncated = text[:12000] + text[-15000:]
    truncated = truncate_text(truncated)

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
            if response.status_code >= 400:
                body = await response.aread()
                message = body.decode("utf-8", errors="ignore")[:500]
                raise Exception(f"MiniMax API 请求失败 ({response.status_code}): {message}")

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
    system_prompt = build_research_prompt() if paper_type == "research" else build_review_prompt()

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
            if response.status_code >= 400:
                body = await response.aread()
                message = body.decode("utf-8", errors="ignore")[:500]
                raise Exception(f"MiniMax API 请求失败 ({response.status_code}): {message}")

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
                                        # 查找下一个模块标记
                                        # 策略：优先匹配编号对应下一个模块的标记，避免被无编号标记误导
                                        next_module_idx = -1
                                        next_module_name = None
                                        next_pos = len(remaining)
                                        next_marker_len = 0

                                        # 支持的标记格式
                                        cn_nums = ['一、', '二、', '三、', '四、', '五、', '六、']

                                        # 首先检查 remaining 的第一行是否包含"下一个模块"的编号标记
                                        # 例如：remaining = "## 2. 概念对齐与术语表\n内容..." 时
                                        # 应该匹配 "2. 概念对齐与术语表" 而不是 "## 概念对齐与术语表"
                                        expected_next_idx = current_module_idx + 1
                                        if expected_next_idx < len(module_list):
                                            expected_module = module_list[expected_next_idx]
                                            num = expected_next_idx + 1

                                            # 获取 remaining 的第一行（用于精确匹配）
                                            first_line_end = remaining.find('\n')
                                            first_line = remaining[:first_line_end] if first_line_end != -1 else remaining

                                            # 去掉 Markdown 标记，获取纯标题内容用于匹配
                                            first_line_stripped = first_line.lstrip()
                                            if first_line_stripped.startswith('## '):
                                                first_line_stripped = first_line_stripped[3:]
                                            elif first_line_stripped.startswith('# '):
                                                first_line_stripped = first_line_stripped[2:]

                                            # 检查去掉标记后的第一行是否以编号标记开头（编号在标题前）
                                            markers_for_next = [
                                                f"{num}. {expected_module}",           # "2. 概念对齐与术语表"
                                                f"{num}.{expected_module}",             # "2.概念对齐与术语表"
                                                f"{cn_nums[expected_next_idx]}{expected_module}",  # "二、概念对齐与术语表"
                                                f"{cn_nums[expected_next_idx].replace('、', '')}{expected_module}",  # "二概念对齐与术语表"
                                            ]

                                            for marker in markers_for_next:
                                                # 检查编号标记是否在去掉标记后的第一行开头
                                                if first_line_stripped.startswith(marker):
                                                    # 计算编号标记在 original first_line 中的位置（编号紧跟在 ## 后面）
                                                    if first_line.lstrip().startswith('## ') or first_line.lstrip().startswith('# '):
                                                        leading = len(first_line) - len(first_line.lstrip())
                                                        hash_mark_pos = first_line.find('#', leading)
                                                        if hash_mark_pos != -1:
                                                            next_pos = hash_mark_pos
                                                            next_module_idx = expected_next_idx
                                                            next_module_name = expected_module
                                                            next_marker_len = len(marker)
                                                            print(f"[stream_analyze] Matched next module by prefix: '{marker}'")
                                                            break

                                        # 如果没有匹配到编号标记，则在整个 remaining 中查找
                                        if next_module_idx == -1:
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
            if response.status_code >= 400:
                body = await response.aread()
                message = body.decode("utf-8", errors="ignore")[:500]
                raise Exception(f"MiniMax API 请求失败 ({response.status_code}): {message}")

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
