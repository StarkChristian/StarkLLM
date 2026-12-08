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
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.toArgb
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
 * Design B, "glass" (chosen by the owner, 7 Dec): the brand colour as a soft aura behind every screen, glass panels (a
 * translucent card with a hairline), a glowing logo, Lucy in the connection ring and a floating pill for the four main
 * places. The brand colour is not one fixed violet: it follows the theme, each of the 23 themes has its own accent
 * (owner, 8 Dec). In the violet themes (Dark, Light, Midnight) it is the violet of the logo.
 */

/** The brand colour of a theme: its accent (glows, rings, the aura, tints) */
internal fun brandOf(t: AppTheme): Color = t.accent

/** The brand colour of the theme in use */
@Composable
internal fun brand(): Color = brandOf(LocalStarkTheme.current)

/** The strength of the aura at its brightest (top right) */
internal fun auraStrength(t: AppTheme): Float = if (t.light) 0.13f else 0.30f

internal val GlassShape = RoundedCornerShape(18.dp)

/** The fill of a glass panel: the theme's card, partly see-through, a touch of the brand colour in it */
internal fun glassFillOf(t: AppTheme): Color =
    if (t.light) lerp(t.card, brandOf(t), 0.025f).copy(alpha = 0.86f) else lerp(t.card, brandOf(t), 0.06f).copy(alpha = 0.78f)

@Composable
internal fun glassFill(): Color = glassFillOf(LocalStarkTheme.current)

/**
 * The backgrounds the brand text can stand on: the screen, the screen under the aura at its strongest, and a glass panel
 * over each of them
 */
internal fun brandTextBackgrounds(t: AppTheme): List<Color> {
    val aura = brandOf(t).copy(alpha = auraStrength(t)).compositeOver(t.bg)
    return listOf(t.bg, aura, glassFillOf(t).compositeOver(t.bg), glassFillOf(t).compositeOver(aura))
}

/**
 * Small text and icons in the brand colour (the kicker above a heading, "now" on the privacy track): the theme's accent
 * (its brighter tone on dark themes), moved just enough toward black or white for 4.5:1 on every background it is on
 */
internal fun brandTextOf(t: AppTheme): Color {
    val start = if (t.light) t.accent else t.bright
    return Color(Contrast.readableOn(start.toArgb(), brandTextBackgrounds(t).map { it.toArgb() }))
}

@Composable
internal fun brandText(): Color = brandTextOf(LocalStarkTheme.current)

/** The hairline around a glass panel */
@Composable
internal fun glassBorder(): BorderStroke {
    val t = LocalStarkTheme.current
    return BorderStroke(1.dp, if (t.light) brandOf(t).copy(alpha = 0.14f) else Color.White.copy(alpha = 0.09f))
}

/** A glass panel's look on any composable: fill, hairline and the shape */
@Composable
internal fun Modifier.glass(shape: Shape = GlassShape): Modifier =
    this.clip(shape).background(glassFill()).border(glassBorder(), shape)

/**
 * A soft light in the brand colour around something (the logo, Lucy's ring, the selected tab). Coloured shadows work from
 * Android 9, the app's minimum is 10, so this needs no fallback; the bigger halo of [GlowingMark] does (blur is Android 12+).
 */
@Composable
internal fun Modifier.brandGlow(radius: Dp, shape: Shape, alpha: Float = 0.55f): Modifier {
    val c = brand()
    return this.shadow(radius, shape, clip = false, ambientColor = c.copy(alpha = alpha), spotColor = c.copy(alpha = alpha))
}

/** The aura in the theme's brand colour behind the screens: from the top, stronger on dark themes */
internal fun DrawScope.aura(t: AppTheme) {
    val strength = auraStrength(t)
    val c = brandOf(t)
    drawRect(Brush.radialGradient(listOf(c.copy(alpha = strength), Color.Transparent),
        center = Offset(size.width * 0.85f, -size.height * 0.04f), radius = size.maxDimension * 0.62f))
    drawRect(Brush.radialGradient(listOf(c.copy(alpha = strength * 0.45f), Color.Transparent),
        center = Offset(0f, size.height * 0.55f), radius = size.maxDimension * 0.45f))
}

/**
 * The StarkLLM mark with a glow in the brand colour. Android 12+ blurs a disc behind it (RenderEffect); older Android cannot
 * blur, so there the glow is a radial gradient of the same size, which looks nearly the same and costs nothing.
 */
@Composable
internal fun GlowingMark(size: Dp, modifier: Modifier = Modifier) {
    val c = brand()
    Box(modifier.size(size * 1.7f), contentAlignment = Alignment.Center) {
        // the soft halo, on every Android
        Canvas(Modifier.fillMaxSize()) {
            drawCircle(Brush.radialGradient(listOf(c.copy(alpha = 0.50f), c.copy(alpha = 0.16f), Color.Transparent),
                center = center, radius = this.size.minDimension / 2), radius = this.size.minDimension / 2)
        }
        // Android 12+: a blurred disc on top of it, for a deeper glow (blur does nothing below 12)
        if (Build.VERSION.SDK_INT >= 31) {
            Box(Modifier.size(size * 0.8f).blur(size * 0.3f, BlurredEdgeTreatment.Unbounded).clip(CircleShape).background(c.copy(alpha = 0.45f)))
        }
        Mark(size)
    }
}

/**
 * Lucy in the connection ring: a disc with a rim in the brand colour, and a green arc while the PC answers. [live] false
 * (not connected) leaves the rim faint without the green.
 */
@Composable
internal fun LucyRing(size: Dp, live: Boolean, modifier: Modifier = Modifier, description: String? = null) {
    Box(modifier.size(size).brandGlow(size * 0.16f, CircleShape, if (live) 0.6f else 0.3f), contentAlignment = Alignment.Center) {
        val light = LocalStarkTheme.current.light
        val c = brand()
        Canvas(Modifier.fillMaxSize()) {
            val r = this.size.minDimension / 2
            drawCircle(Brush.radialGradient(listOf(c.copy(alpha = if (light) 0.22f else 0.38f), c.copy(alpha = 0.08f)), center = center, radius = r))
            val w = r * 0.07f
            drawCircle(c.copy(alpha = if (live) 0.55f else 0.3f), radius = r - w / 2, style = Stroke(w))
            if (live) {
                drawArc(Connected, startAngle = -90f, sweepAngle = 250f, useCenter = false,
                    topLeft = Offset(w / 2, w / 2), size = Size(this.size.width - w, this.size.height - w), style = Stroke(w, cap = StrokeCap.Round))
            }
        }
        Lucy(Modifier.size(size * 0.66f).padding(top = size * 0.04f), description = description, still = !live)
    }
}

/** Lucy beside an answer, where the knot was: small, still, in a circle of the brand colour */
@Composable
internal fun LucyAvatar(size: Dp = 30.dp) {
    val c = brand()
    Box(
        Modifier.size(size).clip(CircleShape)
            .background(Brush.radialGradient(listOf(c.copy(alpha = 0.30f), c.copy(alpha = 0.10f))))
            .border(1.dp, c.copy(alpha = 0.45f), CircleShape)
            .testTag("lucy-avatar"),
        contentAlignment = Alignment.Center,
    ) {
        Lucy(Modifier.size(size * 0.78f), still = true)
    }
}

/** A small label in the brand colour above a heading (the date on the home screen, a section) */
@Composable
internal fun Kicker(text: String, modifier: Modifier = Modifier) {
    Text(text, style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold),
        color = brandText(), modifier = modifier)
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
            Modifier.brandGlow(14.dp, RoundedCornerShape(30.dp), 0.35f).glass(RoundedCornerShape(30.dp)).padding(5.dp).selectableGroup().testTag("nav-pill"),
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

/** The chip of a source under an answer: a tint of the brand colour (the text on it is the theme's normal text) */
internal fun sourceChipOf(t: AppTheme): Color = brandOf(t).copy(alpha = if (t.light) 0.07f else 0.16f)

/** The tint of the note under the privacy track */
internal const val NOTE_TINT = 0.07f
