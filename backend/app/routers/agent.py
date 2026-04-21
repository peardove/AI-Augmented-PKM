"""AI Agent 路由：对话、校对、笔记增强"""
from typing import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..core.config import LLM_MODEL
from ..core.database import session_maker
from ..core.deps import get_current_user
from ..db import User
from ..models.schemas import AgentChatRequest, GrammarProofreadRequest, NoteAugmentRequest, TypoProofreadRequest
from ..services.llm import (
    build_openai_client,
    extract_supervisor_operations,
    sse_event,
    strip_supervisor_ops_block,
    try_parse_json_object,
)
from ..services.supervisor import execute_supervisor_operations

router = APIRouter()


@router.post("/api/agent/chat")
async def agent_chat(payload: AgentChatRequest, current_user: User = Depends(get_current_user)):
    client = build_openai_client()
    assistant_mode = (payload.assistant_mode or "dialogue").strip().lower()
    scene_mode = (payload.scene_mode or "study").strip().lower()

    system_prompt = (
        "你是一个智能伴写助手。请优先依据用户提供的笔记内容回答问题或进行润色、总结。"
        "如果用户问题与笔记有关，先基于笔记作答，不要忽略笔记上下文。"
    )

    if assistant_mode == "assist":
        assistant_mode_prompt = "当前为【智能伴写】模式：优先给出结构化建议，如错别字、语病、表达优化和补充段落。"
    elif assistant_mode == "supervisor":
        assistant_mode_prompt = (
            "当前为【超管模式】：你可以基于用户指令执行文件管理操作。允许操作包括："
            "1) 新建文件夹(create_folder)；2) 新建笔记(create_note/create_file)；"
            "3) 写入笔记(write_note/write_file，支持 replace/append)；4) 移动笔记(move_note/move_file)。"
            "严禁删除任何数据。"
        )
    else:
        assistant_mode_prompt = "当前为【对话】模式：优先直接回答用户问题，保持自然交流。"

    scene_mode_prompt = (
        "当前为【日记】场景：语气更温和，强调情绪支持、陪伴和可执行建议。"
        if scene_mode == "diary"
        else "当前为【学习】场景：强调知识讲解、概念拆解和例子说明。"
    )
    mode_label = (
        "智能伴写" if assistant_mode == "assist"
        else "超管模式" if assistant_mode == "supervisor"
        else "对话模式"
    )
    scene_label = "日记模式" if scene_mode == "diary" else "学习模式"
    mode_snapshot_prompt = (
        f"当前模式快照：功能模式={mode_label}；场景模式={scene_label}。"
        "如果用户询问你现在是什么模式/当前模式/你是什么模式，"
        "你必须在第一句话中严格按以下格式回答："
        f"【模式确认】功能模式：{mode_label}；场景模式：{scene_label}。"
        "然后再继续回答用户问题。"
    )

    composed_messages = [
        {"role": "system", "content": system_prompt},
        {"role": "system", "content": assistant_mode_prompt},
        {"role": "system", "content": scene_mode_prompt},
        {"role": "system", "content": mode_snapshot_prompt},
        {"role": "system", "content": f"当前笔记全文如下：\n{payload.current_note_content}"},
    ]
    extra_context = (payload.additional_context or "").strip()
    if extra_context:
        composed_messages.append({"role": "system", "content": f"用户额外上传的文件上下文如下：\n{extra_context}"})
    for msg in payload.messages:
        composed_messages.append({"role": msg.role, "content": msg.content})

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            if assistant_mode == "supervisor":
                composed_messages.append(
                    {
                        "role": "system",
                        "content": (
                            "当你认为需要执行知识库操作时，请在回答末尾追加一个 JSON 代码块，格式严格如下：\n"
                            "```json\n"
                            "{\"operations\":[{\"type\":\"create_folder\",\"folder_name\":\"示例\"}]}\n"
                            "```\n"
                            "可选 type: create_folder, create_note, create_file, write_note, write_file, move_note, move_file。\n"
                            "如果无需执行操作，则不要输出 JSON 代码块。"
                        ),
                    }
                )
                completion = await client.chat.completions.create(
                    model=LLM_MODEL, messages=composed_messages, stream=False, temperature=0.4,
                )
                raw_text = ""
                if completion.choices and completion.choices[0].message:
                    raw_text = completion.choices[0].message.content or ""
                operations = extract_supervisor_operations(raw_text)
                execution_results = await execute_supervisor_operations(operations, current_user.user_id, session_maker)
                plain_text = strip_supervisor_ops_block(raw_text)
                if execution_results:
                    summary_lines = ["", "【超管执行结果】"]
                    for item in execution_results:
                        status = item.get("status")
                        op_type = item.get("type", "unknown")
                        if status == "ok":
                            summary_lines.append(f"- ✅ {op_type} 执行成功")
                        elif status == "skipped":
                            summary_lines.append(f"- ⏭️ {op_type} 已跳过：{item.get('reason', '无')}")
                        else:
                            summary_lines.append(f"- ❌ {op_type} 执行失败：{item.get('reason', '未知错误')}")
                    plain_text = (plain_text + "\n" + "\n".join(summary_lines)).strip()
                if not plain_text:
                    plain_text = "我已处理你的请求。"
                yield sse_event({"type": "token", "content": plain_text})
                yield sse_event(
                    {
                        "type": "supervisor_ops",
                        "results": execution_results,
                        "applied": any(item.get("status") == "ok" for item in execution_results),
                    }
                )
            else:
                stream = await client.chat.completions.create(
                    model=LLM_MODEL, messages=composed_messages, stream=True, temperature=0.7,
                )
                async for chunk in stream:
                    delta = chunk.choices[0].delta.content if chunk.choices else None
                    if delta:
                        yield sse_event({"type": "token", "content": delta})
            yield sse_event({"type": "done"})
        except Exception as error:
            yield sse_event({"type": "error", "content": str(error)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@router.post("/api/agent/proofread/typos")
async def proofread_typos(payload: TypoProofreadRequest, _: User = Depends(get_current_user)):
    content = (payload.note_content or "").strip()
    if not content:
        return {"issues": []}

    client = build_openai_client()
    title = (payload.note_title or "").strip()
    system_prompt = (
        "你是中文文本校对助手。只做错别字/错词/明显笔误检测，不做大段改写。"
        "输出必须是严格 JSON，不要输出 Markdown 代码块。"
    )
    user_prompt = (
        "请检查下面文本中的错别字或明显笔误，返回 JSON 对象，格式如下：\n"
        "{ \"issues\": ["
        "{ \"wrong\": \"原错误文本\", \"suggestion\": \"建议替换文本\", \"start\": 12, \"end\": 14, \"explanation\": \"简短原因\" }"
        "] }\n"
        "要求：\n"
        "1) start/end 是基于正文字符串的 0-based 半开区间 [start,end)。\n"
        "2) 只返回有把握的错误，最多 20 条。\n"
        "3) 若没有问题，返回 {\"issues\":[]}。\n"
        "4) 不要输出除 JSON 之外的任何文字。\n\n"
        f"标题：{title or '未命名'}\n"
        f"正文：\n{content}"
    )
    try:
        completion = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            stream=False,
            temperature=0.1,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"校对请求失败：{error}")

    raw_text = ""
    if completion.choices and completion.choices[0].message:
        raw_text = completion.choices[0].message.content or ""
    parsed = try_parse_json_object(raw_text)
    raw_issues = parsed.get("issues", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_issues, list):
        raw_issues = []

    issues: list[dict] = []
    for item in raw_issues[:20]:
        if not isinstance(item, dict):
            continue
        wrong = str(item.get("wrong", "")).strip()
        suggestion = str(item.get("suggestion", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        start = item.get("start", -1)
        end = item.get("end", -1)
        if not wrong or not suggestion or wrong == suggestion:
            continue
        if not isinstance(start, int):
            start = -1
        if not isinstance(end, int):
            end = -1
        issues.append({"wrong": wrong, "suggestion": suggestion, "start": start, "end": end, "explanation": explanation})
    return {"issues": issues}


@router.post("/api/agent/proofread/grammar")
async def proofread_grammar(payload: GrammarProofreadRequest, _: User = Depends(get_current_user)):
    content = (payload.note_content or "").strip()
    if not content:
        return {"issues": []}

    client = build_openai_client()
    title = (payload.note_title or "").strip()
    system_prompt = (
        "你是中文病句校对助手。专注识别语序不当、搭配不当、成分残缺、指代不清等病句。"
        "输出必须是严格 JSON，不要输出 Markdown 代码块。"
    )
    user_prompt = (
        "请检查下面文本中的病句，返回 JSON 对象，格式如下：\n"
        "{ \"issues\": ["
        "{ \"original\": \"原句或问题片段\", \"suggestion\": \"建议改写\", \"start\": 12, \"end\": 20, \"explanation\": \"简短原因\" }"
        "] }\n"
        "要求：\n"
        "1) start/end 是基于正文字符串的 0-based 半开区间 [start,end)。\n"
        "2) 仅返回你有把握的病句，最多 20 条。\n"
        "3) 若没有问题，返回 {\"issues\":[]}。\n"
        "4) 不要输出除 JSON 之外的任何文字。\n\n"
        f"标题：{title or '未命名'}\n"
        f"正文：\n{content}"
    )
    try:
        completion = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            stream=False,
            temperature=0.2,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"病句检测失败：{error}")

    raw_text = ""
    if completion.choices and completion.choices[0].message:
        raw_text = completion.choices[0].message.content or ""
    parsed = try_parse_json_object(raw_text)
    raw_issues = parsed.get("issues", []) if isinstance(parsed, dict) else []
    if not isinstance(raw_issues, list):
        raw_issues = []

    issues: list[dict] = []
    for item in raw_issues[:20]:
        if not isinstance(item, dict):
            continue
        original = str(item.get("original", "")).strip()
        suggestion = str(item.get("suggestion", "")).strip()
        explanation = str(item.get("explanation", "")).strip()
        start = item.get("start", -1)
        end = item.get("end", -1)
        if not original or not suggestion or original == suggestion:
            continue
        if not isinstance(start, int):
            start = -1
        if not isinstance(end, int):
            end = -1
        issues.append({"original": original, "suggestion": suggestion, "start": start, "end": end, "explanation": explanation})
    return {"issues": issues}


@router.post("/api/agent/augment-note")
async def augment_note(payload: NoteAugmentRequest, _: User = Depends(get_current_user)):
    content = (payload.note_content or "").strip()
    if not content:
        raise HTTPException(status_code=400, detail="正文为空，请先输入笔记内容")

    client = build_openai_client()
    assistant_mode = (payload.assistant_mode or "assist").strip().lower()
    scene_mode = (payload.scene_mode or "study").strip().lower()
    user_prompt_text = (payload.user_prompt or "").strip()
    note_title = (payload.note_title or "").strip()

    assistant_hint = (
        "当前是智能伴写模式：请输出可直接放入笔记的补充内容。"
        if assistant_mode == "assist"
        else "当前是对话模式：请仍输出可直接放入笔记的补充内容，但更偏解释型。"
    )
    scene_hint = (
        "当前是日记模式：语气温和，有同理心，先认可用户感受，再给出简短可执行建议。"
        if scene_mode == "diary"
        else "当前是学习模式：给出结构化知识点、简短总结、必要时用要点列表。"
    )
    prompt_hint = (
        f"用户提示词：{user_prompt_text}"
        if user_prompt_text
        else "用户未提供额外提示词，请基于正文自动给出最有价值的补充。"
    )

    system_prompt = (
        "你是笔记软件中的智能伴写助手。你的输出会被直接追加到用户正文下方的 AI 补充区。"
        "要求：仅输出 Markdown 正文，不要输出代码块围栏，不要包含客套开场。"
        "控制在 120-260 字，内容具体，不空泛。"
    )
    user_message = (
        f"{assistant_hint}\n{scene_hint}\n{prompt_hint}\n\n"
        f"笔记标题：{note_title or '未命名笔记'}\n"
        f"笔记正文：\n{content}\n\n"
        f"用户上传的额外上下文：\n{(payload.additional_context or '').strip() or '无'}"
    )

    try:
        completion = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_message}],
            stream=False,
            temperature=0.7,
        )
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"生成补充失败：{error}")

    text = ""
    if completion.choices and completion.choices[0].message:
        text = (completion.choices[0].message.content or "").strip()
    if not text:
        raise HTTPException(status_code=502, detail="生成补充失败：模型返回为空")
    return {"supplement_markdown": text}
