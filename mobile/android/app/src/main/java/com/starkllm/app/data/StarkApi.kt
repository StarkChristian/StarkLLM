package com.starkllm.app.data

import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.put
import okhttp3.Call
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okio.BufferedSink
import java.io.IOException
import java.io.InputStreamReader
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.SocketTimeoutException
import java.security.cert.CertificateException
import javax.net.ssl.SSLException

/**
 * Why a request failed, in words the screens can show (strings.xml). removesPairing: the phone forgets the PC. Only the
 * paired PC itself can say that, over the pinned connection with the phone's token ("not-paired"); a device with
 * another certificate (WRONG_PC) cannot, or anyone in the Wi-Fi could unpair the phone.
 */
enum class Problem(val removesPairing: Boolean = false) {
    UNREACHABLE, WRONG_PC, CODE_CLOSED, WRONG_CODE, TOO_MANY_DEVICES, UNPAIRED(removesPairing = true), PC_OFFLINE, NOT_SIGNED_IN, NOT_ALLOWED, AWAY_OFF, PAIR_AT_HOME, UNREACHABLE_AWAY, SERVER,
    /**
     * The connection broke after the request had (at least partly) gone to the PC: a question, an upload. It is never
     * sent a second time (the PC may have it and finishes a question on its own); the app looks again later.
     */
    SENT,
    /** the PC took a read and then said nothing for too long, twice: it is there, and busy. What is shown stays. */
    NO_ANSWER,
    /** the file could not be read on the phone, and: because the phone's storage is full */
    FILE_UNREADABLE, NO_SPACE,
    /** more than the PC takes (100 MB) */
    TOO_LARGE,
    /** the PC is there and refused for now: its engine is still starting or stopped */
    NOT_READY,
    /** the PC is there and does not take this device for about 10 minutes: too many wrong tries came from it (429) */
    TOO_MANY_TRIES,
    /** StarkLLM on the PC is locked (Windows Hello / Touch ID): it answers again once it is unlocked there */
    PC_LOCKED,
    /** pairing: refused on the computer; nobody clicked "Allow" there in time; another phone is being paired right now */
    PAIR_REFUSED, PAIR_TIMEOUT, PAIR_BUSY;

    /** a question for a PC like this is kept on the phone when it is asked */
    val keepsForLater: Boolean get() = this == UNREACHABLE || this == UNREACHABLE_AWAY || this == PC_OFFLINE

    /**
     * a question that waits already goes on waiting: the PC does not have it, and this passes (its engine is starting,
     * nobody is signed in there, the phone is in another Wi-Fi where something else has the PC's address)
     */
    val staysWaiting: Boolean get() = keepsForLater || this == NOT_READY || this == TOO_MANY_TRIES || this == NOT_SIGNED_IN || this == WRONG_PC || this == AWAY_OFF || this == PC_LOCKED
}

/** How often the PC was silent while it answered one read: it is asked twice */
internal class Silence {
    private var times = 0
    fun again(): Boolean = ++times < 2
}

/** what became of a report of an answer (StarkApi.reportAnswer) */
enum class Reported { DONE, PC_CANNOT, GONE }

class ApiException(val problem: Problem, val detail: String = "", val why: AwayWhy? = null) : IOException("$problem $detail")

/**
 * Why the way away from home did not reach the PC, where the relay's answer tells it (item 18 of the stability list):
 * the top bar says it next to "Not reachable". null: not known (nothing answered in time).
 */
enum class AwayWhy { PC_NOT_ONLINE, NO_INTERNET, RELAY_DOWN }

/** what the relay's own failure says (RelaySocket.connect): 404 or 4504 the PC, a name not found the phone's internet */
internal fun awayWhy(e: Throwable?): AwayWhy? {
    val chain = generateSequence(e) { it.cause }.take(8).toList()
    val closed = chain.filterIsInstance<RelayClosedException>().firstOrNull()
    return when {
        chain.isEmpty() -> null
        closed != null && (closed.status == 404 || closed.status == RELAY_PC_DID_NOT_OPEN) -> AwayWhy.PC_NOT_ONLINE
        closed != null && closed.status >= 500 -> AwayWhy.RELAY_DOWN
        chain.any { it is java.net.UnknownHostException } -> AwayWhy.NO_INTERNET
        chain.any { it is java.net.ConnectException || it is java.net.NoRouteToHostException } -> AwayWhy.RELAY_DOWN
        else -> null
    }
}

private val JSON_TYPE = "application/json".toMediaType()
const val DEVICE_HEADER = "X-StarkLLM-Device"
private const val HELLO = "/phone/v1/hello"
private const val DIRECT_RETRY_MS = 2 * 60_000L     // a direct way that failed is tried again after this (or a network change)
private const val KEY_RENEW_MS = 3 * 60_000L         // a new key is asked for when the one in use expires within this
/** the relay gives the PC 10 s to take a phone (relay/server.js, pcWaitMs): the phone waits that and a little more */
internal const val RELAY_CONNECT_S = 12L

/** requests that do the same when they arrive twice: they may go to the next address even after they were sent */
private val RESENDABLE = setOf("GET", "HEAD", "PUT", "DELETE")

/**
 * Whether a request that failed may go to the next address (or once more): always when nothing of its body was written
 * yet (the failure was in the name lookup, the connection, the TLS handshake, the pinning, the direct way's 68 bytes or
 * the relay channel, all before the first byte of the body); after that only a request that does the same twice.
 */
internal fun mayResend(method: String, bodyStarted: Boolean): Boolean = !bodyStarted || method in RESENDABLE

/**
 * The body of one try of a request, which notes when OkHttp begins to write it: from then on the PC may have the
 * request. All ways (home, direct, relay) write the body only after their connection and the TLS handshake are done.
 */
internal class SendingBody(private val inner: RequestBody) : RequestBody() {
    @Volatile var started = false
        private set

    override fun contentType() = inner.contentType()
    override fun contentLength() = inner.contentLength()
    // OkHttp must not write it a second time on its own either (retryOnConnectionFailure is off as well, Pinning.kt)
    override fun isOneShot() = true

    override fun writeTo(sink: BufferedSink) {
        started = true
        inner.writeTo(sink)
    }
}

/** Reads the answer to a request the PC already has: a connection that breaks now is SENT, never a reason to send again */
private inline fun <T> afterSent(block: () -> T): T = try {
    block()
} catch (e: ApiException) {
    throw e
} catch (e: IOException) {
    throw ApiException(Problem.SENT, e.message.orEmpty())
}

/**
 * StarkLLM on the paired PC, through its phone link (desktop/phonelink.js). Tries the PC's addresses in turn (the one
 * that answered last first), always over the pinned TLS connection. Away from home: directly when the PC offers a way
 * that works ([Direct]), else through the relay; a direct way that fails falls back to the relay at once.
 */
class StarkApi(
    private val addresses: List<String>,
    private val port: Int,
    fingerprint: String,
    private val token: String?,
    base: OkHttpClient = OkHttpClient(),
    private val onAddressWorked: (String) -> Unit = {},
    relayUrl: String? = null,
    relayId: String? = null,
    /** called when the way to the PC changes: home network, directly (away from home) or through the relay */
    private val onRouteChanged: (Route) -> Unit = {},
    /** the user's calendar, asked for each request: the PC writes the dates of its answers in it */
    private val calendar: () -> CalendarChoice = { CalendarChoice.AUTO },
    /** the longest silence of the PC while it answers a read and during the TLS handshake (tests make it short) */
    private val silenceMs: Long = READ_SILENCE_MS,
    /** the PC's next certificate fingerprint, announced on an earlier hello (PinRollover) */
    nextPin: String? = null,
    /** called when a hello changed the pins: the link keeps them (LinkStore.updatePins) */
    private val onPinsChanged: (Pins) -> Unit = {},
    /** the shared relay id this phone had before the PC gave it one of its own (RelayIds.kt) */
    relayIdBefore: String? = null,
    /** the relay changed (hello named the phone's own id or a relay for a pairing without one, or the move ended): to be kept */
    private val onRelayIds: (url: String, current: String, before: String?) -> Unit = { _, _, _ -> },
    /** the home addresses did not answer and the way away from home is tried now (the top bar says so) */
    private val onTryingAway: () -> Unit = {},
) {
    @Volatile private var pins = Pins(fingerprint, nextPin)
    private val client = Pinning.client({ pins }, base, silenceMs)
    // away from home: the same pinned TLS, over a WebSocket to the StarkLLM relay (RelaySocket.kt)
    // the relay of the pairing; a pairing without one may be given one in hello (relay_url, RelayIds.kt relayToTake)
    private val pairedRelayUrl = relayUrl
    private val relayBase = base
    @Volatile private var relayIds: RelayIds? = relayId?.takeIf { Relay.validUrl(relayUrl) && Relay.ID.matches(it) }
        ?.let { id -> RelayIds(id, relayIdBefore?.takeIf(Relay.ID::matches), onChange = { now, before -> onRelayIds(relayUrl!!, now, before) }) }
    @Volatile private var relayClient: OkHttpClient? = relayIds?.let { relayClientFor(relayUrl!!, it) }

    private fun relayClientFor(url: String, ids: RelayIds): OkHttpClient = client.newBuilder()
        .dns(Relay.dns)
        .proxy(java.net.Proxy.NO_PROXY)
        .socketFactory(RelaySocketFactory(url, ids, relayBase.newBuilder().pingInterval(20, java.util.concurrent.TimeUnit.SECONDS).build()))
        .connectTimeout(RELAY_CONNECT_S, java.util.concurrent.TimeUnit.SECONDS)
        .addNetworkInterceptor { chain -> chain.proceed(chain.request()).also { answered(chain.connection()?.socket(), it) } }
        .build()

    /** the PC's answer on a relay connection may end the move to this phone's own relay id (RelayIds.kt) */
    private fun answered(tls: java.net.Socket?, response: Response) {
        val ids = relayIds ?: return
        val id = RelayUnder.of(tls)?.openedWith ?: return
        if (id == ids.current) shedOldRelay = false
        if (ids.before == null) return
        val wrongDevice = response.code == 403 && runCatching { response.peekBody(4096).string().contains("\"wrong-device\"") }.getOrDefault(false)
        ids.answered(id, response.code, wrongDevice)
        if (ids.before == null) shedOldRelay = false
    }

    /**
     * hello named a new relay id while a connection on the old one was busy: that connection goes back to the pool after
     * its answer. Until an answer comes on the new id, each relay request first closes the idle ones, so it is not reused.
     */
    @Volatile private var shedOldRelay = false
    // away from home, directly (Direct.kt): the same pinned TLS over a direct connection, when the PC offered one that worked
    @Volatile private var direct: DirectPlan? = null
    @Volatile private var directClient: OkHttpClient? = null
    @Volatile private var directTriedAt = 0L
    @Volatile private var directBusy = false
    private val background = java.util.concurrent.Executors.newSingleThreadExecutor { r -> Thread(r, "starkllm-direct").apply { isDaemon = true } }

    private fun clientFor(address: String): OkHttpClient? = when (address) {
        WAY_RELAY -> relayClient
        WAY_DIRECT -> directClient
        else -> client
    }

    /**
     * For reads: a PC that took the request and is silent is given up after [silenceMs] between two pieces of its answer
     * (not over the whole of it). Questions, uploads and dictation (POST) keep five minutes: there the model works.
     */
    private fun reading(c: OkHttpClient): OkHttpClient = c.newBuilder().readTimeout(silenceMs, java.util.concurrent.TimeUnit.MILLISECONDS).build()

    @Volatile private var lastHomeTry = 0L

    /** true when the last answer came through the relay (the phone is away from home) */
    val viaRelay: Boolean get() = current == WAY_RELAY
    /** the way the last answer came */
    val route: Route get() = when (current) {
        WAY_RELAY -> Route.RELAY
        WAY_DIRECT -> Route.DIRECT
        else -> Route.HOME
    }
    @Volatile private var current: String? = null

    constructor(link: Link, base: OkHttpClient = OkHttpClient(), onAddressWorked: (String) -> Unit = {}, onRouteChanged: (Route) -> Unit = {},
        calendar: () -> CalendarChoice = { CalendarChoice.AUTO }, onPinsChanged: (Pins) -> Unit = {}, onRelayIds: (String, String, String?) -> Unit = { _, _, _ -> },
        onTryingAway: () -> Unit = {}) :
        this(link.addresses, link.port, link.fingerprint, link.token, base, onAddressWorked, link.relayUrl, link.relayId, onRouteChanged, calendar,
            nextPin = link.nextPin, onPinsChanged = onPinsChanged, relayIdBefore = link.relayIdBefore, onRelayIds = onRelayIds, onTryingAway = onTryingAway)

    /** the pins in use now (after a hello may have changed them) */
    val currentPins: Pins get() = pins

    /**
     * After a hello answered 200: over the current pin it may announce or withdraw the next certificate; over nextPin,
     * with this phone's token, it makes nextPin the pin (PinRollover).
     */
    private fun noteHello(res: Response, hello: Hello) {
        val seen = res.request.tag(Reached::class.java)?.certificate ?: return
        val changed = synchronized(this) {
            val before = pins
            val after = PinRollover.afterAnswer(before, seen, res.code, token != null, hello)
            if (after == before) return
            pins = after
            before.pin != after.pin
        }
        // a connection made on the old certificate is not used again once the new one is the pin
        if (changed) runCatching { client.connectionPool.evictAll() }
        onPinsChanged(pins)
    }

    private fun url(address: String, path: String) = "https://${when (address) {
        WAY_RELAY -> Relay.HOST
        WAY_DIRECT -> Direct.HOST
        else -> address
    }}:$port$path"

    private fun arrived(address: String) {
        if (current == address) return
        val before = route
        current = address
        if (address != WAY_RELAY && address != WAY_DIRECT) onAddressWorked(address)
        if (route != before) onRouteChanged(route)
    }

    /** The phone's network changed (Wi-Fi <-> mobile data): the direct way is found again, the home addresses come first. */
    fun networkChanged() {
        dropDirect()
        directTriedAt = 0L
        lastHomeTry = 0L
        if (current == WAY_DIRECT) current = null
        runCatching { client.connectionPool.evictAll() }
    }

    private fun dropDirect() {
        direct = null
        directClient = null
        directTriedAt = System.currentTimeMillis()
    }

    // after an answer through the relay: ask the PC for a direct way, in the background (the answer is not delayed)
    private fun maybeGoDirect() {
        if (relayClient == null || directClient != null || directBusy || System.currentTimeMillis() - directTriedAt < DIRECT_RETRY_MS) return
        directBusy = true
        directTriedAt = System.currentTimeMillis()
        background.execute {
            try {
                goDirect()
            } catch (e: Exception) {
                // the relay stays the way
            } finally {
                directBusy = false
            }
        }
    }

    private fun offer(viaWay: String): DirectOffer? {
        val c = clientFor(viaWay) ?: return null
        return c.newCall(build(viaWay, "POST", "/phone/v1/direct/offer", "{}".toRequestBody(JSON_TYPE))).execute().use { res ->
            if (!res.isSuccessful) null else json.decodeFromString(DirectOffer.serializer(), res.body.string())
        }
    }

    private fun keyOf(o: DirectOffer) = DirectKey(Direct.decode(o.keyId), Direct.decode(o.key), System.currentTimeMillis() + o.expiresIn * 1000L - 60_000L)

    /** Asks the PC (through the relay) for its direct ways and tries them; the first that answers is used from now on. */
    private fun goDirect(): Boolean {
        val o = offer(WAY_RELAY) ?: return false
        val key = keyOf(o)
        val ways = buildList {
            o.mapped?.let { m -> Direct.literal(m.host)?.takeIf { Direct.allowed(it) && m.port in 1..65535 }?.let { add(DirectWay.Mapped(InetSocketAddress(it, m.port))) } }
            if (o.ipv6) Direct.localIpv6()?.let { add(DirectWay.Ipv6(it)) }
            if (o.udp) add(DirectWay.Udp4(UdpEndpoint.stunServer()))
        }
        for (way in ways) {
            val plan = DirectPlan(way, key, udpSignal = ::udpSignal, signal = ::signal)
            val c = Direct.client(client, plan)
            val hello = runCatching {
                reading(c).newCall(build(WAY_DIRECT, "GET", HELLO, null, Reached())).execute().use { res ->
                    if (res.isSuccessful) json.decodeFromString(Hello.serializer(), res.body.string()).also { noteHello(res, it) } else null
                }
            }.getOrNull()
            if (hello?.via == "direct") {
                direct = plan
                directClient = c
                arrived(WAY_DIRECT)
                return true
            }
        }
        return false
    }

    // the key of the direct way is renewed before it expires, through the way in use
    private fun maybeRenewKey() {
        val plan = direct ?: return
        if (directBusy || plan.key.expiresAt - System.currentTimeMillis() > KEY_RENEW_MS) return
        directBusy = true
        background.execute {
            try {
                offer(WAY_DIRECT)?.let { plan.key = keyOf(it) }
            } catch (e: Exception) {
                // the direct way ends when the key does; then the relay answers
            } finally {
                directBusy = false
            }
        }
    }

    // the IPv6 way: tells the PC (through the relay) this phone's address and port; the PC connects to them now
    private fun signal(local: InetAddress, port: Int): InetSocketAddress {
        val rc = relayClient ?: throw DirectRefusedException("no relay")
        val body = json.encodeToString(PunchRequest.serializer(), PunchRequest(local.hostAddress.orEmpty().substringBefore('%'), port))
        try {
            rc.newCall(build(WAY_RELAY, "POST", "/phone/v1/direct/punch", body.toRequestBody(JSON_TYPE))).execute().use { res ->
                if (!res.isSuccessful) throw DirectRefusedException("punch ${res.code}")
                val a = json.decodeFromString(PunchAnswer.serializer(), res.body.string())
                val host = Direct.literal(a.host)?.takeIf { Direct.isGlobalIpv6(it) && a.port in 1..65535 } ?: throw DirectRefusedException("bad address")
                return InetSocketAddress(host, a.port)
            }
        } catch (e: DirectRefusedException) {
            throw e
        } catch (e: Exception) {
            throw DirectRefusedException(e.message ?: "relay")
        }
    }

    // the UDP way: tells the PC (through the relay) a session id, the key id and this phone's public address and port;
    // the PC answers its own and sends probes now (Udp.kt)
    private fun udpSignal(session: ByteArray, keyId: ByteArray, mine: List<InetSocketAddress>): List<InetSocketAddress> {
        val rc = relayClient ?: throw DirectRefusedException("no relay")
        val req = UdpRequest(
            java.util.Base64.getUrlEncoder().withoutPadding().encodeToString(keyId),
            session.joinToString("") { "%02x".format(it) },
            mine.map { DirectAddress(it.address.hostAddress.orEmpty(), it.port) },
        )
        try {
            rc.newCall(build(WAY_RELAY, "POST", "/phone/v1/direct/udp", json.encodeToString(UdpRequest.serializer(), req).toRequestBody(JSON_TYPE))).execute().use { res ->
                if (!res.isSuccessful) throw DirectRefusedException("udp ${res.code}")
                val a = json.decodeFromString(UdpAnswer.serializer(), res.body.string())
                return a.candidates.mapNotNull { udpCandidate(it.host, it.port) }.take(4).ifEmpty { throw DirectRefusedException("bad address") }
            }
        } catch (e: DirectRefusedException) {
            throw e
        } catch (e: Exception) {
            throw DirectRefusedException(e.message ?: "relay")
        }
    }

    private fun build(address: String, method: String, path: String, body: RequestBody?, reached: Reached? = null): Request =
        Request.Builder().url(url(address, path)).method(method, body).apply {
            if (reached != null) tag(Reached::class.java, reached)
            if (token != null) header(DEVICE_HEADER, token)
            // the ready mark: this phone holds the PC's next certificate fingerprint (PinRollover)
            if (path == HELLO) PinRollover.readyHeader(pins)?.let { header(PinRollover.HEADER, it) }
            header("Accept", "application/json")
            calendar().let { if (it != CalendarChoice.AUTO) header(CalendarChoice.HEADER, it.id) }
        }.build()

    /**
     * Runs the request on the first address that answers with the pinned certificate. Throws ApiException: WRONG_PC when
     * only devices with another certificate answered (none of the PC's addresses is the paired PC now), else UNREACHABLE.
     * A question or an upload goes to the next address only while nothing of it was sent ([mayResend]); a connection
     * that breaks after that throws SENT at once, so that the PC never gets it twice. A PC that takes a read and is
     * silent twice ([silence]) throws NO_ANSWER: another address would meet the same PC.
     */
    private fun execute(method: String, path: String, body: RequestBody? = null, silence: Silence = Silence(), register: (Call) -> Unit = {}): Response {
        // the home addresses first, then the direct way, then the relay (when the PC named one); the way that worked last
        // goes first
        val away = current == WAY_RELAY || current == WAY_DIRECT
        // back home: after a minute away from home the home addresses are tried first again (review M5)
        val homeAgain = away && System.currentTimeMillis() - lastHomeTry > 60_000
        if (homeAgain || !away) lastHomeTry = System.currentTimeMillis()
        val order = routeOrder(addresses, directClient != null, relayClient != null, current, homeAgain)
        var last: Exception? = null
        var relayFailed: Exception? = null      // why the relay did not reach the PC, for the top bar (AwayWhy)
        var otherDevice: SSLException? = null
        for (address in order) {
            val c = (clientFor(address) ?: continue).let { if (method == "GET") reading(it) else it }      // null: the direct way ended in between
            // A question or an upload goes out on a new connection. OkHttp takes one that was used in the last ten seconds
            // without looking at it: when the PC closed it meanwhile (StarkLLM was ended there), the question would be
            // written into it, count as sent, and never have arrived.
            if (method !in RESENDABLE || (address == WAY_RELAY && shedOldRelay)) c.connectionPool.evictAll()
            if (address == WAY_RELAY || address == WAY_DIRECT) onTryingAway()
            val sending = body?.let(::SendingBody)      // a new one for each try: whether this try began to send
            val reached = Reached()
            val call = c.newCall(build(address, method, path, sending, reached))
            register(call)
            try {
                val res = call.execute()
                val refusedAway = res.code == 403 && (address == WAY_RELAY || address == WAY_DIRECT) &&
                    runCatching { res.peekBody(512).string() }.getOrDefault("").let { it.contains("away-off") || it.contains("direct-off") || it.contains("wrong-device") }
                if (refusedAway && address == WAY_DIRECT) {
                    // the PC turned the direct way off (or this phone's away use): the relay decides
                    res.close()
                    dropDirect()
                    last = IOException("direct-off")
                    continue
                }
                if (refusedAway && address != order.last()) {
                    res.close()
                    last = IOException("away-off")
                    continue
                }
                arrived(address)
                if (address == WAY_RELAY) maybeGoDirect()
                if (address == WAY_DIRECT) maybeRenewKey()
                return res
            } catch (e: SSLException) {
                if (call.isCanceled()) throw e
                if (address == WAY_DIRECT) dropDirect()
                stopIfSent(method, sending, e)
                // the certificate is not the pinned one: another device has this address now (another network, a
                // router that gave the address away); nothing was sent to it. The PC may still be at its other address.
                if (isPinMismatch(e)) otherDevice = e else last = e      // or closed during the handshake
            } catch (e: IOException) {
                if (call.isCanceled()) throw e
                localFile(e)?.let { throw ApiException(if (it.noSpace) Problem.NO_SPACE else Problem.FILE_UNREADABLE, it.cause?.message.orEmpty()) }
                last = e
                if (address == WAY_RELAY) relayFailed = e
                // the PC took the read and is silent: asked once more on the same way (a connection that died quietly
                // shows then: the new one is not made, and the next way follows)
                val silent = method == "GET" && reached.pc && e is SocketTimeoutException
                if (silent && !silence.again()) throw ApiException(Problem.NO_ANSWER, e.message.orEmpty())
                if (address == WAY_DIRECT && !silent) dropDirect()
                stopIfSent(method, sending, e)
                // the direct way failed (another network, a router that dropped it): the relay at once, no second try
                if (address == WAY_DIRECT && !silent) continue
                // a read once more on the same address (a connection closed by the PC in between); never a question.
                // Not when nothing answers there at all (refused, or no answer within the connect time): that is the
                // same the second time, and only made the phone say "not reachable" later.
                // The relay's own "no" (the PC is not there, or did not take the phone in its 10 s) is the same too.
                val nobodyThere = e is java.net.ConnectException || (e is SocketTimeoutException && !reached.pc) ||
                    generateSequence<Throwable>(e) { it.cause }.take(8).any { it is RelayClosedException }
                if (method == "GET" && !nobodyThere) {
                    c.connectionPool.evictAll()        // there may be more connections the PC closed
                    val reachedAgain = Reached()
                    val again = c.newCall(build(address, method, path, body, reachedAgain))
                    register(again)
                    try {
                        val res = again.execute()
                        current = address
                        return res
                    } catch (e2: IOException) {
                        if (again.isCanceled()) throw e2
                        if (reachedAgain.pc && e2 is SocketTimeoutException && !silence.again()) throw ApiException(Problem.NO_ANSWER, e2.message.orEmpty())
                        if (address == WAY_DIRECT) dropDirect()
                        last = e2
                    }
                }
            }
        }
        if (otherDevice != null) throw ApiException(Problem.WRONG_PC, otherDevice.message.orEmpty())
        throw ApiException(if (relayClient != null) Problem.UNREACHABLE_AWAY else Problem.UNREACHABLE, last?.message.orEmpty(), awayWhy(relayFailed))
    }

    private fun localFile(e: Throwable) = generateSequence(e) { it.cause }.take(8).filterIsInstance<LocalFileException>().firstOrNull()

    // the PC may have the request already: it is not sent again (to this address or another one)
    private fun stopIfSent(method: String, sending: SendingBody?, e: IOException) {
        if (!mayResend(method, sending?.started == true)) throw ApiException(Problem.SENT, e.message.orEmpty())
    }

    private fun isPinMismatch(e: SSLException) = generateSequence<Throwable>(e) { it.cause }.any { it is CertificateException }

    private fun check(res: Response): Response {
        if (res.isSuccessful) return res
        val text = runCatching { res.body.string() }.getOrDefault("")
        val code = runCatching { ((json.parseToJsonElement(text) as JsonObject)["error"] as JsonPrimitive).contentOrNull }.getOrNull()
        res.close()
        throw ApiException(
            when {
                code == "not-paired" -> Problem.UNPAIRED
                code == "offline" -> Problem.PC_OFFLINE
                code == "pairing-closed" -> Problem.CODE_CLOSED
                code == "wrong-code" -> Problem.WRONG_CODE
                code == "too-many-devices" -> Problem.TOO_MANY_DEVICES
                code == "not-allowed" -> Problem.NOT_ALLOWED
                code == "away-off" -> Problem.AWAY_OFF
                code == "engine-not-ready" -> Problem.NOT_READY
                code == "try-later" -> Problem.TOO_MANY_TRIES
                code == "pair-at-home" -> Problem.PAIR_AT_HOME
                code == "pc-locked" -> Problem.PC_LOCKED
                code == "pairing-refused" -> Problem.PAIR_REFUSED
                code == "pairing-timeout" -> Problem.PAIR_TIMEOUT
                code == "pairing-busy" -> Problem.PAIR_BUSY
                res.code == 401 -> Problem.NOT_SIGNED_IN
                else -> Problem.SERVER
            },
            "${res.code} ${code ?: text.take(200)}",
        )
    }

    private suspend fun <T> get(path: String, serializer: KSerializer<T>, seen: (Response, T) -> Unit = { _, _ -> }): T = withContext(Dispatchers.IO) {
        val silence = Silence()
        fun read(): T {
            val res = check(execute("GET", path, silence = silence))
            return json.decodeFromString(serializer, res.use { it.body.string() }).also { seen(res, it) }
        }
        try {
            read()
        } catch (e: SocketTimeoutException) {
            // silent in the middle of its answer: asked once more
            if (!silence.again()) throw ApiException(Problem.NO_ANSWER, e.message.orEmpty())
            try {
                read()
            } catch (e2: SocketTimeoutException) {
                throw ApiException(Problem.NO_ANSWER, e2.message.orEmpty())
            }
        }
    }

    private suspend fun <T> post(path: String, body: String, serializer: KSerializer<T>): T = withContext(Dispatchers.IO) {
        check(execute("POST", path, body.toRequestBody(JSON_TYPE))).use { afterSent { json.decodeFromString(serializer, it.body.string()) } }
    }

    /**
     * Pairs this phone. The computer holds the request open (up to 2 minutes) until the person there clicks "Allow"; a
     * cancelled coroutine (Cancel on the phone) ends the call, and the computer then stores nothing.
     */
    suspend fun pair(code: String, deviceName: String, earlier: Link? = null, nonce: String? = null): PairResponse = withContext(Dispatchers.IO) {
        val body = json.encodeToString(PairRequest.serializer(), PairRequest(code, deviceName, earlier?.deviceId, earlier?.token, nonce))
        val calls = java.util.concurrent.CopyOnWriteArrayList<Call>()
        val done = java.util.concurrent.atomic.AtomicBoolean(false)
        val watch = launch(start = CoroutineStart.UNDISPATCHED) { try { awaitCancellation() } finally { if (!done.get()) calls.forEach { it.cancel() } } }
        try {
            check(execute("POST", "/phone/v1/pair", body.toRequestBody(JSON_TYPE), register = { c -> calls += c; if (!isActive) c.cancel() }))
                .use { afterSent { json.decodeFromString(PairResponse.serializer(), it.body.string()) } }
        } catch (e: IOException) {
            ensureActive()      // ended by Cancel: no "not reachable" for that
            throw e
        } finally {
            done.set(true)
            watch.cancel()
        }
    }

    suspend fun hello(): Hello = heard(get(HELLO, Hello.serializer(), ::noteHello))

    /** the PC named this phone's own relay id (relay_id): new relay connections open with it (RelayIds.kt) */
    private fun heard(hello: Hello): Hello {
        val found = if (relayIds == null) relayToTake(pairedRelayUrl, hello) else null
        if (found != null) synchronized(this) {
            if (relayIds != null) return@synchronized
            val (url, id) = found
            val ids = RelayIds(id, null, onChange = { now, before -> onRelayIds(url, now, before) })
            relayClient = relayClientFor(url, ids)
            relayIds = ids
            onRelayIds(url, id, null)
        } else if (relayIds?.moveTo(hello.relayId) == true) {
            shedOldRelay = true
            relayClient?.connectionPool?.evictAll()
        }
        return hello
    }

    /**
     * The hello, given up after [withinMs] over all the ways together (#645): a PC whose port does not answer is "not
     * reachable" after that, instead of the top bar waiting for minutes with an older state. Its calls are cancelled,
     * which closes their sockets (also one still connecting or in the TLS handshake).
     */
    suspend fun hello(withinMs: Long): Hello = withContext(Dispatchers.IO) {
        val calls = java.util.concurrent.CopyOnWriteArrayList<Call>()
        val late = java.util.concurrent.atomic.AtomicBoolean(false)
        val done = java.util.concurrent.atomic.AtomicBoolean(false)
        // too late, or nobody waits for it any more (the app went into the background): the calls end
        val watch = launch {
            try {
                kotlinx.coroutines.delay(withinMs)
            } finally {
                if (!done.get()) {
                    late.set(true)
                    calls.forEach { it.cancel() }
                }
            }
        }
        try {
            val res = check(execute("GET", HELLO, register = { c -> calls += c; if (late.get()) c.cancel() }))
            heard(json.decodeFromString(Hello.serializer(), res.use { it.body.string() }).also { noteHello(res, it) })
        } catch (e: IOException) {
            if (late.get()) throw ApiException(if (relayClient != null) Problem.UNREACHABLE_AWAY else Problem.UNREACHABLE, "no hello within $withinMs ms")
            throw e
        } finally {
            done.set(true)
            watch.cancel()
        }
    }

    suspend fun workspaces(): List<Workspace> = get("/api/v1/workspaces/", ListSerializer(Workspace.serializer()))

    suspend fun chats(workspaceId: Int): List<ChatSummary> = get("/api/v1/chat/sessions/$workspaceId", ListSerializer(ChatSummary.serializer()))

    suspend fun session(chatId: Int): Session = get("/api/v1/chat/session/$chatId", Session.serializer())

    suspend fun newChat(workspaceId: Int): NewChat = post("/api/v1/chat/sessions/$workspaceId", "{}", NewChat.serializer())

    suspend fun deleteChat(chatId: Int) = withContext(Dispatchers.IO) {
        check(execute("DELETE", "/api/v1/chat/session/$chatId")).close()
    }

    suspend fun models(): List<String> = get("/api/v1/chat/models", ModelList.serializer()).models.filter(::isChatModel)

    suspend fun deadlines(): Deadlines = get("/api/v1/dashboard/deadlines", Deadlines.serializer())

    suspend fun setDeadlineDone(key: String, done: Boolean) = withContext(Dispatchers.IO) {
        val body = json.encodeToString(DoneRequest.serializer(), DoneRequest(key, done)).toRequestBody(JSON_TYPE)
        check(execute("PUT", "/api/v1/dashboard/deadlines/done", body)).close()
    }

    suspend fun home(): Home = get("/api/v1/dashboard/home", Home.serializer())

    /** Marks an answer as reported on the PC, or takes the mark back (report null) */
    suspend fun reportAnswer(messageId: Int, report: AnswerReport?): Reported = withContext(Dispatchers.IO) {
        val path = "/api/v1/chat/message/$messageId/report"
        val res = if (report == null) execute("DELETE", path)
        else execute("PUT", path, json.encodeToString(AnswerReport.serializer(), report).toRequestBody(JSON_TYPE))
        if (res.code == 404 || res.code == 405) {
            // the phone link of an older StarkLLM does not know the call; the engine's 404: the answer was deleted there
            val body = runCatching { res.peekBody(512).string() }.getOrDefault("")
            res.close()
            return@withContext if (res.code == 405 || body.contains("not-available-on-phone")) Reported.PC_CANNOT else Reported.GONE
        }
        check(res).close()
        Reported.DONE
    }

    suspend fun inboxCount(): Int = get("/api/v1/dashboard/inbox/count", InboxCount.serializer()).newCount

    suspend fun engineStatus(): EngineStatus = get("/api/v1/dashboard/system-status", EngineStatus.serializer())

    suspend fun pcStatus(): PcStatus = get("/phone/v1/status", PcStatus.serializer())

    suspend fun action(name: String): ActionResult = post("/phone/v1/actions/$name", "{}", ActionResult.serializer())

    /**
     * A photo or document into a workspace; the PC reads it (OCR for photos) like any other upload. onSent: how much is out.
     * Cancelling the coroutine closes the connection; the PC throws away a file that did not arrive whole.
     */
    suspend fun upload(workspaceId: Int, fileName: String, file: RequestBody, onSent: (Float) -> Unit = {}): UploadResult = stoppable { register ->
        val form = MultipartBody.Builder().setType(MultipartBody.FORM).addFormDataPart("file", fileName, file).build()
        val res = execute("POST", "/api/v1/documents/$workspaceId/upload", CountedBody(form, onSent), register = register)
        if (res.code == 413) {
            res.close()
            throw ApiException(Problem.TOO_LARGE, "413")
        }
        check(res).use { json.decodeFromString(UploadResult.serializer(), it.body.string()) }
    }

    /**
     * A small copy of a photo of a letter, looked at by the PC before the photo itself is sent (services/photo_quality.py):
     * "dark", "bright", "blurry", "small", "tilted", the weightiest first. width and height: of the photo itself.
     */
    suspend fun photoProblems(jpeg: ByteArray, width: Int, height: Int): List<String> = withContext(Dispatchers.IO) {
        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("file", "photo.jpg", jpeg.toRequestBody("image/jpeg".toMediaType()))
            .addFormDataPart("width", width.toString())
            .addFormDataPart("height", height.toString())
            .build()
        check(execute("POST", "/api/v1/photo-quality/check", form)).use { json.decodeFromString(PhotoLook.serializer(), it.body.string()).problems }
    }

    /** whether the PC has read a document that was sent */
    suspend fun documentStatus(workspaceId: Int, documentId: Int): UploadResult =
        get("/api/v1/documents/$workspaceId/documents/$documentId/status", UploadResult.serializer())

    /**
     * Dictation: the recording is turned into text by the speech model on the PC, not by an online service. The PC
     * chooses among the languages the user speaks ("auto": they are stored on the PC); the language of this app and
     * [phoneLanguages] only count until the user chose there, and none is forced on the recording
     * (docs/dictation-languages.md). A PC from before ignores these fields and finds the language by itself.
     */
    suspend fun transcribe(audio: ByteArray, fileName: String, mime: String, appLanguage: String, phoneLanguages: List<String>): Transcription = withContext(Dispatchers.IO) {
        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("file", fileName, audio.toRequestBody(mime.toMediaType()))
            .addFormDataPart("languages", "auto")
            .addFormDataPart("ui_language", appLanguage)
            .apply { if (phoneLanguages.isNotEmpty()) addFormDataPart("phone_languages", phoneLanguages.joinToString(",")) }
            .build()
        check(execute("POST", "/api/v1/voice/transcribe", form)).use { afterSent { json.decodeFromString(Transcription.serializer(), it.body.string()) } }
    }

    /** The same recording written down in another of the user's languages, while the PC still has it in memory */
    suspend fun transcribeAgain(id: String, language: String): Transcription =
        post("/api/v1/voice/again", json.encodeToString(DictationAgain.serializer(), DictationAgain(id, language)), Transcription.serializer())

    /** The dictated text went out (kept) or not: the PC drops the recording, and counts the language when it was kept */
    suspend fun dictationDone(id: String, kept: Boolean) = withContext(Dispatchers.IO) {
        val body = json.encodeToString(DictationDone.serializer(), DictationDone(id, kept)).toRequestBody(JSON_TYPE)
        check(execute("POST", "/api/v1/voice/done", body)).close()
    }

    /**
     * Sends a question and streams the answer: onText gets the whole answer so far after every piece. Returns the chat's
     * id (new chats get one from the PC). Cancelling the coroutine stops the answer. A connection that breaks after the
     * question went out throws SENT: the question is not sent again.
     */
    suspend fun ask(request: ChatRequest, onChat: (Int) -> Unit = {}, onText: (String) -> Unit): Int = stoppable { register ->
        val body = json.encodeToString(ChatRequest.serializer(), request).toRequestBody(JSON_TYPE)
        check(execute("POST", "/api/v1/chat/", body, register = register)).use { res ->
            val chatId = res.header("X-Chat-ID")?.toIntOrNull() ?: request.chatId ?: 0
            onChat(chatId)
            val text = StringBuilder()
            InputStreamReader(res.body.byteStream(), Charsets.UTF_8).use { reader ->
                val buf = CharArray(1024)
                while (true) {
                    val n = reader.read(buf)
                    if (n < 0) break
                    text.appendRange(buf, 0, n)
                    onText(text.toString())
                }
            }
            chatId
        }
    }

    /** A question or an upload that can be stopped: cancelling the coroutine closes its calls ([block] registers them) */
    private suspend fun <T> stoppable(block: (register: (Call) -> Unit) -> T): T = coroutineScope {
        val scope = this
        val calls = Calls()
        // the coroutine is cancelled, but a thread blocked in a read does not notice that (and a completion handler of
        // the job runs only after the read ended). This watcher is cancelled with it and closes the connection, which ends
        // the read with an IOException. Unconfined: it closes it within cancel() itself, so nothing more goes out after
        // Cancel or Stop returned (closing the socket does not write to the network).
        val watcher = launch(Dispatchers.Unconfined, start = CoroutineStart.UNDISPATCHED) {
            try {
                awaitCancellation()
            } finally {
                calls.cancel()
            }
        }
        try {
            withContext(Dispatchers.IO) {
                try {
                    block(calls::add)
                } catch (e: IOException) {
                    // stopped: a CancellationException, not an error. The outer scope is asked: it is cancelled before
                    // its children are, so also when the watcher closed the connection before this child was cancelled
                    scope.ensureActive()
                    // it went out (execute throws UNREACHABLE only when nothing was sent): the PC finishes and saves
                    // the answer on its own, the app fetches it later; never sent a second time
                    throw e as? ApiException ?: ApiException(Problem.SENT, e.message.orEmpty())
                }
            }
        } finally {
            calls.done()            // complete: nothing left to close (a finished call is not touched)
            watcher.cancel()
        }
    }

    /**
     * "Stop" on the PC: the model ends, and what it wrote is saved as stopped. Closing the connection ends the model as
     * well, but the PC then takes the answer for a broken one. A PC up to 2.8.3 refuses this call.
     */
    suspend fun stopAnswer(requestId: String) = withContext(Dispatchers.IO) {
        val body = buildJsonObject { put("request_id", requestId) }.toString().toRequestBody(JSON_TYPE)
        check(execute("POST", "/api/v1/chat/stop", body)).close()
    }

    /** The calls of one answer or upload, so that "Stop" can close them from another thread */
    internal class Calls {
        private val calls = mutableListOf<Call>()
        private var closed = false

        @Synchronized
        fun add(call: Call) {
            if (closed) call.cancel() else calls += call
        }

        @Synchronized
        fun cancel() {
            calls.forEach { it.cancel() }
            calls.clear()
            closed = true
        }

        @Synchronized
        fun done() {
            calls.clear()
        }
    }
}
