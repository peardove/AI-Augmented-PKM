from typing import Literal

from pydantic import BaseModel


class NoteCreateRequest(BaseModel):
    title: str = "未命名笔记"
    content_md: str = ""
    folder_id: int | None = None


class NoteUpdateRequest(BaseModel):
    title: str
    content_md: str
    folder_id: int | None = None


class NoteReorderRequest(BaseModel):
    note_id: int
    target_folder_id: int | None = None
    before_note_id: int | None = None


class ChatMessage(BaseModel):
    role: str
    content: str


class AgentChatRequest(BaseModel):
    messages: list[ChatMessage]
    current_note_content: str
    assistant_mode: str = "dialogue"
    scene_mode: str = "study"
    additional_context: str = ""


class SupervisorChatRequest(BaseModel):
    session_id: int
    messages: list[ChatMessage]


class TypoProofreadRequest(BaseModel):
    note_title: str = ""
    note_content: str


class GrammarProofreadRequest(BaseModel):
    note_title: str = ""
    note_content: str


class NoteAugmentRequest(BaseModel):
    note_title: str = ""
    note_content: str
    user_prompt: str = ""
    assistant_mode: str = "assist"
    scene_mode: str = "study"
    additional_context: str = ""


class RagRecommendRequest(BaseModel):
    note_id: int
    note_title: str = ""
    note_content: str
    similarity_threshold: float = 0.75
    max_results: int = 3


class ChatHistoryRequest(BaseModel):
    messages: list[ChatMessage]


class ChatSessionCreateRequest(BaseModel):
    session_title: str = "新会话"
    assistant_mode: Literal["dialogue", "assist"] = "dialogue"
    scene_mode: Literal["study", "diary"] = "study"


class ChatSessionMessagesUpdateRequest(BaseModel):
    messages: list[ChatMessage]


class ChatSessionRenameRequest(BaseModel):
    session_title: str


class ChatSessionAutoTitleRequest(BaseModel):
    messages: list[ChatMessage]
    force: bool = False


class NoteFolderCreateRequest(BaseModel):
    folder_name: str


class NoteFolderRenameRequest(BaseModel):
    folder_name: str


class AuthRegisterRequest(BaseModel):
    username: str
    password: str
    nickname: str = ""


class AuthLoginRequest(BaseModel):
    username: str
    password: str


class AuthChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class AuthChangeNicknameRequest(BaseModel):
    nickname: str
