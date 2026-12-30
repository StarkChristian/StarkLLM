from fastapi import APIRouter
from app.api import (
    cloud_key, search_key,
    workspaces, documents, document_tables, pdf_forms, chat, voice, auth, knowledge_base,
    dashboard, search, prompts, system, mcp, models_router, memory_router, studio,
    connections, ocr, protection, backup, privacy, watch_folders, tax_pack, meetings, reranker, letters, hints, brief, mail, household, engine_proof,
    side_questions, help, chat_context, chat_folders, chat_branch, trash, file_questions, web_pages, voice_packages, scanner,
    voice_live, ui_language, temporary_chat, photo_quality,
    action_cards, answer_reports, translate, document_pages,
    audit,
    routines,
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(workspaces.router, prefix="/workspaces", tags=["workspaces"])
api_router.include_router(documents.router, prefix="/documents", tags=["documents"])
api_router.include_router(document_tables.router, prefix="/documents", tags=["documents"])
api_router.include_router(pdf_forms.router, prefix="/documents", tags=["documents"])
api_router.include_router(document_pages.router, prefix="/documents", tags=["documents"])
api_router.include_router(studio.router, prefix="/studio", tags=["studio"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(chat_folders.router, prefix="/chat", tags=["chat"])
api_router.include_router(models_router.router, prefix="/chat", tags=["models"])
api_router.include_router(side_questions.router, prefix="/chat", tags=["side questions"])
api_router.include_router(file_questions.router, prefix="/chat", tags=["file questions"])
api_router.include_router(chat_context.router, prefix="/chat", tags=["chat summary"])
api_router.include_router(chat_branch.router, prefix="/chat", tags=["chat rewind"])
api_router.include_router(answer_reports.router, prefix="/chat", tags=["answer reports"])
api_router.include_router(temporary_chat.router, prefix="/chat", tags=["temporary chat"])
api_router.include_router(memory_router.router, prefix="/chat", tags=["memory"])
api_router.include_router(voice.router, prefix="/voice", tags=["voice"])
api_router.include_router(voice_packages.router, prefix="/voice/packages", tags=["voice"])
api_router.include_router(voice_live.router, prefix="/voice", tags=["voice"])
api_router.include_router(knowledge_base.router, prefix="/knowledge-base", tags=["knowledge-base"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(search.router, prefix="/search", tags=["search"])
api_router.include_router(prompts.router, prefix="/prompts", tags=["prompts"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
api_router.include_router(protection.router, prefix="/system/protection", tags=["protection"])
api_router.include_router(backup.router, prefix="/system/backup", tags=["backup"])
api_router.include_router(mcp.router, prefix="/mcp", tags=["mcp"])
api_router.include_router(connections.router, prefix="/connections", tags=["connections"])
api_router.include_router(ocr.router, prefix="/ocr", tags=["ocr"])
api_router.include_router(scanner.router, prefix="/scanner", tags=["scanner"])
api_router.include_router(reranker.router, prefix="/reranker", tags=["reranker"])
api_router.include_router(privacy.router, prefix="/privacy", tags=["privacy"])
api_router.include_router(ui_language.router, prefix="/system/ui-language", tags=["system"])
api_router.include_router(watch_folders.router, prefix="/watch-folders", tags=["watch-folders"])
api_router.include_router(tax_pack.router, prefix="/taxpack", tags=["tax package"])
api_router.include_router(meetings.router, prefix="/meetings", tags=["meetings"])
api_router.include_router(letters.router, prefix="/letters", tags=["letters"])
api_router.include_router(hints.router, prefix="/hints", tags=["hints"])
api_router.include_router(brief.router, prefix="/brief", tags=["brief"])
# law & services phase 1: answers {"enabled": false} unless STARKLLM_ACTION_CARDS=on
api_router.include_router(action_cards.router, prefix="/action-cards", tags=["action cards"])
api_router.include_router(mail.router, prefix="/mail", tags=["mail"])
api_router.include_router(cloud_key.router, prefix="/cloud-key", tags=["cloud-key"])
api_router.include_router(search_key.router, prefix="/search-key", tags=["search-key"])
api_router.include_router(household.router, prefix="/household", tags=["household"])
api_router.include_router(help.router, prefix="/help", tags=["help"])
api_router.include_router(trash.router, prefix="/trash", tags=["trash"])
api_router.include_router(web_pages.router, prefix="/web-pages", tags=["web pages"])
api_router.include_router(engine_proof.router, prefix="/engine", tags=["engine"])
api_router.include_router(translate.router, prefix="/translate", tags=["translate"])
api_router.include_router(photo_quality.router, prefix="/photo-quality", tags=["documents"])
api_router.include_router(audit.router, prefix="/audit", tags=["activity log"])
api_router.include_router(routines.router, prefix="/routines", tags=["routines"])
