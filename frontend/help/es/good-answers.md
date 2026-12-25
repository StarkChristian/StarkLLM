---
title: Cómo obtener buenas respuestas
summary: Unas pocas costumbres sencillas que ayudan a StarkLLM a responder bien a sus preguntas sobre cartas y documentos.
keywords: buenas respuestas, mejores respuestas, consejos, respuesta incorrecta, error, conversación nueva, tema nuevo, preguntar, comprobar, conversación larga
---

StarkLLM trabaja con un modelo de IA en su propio ordenador. Unas pocas costumbres le ayudan mucho.

## Preguntar por una carta {#ask}

- **Un tema, una conversación.** Para otra carta u otro asunto, elija **Nueva conversación**. Lo que ya se dijo en una conversación acompaña a cada pregunta y puede mezclar las cosas.
- **Diga a qué carta se refiere.** «¿Qué quiere de mí la carta de la compañía eléctrica del 3 de mayo?» es mejor que «¿Qué quiere?», sobre todo si el espacio de trabajo contiene muchos documentos.
- **«Esta carta» es una sola carta.** Una pregunta sobre «esta carta», por ejemplo la que acaba de añadir con **+**, se responde solo con esa carta, no con las demás cartas del espacio de trabajo.
- **Pregunte una cosa cada vez.** Primero «¿Hasta cuándo tengo que pagar?» y después «¿Cuánto?».
- **Use el espacio de trabajo correcto.** Una conversación usa los documentos de su propio espacio de trabajo. Vea [Espacios de trabajo](help:workspaces#create).

## Cuando una conversación se alarga {#long}

La IA solo puede leer una cantidad limitada de una vez. En una conversación larga lee un resumen de la parte más antigua, y pueden perderse detalles.

- Empiece una conversación nueva cuando cambie el tema.
- Para seguir con el mismo tema, abra el resumen y elija **Empezar una conversación nueva con este resumen**. Vea [Conversaciones largas](help:chat-memory#summary).
- Fije un mensaje que la IA deba conservar palabra por palabra. Vea [Fijar](help:chat-memory#pins).

## Comprobar lo importante {#check}

- Compare los importes, las fechas y los números de cuenta con la carta. Haga clic en **Documentos** debajo de la respuesta para ver los pasajes en los que se basa.
- Si una respuesta parece incorrecta, mire **Estado del documento** en **Gestionar documentos**: quizá una página no se pudo leer bien. Una foto más nítida suele ayudar.
- Pregunte de nuevo con otras palabras o elija **Regenerar respuesta**.

> **Nota:** StarkLLM comprueba por sí mismo algunas fechas y cifras, pero no encuentra todos los errores.
