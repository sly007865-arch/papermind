"""
LlamaParse PDF 解析模块
"""
import os
import traceback
from llama_parse import LlamaParse


def parse_pdf(file_path: str, api_key: str) -> str:
    """
    使用 LlamaParse 解析 PDF 文件

    Args:
        file_path: PDF 文件路径
        api_key: LlamaParse API Key

    Returns:
        解析后的 Markdown 文本

    Raises:
        Exception: 解析失败时抛出
    """
    print(f"[LlamaParse] Starting to parse: {file_path}")
    print(f"[LlamaParse] API key length: {len(api_key)}")

    try:
        parser = LlamaParse(
            api_key=api_key,
            result_type="markdown",
            num_workers=4
        )

        print(f"[LlamaParse] Parser initialized, loading data...")
        documents = parser.load_data(file_path)
        print(f"[LlamaParse] Loaded {len(documents)} pages")

        # 合并所有页面的文本
        markdown_text = "\n\n".join([doc.text for doc in documents])
        print(f"[LlamaParse] Total text length: {len(markdown_text)} chars")

        return markdown_text

    except Exception as e:
        print(f"[LlamaParse] ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        raise Exception(f"LlamaParse 解析失败: {type(e).__name__}: {e}")
