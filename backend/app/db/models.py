from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Float, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from datetime import datetime
from app.db.session import Base
from app.core.protection import ProtectedText


# ---------------------------------------------------------------------------
# Existing models
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    # core/names.py: what the name is compared by, unique (db/schema.py); empty for an older name that is like another one
    name_key = Column(String, nullable=True)
    hashed_password = Column(String)
    chat_settings = Column(String, nullable=True)   # Settings > Chat as JSON (services/chat_settings.py)
    memory_settings = Column(String, nullable=True)   # memory switches per workspace as JSON (services/chat_recall.py)
    hint_settings = Column(String, nullable=True)   # "Show hints before deadlines" as JSON (services/hints_service.py)
    own_password = Column(Integer, nullable=True)   # 1: chosen by the person; 0: none yet ("local"); empty: before 2.7.1
    # with 0: the password it says that about (auth.py, password_state). An older version changes the password only.
    own_password_for = Column(String, nullable=True)
    profile_context = Column(ProtectedText("users.profile_context", locked_value=None), nullable=True)
    custom_instructions = Column(ProtectedText("users.custom_instructions", locked_value=None), nullable=True)
    # Settings > Answers: a fixed answer language (a code; empty: the question's) and how to call the user (answer_persona.py)
    answer_language = Column(ProtectedText("users.answer_language", locked_value=None), nullable=True)
    call_me = Column(ProtectedText("users.call_me", locked_value=None), nullable=True)
    default_model = Column(String, nullable=True)
    temperature = Column(Float, nullable=True)
    top_p = Column(Float, nullable=True)
    max_tokens = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    workspaces = relationship("Workspace", back_populates="user")
    knowledge_base_folders = relationship(
        "KnowledgeBaseFolder", back_populates="user", cascade="all, delete-orphan"
    )


def _phone_mark():
    from app.core import netguard
    return 1 if netguard.is_phone_request() else None


class Workspace(Base):
    __tablename__ = "workspaces"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    name = Column(ProtectedText("workspaces.name", locked_value="\U0001F512"), index=True)
    active_kb_dir_ids = Column(String, nullable=True)  # JSON-encoded list of integer folder IDs
    system_prompt = Column(ProtectedText("workspaces.system_prompt"), nullable=True)       # Custom workspace-level system prompt
    # A shared household workspace (services/household.py): user_id is its owner, the members are in workspace_members.
    shared = Column(Integer, default=0, nullable=False)
    key_version = Column(Integer, nullable=True)   # current version of its own data key (workspace_keys), with protection on
    # "Use memory" where the account never chose (services/chat_recall.py): off for a new workspace (owner's decision);
    # 1 for the workspaces that existed before this column (db/schema.py adds it with DEFAULT 1), so nobody loses memory
    memory_on_by_default = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="workspaces")
    chats = relationship("Chat", back_populates="workspace")
    documents = relationship("Document", back_populates="workspace")
    chat_folders = relationship("ChatFolder", back_populates="workspace", cascade="all, delete-orphan")


class ChatFolder(Base):
    __tablename__ = "chat_folders"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True, index=True)   # whose folder; None: the workspace owner's (older rows)
    name = Column(ProtectedText("chat_folders.name", locked_value="\U0001F512"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    workspace = relationship("Workspace", back_populates="chat_folders")
    chats = relationship("Chat", back_populates="folder")


class Chat(Base):
    __tablename__ = "chats"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"))
    folder_id = Column(Integer, ForeignKey("chat_folders.id", ondelete="SET NULL"), nullable=True)
    # whose chat: chats are private to their account, also in a shared workspace. None: the workspace owner's (older rows)
    user_id = Column(Integer, nullable=True, index=True)
    title = Column(ProtectedText("chats.title", locked_value="\U0001F512"))
    is_pinned = Column(Integer, default=0, nullable=False)  # 0 = unpinned, 1 = pinned
    created_at = Column(DateTime, default=datetime.utcnow)
    # the running summary of the older part of a long chat (services/chat_compaction.py): it stands in the prompt for
    # the messages up to summary_upto (a message id; 0: a chat started from the summary of another). The messages stay.
    summary = Column(ProtectedText("chats.summary", locked_value=None), nullable=True)
    summary_upto = Column(Integer, nullable=True)
    summary_at = Column(DateTime, nullable=True)
    summary_prev = Column(ProtectedText("chats.summary_prev", locked_value=None), nullable=True)  # before the last change
    summary_prev_upto = Column(Integer, nullable=True)
    summary_auto = Column(Integer, nullable=True)   # 0: the user undid the summary, none is made by itself
    pins = Column(String, nullable=True)   # {"messages": [ids], "documents": [ids]} the user pinned (services/chat_pins.py)
    trashed_at = Column(DateTime, nullable=True)   # in the trash since (services/trash.py); no query sees it then
    temporary = Column(Integer, nullable=True)   # 1: kept only while it is open, in no list (services/temporary_chat.py)
    # the part a "Rewind to here" took out of a chat (services/chat_rewind.py): that chat, and its last message then
    rewound_from = Column(Integer, nullable=True)
    rewound_after = Column(Integer, nullable=True)

    workspace = relationship("Workspace", back_populates="chats")
    folder = relationship("ChatFolder", back_populates="chats")
    messages = relationship("Message", back_populates="chat")


class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(Integer, ForeignKey("chats.id"))
    role = Column(String)  # 'user', 'assistant', 'system'
    content = Column(ProtectedText("messages.content"))
    feedback = Column(String, nullable=True)  # 'positive', 'negative', or None
    # the user's report of an answer, JSON {"reason", "note", "at"}; kept on this computer (services/answer_reports.py)
    report = Column(ProtectedText("messages.report"), nullable=True)
    # JSON {"kb_used", "kb", "ws", "web": [{"title", "url"}]}: the source chips of an answer, shown again when the
    # chat is reopened (they used to exist only in the headers of the live response).
    sources = Column(ProtectedText("messages.sources"), nullable=True)
    # an answer: the user message it answers (services/answer_runs.py); None for questions and older answers
    question_id = Column(Integer, nullable=True)
    # an answer that is not whole: "stopped" (the user), "slow" (it took too long on this computer), "error" (the model) or "incomplete" (it was being written when
    # the app or the engine ended, or the client left); None for a whole answer and all older ones
    status = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    chat = relationship("Chat", back_populates="messages")


class SideQuestion(Base):
    """A side question asked beside a chat about a selected piece of text (services/side_question.py): what was
    selected, where, the question and the answer. Not a message of the chat; deleted with it."""
    __tablename__ = "side_questions"
    id = Column(Integer, primary_key=True, index=True)
    chat_id = Column(Integer, ForeignKey("chats.id"), index=True)
    selection = Column(ProtectedText("side_questions.selection"))
    source = Column(ProtectedText("side_questions.source"), nullable=True)   # "answer", or a file name with its page
    question = Column(ProtectedText("side_questions.question"))
    answer = Column(ProtectedText("side_questions.answer"))
    created_at = Column(DateTime, default=datetime.utcnow)


# Workspace document status constants
class DocStatus:
    UPLOADING  = "uploading"
    EXTRACTING = "extracting"
    CHUNKING   = "chunking"
    EMBEDDING  = "embedding"
    INDEXED    = "indexed"
    FAILED     = "failed"


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"))
    filename = Column(ProtectedText("documents.filename", locked_value="\U0001F512"))
    filepath = Column(String)
    file_type = Column(String)
    status = Column(String, default=DocStatus.INDEXED, nullable=False)
    error_message = Column(ProtectedText("documents.error_message", locked_value=None), nullable=True)
    # layered summaries of large documents (services/summaries.py): None, queued, "<done>/<total>", done, small, failed
    by_phone = Column(Integer, nullable=True, default=_phone_mark)         # 1: added by a paired phone, only models on this PC read it by themselves
    index_attempts = Column(Integer, nullable=True)   # how often a cut-off reading was started again (documents.py)
    summary_status = Column(String, nullable=True)
    added_by = Column(Integer, nullable=True)   # the account that added it ("Added by Anna" in a shared workspace)
    trashed_at = Column(DateTime, nullable=True)   # in the trash since (services/trash.py); no query sees it then
    trashed_by = Column(Integer, nullable=True)    # in whose trash
    trashed_status = Column(String, nullable=True)   # its status before
    parent_id = Column(Integer, nullable=True)  # an attachment of a saved mail: the mail's document (services/mail_files.py)
    created_at = Column(DateTime, default=datetime.utcnow)

    workspace = relationship("Workspace", back_populates="documents")

class PromptTemplate(Base):
    __tablename__ = "prompt_templates"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    title = Column(ProtectedText("prompt_templates.title", locked_value="\U0001F512"), index=True)
    content = Column(ProtectedText("prompt_templates.content"))
    tags = Column(ProtectedText("prompt_templates.tags", locked_value=None), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User")


# ---------------------------------------------------------------------------
# Knowledge Base models v2 — Full lifecycle tracking
# Richer models that track per-document indexing state, chunk counts,
# and error messages.  Designed to back the "My Knowledge Base" UI feature.
# ---------------------------------------------------------------------------

# Document status constants
class KBDocStatus:
    PENDING  = "pending"
    INDEXING = "indexing"
    INDEXED  = "indexed"
    FAILED   = "failed"


class KnowledgeBaseFolder(Base):
    """
    A local folder registered by a user for personal KB indexing.

    `folder_path` is the **full absolute path** on the host machine (passed
    into the container via a bind-mount or exposed through the API).
    `folder_name` is the human-readable label shown in the UI.
    `is_active` lets users temporarily pause indexing without deleting the row.
    """
    __tablename__ = "knowledge_base_folders"

    id               = Column(Integer, primary_key=True, index=True)
    user_id          = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    folder_path      = Column(String, nullable=False)          # full path on host / volume
    folder_name      = Column(String, nullable=False)          # display label
    is_active        = Column(Integer, default=1, nullable=False)  # 1=active, 0=paused (SQLite bool)
    last_indexed_at  = Column(DateTime, nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user      = relationship("User", back_populates="knowledge_base_folders")
    documents = relationship(
        "KnowledgeBaseDocument",
        back_populates="folder",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"<KnowledgeBaseFolder id={self.id} user_id={self.user_id} "
            f"name={self.folder_name!r}>"
        )


class KnowledgeBaseDocument(Base):
    """
    A single file inside a KnowledgeBaseFolder.

    Lifecycle:  pending → indexing → indexed
                                   ↘ failed (error_message populated)

    `chunk_count` is updated after successful indexing so the UI can show
    how many ChromaDB chunks were created for this file.
    `status` is one of the KBDocStatus constants.
    All queries MUST filter on folder.user_id (via join) for data isolation.
    """
    __tablename__ = "knowledge_base_documents"

    id            = Column(Integer, primary_key=True, index=True)
    folder_id     = Column(
        Integer, ForeignKey("knowledge_base_folders.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    file_path     = Column(String, nullable=False, index=True)   # absolute path
    file_name     = Column(String, nullable=False)
    file_type     = Column(String, nullable=False)               # pdf, docx, png, …
    file_size     = Column(Integer, nullable=False)              # bytes
    last_modified = Column(DateTime, nullable=False)             # mtime as datetime
    status        = Column(String, default=KBDocStatus.PENDING, nullable=False)
    chunk_count   = Column(Integer, default=0, nullable=False)
    error_message = Column(ProtectedText("knowledge_base_documents.error_message", locked_value=None), nullable=True)  # set on failure
    indexed_at    = Column(DateTime, nullable=True)
    created_at    = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    folder = relationship("KnowledgeBaseFolder", back_populates="documents")

    def __repr__(self) -> str:
        return (
            f"<KnowledgeBaseDocument id={self.id} folder_id={self.folder_id} "
            f"name={self.file_name!r} status={self.status!r}>"
        )


# ---------------------------------------------------------------------------
# Watched folders for letters (2.7, plan option 8): new files in a folder the user chose (the scanner's output
# folder, Downloads\Letters) go into the inbox of a workspace (services/watch_service.py). Separate from the
# knowledge base folders: those are searched where they are, these are imported like an upload.
# ---------------------------------------------------------------------------
class WatchedFolder(Base):
    __tablename__ = "watched_folders"

    id            = Column(Integer, primary_key=True, index=True)
    user_id       = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id  = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    # the path names the user's folders ("Briefe Finanzamt"): stored protected while protection is on
    folder_path   = Column(ProtectedText("watched_folders.folder_path", locked_value=None), nullable=False)
    move_imported = Column(Integer, default=0, nullable=False)   # 1: imported files go into the "imported" subfolder
    is_active     = Column(Integer, default=1, nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow, nullable=False)


class WatchedImport(Base):
    """One file of a watched folder and what happened to it. status: imported, duplicate (the workspace already had
    the same bytes), failed (error says why), existing (was in the folder when it was added and was not to be
    imported; not shown in the history). A file whose bytes are here already is not imported again."""
    __tablename__ = "watched_imports"

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    folder_id    = Column(Integer, ForeignKey("watched_folders.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(Integer, nullable=True)
    document_id  = Column(Integer, nullable=True)
    file_name    = Column(ProtectedText("watched_imports.file_name", locked_value="\U0001F512"), nullable=False)
    sha256       = Column(String, nullable=True, index=True)
    file_size    = Column(Integer, nullable=True)
    mtime_ns     = Column(Integer, nullable=True)
    status       = Column(String, nullable=False)
    error        = Column(ProtectedText("watched_imports.error", locked_value=None), nullable=True)
    moved        = Column(Integer, default=0, nullable=False)    # 1: moved into the "imported" subfolder
    announced    = Column(Integer, default=0, nullable=False)    # 1: the "letters imported" notice was shown
    created_at   = Column(DateTime, default=datetime.utcnow, nullable=False)


class DocumentReview(Base):
    """What the user decided about a document in the inbox (docs/document-inbox-design.md, B4): done or still new,
    their own title, the case it belongs to. StarkLLM only suggests; nothing is renamed or moved on disk.
    scope "ws" is a workspace document (documents.id), "kb" a knowledge-base file (knowledge_base_documents.id)."""
    __tablename__ = "document_reviews"
    __table_args__ = (UniqueConstraint("user_id", "scope", "document_id", name="uq_document_review"),)

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope       = Column(String, nullable=False)                 # "ws" or "kb"
    document_id = Column(Integer, nullable=False)
    status      = Column(String, default="new", nullable=False)  # "new" or "done"
    title       = Column(ProtectedText("document_reviews.title"), nullable=True)                  # the user's own title, else the suggested one
    case_key    = Column(ProtectedText("document_reviews.case_key"), nullable=True)                  # the user's case, else the suggested one
    actor_id    = Column(Integer, nullable=True)                 # who made the last change (shared workspaces)
    updated_at  = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DateChoice(Base):
    """How the user reads a date that the letter leaves open ("03/04/2026": 3 April or 4 March). StarkLLM never guesses
    such a date: until the user chooses, it is shown with both readings and used for no reminder or calendar entry.
    literal is the date as written in the document; reading is "dmy" (day first) or "mdy" (month first)."""
    __tablename__ = "date_choices"

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope       = Column(String, nullable=False)                 # "ws" or "kb"
    document_id = Column(Integer, nullable=False, index=True)
    literal     = Column(ProtectedText("date_choices.literal"), nullable=False)
    reading     = Column(String, nullable=False)                 # "dmy" or "mdy"
    actor_id    = Column(Integer, nullable=True)                 # who chose (shared workspaces)
    updated_at  = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DeadlineReminder(Base):
    """A reminder the user set for a deadline found in a letter (docs/document-inbox-design.md, B5): "remind me
    N days before". The deadline itself is not stored; it is found again in the document text by rules, and is
    identified by document, date and kind. A reminder becomes active on (due date - days_before) and stays on the
    dashboard until the user confirms it. Nothing leaves the PC."""
    __tablename__ = "deadline_reminders"
    __table_args__ = (UniqueConstraint("user_id", "scope", "document_id", "due_date", "kind", "days_before",
                                       name="uq_deadline_reminder"),)

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope        = Column(String, nullable=False)                 # "ws" or "kb", as in DocumentReview
    document_id  = Column(Integer, nullable=False)
    due_date     = Column(String, nullable=False)                 # ISO yyyy-mm-dd
    kind         = Column(String, nullable=False)                 # "deadline", "payment" or "appointment"
    days_before  = Column(Integer, nullable=False)                # 0 = on the day
    acknowledged = Column(Integer, default=0, nullable=False)     # 1 once the user confirmed the reminder
    created_at   = Column(DateTime, default=datetime.utcnow)


class HintState(Base):
    """What the user chose for a hint before a deadline (docs/design/proactive.md, 4.5): "later" (Not now) hides it until
    its next stage, "never" (Not for this letter) hides every hint of that deadline. The deadline is identified by its
    key (deadlines_service.deadline_key), like a reminder, so the choice survives re-indexing; scope and document_id
    (the key's own parts) let it go with its letter (DOCUMENT_LINKED). Nothing leaves the PC."""
    __tablename__ = "hint_states"
    __table_args__ = (UniqueConstraint("user_id", "deadline_key", "kind", name="uq_hint_state"),)

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    deadline_key = Column(String, nullable=False)                 # "ws:12:2027-01-31:deadline"
    scope        = Column(String, nullable=True)                  # "ws" or "kb" of the key
    document_id  = Column(Integer, nullable=True)                 # the letter of the key
    kind         = Column(String, nullable=False)                 # "notice_ahead", ... ("*" for never)
    stage        = Column(Integer, nullable=True)                 # the stage it was put off at (30, 14, 3, ...)
    state        = Column(String, nullable=False)                 # "later" or "never"
    changed_at   = Column(DateTime, default=datetime.utcnow)


class DeadlineDone(Base):
    """A deadline the user marked done (a paid invoice, a kept appointment), independent of its letter: it leaves the
    list, the dashboard and the calendar file, the letter stays, and the mark can be undone. Identified like a
    reminder: document, date and kind (docs/document-inbox-design.md, B5)."""
    __tablename__ = "deadline_done"
    __table_args__ = (UniqueConstraint("user_id", "scope", "document_id", "due_date", "kind", name="uq_deadline_done"),)

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope       = Column(String, nullable=False)                 # "ws" or "kb"
    document_id = Column(Integer, nullable=False)
    due_date    = Column(String, nullable=False)                 # ISO yyyy-mm-dd
    kind        = Column(String, nullable=False)
    actor_id    = Column(Integer, nullable=True)                 # who marked it done ("Marked done by Anna")
    created_at  = Column(DateTime, default=datetime.utcnow)


class MeetingRecording(Base):
    """A meeting recorded on this PC (services/meetings.py). Its document is the transcript ("[00:12:30] ..."); the
    audio is kept beside it until the user deletes it (audio_path None then: the text stays). summary is the checked
    summary as JSON (decisions, open points, proposed tasks with their status); nothing of it is added anywhere until
    the user confirms a task. Deleted with its document."""
    __tablename__ = "meeting_recordings"

    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope        = Column(String, default="ws", nullable=False)   # the transcript is a workspace document
    document_id  = Column(Integer, nullable=False, index=True)
    workspace_id = Column(Integer, nullable=False)
    audio_path   = Column(String, nullable=True)                  # None once the user deleted the audio
    mime         = Column(String, nullable=True)
    started      = Column(String, nullable=True)                  # local time the recording began, ISO
    duration     = Column(Float, nullable=True)
    language     = Column(String, nullable=True)
    system_audio = Column(Boolean, default=False)
    status       = Column(String, default="transcribing")         # transcribing, ready, failed
    summary      = Column(ProtectedText("meeting_recordings.summary"), nullable=True)
    created_at   = Column(DateTime, default=datetime.utcnow)


class MeetingTask(Base):
    """A task from a meeting that the user confirmed: in the inbox's deadline list with the time it was said. owner,
    due_text and due_date are only what was said in the meeting, or what the user typed when confirming."""
    __tablename__ = "meeting_tasks"

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    scope       = Column(String, default="ws", nullable=False)
    document_id = Column(Integer, nullable=False, index=True)     # the meeting's transcript
    meeting_id  = Column(Integer, nullable=False, index=True)
    text        = Column(ProtectedText("meeting_tasks.text"), nullable=False)
    owner       = Column(ProtectedText("meeting_tasks.owner"), nullable=True)
    due_text    = Column(ProtectedText("meeting_tasks.due_text"), nullable=True)
    due_date    = Column(String, nullable=True)                   # ISO yyyy-mm-dd, only for a day that was said
    seconds     = Column(Integer, nullable=False, default=0)      # where in the meeting it was said
    done        = Column(Integer, default=0, nullable=False)
    created_at  = Column(DateTime, default=datetime.utcnow)


class LetterProfile(Base):
    """The user's own name and address for reply letters (services/reply_letters.py), filled in once in Settings.
    Every field is protected at rest while protection is on. Stays on this PC; nothing is ever sent."""
    __tablename__ = "letter_profiles"

    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    full_name   = Column(ProtectedText("letter_profiles.full_name", locked_value=None), nullable=True)
    street      = Column(ProtectedText("letter_profiles.street", locked_value=None), nullable=True)
    postal_code = Column(ProtectedText("letter_profiles.postal_code", locked_value=None), nullable=True)
    city        = Column(ProtectedText("letter_profiles.city", locked_value=None), nullable=True)
    country     = Column(ProtectedText("letter_profiles.country", locked_value=None), nullable=True)
    updated_at  = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DictationProfile(Base):
    """The languages a user speaks, for dictation (services/dictation.py): the language codes the user chose, counters
    of the languages used lately and of languages heard but not named, and the speech model chosen. One JSON text,
    protected at rest while protection is on. Never sound, never dictated text. Stays on this PC."""
    __tablename__ = "dictation_profiles"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    data       = Column(ProtectedText("dictation_profiles.data", locked_value=None), nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)



# ---------------------------------------------------------------------------
# Shared household workspaces (services/household.py, docs/household-design.md)
# ---------------------------------------------------------------------------

class WorkspaceMember(Base):
    """An account's place in a shared workspace: the owner (role "owner") and the members (role "member"). An invited
    account has status "invited" and sees nothing until it accepts ("active")."""
    __tablename__ = "workspace_members"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),)

    id           = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role         = Column(String, nullable=False, default="member")    # "owner" or "member"
    status       = Column(String, nullable=False, default="invited")   # "invited" or "active"
    invited_by   = Column(Integer, nullable=True)
    created_at   = Column(DateTime, default=datetime.utcnow)
    joined_at    = Column(DateTime, nullable=True)


class AccountKey(Base):
    """Each account's own key (32 random bytes), wrapped with the PC's data key (HKDF purpose "account-keys", the
    account id as authenticated data). It wraps the keys of the shared workspaces the account belongs to.
    dk_id names the data key it is wrapped with; a row wrapped with an older data key is replaced."""
    __tablename__ = "account_keys"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)
    dk_id      = Column(String, nullable=False)
    wrapped    = Column(String, nullable=False)       # base64(nonce | AES-256-GCM(account key))
    created_at = Column(DateTime, default=datetime.utcnow)


class WorkspaceKey(Base):
    """A shared workspace's own data key, one row per version and member: the key wrapped with that member's account
    key. key_id is the public fingerprint of the files key made from it (it stands in the header of every document
    file protected with it). A member who leaves or is removed loses their rows, and the key gets a new version."""
    __tablename__ = "workspace_keys"
    __table_args__ = (UniqueConstraint("workspace_id", "version", "user_id", name="uq_workspace_key"),)

    id           = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    version      = Column(Integer, nullable=False)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    key_id       = Column(String, nullable=False, index=True)
    wrapped      = Column(String, nullable=False)     # base64(nonce | AES-256-GCM(workspace key)), the member's account key
    created_at   = Column(DateTime, default=datetime.utcnow)


class WorkspaceActivity(Base):
    """Who did what in a shared workspace ("Marked done by Anna"). detail holds the file name of a deleted document
    and is stored protected; a document that still exists is named by its id."""
    __tablename__ = "workspace_activity"

    id           = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id     = Column(Integer, nullable=True)
    action       = Column(String, nullable=False)
    target_id    = Column(Integer, nullable=True)     # the account an invitation or a removal is about
    document_id  = Column(Integer, nullable=True)
    detail       = Column(ProtectedText("workspace_activity.detail", locked_value=None), nullable=True)
    created_at   = Column(DateTime, default=datetime.utcnow, index=True)



# ---------------------------------------------------------------------------
# What the user decided about a document goes with the document (MSI night test of 2.3.0, N38)
# ---------------------------------------------------------------------------
# Reviews, date readings, reminders and done marks point to a document by (scope, id), without a foreign key. SQLite
# gives a new document the id of a deleted one, so a new bill inherited the deleted letter's "done", its title and
# its case, and could have hidden its deadline. They are now deleted with the document, however it is deleted (one
# document, a workspace, a knowledge-base folder), and rows left by older versions are removed at start-up.
from sqlalchemy import delete as _delete, event as _event, select as _select, update as _update  # noqa: E402
from sqlalchemy.orm import Session as _Session, with_loader_criteria  # noqa: E402

DOCUMENT_LINKED = (DocumentReview, DateChoice, DeadlineReminder, DeadlineDone, HintState, MeetingRecording, MeetingTask)


def _remove_meeting_audio(connection_or_session, condition) -> None:
    """A meeting's transcript goes: its audio file goes with it."""
    from app.services.meetings import remove_audio
    paths = _select(MeetingRecording.audio_path).where(condition).execution_options(with_trash=True)
    for (path,) in connection_or_session.execute(paths).all():   # a document in the trash is still there (WITH_TRASH below)
        remove_audio(path)



# ---------------------------------------------------------------------------
# The activity log (services/audit_log.py): what the user and the AI did, append-only, events only
# ---------------------------------------------------------------------------

class AuditEvent(Base):
    __tablename__ = "audit_log"
    id           = Column(Integer, primary_key=True, index=True)
    user_id      = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at   = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    actor        = Column(String, nullable=False)        # "user" or "ai"
    event        = Column(String, nullable=False)        # document_added, web_task_run, tool_used, settings_changed, ...
    target       = Column(String, nullable=True)         # a short code (file kind, tool, setting); never content
    workspace_id = Column(Integer, nullable=True)


class AuditSettings(Base):
    __tablename__ = "audit_settings"
    user_id        = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    retention_days = Column(Integer, nullable=False, default=90)   # 30, 90, 365, or 0: kept with the account


class Routine(Base):
    """A routine of the user (services/routines.py, docs/design/safe-agent.md section 8): a ready-made kind with
    fixed steps; the first and only kind is the morning brief. It runs while StarkLLM is open."""
    __tablename__ = "routines"
    id          = Column(Integer, primary_key=True, index=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    kind        = Column(String, nullable=False)                 # "morning_brief"
    state       = Column(String, nullable=False, default="on")   # "on" or "paused"
    at          = Column(String, nullable=False, default="first_start")  # "first_start" or "HH:MM" (engine's day)
    notify      = Column(Boolean, nullable=False, default=False)  # a neutral notice when it is ready
    created_at  = Column(DateTime, default=datetime.utcnow)
    changed_at  = Column(DateTime, default=datetime.utcnow)
    last_run_at = Column(DateTime, nullable=True)                # local time of the engine
    __table_args__ = (UniqueConstraint("user_id", "kind", name="uq_routine_kind"),)


class RoutineRun(Base):
    """One run of a routine: what happened, never the content (that is shown on the card)."""
    __tablename__ = "routine_runs"
    id         = Column(Integer, primary_key=True, index=True)
    routine_id = Column(Integer, ForeignKey("routines.id", ondelete="CASCADE"), nullable=False, index=True)
    started_at = Column(DateTime, nullable=False)               # local time of the engine
    cause      = Column(String, nullable=False)                 # "first_start", "time", "catch_up", "run_now"
    outcome    = Column(String, nullable=False)                 # "done", "nothing_new", "failed"
    parts      = Column(Integer, nullable=False, default=0)     # how many sections the result had


# ---------------------------------------------------------------------------
# Letters from e-mail (docs/mail-import.md): an IMAP account whose attachments become documents of a workspace.
# The password is NOT here: it lives in the Windows key store of the desktop app and only in the engine's memory.
# ---------------------------------------------------------------------------

class MailAccount(Base):
    __tablename__ = "mail_accounts"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False)   # where the letters go
    host = Column(String, nullable=False)
    port = Column(Integer, nullable=False)
    security = Column(String, nullable=False)          # "ssl" (IMAPS) or "starttls"; plain IMAP is refused
    username = Column(ProtectedText("mail_accounts.username", locked_value="\U0001F512"), nullable=False)
    folders = Column(ProtectedText("mail_accounts.folders", locked_value="[]"), nullable=False)        # JSON list
    senders = Column(ProtectedText("mail_accounts.senders", locked_value="[]"), nullable=True)         # JSON list (filter)
    subjects = Column(ProtectedText("mail_accounts.subjects", locked_value="[]"), nullable=True)       # JSON list (filter)
    interval_minutes = Column(Integer, default=15, nullable=False)
    mark_read = Column(Boolean, default=False, nullable=False)   # the only change on the server, and only when asked
    enabled = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)       # mails before this are imported only on request
    last_check_at = Column(DateTime, nullable=True)
    last_error = Column(String, nullable=True)                   # a code (login_failed, tls_failed, ...), no server text
    secret_for = Column(String, nullable=True)                   # fingerprint of the server the saved password belongs to
    state = Column(ProtectedText("mail_accounts.state", locked_value="{}"), nullable=True)  # JSON {folder: {uidvalidity, last_uid}}


class MailImport(Base):
    """One line of the import history: an attachment that was imported, a duplicate, a skipped mail or an error of a
    check. Sender and subject are untrusted text of a stranger: they are shown in Settings and never given to a model."""
    __tablename__ = "mail_imports"
    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("mail_accounts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    outcome = Column(String, nullable=False)           # imported, duplicate, skipped, error
    folder = Column(ProtectedText("mail_imports.folder", locked_value="\U0001F512"), nullable=True)
    sender = Column(ProtectedText("mail_imports.sender", locked_value="\U0001F512"), nullable=True)
    subject = Column(ProtectedText("mail_imports.subject", locked_value="\U0001F512"), nullable=True)
    mail_date = Column(DateTime, nullable=True)
    filename = Column(ProtectedText("mail_imports.filename", locked_value="\U0001F512"), nullable=True)
    sha256 = Column(String, nullable=True)
    document_id = Column(Integer, nullable=True)
    detail = Column(String, nullable=True)             # a code: too_large, not_a_pdf, login_failed, ...
    flagged = Column(Boolean, default=False, nullable=False)   # sender or subject is written to an AI assistant


def forget_documents(connection_or_session, scope: str, ids) -> None:
    """Delete everything the user decided about these documents (scope "ws" or "kb")."""
    ids = [i for i in ids if i is not None]
    if not ids:
        return
    _remove_meeting_audio(connection_or_session, (MeetingRecording.scope == scope) & MeetingRecording.document_id.in_(ids))
    for model in DOCUMENT_LINKED:
        connection_or_session.execute(_delete(model).where(model.scope == scope, model.document_id.in_(ids)))
    if scope == "ws":   # the activity of a shared workspace keeps the file name, but must not point to a later document
        connection_or_session.execute(_update(WorkspaceActivity).where(WorkspaceActivity.document_id.in_(ids))
                                      .values(document_id=None))


@_event.listens_for(_Session, "after_flush")
def _forget_deleted_documents(session, _context):
    ws = [o.id for o in session.deleted if isinstance(o, Document)]
    kb = [o.id for o in session.deleted if isinstance(o, KnowledgeBaseDocument)]
    if ws:
        forget_documents(session.connection(), "ws", ws)
    if kb:
        forget_documents(session.connection(), "kb", kb)


# ---------------------------------------------------------------------------
# The trash (services/trash.py): a chat or document in it is in no list, search, answer, deadline or phone
# ---------------------------------------------------------------------------
# One rule for every query instead of one more condition in each of them: a new query cannot forget it. Only what manages
# the trash, or the files of every document (keys, backup, deleting a workspace), asks for all rows with
# .execution_options(**WITH_TRASH). UPDATE and DELETE always reach all rows.
WITH_TRASH = {"with_trash": True}
_NOT_IN_TRASH = tuple(with_loader_criteria(m, lambda cls: cls.trashed_at.is_(None), include_aliases=True)
                      for m in (Chat, Document))


@_event.listens_for(_Session, "do_orm_execute")
def _leave_out_the_trash(state):
    # not when SQLAlchemy reads an object it has again (after a commit): a row that was just moved would be "gone"
    if state.is_select and not state.is_column_load and not state.execution_options.get("with_trash"):
        state.statement = state.statement.options(*_NOT_IN_TRASH)


def fill_missing_days(session) -> int:
    """The day a document was added is what a date without a year is counted from in a letter without a date
    (dates_service.letter_dates), so every document needs one that stays. A document of an old version without it gets
    it once, stored: the day of its file, else the day of the next document added after it, else a day before the list of
    new letters starts (a document does not become new by this). Returns how many rows were filled."""
    import os
    from datetime import timedelta
    filled = 0
    for doc in session.query(Document).filter(Document.created_at.is_(None)).order_by(Document.id).all():
        day = None
        try:
            day = datetime.utcfromtimestamp(os.path.getmtime(doc.filepath)) if doc.filepath else None
        except (OSError, ValueError, OverflowError):
            pass
        if day is None:
            later = (session.query(Document.created_at).filter(Document.id > doc.id, Document.created_at.isnot(None))
                     .order_by(Document.id).first())
            day = later[0] if later else datetime.utcnow() - timedelta(days=31)
        doc.created_at = day
        filled += 1
    if filled:
        session.commit()
    return filled


def forget_orphans(session) -> int:
    """Remove decisions about documents that no longer exist; returns how many rows went."""
    removed = 0
    for scope, model in (("ws", Document), ("kb", KnowledgeBaseDocument)):
        existing = _select(model.id)
        _remove_meeting_audio(session, (MeetingRecording.scope == scope) & MeetingRecording.document_id.not_in(existing))
        for linked in DOCUMENT_LINKED:
            result = session.execute(_delete(linked).where(linked.scope == scope, linked.document_id.not_in(existing)))
            removed += result.rowcount or 0
    session.commit()
    return removed


class EndedSession(Base):
    """A session that was signed out before it ran out (api/auth.py): its SHA-256 until then, never the session."""
    __tablename__ = "ended_sessions"
    digest = Column(String, primary_key=True)
    ends = Column(Integer, nullable=False)          # when it would have run out (Unix time); then the row goes
