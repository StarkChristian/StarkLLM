package com.starkllm.app.pc

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assume.assumeTrue
import java.io.BufferedReader
import java.io.File
import java.net.HttpURLConnection
import java.net.URI
import java.security.Key
import java.security.KeyStoreSpi
import java.security.Provider
import java.security.SecureRandom
import java.security.Security
import java.security.cert.Certificate
import java.security.spec.AlgorithmParameterSpec
import java.util.Collections
import java.util.Date
import java.util.Enumeration
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import javax.crypto.KeyGenerator
import javax.crypto.KeyGeneratorSpi
import javax.crypto.SecretKey

/** A PC: the real desktop/phonelink.js in Node with a stand-in engine (src/test/pc/phonelink-harness.js), on 127.0.0.1 */
class RealPc private constructor(private val process: Process, private val hello: JsonObject) : AutoCloseable {
    val port = hello.getValue("port").jsonPrimitive.content.toInt()
    val fingerprint = hello.getValue("fingerprint").jsonPrimitive.content
    val code = hello.getValue("code").jsonPrimitive.content
    private val control = hello.getValue("controlPort").jsonPrimitive.content.toInt()

    fun tell(what: String): String {
        val c = URI("http://127.0.0.1:$control/$what").toURL().openConnection() as HttpURLConnection
        c.requestMethod = "POST"
        check(c.responseCode == 200) { what }
        return c.inputStream.use { it.readBytes().toString(Charsets.UTF_8) }
    }

    private fun log(): JsonObject = Json.parseToJsonElement(tell("log")).jsonObject
    private fun list(name: String): JsonArray = log().getValue(name).jsonArray
    val questions: List<String> get() = list("questions").map { it.jsonObject.getValue("message").jsonPrimitive.content }
    val asked: List<JsonObject> get() = list("questions").map { it.jsonObject }
    val uploads: List<JsonObject> get() = list("uploads").map { it.jsonObject }
    val dictations: List<JsonObject> get() = list("dictations").map { it.jsonObject }
    val stops: List<String> get() = list("stops").map { it.jsonPrimitive.content }
    /** the last answer as the PC saved it: its text and its state */
    val lastAnswer: Pair<String, String?>? get() = list("chats").lastOrNull()?.jsonObject?.getValue("messages")?.jsonArray?.lastOrNull()?.jsonObject
        ?.takeIf { it.getValue("role").jsonPrimitive.content == "assistant" }
        ?.let { it.getValue("content").jsonPrimitive.content to it["status"]?.jsonPrimitive?.contentOrNull }
    val done: Int get() = list("done").size

    override fun close() {
        runCatching { process.outputStream.close() }
        if (!process.waitFor(3, TimeUnit.SECONDS)) process.destroyForcibly()
    }

    companion object {
        /** Without Node the test is skipped, except on a build server (CI): there it fails */
        fun start(name: String = "PC-A"): RealPc {
            val node = System.getenv("STARKLLM_NODE") ?: "node"
            val there = runCatching { ProcessBuilder(node, "--version").start().waitFor() == 0 }.getOrDefault(false)
            // on a build server a missing Node must not pass as "green": there the tests fail instead of being skipped
            check(there || System.getenv("CI") == null) { "Node is missing: the tests against the real phone link cannot run" }
            assumeTrue("no Node", there)
            val process = ProcessBuilder(node, File("src/test/pc/phonelink-harness.js").absolutePath, name)
                .redirectError(ProcessBuilder.Redirect.INHERIT).start()
            val line = process.inputStream.bufferedReader().let(BufferedReader::readLine) ?: error("the PC did not start")
            return RealPc(process, Json.parseToJsonElement(line).jsonObject)
        }
    }
}

/** The Android Keystore is not there on the JVM: an AES key in memory stands in for it */
class FakeAndroidKeyStore : KeyStoreSpi() {
    override fun engineGetKey(alias: String, password: CharArray?): Key? = KEYS[alias]
    override fun engineDeleteEntry(alias: String) { KEYS.remove(alias) }
    override fun engineContainsAlias(alias: String) = KEYS.containsKey(alias)
    override fun engineIsKeyEntry(alias: String) = KEYS.containsKey(alias)
    override fun engineAliases(): Enumeration<String> = Collections.enumeration(KEYS.keys)
    override fun engineSize() = KEYS.size
    override fun engineLoad(stream: java.io.InputStream?, password: CharArray?) = Unit
    override fun engineStore(stream: java.io.OutputStream?, password: CharArray?) = Unit
    override fun engineGetCertificateChain(alias: String?): Array<Certificate>? = null
    override fun engineGetCertificate(alias: String?): Certificate? = null
    override fun engineGetCreationDate(alias: String?): Date? = null
    override fun engineSetKeyEntry(alias: String?, key: Key?, password: CharArray?, chain: Array<out Certificate>?) = Unit
    override fun engineSetKeyEntry(alias: String?, key: ByteArray?, chain: Array<out Certificate>?) = Unit
    override fun engineSetCertificateEntry(alias: String?, cert: Certificate?) = Unit
    override fun engineIsCertificateEntry(alias: String?) = false
    override fun engineGetCertificateAlias(cert: Certificate?): String? = null

    companion object {
        val KEYS = ConcurrentHashMap<String, SecretKey>()

        fun install() {
            KEYS.clear()
            Security.removeProvider("AndroidKeyStore")
            Security.addProvider(object : Provider("AndroidKeyStore", 1.0, "in memory, for tests") {
                init {
                    put("KeyStore.AndroidKeyStore", FakeAndroidKeyStore::class.java.name)
                    put("KeyGenerator.AES", FakeAesGenerator::class.java.name)
                }
            })
        }
    }
}

class FakeAesGenerator : KeyGeneratorSpi() {
    private var alias = ""
    override fun engineInit(random: SecureRandom?) = Unit
    override fun engineInit(keysize: Int, random: SecureRandom?) = Unit
    override fun engineInit(params: AlgorithmParameterSpec, random: SecureRandom?) {
        alias = (params as android.security.keystore.KeyGenParameterSpec).keystoreAlias
    }
    override fun engineGenerateKey(): SecretKey {
        val provider = Security.getProviders("KeyGenerator.AES").first { it.name != "AndroidKeyStore" }
        return KeyGenerator.getInstance("AES", provider).apply { init(256) }.generateKey().also { FakeAndroidKeyStore.KEYS[alias] = it }
    }
}
