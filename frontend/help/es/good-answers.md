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

## Notificar una respuesta {#report}

Si una respuesta es dañina, incorrecta o engañosa, puede notificarla. Una notificación solo marca la respuesta, en su propio ordenador. **No se envía nada a StarkLLM ni a nadie más.**

**En el ordenador:** debajo de una respuesta que StarkLLM ha guardado, haga clic en la bandera (**Notificar esta respuesta**).

1. Elija un motivo: **Ofensiva o dañina**, **Incorrecta o engañosa** u **Otra cosa**.
2. Si quiere, escriba una nota breve (hasta 500 caracteres). No escriba en ella contraseñas ni datos privados.
3. Haga clic en **Notificar**. La respuesta muestra ahora **Notificada**.

Para deshacerlo, haga clic en **Notificada** y elija **Retirar la notificación**.

**En Android y iPhone:** debajo de una respuesta, toque **Notificar** y elija un motivo de la misma manera. El móvil pide a su ordenador que marque la respuesta, así que el ordenador debe estar conectado y tener una versión de StarkLLM que pueda hacerlo. Si no puede, el móvil se lo indica. Si la respuesta ya no está en el ordenador, también se lo indica. Una notificación que hace o retira en el móvil también aparece en el ordenador: una conversación abierta allí la recoge en unos 20 segundos.

**Escríbanos:** siempre puede escribirnos sobre una respuesta a info@starkllm.com. Diga qué estaba mal y, si quiere, copie la respuesta en su mensaje. Respondemos en un plazo de 14 días. En el iPhone, **Escribir a StarkLLM** abre un correo con la respuesta. Verá el mensaje completo y podrá cambiarlo antes de enviarlo; si no hay ninguna cuenta de correo configurada en el dispositivo, la aplicación muestra la dirección.

**Una opción para enviar una notificación a StarkLLM** está prevista para una versión posterior. Estará desactivada hasta que usted la active, y cada notificación mostrará exactamente lo que se envía antes de enviarla. Hasta entonces, StarkLLM no envía ninguna notificación por su cuenta.
