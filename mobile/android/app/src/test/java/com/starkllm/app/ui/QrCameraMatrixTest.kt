package com.starkllm.app.ui

import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.Random
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.pow
import kotlin.math.roundToInt
import kotlin.math.sin

/**
 * The computer's pairing code as the phone's camera sees it, in a simple camera model: the code as the PC draws it
 * (error correction L, a white border of 4 squares, in a dark window), the lens blur, the screen's pixel grid seen at a
 * slight angle (moiré), the exposure (the sensor clips at white, brightness with gamma 2.2) and some noise; frames of
 * 1280x960. Each frame is read as the live scanner did before (local threshold, the usual reader) and as it does now
 * (both thresholds, then each likely three of corner marks). The tables go to build/outputs/screens (CI keeps them).
 */
class QrCameraMatrixTest {
    private data class Look(val blur: Double, val tilt: Boolean, val grid: Boolean, val degrees: Double = 3.0)

    private val w = 1280
    private val h = 960

    // the PC's code without (138 characters, 45 squares) and with the relay's id (196 characters, 53 squares)
    private val home = "starkllm://pair?v=1&n=PC-A&a=192.168.0.47,10.0.0.2&p=47615&f=${"A".repeat(43)}&c=${"b".repeat(22)}".let { it + "x".repeat(138 - it.length) }
    private val away = home + "&r=" + "c".repeat(196 - home.length - 3)

    private fun squares(text: String): Array<BooleanArray> {
        val hints = mapOf(EncodeHintType.ERROR_CORRECTION to ErrorCorrectionLevel.L, EncodeHintType.MARGIN to 0)
        val m = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, 1, 1, hints)
        return Array(m.height) { y -> BooleanArray(m.width) { x -> m.get(x, y) } }
    }

    /**
     * A frame: [px] camera pixels a square, [exposure] 1 = white just under the sensor's limit, 2/4/8 = so much more
     * light (below 1: darker), and the [look]: lens blur (Gaussian, camera pixels), the code turned by 3 degrees, the
     * screen's pixel grid.
     */
    private fun frame(code: Array<BooleanArray>, px: Double, exposure: Double, look: Look, seed: Long): ByteArray {
        val n = code.size
        val angle = if (look.tilt) look.degrees * PI / 180 else 0.0
        val ca = cos(angle)
        val sa = sin(angle)
        val half = (n + 8) / 2.0
        val screenPxPerSquare = 320.0 / (n + 8)
        val light = FloatArray(w * h)
        val sub = doubleArrayOf(0.25, 0.75)
        for (y in 0 until h) for (x in 0 until w) {
            var sum = 0.0
            for (sy in sub) for (sx in sub) {
                val dx = x + sx - w / 2.0
                val dy = y + sy - h / 2.0
                // camera pixels -> squares of the code (0..n+8 is the code with its border)
                val u = (ca * dx + sa * dy) / px + half
                val v = (-sa * dx + ca * dy) / px + half
                var r = if (u < -6 || v < -6 || u >= n + 14 || v >= n + 14) 0.02          // the desk around the screen
                else if (u < 0 || v < 0 || u >= n + 8 || v >= n + 8) 0.08                   // the dark window
                else {
                    val cx = (u - 4).toInt()
                    val cy = (v - 4).toInt()
                    if (u >= 4 && v >= 4 && cx < n && cy < n && code[cy][cx]) 0.04 else 1.0
                }
                if (look.grid) {
                    // the dark lines between the screen's pixels
                    val gu = u * screenPxPerSquare
                    val gv = v * screenPxPerSquare
                    r *= 1 - 0.3 * (0.5 - 0.5 * cos(2 * PI * gu)) * (0.5 - 0.5 * cos(2 * PI * gv))
                }
                sum += r
            }
            light[y * w + x] = (sum / 4).toFloat()
        }
        val sharp = if (look.blur > 0) blurred(light, look.blur) else light
        val noise = Random(seed)
        return ByteArray(w * h) { i ->
            val e = (sharp[i] * exposure * 0.95).coerceIn(0.0, 1.0)
            (255 * e.pow(1 / 2.2) + noise.nextGaussian() * 3).roundToInt().coerceIn(0, 255).toByte()
        }
    }

    private fun blurred(a: FloatArray, sigma: Double): FloatArray {
        val r = (sigma * 3).toInt().coerceAtLeast(1)
        val k = DoubleArray(2 * r + 1) { exp(-((it - r) * (it - r)) / (2 * sigma * sigma)) }.let { k -> val s = k.sum(); DoubleArray(k.size) { k[it] / s } }
        val t = FloatArray(a.size)
        for (y in 0 until h) for (x in 0 until w) {
            var s = 0.0
            for (i in -r..r) s += a[y * w + (x + i).coerceIn(0, w - 1)] * k[i + r]
            t[y * w + x] = s.toFloat()
        }
        val out = FloatArray(a.size)
        for (y in 0 until h) for (x in 0 until w) {
            var s = 0.0
            for (i in -r..r) s += t[(y + i).coerceIn(0, h - 1) * w + x] * k[i + r]
            out[y * w + x] = s.toFloat()
        }
        return out
    }

    /** as the live scanner read before (local threshold, usual reader), and as now */
    private fun before(f: ByteArray) = qrInFrame(f, w, w, h, ways = listOf(LOCAL_THRESHOLD), everyTriple = false)
    private fun now(f: ByteArray) = qrInFrame(f, w, w, h)

    private fun mark(before: Boolean, now: Boolean) = when {
        before && now -> "B"
        now -> "N"
        before -> "L"
        else -> "."
    }

    private fun write(name: String, report: StringBuilder) {
        println(report)
        val dir = File(System.getProperty("screens.out") ?: "build/outputs/screens").apply { mkdirs() }
        File(dir, name).writeText(report.toString())
    }

    @Test
    fun theCodeThroughACamera() {
        val codes = listOf("45" to home, "53" to away)
        assertEquals(45, squares(home).size)
        assertEquals(53, squares(away).size)
        val exposures = listOf(0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
        val looks = listOf(Look(0.0, false, false), Look(1.0, false, false), Look(0.0, true, false), Look(0.0, false, true), Look(1.0, true, true))
        val missed = mutableListOf<String>()
        val report = StringBuilder()
        report.append("B = read before and now, N = read only now, L = only before, '.' = not read\n")
        report.append("columns: exposure x1/4 .. x8 (x1: white just under the sensor's limit), each: sharp, blur 1 px, turned 3 deg, screen grid, all three\n\n")
        var nBefore = 0
        var nNow = 0
        var total = 0
        for ((name, text) in codes) {
            val code = squares(text)
            report.append("$name squares\n px | ").append(exposures.joinToString(" | ") { "x$it".padEnd(9) }).append('\n')
            for (px in 2..8) {
                report.append(" ${px}  | ")
                for (e in exposures) {
                    val cells = looks.map { look ->
                        val f = frame(code, px.toDouble(), e, look, seed = (px * 100 + e * 10).toLong())
                        val b = before(f) == text
                        val n = now(f) == text
                        total++
                        if (b) nBefore++
                        if (n) nNow++
                        if (!n && px >= 3 && e <= 1.0) missed += "$name squares, $px px, x$e, $look"
                        mark(b, n)
                    }
                    report.append(cells.joinToString("").padEnd(9)).append(" | ")
                }
                report.append('\n')
            }
            report.append('\n')
        }
        report.append("read: before $nBefore of $total, now $nNow of $total\n")
        write("qr-camera-matrix.txt", report)
        assertTrue("now reads at least what was read before", nNow >= nBefore)
        // what the scanner's exposure (metering on the code, then darker by steps) is for: not too much light
        assertEquals("not read with the right exposure", emptyList<String>(), missed)
    }

    /** the code turned, at a fair exposure, sharp: this payload, each size and angle; written to qr-tilt.txt */
    @Test
    fun theCodeTurned() {
        val angles = listOf(0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 20.0, 45.0)
        val report = StringBuilder("rows: squares and px a square; columns: degrees turned; B/N/L as in qr-camera-matrix.txt\n")
        report.append("          ").append(angles.joinToString(" ") { "$it".padStart(5) }).append('\n')
        val missed = mutableListOf<String>()
        for ((name, text) in listOf("45" to home, "53" to away)) {
            val code = squares(text)
            for (px in listOf(3, 4, 5, 6, 8, 10)) {
                report.append("$name  ${"$px".padStart(2)} px ")
                for (a in angles) {
                    val f = frame(code, px.toDouble(), 0.5, Look(0.0, a != 0.0, false, a), seed = px.toLong())
                    val n = now(f) == text
                    if (!n && a <= 20.0) missed += "$name squares, $px px, $a deg"
                    report.append(mark(before(f) == text, n).padStart(5)).append(' ')
                }
                report.append('\n')
            }
        }
        write("qr-tilt.txt", report)
        assertEquals("a turned code not read", emptyList<String>(), missed)
    }

    /**
     * The same with made-up pairing codes as the PC makes them (random key, code and relay id): of 12 codes of each
     * size, how many are read before and now, held at a small angle. A shape in the data that looks like a corner
     * mark depends on the code, so one code alone says little; written to qr-tilt-random.txt.
     */
    @Test
    fun manyCodesTurned() {
        val letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        val random = Random(2026)
        fun word(n: Int) = String(CharArray(n) { letters[random.nextInt(letters.length)] })
        fun link(length: Int, relay: Boolean): String {
            val base = "starkllm://pair?v=1&n=PC-${word(5)}&a=192.168.0.${random.nextInt(250) + 2}&p=47615&f=${word(43)}&c=${word(22)}"
            return if (relay) base + "&r=" + word(length - base.length - 3) else base + "&x=" + word(length - base.length - 3)
        }
        val angles = listOf(0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0)
        val report = StringBuilder("read before / now, of 12 codes; rows: squares and px a square; columns: degrees turned\n")
        report.append("          ").append(angles.joinToString(" ") { "$it".padStart(7) }).append('\n')
        for ((name, relay) in listOf("45" to false, "53" to true)) {
            val texts = List(12) { link(if (relay) 196 else 138, relay) }
            texts.forEach { assertEquals(name.toInt(), squares(it).size) }
            for (px in listOf(4, 6, 8)) {
                report.append("$name  ${"$px".padStart(2)} px ")
                for (a in angles) {
                    var b = 0
                    var n = 0
                    texts.forEachIndexed { i, text ->
                        val f = frame(squares(text), px.toDouble(), 0.5, Look(0.0, a != 0.0, false, a), seed = (i * 10 + px).toLong())
                        if (before(f) == text) b++
                        if (now(f) == text) n++
                    }
                    report.append("$b/$n".padStart(7)).append(' ')
                }
                report.append('\n')
            }
        }
        write("qr-tilt-random.txt", report)
    }
}
