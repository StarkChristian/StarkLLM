"""The last stage of the answer: the model is asked (streamed or as JSON), the answer is checked and repaired, and it is
stored with its sources. Moved from api/chat.py unchanged (split plan for 2.11, step 6)."""
import asyncio
import json
import logging
import time
import urllib.parse

from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from app.core import eval_build
from app.db import models
from app.services import (
    about_question, answer_guard, answer_repair, answer_runs, change_claims, chat_compaction, chat_trace,
    date_check, date_list, date_tool, empty_answer, endless_answer, engine_error, genuine_claim, language_guard,
    left_out_notice, model_route, note_echo, odd_answer, ollama_restart, pasted_demand, prompt_cache,
    reading_notice, refused_calls, replaced_notice, scam_advice, scam_alert, scam_aside, scam_contacts,
    scam_premise, sum_facts, tool_args, user_dates, web_failed_notice, web_off_notice, web_page, weekday_fix,
)
from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer
from app.services.chat_pipeline import own_search
from app.services.chat_pipeline.answer_text import (
    _LANGUAGE_CODES, _measured, _with_language, _with_speed, notice_language,
)
from app.services.chat_pipeline.citations import _sources_used
from app.services.llm_service import llm_service, LLMBackendError, ModelNotFoundError, status_marker

logger = logging.getLogger("app.api.chat")


async def _call_prepare(ct):
    """Call: the guards of the model's answer and the notices in front of it."""
    req, db = ct.req, ct.db

    def _tool_guard():
        if not ct.active_tools:
            return None
        # with a connection of the user on, the start of the answer is held back a little, so a made-up listing
        # can be replaced whole by the real tool call
        return answer_guard.ToolHonestyGuard(ct.active_tools, ct._known_results, ct._answer_code,
                                             hold=answer_guard.HOLD_WITH_CONNECTIONS if ct.ext_tools else 0)
    ct._tool_guard = _tool_guard

    ct._language, ct._user_dates = language_guard.for_turn(ct), user_dates.for_turn(ct)  # another language (#592, #664) or date than the user's

    def _answer_stream(again=False):
        return answer_guard.AnswerStream((language_guard.UNCHECKED if again else ct._language).wrap(about_question.wrap(note_echo.wrap(scam_advice.wrap(genuine_claim.wrap(scam_contacts.wrap(weekday_fix.wrap(AnswerSanitizer(ct._instructions, ct._shown_lang, ct._passages,
                                         ct._reminders), ct._today, ct._answer_code, req.message, passages=ct._passages, mine=ct._user_dates, meant=ct._day_meant.sure), ct._scam_keys, ct._answer_code), ct._genuine, ct._answer_code), ct), ct), ct)), ct._tool_guard(), ct._answer_code, ct._top_source)
    ct._answer_stream = _answer_stream

    def _known_files():
        try:
            # names may be stored protected: read through the model
            names = [d.filename for d in db.query(models.Document).filter(
                models.Document.workspace_id == req.workspace_id)]
        except Exception as e:
            logger.warning(f"workspace file names not read: {e}")
            return None
        return names + [d.file_name for d in ct.kb_docs]

    def _refused(call_text):
        """The messages to ask again when the model called a document tool for a file that does not exist, or a tool
            with arguments its schema does not allow (#569, it may call once more); None: to the approval card."""
        if not call_text:
            return None
        if ct._bad_args(call_text):  # not run; the model is told what is wrong
            return ct.messages + [{"role": "assistant", "content": call_text}, {"role": "system", "content": ct._bad_args(call_text)}]
        known = _known_files()
        missing = refused_calls.unknown_file(refused_calls.parse_call(call_text), known) if known is not None else None
        if not missing:
            return None
        logger.info("Tool call for a file that is not in the workspace: refused, the model answers without it")
        return _no_tools(ct.messages) + [{"role": "assistant", "content": call_text},
                                      {"role": "system", "content": refused_calls.refused_note(missing)}]
    ct._refused = date_tool.first(ct, _refused, lambda msgs: _no_tools(msgs))  # a date sum is worked out by the engine
    ct._bad_args = lambda text: tool_args.problem_note(refused_calls.parse_call(text), ct.active_tools)

    def _no_tools(msgs):
        return prompt_cache.without(msgs, ct._tools_section)  # wherever the turn part stands (#559)

    def _without_tools(msgs, other=None):
        """The messages for one more try when nothing of the answer was left (an echo of the question) or it came in
            another language (other): no tools, a plain nudge at the end"""
        return _no_tools(msgs) + [{"role": "system", "content": ct._language.nudge(other) if other else refused_calls.ECHO_NUDGE}]
    ct._without_tools = _without_tools
    ct._once = lambda msgs: empty_answer.once_for(ct, lambda: _no_tools(msgs))  # no word after a tool
    ct._steps = empty_answer.steps(ct)

    # the notices, warnings and tips of this answer: in the language of the answer (2.8: they were in the interface
    # language, so a Persian question in the Arabic interface read as Arabic and Persian mixed). Kept with the answer,
    # so the app shows them in it also after the interface language changed.
    ct._notice_code = notice_language(ct._tool_question or req.message, req.language,
                                   (ct._wished[0] if len(ct._wished) == 1 else None) if ct._wished else getattr(ct, "_fixed_lang", None), ct._chat_lang)
    ct.sources_json = _with_language(ct.sources_json, ct._notice_code)
    # written by rule in front of the answer; with the first words of the answer, so an answer that fails is not
    # saved as a notice alone
    ct._notice = replaced_notice.notice([(file, by, text) for file, (by, text) in sorted(ct.replaced_named.items())],
                                     ct._notice_code)
    # a question about current information has its own notice, which also names the privacy level
    if ct._web_off_level and not ct._current_notice:
        ct._notice = web_off_notice.notice(ct._web_off_level, ct._notice_code) + ct._notice
    if ct.web_empty and ct.web_failed[0]:
        ct._notice = web_failed_notice.notice(ct.web_failed[0], ct._notice_code) + ct._notice
    ct._notice = reading_notice.notice(ct.reading_docs, ct._notice_code) + ct._notice
    ct._notice = ct._current_notice + ct._notice  # live information the answer does not have (services/current_info.py)
    if ct.model_name != ct.wanted_model or getattr(ct, "route_hint", None):
        _line = model_route.notice_line(ct)  # another model of the tier, the chosen one is not installed, or a tip
        # once in a chat, not in front of every answer
        if not any(scam_alert.strip(c or "").startswith(_line.strip()) for (c,) in db.query(models.Message.content).filter(
                models.Message.chat_id == ct.chat_obj.id, models.Message.role == "assistant")):
            ct._notice = _line + ct._notice
    _pay_code = (_LANGUAGE_CODES.get(ct._wished[0]) if len(ct._wished) == 1 else None) or ct._answer_code
    ct._premise = scam_premise.Front(req.message, ct.warnings, _pay_code, done=ct.scam, top=scam_premise.top_file(ct.ws_results or ct.kb_results))  # a leading question about a scam
    if ct.scam:
        # first of all, in the language of the answer: the one the user names, else the question's
        ct._notice = scam_alert.line(_pay_code, ct.scam_files) + ct._notice
        logger.info(f"Scam alert in front of the answer ({'documents' if ct.scam_files else 'question'})")
    ct._valid = {by for by, _ in ct.replaced_named.values()}
    # 2.8.1: an account number or an amount of the answer that the documents do not hold (an IBAN cut short or with
    # a wrong digit, an amount read wrong from a scan): a note after the answer, written by rule
    # (services/payment_check.py). Only for answers about documents; what the model read is the text compared with.
    _pay_read = ("\n".join(m["content"] for m in ct.messages if isinstance(m.get("content"), str))
                 if ct._passages.strip() else None)

    # the notes after the answer, by rule: a wrong result date or weekday (services/date_check.py), then the
    # payment data (services/payment_check.py)
    ct._after_notes = left_out_notice.after_notes(ct, _pay_code, empty_answer.after_notes(ct, _pay_code, about_question.after_notes(ct, sum_facts.after_notes(ct, _pay_code, change_claims.after_notes(ct, _pay_code, pasted_demand.after_notes(ct, _pay_code, scam_aside.after_notes(ct, _pay_code, date_check.notes_after(
        ct.messages, _pay_read, _pay_code, ct.unreadable_account, ct.calendar_rule, req.message, f"{ct.ws_context or ''}\n{ct.kb_context or ''}", ct._today))))))))  # + a scam letter used (#586), card data for a pasted message, a change no tool made, a total worked out


async def _call_streamed(ct):
    """Call and post-process, streamed: the model writes into the run of the answer (answer_runs), which the client
    reads; the answer is checked and saved as it is written."""
    req, request = ct.req, ct.request
    speed, began = {"tokens": 0, "seconds": 0.0}, time.perf_counter()  # the model's own count and time (_measured)

    def save_answer():
        chat_trace.finish(ct, ct.run.text, dict(speed, call_ms=round((time.perf_counter() - began) * 1000, 1)))
        answer_runs.save(ct.run, ct.run.text, _with_speed(_sources_used(ct.sources_json, ct.run.text, [ct.ws_context, ct.kb_context],
                                                                  ct._valid, [req.message] if ct.tool_result_turn else (), getattr(ct, "told", "")), speed)
                         if ct.run.text.strip() else None)

    def produce(run):
        notice = ct._notice
        said = []  # the answer as the model wrote it, without the notices in front of it
        # the model's reasoning and copies of the instructions never reach the user (2.7.0 rc1 §50), nor a raw
        # passage or a tool result the model wrote itself (§54)
        clean = ct._answer_stream()

        def put(out):
            nonlocal notice
            if out:
                said.append(out)
                out, notice = ct._premise.lead(out) + notice + out, ""
                run.emit(out)

        def put_rest():
            out = clean.sanitizer.finish()
            if clean.guard:
                out = clean.guard.feed(out) + clean.guard.finish()
            put(out)
        def loading(status):
            # shown, never saved (keep=False); it also tells the page that the engine still waits for the model,
            # so the page's own wait for a word starts again
            if not run.stopped:
                run.emit(status_marker(status), keep=False)

        def ask(msgs):
            once = ct._once(msgs)
            return run.read(lambda: empty_answer.only_text(_measured(ollama_restart.once(lambda: llm_service.generate_chat(
                ct.model_name,
                msgs,
                stream=True,
                options=ct.options,
                provider=req.provider or "ollama",
                api_key=req.api_key,
                base_url=req.base_url,
                **({"on_status": loading} if req.stream_status else {}),
                **({"once": once} if once else {}), allow_cloud=True,   # the model the user picked in the chat
            ), req.provider, req.base_url, loading if req.stream_status else None), speed), once, ct.model_name))
        try:
            used = ct.messages = chat_compaction.in_time(ct, loading if req.stream_status else None)
            hold = refused_calls.LeadingCall([t.get("name") for t in ct.active_tools])  # held until checked
            for chunk in date_list.guarded(odd_answer.streamed(ask, ct), used, ct.dates_section, req.message, ct._today):  # no copy of the list
                put(clean.feed(hold.feed(chunk)))
                if language_guard.wrong(clean):
                    break  # the rest is not waited for
            rest = hold.finish()
            again = None if run.stopped else ct._refused(hold.held)
            if again:
                used, hold = again, refused_calls.LeadingCall([t.get("name") for t in ct.active_tools], refuse=ct._bad_args)
                for chunk in ask(used):
                    put(clean.feed(hold.feed(chunk)))
                put(clean.feed(hold.finish()))  # a second call with wrong arguments is dropped, never run (#569)
            else:
                put(clean.feed(rest))
            if run.stopped:
                put_rest()
            else:
                put(clean.finish(note=False))
                if not clean.shown.strip() and not run.stopped:
                    # nothing of the answer is left (an echo, another language): once more, without tools
                    logger.warning("answer guard: no answer left; asked once more without tools")
                    other, clean = language_guard.wrong(clean), ct._answer_stream(again=True)
                    for chunk in ask(ct._without_tools(used, other)):
                        put(clean.feed(chunk))
                    put(clean.finish(note=not run.stopped and not ct._steps))
                    if ct._steps and not clean.shown.strip() and not run.stopped:
                        put(empty_answer.note(ct._answer_code, ct._steps))
                if not run.stopped:
                    note = answer_repair.streamed(ct, ask, "".join(said)) + endless_answer.note(speed.get("endless"), ct._answer_code)
                    if note:
                        run.emit(note)
        except Exception as e:
            put_rest()
            if not run.stopped:  # a stop closes the model's connection: that is no error
                text = empty_answer.note(ct._answer_code, ct._steps, getattr(e, "thought", False)) if empty_answer.is_empty(e) else None
                if text and ct._steps:  # what was done is part of the chat
                    run.emit(("\n\n" if said else "") + text)
                else:
                    run.failed = True
                    run.emit(f"\n\n{text or ollama_restart.note(e, req.language, req.provider, req.base_url) or engine_error.note(e, ct._answer_code) or f'Error generating response: {e}'}", keep=False)
        finally:
            save_answer()

    # stopped, or left, while the documents were searched: the model is not asked
    if not ct.run.stopped and await answer_runs.client_left(request, within=0.02):
        ct.run.stop("disconnected")
    if ct.run.stopped:
        save_answer()
        ct.run.finish()
    else:
        ct.run.start(produce)
    ct.handed_over = True

    return StreamingResponse(
        ct.run.relay(request),
        media_type="text/plain",
        headers={
            "X-Chat-ID": str(ct.chat_obj.id),
            "X-Question-ID": str(ct.question_id),
            "X-KB-Used": "true" if (req.use_knowledge_base and bool(ct.kb_results)) else "false",
            "X-KB-Sources": urllib.parse.quote("|".join(ct.kb_sources)),
            "X-WS-Sources": urllib.parse.quote("|".join(ct.ws_sources)),
            **own_search.headers(ct),
            "X-Cloud-Provider": ct.cloud,
            "X-Chat-Renamed": "true" if ct.chat_renamed else "false",
            "X-Doc-Warnings": urllib.parse.quote(json.dumps(ct.warnings)),
            "X-Sources-Mode": ct.sources_mode,
            "X-Memory-Sources": urllib.parse.quote(json.dumps(ct.memory_sources)),
            "X-Answer-Language": ct._notice_code, "X-Web-Failed": web_page.failure(ct),
            "Access-Control-Expose-Headers": "X-Chat-ID,X-KB-Used,X-KB-Sources,X-WS-Sources,X-Web-Sources,X-Web-Sources-Urls,X-Web-Sources-Json,X-Cloud-Provider,X-Chat-Renamed,X-Doc-Warnings,X-Sources-Mode,X-Memory-Sources,X-Answer-Language",
        },
    )


async def _call_json(ct):
    """Call: the model's whole answer at once, checked, asked again without tools when nothing is left."""
    req, ct.messages = ct.req, await asyncio.to_thread(chat_compaction.in_time, ct)
    def _ask(msgs):
        once = ct._once(msgs)
        return empty_answer.checked(llm_service.generate_chat(ct.model_name, msgs, False, ct.options, req.provider or "ollama",
                                                              req.api_key, req.base_url, **({"once": once} if once else {}), allow_cloud=True), once, ct.model_name)
    try:
        llm_response = await asyncio.to_thread(odd_answer.whole(_ask, ct), ct.messages)  # one odd word: once more

        def _clean(resp):
            text = about_question.fix(note_echo.scrub_answer(scam_advice.scrub_answer(genuine_claim.scrub_answer(scam_contacts.scrub_answer(weekday_fix.fix(sanitize_answer(resp.get("message", {}).get("content", ""),
                                              ct._instructions, ct._shown_lang, ct._passages, ct._reminders), ct._today, ct._answer_code, req.message, passages=ct._passages, mine=ct._user_dates, meant=ct._day_meant.sure), ct._scam_keys, ct._answer_code), ct._genuine, ct._answer_code), ct), ct), ct)
            guard = ct._tool_guard()
            return (guard.feed(text) + guard.finish()).strip() if guard else text

        used = ct.messages
        llm_response = refused_calls.as_response(llm_response, [t.get("name") for t in ct.active_tools])
        llm_response = await asyncio.to_thread(date_list.checked, _ask, used, llm_response, ct.dates_section, req.message, ct._today)
        _raw = llm_response.get("message", {}).get("content", "") or ""
        again = ct._refused(_raw) if _raw.lstrip().startswith(("```tool_call", "<tool_call>")) else None
        if again:
            used = again
            llm_response = await asyncio.to_thread(_ask, used)
            llm_response = tool_args.dropped(llm_response, ct._bad_args)  # wrong arguments twice: never run (#569)
        ct.content, ct.prompt_tokens = _clean(llm_response), llm_response.get("prompt_eval_count")  # engine's count (#561)
        ct.endless, ct.content = llm_response.get("endless"), await answer_repair.whole(ct, used, ct.content, _clean)  # one targeted second try (idea D)
        other = ct._language.found_other(ct.content)
        if other or not ct.content.strip():
            logger.warning(f"answer guard: {f'answer in {other}' if other else 'no answer left'}; asked once more without tools")
            ct.content = _clean(await asyncio.to_thread(_ask, ct._without_tools(used, other))) or ct.content
        if not ct.content.strip():
            # nothing of the answer is left (empty, or only a raw copy of a passage, §54)
            ct.content = empty_answer.note(ct._answer_code, ct._steps) if ct._steps else answer_guard.no_answer_message(ct._answer_code, ct._top_source)
            logger.warning("answer guard: no answer left; the note is shown instead")
    except Exception as e:
        # An error must not be stored as the assistant's answer (it would be replayed into later prompts)
        # and must not come back as HTTP 200.
        logger.error(f"LLM error: {e}")
        if isinstance(e, ModelNotFoundError):
            raise HTTPException(status_code=404, detail=str(e))
        if empty_answer.is_empty(e):
            ct.content = empty_answer.note(ct._answer_code, ct._steps, getattr(e, "thought", False))
            if ct._steps:
                return  # what was done is part of the chat
            raise HTTPException(status_code=e.http_status, detail=ct.content)
        if isinstance(e, LLMBackendError):
            raise HTTPException(status_code=e.http_status, detail=engine_error.note(e, ct._answer_code) or str(e))
        raise HTTPException(status_code=502, detail=f"The language model backend (Ollama) failed: {e}")


async def _post_json(ct):
    """Post-process: the notices around the answer, the answer saved, the headers of the response."""
    req, response, db = ct.req, ct.response, ct.db
    ct.content = ct._premise.lead(ct.content) + ct._notice + ct.content + ct._after_notes(ct.content) + endless_answer.note(getattr(ct, "endless", None), ct._answer_code)
    saved_sources = _with_speed(_sources_used(ct.sources_json, ct.content, [ct.ws_context, ct.kb_context], ct._valid, [req.message] if ct.tool_result_turn else (), getattr(ct, "told", "")),
                                {"prompt_tokens": getattr(ct, "prompt_tokens", None)})
    if not req.compare:
        ast_msg = models.Message(
            chat_id=ct.chat_obj.id, role="assistant", content=ct.content, sources=saved_sources,
            question_id=ct.question_id, created_at=answer_runs.place_after(db, ct.user_msg)
        )
        db.add(ast_msg)
        db.commit()
    # Set headers on the Response object for non-streaming paths
    kb_used_val = "true" if (req.use_knowledge_base and bool(ct.kb_results)) else "false"
    response.headers["X-Chat-ID"] = str(ct.chat_obj.id)
    response.headers["X-Question-ID"] = str(ct.question_id)
    response.headers["X-KB-Used"] = kb_used_val
    response.headers["X-KB-Sources"] = urllib.parse.quote("|".join(ct.kb_sources))
    response.headers["X-WS-Sources"] = urllib.parse.quote("|".join(json.loads(saved_sources).get("ws") or []))
    response.headers.update(own_search.headers(ct))
    response.headers["X-Cloud-Provider"] = ct.cloud
    response.headers["X-Chat-Renamed"] = "true" if ct.chat_renamed else "false"
    response.headers["X-Doc-Warnings"] = urllib.parse.quote(json.dumps(json.loads(saved_sources).get("warnings") or []))
    response.headers["X-Sources-Mode"] = ct.sources_mode
    response.headers["X-Memory-Sources"] = urllib.parse.quote(json.dumps(ct.memory_sources))
    response.headers.update({"X-Answer-Language": ct._notice_code, "X-Web-Failed": web_page.failure(ct), **eval_build.headers(list(ct.ws_results or []) + list(ct.kb_results or []))})
    response.headers["Access-Control-Expose-Headers"] = "X-Chat-ID,X-KB-Used,X-KB-Sources,X-WS-Sources,X-Web-Sources,X-Web-Sources-Urls,X-Web-Sources-Json,X-Cloud-Provider,X-Chat-Renamed,X-Doc-Warnings,X-Sources-Mode,X-Memory-Sources,X-Answer-Language"
    return {"response": ct.content, "chat_id": ct.chat_obj.id}
