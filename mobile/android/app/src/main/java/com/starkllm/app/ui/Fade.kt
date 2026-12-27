package com.starkllm.app.ui

import androidx.compose.foundation.ScrollState
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * Lets a scrolling page fade out over its last [edge] while there is more below, so a card cut off by the page's end does
 * not stop hard against what sits under the page (the New chat button on Today, seen with the longer Arabic texts).
 * Put it before verticalScroll, so that it fades the visible part, not the whole content.
 */
internal fun Modifier.fadeBottomWhileMore(scroll: ScrollState, edge: Dp = 28.dp): Modifier =
    graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }
        .drawWithContent {
            drawContent()
            if (scroll.canScrollForward) {
                val h = edge.toPx().coerceAtMost(size.height)
                val top = size.height - h
                drawRect(
                    brush = Brush.verticalGradient(listOf(Color.Black, Color.Transparent), startY = top, endY = size.height),
                    topLeft = Offset(0f, top),
                    size = Size(size.width, h),
                    blendMode = BlendMode.DstIn,
                )
            }
        }
