package com.starkllm.app.ui

import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.detector.DimensionProbe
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
 * 1280x960. Each frame is read with the local threshold, with one threshold, and with both (the live scanner now).
 * The table goes to build/outputs/screens/qr-camera-matrix.txt (CI keeps it with the test reports).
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

    @Test
    fun theCodeThroughACamera() {
        val codes = listOf("45" to home, "53" to away)
        assertEquals(45, squares(home).size)
        assertEquals(53, squares(away).size)
        val exposures = listOf(0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
        val looks = listOf(Look(0.0, false, false), Look(1.0, false, false), Look(0.0, true, false), Look(0.0, false, true), Look(1.0, true, true))
        val missed = mutableListOf<String>()
        val report = StringBuilder()
        report.append("L = local threshold only (before), O = one threshold only, B = both (now); '.' = not read\n")
        report.append("columns: exposure x1/4 .. x8 (x1: white just under the sensor's limit), each: sharp, blur 1 px, turned 3 deg, screen grid, all three\n\n")
        var local = 0
        var both = 0
        var total = 0
        for ((name, text) in codes) {
            val code = squares(text)
            report.append("$name squares\n px | ").append(exposures.joinToString(" | ") { "x$it".padEnd(9) }).append('\n')
            for (px in 2..8) {
                report.append(" ${px}  | ")
                for (e in exposures) {
                    val cells = looks.map { look ->
                        val f = frame(code, px.toDouble(), e, look, seed = (px * 100 + e * 10).toLong())
                        val l = qrInFrame(f, w, w, h, ways = listOf(LOCAL_THRESHOLD)) == text
                        val o = qrInFrame(f, w, w, h, ways = listOf(ONE_THRESHOLD)) == text
                        total++
                        if (l) local++
                        if (l || o) both++
                        if (!(l || o) && px >= 3 && e <= 1.0 && !look.tilt && !look.grid) missed += "$name squares, $px px, x$e, blur ${look.blur}"
                        when {
                            l && o -> "B"
                            l -> "L"
                            o -> "O"
                            else -> "."
                        }
                    }
                    report.append(cells.joinToString("").padEnd(9)).append(" | ")
                }
                report.append('\n')
            }
            report.append('\n')
        }
        report.append("read: local threshold $local of $total, both $both of $total\n")
        println(report)
        val dir = File(System.getProperty("screens.out") ?: "build/outputs/screens").apply { mkdirs() }
        File(dir, "qr-camera-matrix.txt").writeText(report.toString())
        assertTrue("both ways read at least what the local threshold reads", both >= local)
        // what the scanner's exposure (metering on the code, then darker by steps) is for: not too much light
        assertEquals("not read with the right exposure", emptyList<String>(), missed)
    }

    /** how far the code may be turned: each size and angle, at a fair exposure, sharp; written to qr-tilt.txt */
    @Test
    fun theCodeTurned() {
        val angles = listOf(0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 20.0, 45.0)
        val report = StringBuilder("rows: squares and px a square; columns: degrees turned; L/O/B as in qr-camera-matrix.txt\n")
        val probes = mutableListOf<String>()
        report.append("          ").append(angles.joinToString(" ") { "$it".padStart(5) }).append('\n')
        for ((name, text) in listOf("45" to home, "53" to away)) {
            val code = squares(text)
            for (px in listOf(3, 4, 5, 6, 8, 10)) {
                report.append("$name  ${"$px".padStart(2)} px ")
                for (a in angles) {
                    val f = frame(code, px.toDouble(), 0.5, Look(0.0, a != 0.0, false, a), seed = px.toLong())
                    val l = qrInFrame(f, w, w, h, ways = listOf(LOCAL_THRESHOLD)) == text
                    val o = qrInFrame(f, w, w, h, ways = listOf(ONE_THRESHOLD)) == text
                    report.append((if (l && o) "B" else if (l) "L" else if (o) "O" else ".").padStart(5)).append(' ')
                    if (!l) {
                        val black = HybridBinarizer(PlanarYUVLuminanceSource(f, w, h, 0, 0, w, h, false)).blackMatrix
                        probes += "$name squares, $px px, $a deg: " + DimensionProbe(black).probe(text)
                    }
                }
                report.append('\n')
            }
        }
        println(report)
        val dir = File(System.getProperty("screens.out") ?: "build/outputs/screens").apply { mkdirs() }
        report.append("\nnot read with the local threshold: squares counted between the finder patterns (across/down) -> ZXing's size; sizes at which the grid reads\n")
        probes.forEach { report.append(it).append('\n') }
        File(dir, "qr-tilt.txt").writeText(report.toString())
    }
}
