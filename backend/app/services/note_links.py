"""
笔记双链（WikiLink）的解析与同步。
"""
import re

from sqlalchemy import delete, select

from ..db import Note, NoteLink

WIKILINK_PATTERN = re.compile(r"\[\[([^\[\]\n]+?)\]\]")


def extract_wikilink_titles(content_md: str) -> list[str]:
    titles: list[str] = []
    seen: set[str] = set()
    for match in WIKILINK_PATTERN.finditer(content_md or ""):
        title = match.group(1).strip()
        if not title:
            continue
        norm = title.casefold()
        if norm in seen:
            continue
        seen.add(norm)
        titles.append(title)
    return titles


async def sync_note_links(session, note_id: int, user_id: int, content_md: str) -> None:
    await session.execute(
        delete(NoteLink).where(
            NoteLink.user_id == user_id,
            NoteLink.source_note_id == note_id,
        )
    )
    titles = extract_wikilink_titles(content_md)
    if not titles:
        return

    result = await session.execute(
        select(Note.note_id, Note.title).where(
            Note.user_id == user_id,
            Note.title.in_(titles),
        )
    )
    matched = result.all()
    title_to_note_id = {str(row.title).casefold(): int(row.note_id) for row in matched}

    for title in titles:
        target_id = title_to_note_id.get(title.casefold())
        if not target_id or target_id == note_id:
            continue
        session.add(
            NoteLink(
                user_id=user_id,
                source_note_id=note_id,
                target_note_id=target_id,
            )
        )
