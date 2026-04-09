"""
LlamaCloud PDF 解析模块
"""
import os
import traceback
from llama_cloud import LlamaCloud


def parse_pdf(file_path: str, api_key: str) -> str:
    """
    使用 LlamaCloud 解析 PDF 文件

    Args:
        file_path: PDF 文件路径
        api_key: LlamaCloud API Key

    Returns:
        解析后的 Markdown 文本

    Raises:
        Exception: 解析失败时抛出
    """
    print(f"[LlamaCloud] Starting to parse: {file_path}")
    print(f"[LlamaCloud] API key length: {len(api_key)}")

    try:
        client = LlamaCloud(api_key=api_key)

        print(f"[LlamaCloud] Uploading file...")
        # 1) Upload the file
        file_obj = client.files.create(
            file=file_path,
            purpose="parse"
        )
        print(f"[LlamaCloud] File uploaded, ID: {file_obj.id}")

        # 2) Create a parse job (using agentic tier for best quality)
        print(f"[LlamaCloud] Starting parse job...")
        result = client.parsing.parse(
            file_id=file_obj.id,
            tier="agentic",
            version="latest",
            expand=["markdown"]
        )
        print(f"[LlamaCloud] Parse complete")

        # 3) Extract markdown content
        markdown_text = ""
        if result.markdown and result.markdown.pages:
            for page in result.markdown.pages:
                if page.markdown:
                    markdown_text += page.markdown + "\n\n"

        print(f"[LlamaCloud] Total text length: {len(markdown_text)} chars")

        return markdown_text

    except Exception as e:
        print(f"[LlamaCloud] ERROR: {type(e).__name__}: {e}")
        traceback.print_exc()
        raise Exception(f"LlamaCloud 解析失败: {type(e).__name__}: {e}")
