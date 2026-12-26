---
title: Hablar
summary: Hable con StarkLLM y escuche la respuesta. La voz es una voz de ordenador y funciona en su ordenador.
keywords: hablar, voz, micrófono, leer en voz alta, respuesta en voz alta, voz de ordenador, interrumpir, tocar, barra espaciadora, enviar cuando deje de hablar, manos libres
---

Con **Hablar** usted habla con StarkLLM y escucha la respuesta. Usted dice lo que quiere, StarkLLM lo escribe, responde en la conversación y lee la respuesta en voz alta mientras se escribe. La conversación se guarda como un chat escrito.

## Mantener una conversación {#start}

1. Abra una conversación y haga clic en **Hablar** (el icono de ondas de sonido debajo del cuadro de mensaje). El panel Hablar se abre encima del cuadro de mensaje.
2. Mantenga pulsado **Mantener pulsado para hablar**, o la barra espaciadora mientras el botón está seleccionado, y hable. El panel indica que está escuchando. Suelte cuando termine; una pulsación demasiado corta se ignora.
3. StarkLLM escribe lo que ha dicho, lo envía y responde. La respuesta aparece en la conversación y se lee en voz alta.

Un turno puede durar hasta dos minutos. Con **Mostrar las palabras mientras hablo** ve sus palabras mientras habla; cuando termina, toda la grabación se escribe una vez más y ese texto es el que se envía.

En Hablar las respuestas son cortas y sencillas: unas pocas frases, sin tablas ni listas, porque una voz no puede leerlas. Si pide una carta o un correo electrónico para conservar, StarkLLM lo escribe completo, como en un chat escrito.

## Elegir cómo funciona {#options}

El panel tiene estas opciones debajo del botón:

- **Tocar para empezar y terminar**: toque una vez para empezar y otra para enviar, en lugar de mantener pulsado. Ayuda cuando no puede mantener una tecla pulsada.
- **Enviar cuando deje de hablar**: desactivada de forma predeterminada y solo funciona junto con **Tocar para empezar y terminar**. Si está activada, StarkLLM envía su mensaje cuando oye que ha terminado, sin necesidad de un segundo toque. Déjela desactivada si le gusta hacer pausas mientras piensa: así decide usted cuándo se envía. Si mantiene pulsado el botón, soltarlo siempre termina su turno.
- **Leer las respuestas en voz alta**: activada de forma predeterminada. Desactívela para recibir las respuestas solo como texto.
- **Interrumpir hablando**: permite detener la voz hablando. Use auriculares: sin ellos, la propia voz puede interrumpirse. Está activada de forma predeterminada solo donde el ordenador puede evitar que la voz se oiga a sí misma.
- **Mostrar las palabras mientras hablo**: el mismo ajuste que al [dictar](help:chat#dictation).

## Siempre sabe que es un ordenador {#computer-voice}

La voz de StarkLLM es una voz de ordenador, y Hablar lo dice:

- Cuando empieza una sesión, la voz dice: «Hola, le habla StarkLLM. Soy una voz de ordenador, no una persona. Funciono en su ordenador.»
- El panel escribe durante toda la sesión: «Está hablando con un programa de ordenador (IA). Su voz se queda en este ordenador.» Si eligió un servicio de IA en internet en los Ajustes, la voz dice al empezar que las respuestas vienen de ese servicio, y el panel dice además que sus palabras van a él y que la respuesta viene de allí.
- **Voz de ordenador** se muestra siempre que habla la voz de StarkLLM.
- Después de una pausa de unos diez minutos, o después de que la ventana haya estado en segundo plano, StarkLLM dice y escribe «Le sigue hablando StarkLLM, un programa de ordenador.» antes de volver a hablar.
- Si pregunta si está hablando con una persona, StarkLLM está configurado para responder con la verdad: es un programa de ordenador.

Estos avisos no se pueden desactivar.

## Parar {#stop}

- Pulse `Esc` para parar lo que esté pasando: escuchar, pensar o hablar. Pulse `Esc` otra vez, o haga clic en la **x**, para cerrar el panel.
- Mientras habla la voz, pulse el botón (**Interrumpir y hablar**) para pararla y hablar de inmediato. Con **Interrumpir hablando** también basta con hablar.
- En el modo de tocar, **Detener y enviar** termina su turno.
- Cambiar a otra conversación también detiene Hablar.

## Qué se queda en su ordenador {#privacy}

- Su voz se escribe en este ordenador y no se guarda. El modelo de voz y la voz funcionan en este ordenador.
- Las palabras que ha dicho quedan como texto en la conversación, igual que un mensaje escrito. Van adonde iría un mensaje escrito: al modelo que eligió y, si en los Ajustes eligió un proveedor en la nube, a ese servicio. Un aviso indica cuál. Si **Búsqueda web** está activada, la pregunta va al servicio de búsqueda.
- Si el modelo de voz comete muchos errores en su idioma, el panel lo indica; en [Dictar](help:chat#dictation) se explica cómo conseguir uno mejor. Si todavía no hay una voz para su idioma, la respuesta solo se escribe.
