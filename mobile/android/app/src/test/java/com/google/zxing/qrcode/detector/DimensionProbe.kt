package com.google.zxing.qrcode.detector

import com.google.zxing.ResultPoint
import com.google.zxing.common.BitMatrix
import com.google.zxing.common.GridSampler
import com.google.zxing.common.PerspectiveTransform
import com.google.zxing.qrcode.decoder.Decoder
import com.google.zxing.qrcode.decoder.Version
import kotlin.math.roundToInt

/**
 * A look inside ZXing's QR detector, for QrCameraMatrixTest only: the squares it counts between the finder patterns,
 * and whether the code reads when the grid is sampled one size smaller or larger than its estimate.
 */
class DimensionProbe(private val bits: BitMatrix) : Detector(bits) {
    /** "tltr/tlbl -> estimate; read at: sizes" */
    fun probe(text: String): String {
        val info = try { FinderPatternFinder(bits, null).find(null) } catch (e: Exception) { return "no finder patterns" }
        val tl = info.topLeft
        val tr = info.topRight
        val bl = info.bottomLeft
        val module = calculateModuleSize(tl, tr, bl)
        val a = ResultPoint.distance(tl, tr) / module
        val b = ResultPoint.distance(tl, bl) / module
        val est = (a.roundToInt() + b.roundToInt()) / 2 + 7
        val read = (est - 8..est + 8).filter { it % 4 == 1 }.filter { d -> decodes(tl, tr, bl, module, d) == text }
        return "%.2f/%.2f -> %d; read at %s".format(a, b, est, read)
    }

    private fun decodes(tl: ResultPoint, tr: ResultPoint, bl: ResultPoint, module: Float, d: Int): String? = try {
        val version = Version.getProvisionalVersionForDimension(d)
        var align: ResultPoint? = null
        if (version.alignmentPatternCenters.isNotEmpty()) {
            val brX = tr.x - tl.x + bl.x
            val brY = tr.y - tl.y + bl.y
            val corr = 1f - 3f / (d - 7)
            val x = (tl.x + corr * (brX - tl.x)).toInt()
            val y = (tl.y + corr * (brY - tl.y)).toInt()
            for (i in listOf(4, 8, 16)) { align = runCatching { findAlignmentInRegion(module, x, y, i.toFloat()) }.getOrNull(); if (align != null) break }
        }
        val m3 = d - 3.5f
        val t = if (align != null) PerspectiveTransform.quadrilateralToQuadrilateral(3.5f, 3.5f, m3, 3.5f, m3 - 3f, m3 - 3f, 3.5f, m3, tl.x, tl.y, tr.x, tr.y, align.x, align.y, bl.x, bl.y)
        else PerspectiveTransform.quadrilateralToQuadrilateral(3.5f, 3.5f, m3, 3.5f, m3, m3, 3.5f, m3, tl.x, tl.y, tr.x, tr.y, tr.x - tl.x + bl.x, tr.y - tl.y + bl.y, bl.x, bl.y)
        Decoder().decode(GridSampler.getInstance().sampleGrid(bits, d, d, t)).text
    } catch (e: Exception) {
        null
    }
}
