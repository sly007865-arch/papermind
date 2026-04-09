"""
PaperMind 后端服务
FastAPI 入口文件
"""
import os
import uuid
import asyncio
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import Optional
import json

from parser import parse_pdf
from analyzer import stream_judge_type, stream_analyze, stream_chat, truncate_text

app = FastAPI(title="PaperMind API")

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 上传目录
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# 存储解析后的文本（内存中，key 为 file_id）
parsed_texts = {}


@app.post("/api/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    llama_key: str = Form(...)
):
    """
    上传 PDF 文件并解析

    Returns:
        file_id: 文件 ID，用于后续分析
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 格式")

    # 保存文件
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.pdf")

    print(f"[Upload] Received file: {file.filename}, size estimate: N/A")

    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        print(f"[Upload] File saved to: {file_path}, size: {len(content)} bytes")

        # 解析 PDF (在线程池中执行，避免 asyncio.run() 冲突)
        print(f"[Upload] Starting PDF parsing...")
        parsed_text = await asyncio.to_thread(parse_pdf, file_path, llama_key)
        parsed_texts[file_id] = parsed_text

        print(f"[Upload] Parsing complete, text length: {len(parsed_text)}")

        return {
            "file_id": file_id,
            "filename": file.filename,
            "pages": len(parsed_text.split("\n\n")),
            "text_length": len(parsed_text)
        }

    except Exception as e:
        # 清理文件
        if os.path.exists(file_path):
            os.remove(file_path)
        print(f"[Upload] ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/analyze")
async def analyze(
    file_id: str,
    minimax_key: str
):
    """
    SSE 流式分析论文

    Args:
        file_id: 文件 ID
        minimax_key: Minimax API Key
    """
    if file_id not in parsed_texts:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

    text = parsed_texts[file_id]
    print(f"[Analyze] Starting analysis for file_id: {file_id}")

    async def event_generator():
        # Step 1: 判断文献类型
        print("[Analyze] Step 1: Judging paper type...")
        paper_type = "research"  # 默认值
        type_content = ""

        try:
            async for chunk in stream_judge_type(text, minimax_key):
                yield chunk
                # 收集类型判断的内容
                if '"type"' in chunk and '"content"' in chunk:
                    try:
                        data = json.loads(chunk.replace("data: ", ""))
                        if data.get("type") == "type":
                            type_content = data.get("content", "").strip().lower()
                            print(f"[Analyze] Type content: {type_content}")
                    except:
                        pass

            # 确定论文类型
            if "review" in type_content:
                paper_type = "review"
            print(f"[Analyze] Final paper type: {paper_type}")

        except Exception as e:
            print(f"[Analyze] Error in type judgment: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': f'类型判断失败: {str(e)}'})}\n\n"
            return

        # Step 2: 流式分析内容
        print("[Analyze] Step 2: Starting content analysis...")
        try:
            async for chunk in stream_analyze(text, paper_type, minimax_key):
                yield chunk
        except Exception as e:
            print(f"[Analyze] Error in content analysis: {e}")
            yield f"data: {json.dumps({'type': 'error', 'content': f'内容分析失败: {str(e)}'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.post("/api/chat")
async def chat(
    file_id: str = Form(...),
    question: str = Form(...),
    chat_history: str = Form(...),
    minimax_key: str = Form(...)
):
    """
    SSE 流式问答

    Args:
        file_id: 文件 ID
        question: 用户问题
        chat_history: JSON 字符串的历史对话
        minimax_key: Minimax API Key
    """
    if file_id not in parsed_texts:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

    text = parsed_texts[file_id]

    try:
        history = json.loads(chat_history) if chat_history else []
    except json.JSONDecodeError:
        history = []

    async def event_generator():
        async for chunk in stream_chat(text, question, history, minimax_key):
            # 以 SSE 格式返回
            yield f"data: {chunk}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
