# Changelog

All notable changes to this project are documented in this file.

## [2026-04-23] - Stability + Supervisor Delivery

### Added
- Supervisor mode end-to-end flow:
  - dedicated supervisor sessions and message APIs
  - tool-calling workflow for workspace operations (create folder, create/move note, propose note edit)
  - supervisor action log and confirm/reject flow for high-risk note modifications
- Global chat session search API and UI integration.
- Duplicate-name protection for note/folder creation and rename paths.
- Coursework-oriented documentation outputs:
  - submission-ready project report (Markdown)
  - assignment filling guide and paste-ready content

### Changed
- Session model compatibility and schema migration behavior for mixed historical databases.
- Note and folder operation consistency when moving/reordering notes across folders.
- Frontend workflow polish for session bootstrap and supervisor entry path.

### Fixed
- Fixed MySQL integrity failure when creating supervisor sessions:
  - root cause: `note_chat_sessions.note_id` remained `NOT NULL` in historical schema
  - migration now performs safe nullable conversion with FK-aware sequence:
    1. detect nullable state
    2. drop existing FK on `note_id` if present
    3. modify `note_id` to nullable using the actual `notes.note_id` column type
    4. recreate FK constraint
- Fixed foreign key type mismatch risks around supervisor action linkage.

### Notes for Recruiters / Interviewers
- This iteration focuses on production-minded behavior over pure feature stacking:
  - schema compatibility for legacy environments
  - auditable AI operations
  - explicit human confirmation for destructive/high-impact edits
