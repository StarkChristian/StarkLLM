---
title: Chats largos y la memoria de la conversación
summary: Vea cuánto de la memoria de la IA llena un chat, resuma un chat largo y decida cuándo lo hace StarkLLM por sí mismo.
keywords: tokens, contexto, tamaño de contexto, memoria de la conversación, chat largo, resumen, resumir, comprimir, olvidar, indicador, ajustes del chat
---

Un modelo de IA solo puede leer una cantidad limitada de texto de una vez: su tamaño de contexto, contado en tokens (unas tres cuartas partes de una palabra cada uno). Su pregunta, las instrucciones, los pasajes de sus documentos y el chat hasta ahora tienen que caber en él.

## El indicador de memoria {#meter}

Debajo del modelo de IA en la barra lateral, una pequeña barra muestra cuánto del tamaño de contexto del modelo actual llenó el chat en la última respuesta, por ejemplo «6.2k / 16k · 38 %». Pase el puntero por encima para ver qué lo llena: historial del chat, documentos, el resumen del chat e instrucciones. Haga clic para abrir el resumen del chat.

## El resumen de un chat largo {#summary}

Cuando la memoria se llena, StarkLLM escribe para la IA un breve resumen de la parte más antigua del chat: lo que usted le pidió mantener, los datos que dio, objetivos, decisiones, documentos y preguntas abiertas. Sus mensajes se quedan en el chat; solo cambia lo que lee la IA. Una línea en el chat muestra dónde termina el resumen.

- Bajo una respuesta, elija **Resumir todo hasta aquí** para hacerlo usted.
- En la ventana del resumen puede leerlo y corregirlo, deshacerlo o elegir **Empezar una conversación nueva con este resumen**.

## Fijar lo que debe quedarse {#pins}

Algunas cosas deben llegar a la IA palabra por palabra, como una cláusula de un contrato o una dirección exacta. Elija el alfiler bajo un mensaje: así se queda completo en lo que lee la IA, también en un chat muy largo. En la ventana del resumen puede ver los mensajes fijados, desfijarlos y fijar un documento del espacio de trabajo: la IA lo conoce en cada pregunta y sus pasajes tienen preferencia cuando StarkLLM busca. En un chat se pueden fijar hasta 10 mensajes y 5 documentos.

## Ajustes de los chats {#settings}

En **Ajustes › Respuestas y modelo de IA › Conversación** usted elige:

- si los chats largos se resumen automáticamente;
- con qué nivel de llenado de la memoria (75 % por defecto);
- cuántos de los turnos más recientes (una pregunta y su respuesta) se conservan siempre palabra por palabra (3 por defecto);
- el tamaño de contexto del modelo actual. StarkLLM nunca supera lo que este PC permite para él. Más grande significa que la IA lee más de una vez, pero necesita más memoria y responde más despacio.
