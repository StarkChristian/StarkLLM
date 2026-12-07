package com.starkllm.app.ui

import android.os.Build
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.BlurredEdgeTreatment
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.starkllm.app.R
import com.starkllm.app.Screen

/*
 * Design B, "violet glass" (chosen by the owner, 7 Dec): the brand's violet as a soft aura behind every screen, glass
 * panels (a translucent card with a hairline), a glowing logo, Lucy in the connection ring and a floating pill for the
 * four main places. The themes keep their own colours for text, accents and the question bubbles; the violet is the
 * brand's and the same in all 23 themes.
 */

/** The brand violet of StarkLLM (the logo) and its lighter tone on dark backgrounds */
val BrandViolet = Color(0xFF8C14FC)
val BrandVioletBright = Color(0xFFB78CFF)

internal val GlassShape = RoundedCornerShape(18.dp)

/** The fill of a glass panel: the theme's card, partly see-through, a touch of violet in it */
@Composable
internal fun glassFill(): Color {
    val t = LocalStarkTheme.current
    return if (t.light) lerp(t.card, BrandViolet, 0.025f).copy(alpha = 0.86f) else lerp(t.card, BrandViolet, 0.06f).copy(alpha = 0.78f)
}

/** The hairline around a glass panel */
@Composable
internal fun glassBorder(): BorderStroke {
    val t = LocalStarkTheme.current
    return BorderStroke(1.dp, if (t.light) BrandViolet.copy(alpha = 0.14f) else Color.White.copy(alpha = 0.09f))
}

/** A glass panel's look on any composable: fill, hairline and the shape */
@Composable
internal fun Modifier.glass(shape: Shape = GlassShape): Modifier =
    this.clip(shape).background(glassFill()).border(glassBorder(), shape)

/**
 * A soft violet light around something (the logo, Lucy's ring, the selected tab). Coloured shadows work from Android 9,
 * the app's minimum is 10, so this needs no fallback; the bigger halo of [GlowingMark] does (blur is Android 12+).
 */
internal fun Modifier.violetGlow(radius: Dp, shape: Shape, alpha: Float = 0.55f): Modifier =
    this.shadow(radius, shape, clip = false, ambientColor = BrandViolet.copy(alpha = alpha), spotColor = BrandViolet.copy(alpha = alpha))

/** The violet aura behind the screens: from the top, stronger on dark themes */
internal fun DrawScope.aura(t: AppTheme) {
    val strength = if (t.light) 0.13f else 0.30f
    drawRect(Brush.radialGradient(listOf(BrandViolet.copy(alpha = strength), Color.Transparent),
        center = Offset(size.width * 0.85f, -size.height * 0.04f), radius = size.maxDimension * 0.62f))
    drawRect(Brush.radialGradient(listOf(BrandViolet.copy(alpha = strength * 0.45f), Color.Transparent),
        center = Offset(0f, size.height * 0.55f), radius = size.maxDimension * 0.45f))
}

/**
 * The StarkLLM mark with a violet glow. Android 12+ blurs a violet disc behind it (RenderEffect); older Android cannot
 * blur, so there the glow is a radial gradient of the same size, which looks nearly the same and costs nothing.
 */
@Composable
internal fun GlowingMark(size: Dp, modifier: Modifier = Modifier) {
    Box(modifier.size(size * 1.7f), contentAlignment = Alignment.Center) {
        // the soft halo, on every Android
        Canvas(Modifier.fillMaxSize()) {
            drawCircle(Brush.radialGradient(listOf(BrandViolet.copy(alpha = 0.50f), BrandViolet.copy(alpha = 0.16f), Color.Transparent),
                center = center, radius = this.size.minDimension / 2), radius = this.size.minDimension / 2)
        }
        // Android 12+: a blurred violet disc on top of it, for a deeper glow (blur does nothing below 12)
        if (Build.VERSION.SDK_INT >= 31) {
            Box(Modifier.size(size * 0.8f).blur(size * 0.3f, BlurredEdgeTreatment.Unbounded).clip(CircleShape).background(BrandViolet.copy(alpha = 0.45f)))
        }
        Mark(size)
    }
}

/**
 * Lucy in the connection ring: a violet disc with a violet rim, and a green arc while the PC answers. [live] false
 * (not connected) leaves the rim grey-violet without the green.
 */
@Composable
internal fun LucyRing(size: Dp, live: Boolean, modifier: Modifier = Modifier, description: String? = null) {
    Box(modifier.size(size).violetGlow(size * 0.16f, CircleShape, if (live) 0.6f else 0.3f), contentAlignment = Alignment.Center) {
        val light = LocalStarkTheme.current.light
        Canvas(Modifier.fillMaxSize()) {
            val r = this.size.minDimension / 2
            drawCircle(Brush.radialGradient(listOf(BrandViolet.copy(alpha = if (light) 0.22f else 0.38f), BrandViolet.copy(alpha = 0.08f)), center = center, radius = r))
            val w = r * 0.07f
            drawCircle(BrandViolet.copy(alpha = if (live) 0.55f else 0.3f), radius = r - w / 2, style = Stroke(w))
            if (live) {
                drawArc(Connected, startAngle = -90f, sweepAngle = 250f, useCenter = false,
                    topLeft = Offset(w / 2, w / 2), size = Size(this.size.width - w, this.size.height - w), style = Stroke(w, cap = StrokeCap.Round))
            }
        }
        Lucy(Modifier.size(size * 0.66f).padding(top = size * 0.04f), description = description, still = !live)
    }
}

/** Lucy beside an answer, where the knot was: small, still, in a violet circle */
@Composable
internal fun LucyAvatar(size: Dp = 30.dp) {
    Box(
        Modifier.size(size).clip(CircleShape)
            .background(Brush.radialGradient(listOf(BrandViolet.copy(alpha = 0.30f), BrandViolet.copy(alpha = 0.10f))))
            .border(1.dp, BrandViolet.copy(alpha = 0.45f), CircleShape)
            .testTag("lucy-avatar"),
        contentAlignment = Alignment.Center,
    ) {
        Lucy(Modifier.size(size * 0.78f), still = true)
    }
}

/** A small violet label above a heading (the date on the home screen, a section) */
@Composable
internal fun Kicker(text: String, modifier: Modifier = Modifier) {
    Text(text, style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold),
        color = if (LocalStarkTheme.current.light) BrandViolet else BrandVioletBright, modifier = modifier)
}

// ---- the floating pill of the main places

/** Where the pill goes; given by StarkApp. Null (a screen alone, as in the tests) shows no pill. */
val LocalNavigate = compositionLocalOf<((Screen) -> Unit)?> { null }

internal enum class NavTab(val screen: Screen, val label: Int) {
    HOME(Screen.Home, R.string.nav_home),
    DOCUMENTS(Screen.Documents, R.string.nav_documents),
    DEADLINES(Screen.Deadlines, R.string.nav_deadlines),
    SETTINGS(Screen.Settings, R.string.nav_settings),
}

private fun NavTab.icon(): ImageVector = when (this) {
    NavTab.HOME -> Icons.Filled.Home
    NavTab.DOCUMENTS -> StarkIcons.Document
    NavTab.DEADLINES -> Icons.Filled.DateRange
    NavTab.SETTINGS -> Icons.Filled.Settings
}

/**
 * The glass pill at the bottom of the four main screens: the selected place in the theme's gradient with its name, the
 * others as icons (TalkBack reads every name). Hidden while the keyboard is open and on the small cover screen.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun FloatingNav(selected: NavTab) {
    val navigate = LocalNavigate.current ?: return
    if (WindowInsets.isImeVisible || isCompactHeight()) return
    val t = LocalStarkTheme.current
    Box(Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp, vertical = 8.dp), contentAlignment = Alignment.Center) {
        Row(
            Modifier.violetGlow(14.dp, RoundedCornerShape(30.dp), 0.35f).glass(RoundedCornerShape(30.dp)).padding(5.dp).selectableGroup().testTag("nav-pill"),
            horizontalArrangement = Arrangement.spacedBy(2.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            NavTab.entries.forEach { tab ->
                val on = tab == selected
                val label = stringResource(tab.label)
                Row(
                    Modifier.clip(RoundedCornerShape(24.dp))
                        .then(if (on) Modifier.background(textGradientOf(t)) else Modifier)
                        .selectable(selected = on, role = Role.Tab, onClick = { if (!on) navigate(tab.screen) })
                        .heightIn(min = 44.dp)
                        .padding(horizontal = if (on) 14.dp else 13.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(tab.icon(), contentDescription = if (on) null else label, Modifier.size(20.dp),
                        tint = if (on) onGradientOf(t) else MaterialTheme.colorScheme.onSurfaceVariant)
                    if (on) Text(label, style = MaterialTheme.typography.labelLarge, color = onGradientOf(t), maxLines = 1,
                        overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 7.dp))
                }
            }
        }
    }
}

/** A glass panel with content (the cards of the screens) */
@Composable
internal fun GlassCard(modifier: Modifier = Modifier, onClick: (() -> Unit)? = null, content: @Composable () -> Unit) {
    if (onClick != null) Surface(onClick = onClick, shape = GlassShape, color = glassFill(), border = glassBorder(), modifier = modifier, content = content)
    else Surface(shape = GlassShape, color = glassFill(), border = glassBorder(), modifier = modifier, content = content)
}
