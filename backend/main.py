"""
PaperMind 后端服务
FastAPI 入口文件
"""
import os
import uuid
import asyncio
import hashlib
import json
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from typing import Optional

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

# 缓存目录
CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

# 存储解析后的文本（内存中，key 为 file_id）
parsed_texts = {}

# 缓存索引 (md5 -> {file_id, filename, text_length})
cache_index = {}


def get_file_md5(file_path: str) -> str:
    """计算文件的 MD5 哈希值"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


def get_cache_path(md5_hash: str) -> str:
    """获取缓存文件路径"""
    return os.path.join(CACHE_DIR, f"{md5_hash}.txt")


def load_cache_index():
    """加载缓存索引"""
    global cache_index
    index_file = os.path.join(CACHE_DIR, "index.json")
    if os.path.exists(index_file):
        try:
            with open(index_file, "r", encoding="utf-8") as f:
                cache_index = json.load(f)
                print(f"[Cache] Loaded {len(cache_index)} cached files")
        except Exception as e:
            print(f"[Cache] Failed to load index: {e}")
            cache_index = {}


def save_cache_index():
    """保存缓存索引"""
    index_file = os.path.join(CACHE_DIR, "index.json")
    try:
        with open(index_file, "w", encoding="utf-8") as f:
            json.dump(cache_index, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Cache] Failed to save index: {e}")


# 启动时加载缓存索引
load_cache_index()


@app.post("/api/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    llama_key: str = Form(...)
):
    """
    上传 PDF 文件并解析（支持缓存）

    Returns:
        file_id: 文件 ID，用于后续分析
        cached: 是否使用缓存
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 格式")

    # 保存文件
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.pdf")

    print(f"[Upload] Received file: {file.filename}")

    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        print(f"[Upload] File saved to: {file_path}, size: {len(content)} bytes")

        # 计算 MD5
        md5_hash = get_file_md5(file_path)
        print(f"[Upload] MD5: {md5_hash}")

        # 检查缓存
        cache_file = get_cache_path(md5_hash)
        if md5_hash in cache_index and os.path.exists(cache_file):
            print(f"[Upload] Cache HIT! Using cached result for {file.filename}")

            # 读取缓存
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_text = f.read()

            parsed_texts[file_id] = cached_text
            cache_info = cache_index[md5_hash]

            return {
                "file_id": file_id,
                "filename": file.filename,
                "pages": len(cached_text.split("\n\n")),
                "text_length": len(cached_text),
                "cached": True
            }

        # 没有缓存，解析 PDF
        print(f"[Upload] Cache MISS. Starting PDF parsing...")
        parsed_text = await asyncio.to_thread(parse_pdf, file_path, llama_key)
        parsed_texts[file_id] = parsed_text

        print(f"[Upload] Parsing complete, text length: {len(parsed_text)}")

        # 保存到缓存
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                f.write(parsed_text)
            cache_index[md5_hash] = {
                "filename": file.filename,
                "text_length": len(parsed_text)
            }
            save_cache_index()
            print(f"[Upload] Saved to cache: {cache_file}")
        except Exception as e:
            print(f"[Cache] Failed to save cache: {e}")

        return {
            "file_id": file_id,
            "filename": file.filename,
            "pages": len(parsed_text.split("\n\n")),
            "text_length": len(parsed_text),
            "cached": False
        }

    except Exception as e:
        # 清理文件
        if os.path.exists(file_path):
            os.remove(file_path)
        print(f"[Upload] ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/parsed-text/{file_id}")
async def get_parsed_text(file_id: str):
    """
    获取指定文件的解析文本（用于保存历史记录）
    """
    if file_id not in parsed_texts:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

    return {"text": parsed_texts[file_id]}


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
            print(f"[Analyze] Error in content analysis: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            yield f"data: {json.dumps({'type': 'error', 'content': f'内容分析失败: {type(e).__name__}: {str(e)}'})}\n\n"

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
    minimax_key: str = Form(...),
    parsed_text: str = Form(None)  # 可选：直接传递解析文本（从历史记录加载时）
):
    """
    SSE 流式问答

    Args:
        file_id: 文件 ID
        question: 用户问题
        chat_history: JSON 字符串的历史对话
        minimax_key: Minimax API Key
        parsed_text: 可选，直接传递解析文本（优先使用）
    """
    # 优先使用传入的 parsed_text，否则从缓存获取
    text = parsed_text if parsed_text else parsed_texts.get(file_id)

    if not text:
        raise HTTPException(status_code=404, detail="文件不存在或已过期")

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


@app.get("/api/cache/stats")
async def cache_stats():
    """获取缓存统计"""
    return {
        "cached_files": len(cache_index),
        "cache_dir": CACHE_DIR
    }


@app.delete("/api/cache")
async def clear_cache():
    """清空所有缓存"""
    global cache_index
    try:
        for filename in os.listdir(CACHE_DIR):
            file_path = os.path.join(CACHE_DIR, filename)
            if os.path.isfile(file_path):
                os.remove(file_path)
        cache_index = {}
        save_cache_index()
        return {"message": "Cache cleared"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
