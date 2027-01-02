package com.starkllm.app

import android.app.Application
import android.net.ConnectivityManager
import android.net.Network
import androidx.annotation.StringRes
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ApiException
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.ChatRequest
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Hello
import com.starkllm.app.data.Link
import com.starkllm.app.data.LinkStore
import com.starkllm.app.data.PairingInfo
import com.starkllm.app.data.Problem
import com.starkllm.app.data.QuestionQueue
import com.starkllm.app.data.QueuedQuestion
import com.starkllm.app.data.Route
import com.starkllm.app.data.Session
import com.starkllm.app.data.STOPPED_MARK
import com.starkllm.app.data.SharedFiles
import com.starkllm.app.data.StarkApi
import com.starkllm.app.data.Workspace
import com.starkllm.app.data.newRequestId
import com.starkllm.app.data.phoneToday
import com.starkllm.app.data.openDeadlines
import com.starkllm.app.data.route
import com.starkllm.app.reminders.Reminders
import com.starkllm.app.widget.DeadlinesWidget
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import okhttp3.RequestBody
import java.util.Locale
import java.util.UUID

private const val RETRY_MS = 30_000L
/** the longest wait for the hello over all ways together: home addresses (10 s for all, HOME_ALL_MS), direct, then the relay */
/** "Not reachable" after this at the latest, also away from home (item 18: it took about 70 s on a tablet); 20 s as on iPhone */
internal const val HELLO_WITHIN_MS = 20_000L

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val store = LinkStore(app)
    private val prefs = AppPrefs(app)
    // a question still "sending" from the last run may have reached the PC: failed, never sent again on its own
    private val questions = QuestionQueue.of(app).also { it.failInterrupted() }
    private var flushing: Job? = null
    private var retry: Job? = null
    private var pairJob: Job? = null
    private val _state = MutableStateFlow(UiState())
    val state: StateFlow<UiState> = _state
    private var api: StarkApi? = null
    private var answer: Job? = null
    private var asked: Asked? = null
    private val restore = ScreenRestore()
    /** what runs for the PC in use; ended when another PC is used or it is unpaired, so that nothing late of it arrives */
    private var ofThisPc: Job = SupervisorJob(viewModelScope.coroutineContext[Job])
    private fun launchForPc(block: suspend CoroutineScope.() -> Unit): Job = viewModelScope.launch(ofThisPc, block = block)

    private fun endOfThisPc() {
        answer?.cancel()
        ofThisPc.cancel()
        ofThisPc = SupervisorJob(viewModelScope.coroutineContext[Job])
        loads = 0
        // a question that was on its way to that PC may have arrived: never sent again on its own
        questions.failInterrupted()
        // the widget and the reminders show the deadlines of the PC in use
        prefs.forgetDeadlines()
        DeadlinesWidget.update(getApplication())
    }
    private var loads = 0

    init {
        _state.update {
            it.copy(appLock = prefs.appLock, reminders = prefs.reminders, model = prefs.model, workspaceId = prefs.workspaceId,
                theme = prefs.theme, calendar = prefs.calendar, introSeen = prefs.introSeen,
                useKnowledgeBase = prefs.useKnowledgeBase, useWebSearch = prefs.useWebSearch)
        }
        store.current()?.let { link ->
            connect(link)
            // what the phone kept of the PC is shown until it answers (#668: offline start)
            _state.update { it.copy(link = link, links = store.all(), screen = Screen.Home, queue = questions.forPc(link.id)).withKept(prefs, link.id) }
            refreshAll()
            if (_state.value.queue.isNotEmpty()) waitForPc()
        }
    }

    // Wi-Fi <-> mobile data: the way to the PC is found again (home network, direct, relay; docs/phone-away.md)
    private val networkWatch = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) { api?.networkChanged() }
        override fun onLost(network: Network) { api?.networkChanged() }
    }

    init {
        runCatching { app.getSystemService(ConnectivityManager::class.java)?.registerDefaultNetworkCallback(networkWatch) }
    }

    override fun onCleared() {
        runCatching { getApplication<Application>().getSystemService(ConnectivityManager::class.java)?.unregisterNetworkCallback(networkWatch) }
        super.onCleared()
    }

    private fun connect(link: Link) {
        api = StarkApi(link, onAddressWorked = { store.preferAddress(link.id, it) }, onRelayIds = { url, now, before -> store.relayIds(link.id, url, now, before) }, onRouteChanged = { route ->
            // the top bar says "away · direct" or "away · via relay" from the way the last answer really came, not only
            // from the hello at the start
            _state.update { s -> s.hello?.takeIf { it.route != route }?.let { s.copy(hello = it.copy(viaRelay = route == Route.RELAY, via = route.wire)) } ?: s }
        }, calendar = { _state.value.calendar }, onPinsChanged = { store.updatePins(link.id, it) }, onTryingAway = { _state.update { if (it.checking) it.copy(checkingAway = true) else it } })
    }

    /** again: what "Try again" does, for a read the PC was too busy for */
    private fun failed(e: Exception, again: (() -> Unit)? = null) {
        android.util.Log.w("StarkLLM", "request failed", e)   // only the phone's own log (logcat); no network
        val problem = (e as? ApiException)?.problem ?: Problem.UNREACHABLE
        // only the paired PC's own "not-paired" removes the pairing; another device at its address (WRONG_PC) does not
        if (problem.removesPairing) _state.update { it.copy(notice = Notice(problem)) }.also { forgetCurrent() }   // first: it is kept
        val unreachable = problem == Problem.UNREACHABLE || problem == Problem.UNREACHABLE_AWAY || problem == Problem.WRONG_PC ||
            problem == Problem.PC_OFFLINE
        val silent = problem == Problem.NO_ANSWER
        _state.update { it.copy(notice = it.noticeAfter(Notice(problem, again = again?.takeIf { silent })), hello = if (unreachable) null else it.hello, silent = silent, awayWhy = (e as? ApiException)?.why) }
    }

    /** null when the PC refuses or fails it: the screen goes on without it. A PC that is silent is not asked for the next. */
    private suspend fun <T> optional(read: suspend () -> T): T? = try {
        read()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        currentCoroutineContext().ensureActive()
        if ((e as? ApiException)?.problem == Problem.NO_ANSWER) throw e
        if (keepsForLater(e)) noHello(e)      // the PC cannot be reached: not "Connected" any more
        null
    }
    fun dayChanged() = _state.update { it.onToday(phoneToday()) }       // a new day: deadlines counted again from their dates

    /** a hello that failed: not connected, or (silent) there and busy; a PC that removed this phone says so at once */
    private fun noHello(e: Exception) = if ((e as? ApiException)?.problem?.removesPairing == true) failed(e) else _state.update { it.afterNoHello((e as? ApiException)?.problem, (e as? ApiException)?.why) }

    /** A hello that says whether the PC can be reached (#645): CHECKING while it is on its way, never an older "Connected" */
    private suspend fun checkedHello(a: StarkApi): Hello {
        _state.update { it.copy(checking = true, checkingAway = false) }
        val hello = try {
            a.hello(HELLO_WITHIN_MS)
        } catch (e: Exception) {
            when {      // a !== api: a late answer of the PC before a switch ("not paired" too) is not about this one a !== api -> Unit; e is CancellationException -> _state.update { it.copy(checking = false) }; else -> noHello(e) }
            throw e
        }
        _state.update { it.copy(hello = hello, silent = false, checking = false, engineDown = false, tooManyTries = false) }
        return hello
    }

    /**
     * Back from the background (#645): the PC is asked again whether it can be reached. One that could not be reached
     * before (or whose workspaces are missing), or after a few minutes away, is read again as a whole; else only the hello.
     */
    fun checkConnection(awayMs: Long = 0) {
        val a = api ?: return
        val s = _state.value
        if (s.checking || s.busy) return
        if (s.hello == null || !s.workspacesRead) return refreshAll()
        launchForPc {
            try {
                if (checkedHello(a).signedIn && listsAreOld(awayMs)) refreshAll()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // the top bar says it (checkedHello); no notice for a check the user did not ask for
            }
        }
    }

    /** A quiet check while the app is open (watchConnection, #645): no "Connecting...", no notice; a PC that is back is read again */
    internal suspend fun recheck() {
        val a = api?.takeIf { _state.value.mayRecheck } ?: return
        val answer = runCatching { a.hello(HELLO_WITHIN_MS) }
        currentCoroutineContext().ensureActive()
        if (a !== api || !_state.value.mayRecheck) return        // something newer asks the PC, or another PC is used
        val hello = answer.getOrElse { e -> return noHello(e as? Exception ?: throw e) }
        val back = hello.signedIn && (_state.value.hello == null || !_state.value.workspacesRead)
        _state.update { it.copy(hello = hello, silent = false, engineDown = false, tooManyTries = false) }
        if (back) refreshAll()
    }

    /** Runs a request; a removed pairing sends the user back to the pairing screen. again: what "Try again" does. */
    private fun request(again: (() -> Unit)? = null, block: suspend (StarkApi) -> Unit) {
        val a = api ?: return
        launchForPc {
            loads++
            _state.update { it.copy(busy = true, notice = it.noticeAfter(null)) }
            try {
                block(a)
                _state.update { it.copy(silent = false) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // a read that was blocked ends with its own error although the PC is not the one in use any more
                currentCoroutineContext().ensureActive()
                failed(e, again)
            } finally {
                if (a === api) loads--
                if (loads == 0) _state.update { it.copy(busy = false) }
            }
        }
    }

    // ---- pairing and PCs

    fun scanned(text: String) {
        val info = PairingInfo.parse(PairingInfo.linkIn(text))
        _state.update { it.copy(scanned = info, notice = if (info == null) Notice(null, notACode = true) else null) }
    }

    fun cancelPairing() {   // also Cancel while the computer asks "Allow?": the request ends, nothing is stored, the code stays open there
        pairJob?.cancel(); _state.update { it.copy(scanned = null, notice = null, screen = if (it.link != null && it.screen == Screen.Pair) Screen.Home else it.screen) }
    }

    fun confirmPairing() {
        val info = _state.value.scanned ?: return
        val (nonce, match) = info.newTry()
        pairJob = viewModelScope.launch {
            _state.update { it.copy(busy = true, notice = null, pairMatch = match) }
            try {
                val earlier = store.all().firstOrNull { it.fingerprint == info.fingerprint || it.nextPin == info.fingerprint }
                val r = StarkApi(info.addresses, info.port, info.fingerprint, token = null).pair(info.code, deviceName(getApplication()), earlier, nonce)
                val link = Link(r.pcName.ifBlank { info.pcName }, info.addresses, info.port, info.fingerprint, r.deviceId, r.token, info.relayUrl, info.relayId, linkId = earlier?.id)
                store.save(link)
                switchTo(link)
            } catch (e: CancellationException) {
                throw e
            } catch (e: ApiException) {   // another phone is being paired: the code is still open, "Pair" again a moment later
                _state.update { it.copy(notice = Notice(e.problem), scanned = it.scanned.takeIf { e.problem == Problem.PAIR_BUSY }) }
            } catch (e: Exception) {
                _state.update { it.copy(notice = Notice(Problem.UNREACHABLE), scanned = null) }
            } finally {
                _state.update { it.copy(busy = false, pairMatch = null) }
            }
        }
    }

    private fun switchTo(link: Link) {
        endOfThisPc()
        connect(link)
        _state.update {
            UiState(link = link, links = store.all(), screen = Screen.Home, notice = it.noticeAfter(null), appLock = it.appLock, reminders = it.reminders, theme = it.theme,
                calendar = it.calendar, model = null, workspaceId = 0, useKnowledgeBase = it.useKnowledgeBase, useWebSearch = it.useWebSearch, queue = questions.forPc(link.id)).withKept(prefs, link.id)
        }
        prefs.model = null
        prefs.workspaceId = 0
        refreshAll()
        if (_state.value.queue.isNotEmpty()) waitForPc()
    }

    fun addPc() = _state.update { it.copy(screen = Screen.Pair, scanned = null, notice = null) }

    fun switchPc(id: String) {   // the PC in use already: only Today (a switch to itself forgot its chosen workspace and its kept deadlines)
        val link = store.all().firstOrNull { it.id == id }?.takeIf { id != _state.value.link?.id } ?: return go(Screen.Home)
        store.select(id).also { dismissNotice() }   // picked by the user: a notice of the PC before is done
        switchTo(link)
    }

    private fun forgetCurrent() {
        val id = _state.value.link?.id ?: return
        removePc(id)
    }

    fun removePc(id: String) {
        val inUse = id == _state.value.link?.id
        if (inUse) endOfThisPc()
        store.remove(id)
        questions.removePc(id)
        prefs.forgetWorkspaces(id)
        // another PC than the one in use: what runs for that one goes on
        if (!inUse) return _state.update { it.copy(links = store.all()) }
        val next = store.current()
        if (next != null) {
            store.select(next.id)
            switchTo(next)
        } else {
            api = null
            _state.update { UiState(notice = it.notice, appLock = it.appLock, reminders = it.reminders, theme = it.theme, calendar = it.calendar, useKnowledgeBase = it.useKnowledgeBase, useWebSearch = it.useWebSearch) }
        }
    }

    // ---- loading

    fun refreshAll(): Unit = request(again = ::refreshAll) { a ->
        val hello = checkedHello(a)
        if (!hello.signedIn) {
            _state.update { it.copy(notice = it.noticeAfter(Notice(Problem.NOT_SIGNED_IN))) }
            return@request
        }
        val list = a.workspaces()
        _state.update { it.withWorkspaces(list) }
        _state.value.link?.let { prefs.keepWorkspaces(it.id, list) }
        sendWaiting()
        coroutineScope {
            launch { loadDashboard(a) }
            launch { optional { a.models() }?.let { m -> _state.update { it.copy(models = m) } } }
            launch { loadRecent(a, list) }
        }
    }

    private suspend fun loadDashboard(a: StarkApi) {
        val home = optional { a.home() }
        val count = optional { a.inboxCount() }
        val deadlines = optional { a.deadlines() }
        // counted for today on this phone, as the Today header (#668)
        _state.update { it.withDashboard(home, count, deadlines?.deadlines) }
        if (deadlines != null) {
            prefs.cachedDeadlines = openDeadlines(deadlines.deadlines)
            DeadlinesWidget.update(getApplication())
        }
    }

    /** the newest chats: of the chosen workspace always, and of the newest others (UiTypes.kt, recentSources; #672) */
    private suspend fun loadRecent(a: StarkApi, workspaces: List<Workspace>) {
        val chosen = _state.value.workspace?.id
        val lists = coroutineScope { recentSources(workspaces, chosen).map { ws -> async { ws to optional { a.chats(ws.id) } } }.awaitAll() }
        _state.update { it.withChats(lists, chosen) }
    }

    // ---- navigation

    fun go(screen: Screen) {
        _state.update { it.copy(screen = screen, notice = null) }
        when (screen) {
            Screen.Deadlines -> loadDeadlines()
            Screen.ThisPc, Screen.Privacy -> refreshPc()
            Screen.Workspaces, Screen.Home, Screen.Documents -> if (!_state.value.workspacesRead) refreshAll()
            else -> Unit
        }
    }

    private fun loadDeadlines(): Unit = request(again = ::loadDeadlines) { a -> loadDashboard(a) }

    fun openWorkspace(ws: Workspace) {
        _state.update { it.copy(screen = Screen.Chats(ws), chats = null) }
        refreshChats(ws)
    }

    fun refreshChats(ws: Workspace): Unit = request(again = { refreshChats(ws) }) { a -> _state.update { it.copy(chats = a.chats(ws.id)) } }

    fun openChat(ws: Workspace, chat: ChatSummary) {
        val from = _state.value.screen.let { if (it is Screen.Chat) it.from else it }
        _state.update { it.copy(screen = Screen.Chat(ws, chat.id, chat.title, from), lines = emptyList()) }
        readChat(chat.id)
    }

    private fun readChat(chatId: Int): Unit = request(again = { readChat(chatId) }) { a -> loadChat(a, chatId) }

    fun newChat(ws: Workspace) = _state.update { it.copy(screen = Screen.Chat(ws, null, "", it.screen.let { s -> if (s is Screen.Chat) s.from else s }), lines = emptyList()) }
    /** a new chat in the chosen workspace (top bar and drawer); none known yet: the list of workspaces */
    fun startNewChat() = _state.value.newChatPlace?.let(::newChat) ?: go(Screen.Workspaces)

    fun deleteChat(ws: Workspace, chat: ChatSummary) = request { a ->
        a.deleteChat(chat.id)
        _state.update { s -> s.copy(chats = s.chats?.filter { it.id != chat.id }, recent = s.recent.filter { it.chat.id != chat.id }) }
    }

    private suspend fun loadChat(a: StarkApi, chatId: Int) {
        val session = a.session(chatId)
        val lines = session.messages.filter { it.role == "user" || it.role == "assistant" }
            .map { ChatLine(it.role, if (it.content.trim() == STOPPED_MARK) "" else it.content, AnswerSources.from(it.sources), status = it.status, id = it.id, reported = it.reported, report = it.reportGiven) }
        _state.update { s ->
            val screen = s.screen
            if (screen is Screen.Chat && screen.chatId == chatId) s.copy(lines = lines, screen = screen.copy(title = session.title)) else s
        }
    }

    fun dismissNotice() = _state.update { it.copy(notice = null) }
    fun dismissInfo() = _state.update { it.copy(info = null) }

    // ---- choices for asking

    fun setWorkspace(id: Int) {
        prefs.workspaceId = id
        _state.update { it.copy(workspaceId = id) }
        // its chats for the drawer, when they were not read yet (#672)
        api?.takeIf { _state.value.recent.none { r -> r.workspace.id == id } }?.let { a -> viewModelScope.launch { runCatching { _state.value.workspaces?.let { loadRecent(a, it) } } } }
    }

    fun setModel(name: String?) {
        prefs.model = name
        _state.update { it.copy(model = name) }
    }

    fun setKnowledgeBase(on: Boolean) {
        prefs.useKnowledgeBase = on
        _state.update { it.copy(useKnowledgeBase = on) }
    }

    fun setWebSearch(on: Boolean) {
        prefs.useWebSearch = on
        _state.update { it.copy(useWebSearch = on) }
    }

    // ---- asking

    private fun mayAsk(text: String): Boolean {
        if (text.isBlank() || api == null) return false
        if (_state.value.answeringFor != null) {
            _state.update { it.copy(info = Info(R.string.answer_running)) }
            return false
        }
        return true
    }

    /** false: the question was not sent, and the field keeps it */
    fun ask(text: String): Boolean {
        val question = text.trim()
        val screen = _state.value.screen as? Screen.Chat ?: return false
        val a = api ?: return false
        if (!mayAsk(question)) return false
        dictation.sent(question)
        if (waitsForItsChat(screen, question)) return true
        val s0 = _state.value
        val nonce = screen.nonce
        // changes of the chat on the screen, only while it is still the chat of this answer
        fun here(change: (UiState) -> UiState) = _state.update { s -> if ((s.screen as? Screen.Chat)?.nonce == nonce) change(s) else s }
        _state.update {
            it.copy(answeringFor = nonce, stoppingFor = null, notice = null,
                lines = it.lines + ChatLine("user", question) + ChatLine("assistant", "", streaming = true))
        }
        AnswerService.start(getApplication())
        val requestId = newRequestId()
        val now = Asked(a, requestId).also { asked = it }
        // the chat of this question (a new chat gets its number from the PC with the first answer)
        var askedIn: Int? = screen.chatId
        val request = requestFor(screen, question, s0, requestId)
        answer = launchForPc {
            try {
                val chatId = uploads.fresh.sendWith(nonce, request) { r -> a.ask(r, onChat = { id ->
                    now.reached = true
                    askedIn = id
                    if (screen.chatId == null) named(nonce, id)
                }) { sofar ->
                    now.reached = true
                    here { s -> s.copy(lines = s.lines.dropLast(1) + ChatLine("assistant", sofar, streaming = true)) }
                } }
                // the source line and the quotation check are saved with the answer once it is complete
                if ((_state.value.screen as? Screen.Chat)?.nonce == nonce) {
                    runCatching { loadChat(a, chatId) }
                        .onFailure { here { s -> s.copy(lines = s.lines.map { l -> l.copy(streaming = false) }) } }
                }
                runCatching { _state.value.workspaces?.let { loadRecent(a, it) } }
            } catch (e: CancellationException) {
                here { s -> s.copy(lines = s.lines.map { l -> l.copy(streaming = false) }) }
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                if (wasSent(e)) {
                    // the question went to the PC before the connection broke: it is never asked again (and not kept
                    // as a new question). The PC finishes and saves the answer on its own; the chat is read again from
                    // the PC as soon as it can be reached (settleSent).
                    keep(screen, request, sent = true, sentIn = askedIn)
                    here { s ->
                        val lines = if (s.lines.isEmpty()) s.lines else s.lines.dropLast(1) + s.lines.last().copy(streaming = false, waiting = true)
                        s.copy(lines = lines)
                    }
                    _state.update { it.copy(hello = null) }
                    waitForPc()
                } else if (!now.reached && keepsForLater(e)) {
                    val kept = keep(screen, request)
                    // the question waits on the phone (keep); the chat stays open and shows it as waiting (#572)
                    here { s -> s.copy(lines = s.lines.dropLast(2)) }
                    if (kept == QuestionQueue.Added.KEPT) {
                        _state.update { it.copy(hello = null, info = Info(R.string.queue_saved)) }
                        waitForPc()
                    } else {
                        // why it was not kept; the question goes back into the field
                        _state.update { it.copy(hello = null, notice = notKept(kept), draft = question, draftFor = nonce) }
                    }
                } else {
                    failed(e)
                    here { s ->
                        val lines = if (s.lines.isEmpty()) s.lines else s.lines.dropLast(1) + s.lines.last().copy(streaming = false, failed = true)
                        s.copy(lines = lines)
                    }
                }
            } finally {
                // (the next PC may have an answer of its own by now)
                _state.update { if (it.answeringFor == nonce) it.copy(answeringFor = null, stoppingFor = null) else it }
                if (_state.value.answeringFor == null) AnswerService.stop(getApplication())
            }
        }
        return true
    }

    fun stop() {
        _state.update { it.copy(stoppingFor = it.answeringFor) }
        answer?.let { asked?.stop(viewModelScope, it) }
    }

    // ---- questions that wait for the PC

    /**
     * Keeps a question on the phone. sent: the question went to the PC already (in the chat sentIn, when known); it is
     * kept only so that its answer is fetched later.
     */
    private fun keep(screen: Screen.Chat, request: ChatRequest, sent: Boolean = false, sentIn: Int? = null): QuestionQueue.Added {
        val link = _state.value.link ?: return QuestionQueue.Added.NOT_WRITTEN
        val q = QueuedQuestion(
            id = UUID.randomUUID().toString(), pcId = link.id, workspaceId = request.workspaceId, workspaceName = screen.workspace.name,
            chatId = sentIn ?: request.chatId, text = request.message, model = request.model, useKnowledgeBase = request.useKnowledgeBase, useWebSearch = request.useWebSearch,
            language = request.language, askedAt = System.currentTimeMillis(), sent = sent, newChat = screen.nonce.takeIf { request.chatId == null },
        )
        val added = questions.add(q)
        // a new chat that is still open shows it (#572, tablet round 14 Dec 2026: it closed, and Home showed the question)
        if (added == QuestionQueue.Added.KEPT) _state.update { s -> s.copy(queue = questions.forPc(link.id),
            screen = (s.screen as? Screen.Chat)?.takeIf { !sent && it.nonce == screen.nonce && it.chatId == null }?.let { it.copy(kept = it.kept + q.id) } ?: s.screen) }
        return added
    }

    /** The PC named the number of the new chat with this mark: for its other waiting questions and for the open screen */
    private fun named(mark: Long, chatId: Int) {
        if (chatId <= 0 || !questions.named(mark, chatId)) return
        _state.update { s ->
            val open = (s.screen as? Screen.Chat)?.takeIf { it.nonce == mark && it.chatId == null }
            s.copy(queue = s.link?.let { questions.forPc(it.id) }.orEmpty(), screen = open?.copy(chatId = chatId) ?: s.screen)
        }
    }

    /**
     * A question asked in a new chat while a waiting one of that chat is on its way and the PC has not named the chat yet:
     * sent now, it would open a second chat. It waits behind the other one and is sent next (sendWaiting).
     */
    private fun waitsForItsChat(screen: Screen.Chat, question: String): Boolean {
        val s = _state.value
        if (screen.chatId != null || s.queue.none { it.id == s.queueSending && it.newChat == screen.nonce }) return false
        return keep(screen, requestFor(screen, question, s)) == QuestionQueue.Added.KEPT
    }

    private fun requestFor(screen: Screen.Chat, question: String, s: UiState, requestId: String? = null) =
        ChatRequest(screen.workspace.id, screen.chatId, question, language = Locale.getDefault().language, model = s.model?.takeIf { it in s.models },
            useKnowledgeBase = s.useKnowledgeBase, useWebSearch = s.useWebSearch && s.offersWebSearch, requestId = requestId)

    fun cancelQueued(id: String) {
        if (_state.value.queueSending == id) return      // on its way already: the answer comes as usual
        questions.remove(id)
        _state.update { s -> s.copy(queue = s.link?.let { questions.forPc(it.id) }.orEmpty()) }
    }

    /** "Send again" on a failed question: by the user's hand only; it is sent once, as soon as the PC can be reached */
    fun sendAgain(id: String) {
        questions.sendAgain(id)
        _state.update { s -> s.copy(queue = s.link?.let { questions.forPc(it.id) }.orEmpty()) }
        if (_state.value.hello != null) sendWaiting() else waitForPc()
    }

    fun openAnswered(a: Answered) {
        _state.update { s -> s.copy(answered = s.answered.filter { it.id != a.id }) }
        openChat(a.workspace, ChatSummary(a.chatId, a.question))
    }

    fun dismissAnswered(id: String) = _state.update { s -> s.copy(answered = s.answered.filter { it.id != id }) }

    /**
     * While questions wait and the app is open: asks the PC every half minute whether it can be reached again (only the
     * small hello, to the paired PC); then everything is read again and the questions are sent.
     */
    private fun waitForPc() {
        if (retry?.isActive == true) return
        retry = launchForPc {
            while (isActive && _state.value.queue.any { !it.failed }) {
                delay(RETRY_MS)
                if (_state.value.hello?.signedIn == true) {
                    sendWaiting()
                    flushing?.join()
                    // the PC was still starting when its workspaces were asked for
                    val s = _state.value
                    if (!s.workspacesRead && s.hello != null && s.queue.none { !it.failed }) refreshAll()
                    continue
                }
                val a = api ?: break
                // nobody is signed in on the PC yet: asked again quietly, without its notice every half minute
                val hello = runCatching { a.hello() }.getOrNull()?.takeIf { it.signedIn } ?: continue
                _state.update { it.copy(hello = hello, notice = it.noticeAfter(null), silent = false, engineDown = false, tooManyTries = false) }
                refreshAll()
            }
        }
    }

    /** Sends the waiting questions of this PC, one after the other; stops when the PC cannot be reached again */
    private fun sendWaiting() {
        val link = _state.value.link ?: return
        if (flushing?.isActive == true) return
        if (questions.forPc(link.id).none { !it.failed }) return
        flushing = launchForPc {
            if (!settleSent(link)) return@launchForPc
            val tried = mutableSetOf<String>()
            while (true) {
                // one answer at a time: the PC's model is busy while another answer is coming in
                while (_state.value.answeringFor != null) delay(1_000)
                val a = api ?: break
                if (_state.value.link?.id != link.id) break
                // read again right before it is sent: cancelled meanwhile, or its new chat got a number by the one before it.
                // Never one that was sent already (QuestionQueue.toSend)
                val q = questions.toSend(link.id).firstOrNull { tried.add(it.id) } ?: break
                _state.update { it.copy(queueSending = q.id) }
                var chatId = q.chatId ?: 0
                var starting = false
                try {
                    val request = ChatRequest(q.workspaceId, q.chatId, q.text, language = q.language, model = q.model,
                        useKnowledgeBase = q.useKnowledgeBase, useWebSearch = q.useWebSearch && _state.value.offersWebSearch)
                    // stored as "sending" first: a question that went out is never sent again on its own
                    val outcome = questions.send(q) {
                        try {
                            chatId = a.ask(request, onChat = { id -> if (q.chatId == null) q.newChat?.let { named(it, id) } }) { }
                            QuestionQueue.Outcome.ANSWERED
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            when {
                                wasSent(e) -> QuestionQueue.Outcome.INTERRUPTED      // failed; "Send again" by hand
                                staysWaiting(e) -> {
                                    starting = (e as? ApiException)?.problem == Problem.NOT_READY
                                    QuestionQueue.Outcome.NOT_SENT
                                }
                                else -> QuestionQueue.Outcome.REFUSED
                            }
                        }
                    }
                    _state.update { it.copy(queue = questions.forPc(link.id)) }
                    if (outcome == QuestionQueue.Outcome.INTERRUPTED || outcome == QuestionQueue.Outcome.NOT_SENT) {
                        // a PC that is only starting is still there
                        if (!starting) _state.update { it.copy(hello = null) }
                        waitForPc()
                        break
                    }
                    if (outcome == QuestionQueue.Outcome.ANSWERED) {
                        val ws = _state.value.workspaces?.firstOrNull { it.id == q.workspaceId } ?: Workspace(q.workspaceId, q.workspaceName)
                        // a stream that ended is not yet a whole answer: the PC says what it saved
                        val session = optional { a.session(chatId) }
                        _state.update { s -> s.copy(answered = s.answered + Answered(q.id, ws, chatId, q.text, statusOf(session))) }
                        // the chat that is open on the screen shows the answer at once; a new chat it was asked in becomes that chat
                        _state.update { s -> (s.screen as? Screen.Chat)?.takeIf { q.id in it.kept }?.let { sc -> s.copy(screen = sc.copy(chatId = sc.chatId ?: chatId, kept = sc.kept - q.id)) } ?: s }
                        val open = _state.value.screen as? Screen.Chat
                        if (open != null && open.chatId == chatId && _state.value.answeringFor == null) runCatching { loadChat(a, chatId) }
                    }
                } finally {
                    _state.update { if (it.queueSending == q.id) it.copy(queueSending = null) else it }
                }
            }
            runCatching { _state.value.workspaces?.let { loadRecent(a = api ?: return@runCatching, workspaces = it) } }
        }
    }

    /**
     * The questions that went to the PC while the connection broke (Problem.SENT): when the PC can be reached again, the
     * open chat is read again from the PC, which finished and saved the answer on its own, and the home screen offers the
     * chat like an answered waiting question. Nothing is sent again. false: the PC cannot be reached yet (they wait).
     */
    private suspend fun settleSent(link: Link): Boolean {
        val sent = questions.sentTo(link.id)
        if (sent.isEmpty()) return true
        val a = api ?: return false
        try {
            a.hello()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            currentCoroutineContext().ensureActive()
            noHello(e)
            waitForPc()
            return false
        }
        for (q in sent) {
            val chatId = q.chatId
            // the PC has it when it is in its chat. Without a chat (the connection broke before the PC named it) or not in
            // it, it stays, as interrupted: it must not vanish without a word
            var session: Session? = null
            val there = if (chatId == null) false else {
                session = runCatching { a.session(chatId) }.getOrElse { e -> if (e is CancellationException) throw e else null }
                session == null || session.messages.any { it.role == "user" && it.content.trim() == q.text.trim() }
            }
            if (!there) {
                questions.markInterrupted(q.id)
                _state.update { it.copy(queue = questions.forPc(link.id)) }
                continue
            }
            questions.remove(q.id)
            val ws = _state.value.workspaces?.firstOrNull { it.id == q.workspaceId } ?: Workspace(q.workspaceId, q.workspaceName)
            _state.update { s ->
                s.copy(queue = questions.forPc(link.id), answered = if (chatId != null) s.answered + Answered(q.id, ws, chatId, q.text, statusOf(session)) else s.answered)
            }
            val open = _state.value.screen as? Screen.Chat
            if (chatId != null && open != null && open.chatId == chatId && _state.value.answeringFor == null) runCatching { loadChat(a, chatId) }
        }
        return true
    }

    // ---- sending documents and photos

    internal val uploads = PhoneUploads(_state, api = { api }, scope = viewModelScope, watch = { launchForPc(it) }, onRead = { loadDashboard(it) }) { a, e ->
        if (a === api) failed(e) else _state.update { it.copy(notice = it.noticeAfter(Notice((e as? ApiException)?.problem ?: Problem.UNREACHABLE))) }
    }
    fun upload(ws: Workspace, fileName: String, body: RequestBody, chat: Long? = null, onDone: () -> Unit = {}) = uploads.send(ws, fileName, body, chat, onDone)
    fun cancelUpload() = uploads.cancel()

    // ---- dictation (PhoneDictation.kt); reports of answers (AnswerReports.kt)

    internal val dictation = PhoneDictation(_state, api = { api }, phoneLanguages = { PhoneLanguages.of(getApplication()) }, launch = { launchForPc(it) }, failed = { failed(it) })
    internal val reports = AnswerReports(_state, api = { api }, launch = { launchForPc(it) }, failed = { failed(it) }, reread = { a, chat -> loadChat(a, chat) })
    fun transcribe(audio: ByteArray, fileName: String, mime: String) = dictation.transcribe(audio, fileName, mime)

    // ---- shared from another app

    /** To ask about shared text: Today opens a new chat with it in the field, for a question about it (nothing is sent yet) */
    fun sharedText(text: String) {
        if (_state.value.link == null) {
            _state.update { it.copy(info = Info(R.string.share_not_paired)) }
            return
        }
        if ((_state.value.screen as? Screen.Chat)?.chatId != null || _state.value.screen !is Screen.Chat) go(Screen.Home)   // an open new chat takes it itself
        _state.update { it.copy(draft = text.take(SharedFiles.MAX_TEXT), draftFor = null, info = if (it.newChatPlace == null && it.screen !is Screen.Chat) Info(R.string.share_waits) else it.info) }
    }

    fun draftTaken() = _state.update { it.copy(draft = null, draftFor = null) }

    /** a short word on the screen (a toast, which TalkBack reads) */
    fun say(@StringRes text: Int) = _state.update { it.copy(info = Info(text)) }

    fun show(problem: Problem) = _state.update { it.copy(notice = Notice(problem)) }

    fun refuseShared() = _state.update { it.copy(info = Info(R.string.share_refused)) }

    // ---- deadlines

    // the card moves only after the PC agreed (moving it first and back left a refused one above the visible list)
    fun setDone(d: Deadline, done: Boolean) = request { a ->
        try {
            a.setDeadlineDone(d.key, done)
        } catch (e: Exception) {
            runCatching { loadDashboard(a) }        // the PC is the authority
            throw e
        }
        _state.update { s -> s.copy(deadlines = s.deadlines?.map { if (it.key == d.key) it.copy(done = done) else it }) }
        prefs.cachedDeadlines = openDeadlines(_state.value.deadlines.orEmpty())
        DeadlinesWidget.update(getApplication())
    }

    // ---- this PC

    fun refreshPc(): Unit = request(again = ::refreshPc) { a ->
        // a PC with the first phone link (StarkLLM before the levels) has no status page: the screen shows what it knows
        val pc = try {
            a.pcStatus()
        } catch (e: ApiException) {
            if (e.problem != Problem.SERVER) throw e
            null
        }
        if (pc != null) _state.update { it.copy(pc = pc, hello = it.hello?.copy(level = pc.level)) }
        optional { a.engineStatus() }?.let { e -> _state.update { it.copy(engine = e) } }
    }

    /** runs after the fingerprint was confirmed on the phone (ThisPcScreen) */
    fun runAction(name: String) {
        val a = api ?: return
        launchForPc {
            _state.update { it.copy(actionRunning = name, notice = null, info = null) }
            try {
                val r = a.action(name)
                _state.update { it.copy(info = Info(actionText(name, r.ok))) }
                if (name != "go-offline") runCatching { _state.update { it.copy(pc = a.pcStatus()) } }
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                currentCoroutineContext().ensureActive()
                failed(e)
            } finally {
                _state.update { it.copy(actionRunning = null) }
            }
        }
    }

    // ---- settings of the phone

    /**
     * The app lock changes only after the person confirmed it: switched on, so nobody is locked out by a sensor that
     * does not work; switched off, so whoever holds the open phone cannot take the lock away.
     */
    fun changeAppLock(on: Boolean, confirm: (onOk: () -> Unit) -> Unit) = confirm { setAppLock(on) }

    // internal: the tests switch it without the confirmation
    internal fun setAppLock(on: Boolean) {
        prefs.appLock = on
        _state.update { it.copy(appLock = on) }
        DeadlinesWidget.update(getApplication())      // the widget shows only a count while the lock is on
    }

    fun setTheme(id: String) {
        prefs.theme = id
        _state.update { it.copy(theme = id) }
    }

    fun setCalendar(choice: CalendarChoice) {
        prefs.calendar = choice
        _state.update { it.copy(calendar = choice) }
        DeadlinesWidget.update(getApplication())      // the widget shows dates too
    }

    fun introDone() {
        prefs.introSeen = true
        _state.update { it.copy(introSeen = true) }
    }

    fun setReminders(on: Boolean) {
        prefs.reminders = on
        _state.update { it.copy(reminders = on) }
        if (on) Reminders.schedule(getApplication()) else Reminders.cancel(getApplication())
    }

    /** After the end of the process the screen that was open is open again (ScreenRestore.kt); a new model takes it once */
    fun restoreScreen(saved: String?) = restore.take(saved, _state.value.link?.id)?.let { s ->
        if (s is Screen.Chat) { _state.update { it.copy(screen = s, lines = emptyList()) }; s.chatId?.let(::readChat) } else if (s is Screen.Chats) openWorkspace(s.workspace) else go(s)
    }

    // ---- back

    /** false: nothing to go back to (the system closes the app) */
    fun back(): Boolean {
        val s = _state.value
        when (val screen = s.screen) {
            // the answer goes on (as in the PC's app): the chat shows it when it is opened again
            is Screen.Chat -> {
                when (val from = screen.from) {
                    is Screen.Chats -> {
                        _state.update { it.copy(screen = from) }
                        refreshChats(from.workspace)
                    }
                    else -> _state.update { it.copy(screen = from) }
                }
            }
            is Screen.Chats -> _state.update { it.copy(screen = Screen.Workspaces) }
            Screen.Workspaces, Screen.Deadlines, Screen.ThisPc, Screen.Settings, Screen.Guide, Screen.Documents, Screen.Privacy ->
                _state.update { it.copy(screen = if (it.link == null) Screen.Pair else Screen.Home) }   // Settings before pairing
            Screen.Pair -> when {
                s.scanned != null -> cancelPairing()
                s.link != null -> _state.update { it.copy(screen = Screen.Home, notice = null) }   // "not a pairing code" stays on the pairing page
                else -> return false
            }
            Screen.Home -> return false
        }
        return true
    }
}
