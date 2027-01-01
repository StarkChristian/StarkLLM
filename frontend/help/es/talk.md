---
title: Hablar
summary: Hable con StarkLLM y escuche la respuesta. La voz es una voz de ordenador y funciona en su ordenador.
keywords: hablar, voz, micrófono, leer en voz alta, respuesta en voz alta, voz de ordenador, interrumpir, tocar, barra espaciadora, enviar cuando deje de hablar, manos libres, leer el resto
---

Con **Hablar** usted habla con StarkLLM y escucha la respuesta. Usted dice lo que quiere, StarkLLM lo escribe, responde en la conversación y lee la respuesta en voz alta mientras se escribe. La conversación se guarda como un chat escrito.

## Mantener una conversación {#start}

1. Abra una conversación y haga clic en **Hablar** (el icono de ondas de sonido debajo del cuadro de mensaje). El panel Hablar se abre encima del cuadro de mensaje.
2. Mantenga pulsado **Mantener pulsado para hablar**, o la barra espaciadora mientras el botón está seleccionado, y hable. El panel indica que está escuchando. Suelte cuando termine; una pulsación demasiado corta se ignora. Pulsar `Enter` en el botón, o hacer clic con un lector de pantalla, funciona como un toque: la primera vez empieza y la segunda envía. Mientras el micrófono está abierto, el lector de pantalla permanece en silencio para que el micrófono no lo oiga.
3. StarkLLM escribe lo que ha dicho, lo envía y responde. La respuesta aparece en la conversación y se lee en voz alta.

También puede abrir Hablar con `Ctrl+Shift+Space`. En un Mac, use `Cmd` en lugar de `Ctrl`. Si Hablar ya está abierto, la tecla devuelve el foco a **Mantener pulsado para hablar**. La tecla aparece en [Búsqueda y atajos de teclado](help:search#shortcuts) como «Hablar con StarkLLM».

Antes de enviarlo, StarkLLM le muestra lo que ha escrito: «Se enviará en un momento: …» con **Cancelar**. Pasado aproximadamente un segundo y medio, el texto se envía. Pulse **Cancelar** o `Esc` para detenerlo: no se envía nada y el panel dice «No se ha enviado.» Si vuelve a pulsar el botón para hablar, el texto también se descarta. Si todavía se está escribiendo una respuesta, tampoco se envía nada: vuelva a preguntar cuando termine.

Un turno puede durar hasta dos minutos. Con **Mostrar las palabras mientras hablo** ve sus palabras mientras habla; cuando termina, toda la grabación se escribe una vez más y ese texto es el que se envía. A los 120 segundos el turno termina solo, como si hubiera soltado (o tocado), y lo que dijo se envía. Si la escritura es más lenta que su habla, el panel dice «Se escribe más despacio de lo que habla…».

## Elegir cómo funciona {#options}

Las opciones están tras el engranaje **Ajustes de la conversación por voz** de la barra de Hablar, y también en **Ajustes** > **Apariencia e idioma** > **Idiomas**:

- **Tocar para empezar y terminar**: toque una vez para empezar y otra para enviar, en lugar de mantener pulsado. Ayuda cuando no puede mantener una tecla pulsada.
- **Enviar cuando deje de hablar**: desactivada de forma predeterminada y solo funciona junto con **Tocar para empezar y terminar**. Si está activada, StarkLLM envía su mensaje cuando oye que ha terminado, sin necesidad de un segundo toque. StarkLLM espera aproximadamente 1,2 segundos de silencio antes de enviar, así que una breve pausa para respirar no termina su turno. Déjela desactivada si le gusta hacer pausas mientras piensa: así decide usted cuándo se envía. Si mantiene pulsado el botón, soltarlo siempre termina su turno.
- **Leer las respuestas en voz alta**: activada de forma predeterminada. Desactívela para recibir las respuestas solo como texto.
- **Interrumpir hablando**: permite detener la voz hablando. Use auriculares: sin ellos, la propia voz puede interrumpirse. Está activada de forma predeterminada solo donde el ordenador puede evitar que la voz se oiga a sí misma. Mientras habla la voz, StarkLLM mantiene el micrófono abierto para oír que empieza a hablar, y el panel muestra «Micrófono activado». Si habla mientras habla la voz, su turno termina solo tras aproximadamente 1,2 segundos de silencio, porque no hay ningún botón que soltar. Solo se mide el volumen, y los últimos 3 segundos de sonido se guardan en la memoria para que sus primeras palabras no se pierdan cuando interrumpe. Se guardan solo mientras Hablar escucha, nunca se almacenan y se descartan después de cada turno. No se escribe nada hasta que usted habla.
- **Confirmar siempre antes de enviar**: desactivada por defecto. Si está activada, el texto no se envía pasado un momento. El panel pregunta «¿Es correcto? …» y espera hasta que pulse **Enviar**; el foco ya está en **Enviar**, así que `Enter` lo envía. **Cancelar** o `Esc` lo descarta.
- **Mostrar las palabras mientras hablo**: el mismo ajuste que al [dictar](help:chat#dictation).

## Siempre sabe que es un ordenador {#computer-voice}

La voz de StarkLLM es una voz de ordenador, y Hablar lo dice:

- Cuando empieza una sesión, la voz dice: «Hola, le habla StarkLLM. Soy una voz de IA, no una persona. Funciono en su ordenador.»
- El panel escribe durante toda la sesión: «Está hablando con un programa de ordenador (IA), no con una persona. Su voz se queda en este ordenador.» Si un servicio de IA en internet puede generar las respuestas (el que eligió en los Ajustes, un modelo en la nube o un modelo del que StarkLLM no puede saber dónde se ejecuta), la voz dice al empezar que las respuestas vienen de un servicio de IA en línea. Siempre que sus palabras puedan llegar a un lugar de internet, el panel añade «Sus palabras van a … y las respuestas vienen de allí.» y nombra cada uno de esos lugares: el servicio en línea, «un servicio de búsqueda web» si la **Búsqueda web** está activada, «los sitios web de la tarea web», «las herramientas que ha conectado» o «un servicio de IA que puede estar en línea» donde StarkLLM no puede saberlo.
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
- Las palabras que ha dicho quedan como texto en la conversación, igual que un mensaje escrito. Van adonde iría un mensaje escrito: al modelo que eligió y, si en los Ajustes eligió un proveedor en la nube, a ese servicio. Un aviso indica cuál. Si **Búsqueda web** está activada, la pregunta va al servicio de búsqueda; con una tarea web o herramientas conectadas puede llegar también a sus sitios web y herramientas. El panel nombra cada uno de estos lugares.
- Si el modelo de voz comete muchos errores en su idioma, el panel lo indica antes de que hable por primera vez y ofrece un modelo mejor: pulse **Descargar**. Solo se descarga si usted lo acepta, y el panel muestra cómo avanza la descarga. En [Dictar](help:chat#dictation) encontrará más información. Si todavía no hay una voz para su idioma, la respuesta solo se escribe.
- El modelo de voz y la voz solo se descargan si usted lo acepta, y cada archivo se comprueba antes de usarse.

## Cómo se lee la respuesta {#reading}

StarkLLM lee la misma respuesta que está escrita en el chat. No la acorta ni deja que el modelo de IA la diga de nuevo con otras palabras. Así, la respuesta que oye tiene los mismos datos que la respuesta que ve.

- Los importes, las fechas, los números de referencia y los números de teléfono se leen exactamente como están escritos en la respuesta.
- Un número de cuenta (IBAN) se lee en grupos de cuatro, para que pueda anotarlo.
- Una tabla se lee fila por fila: primero la primera columna y después cada valor con el nombre de su columna.
- Las listas se leen como frases, sin los signos de formato.
- Los enlaces y el código de programas no se leen. Se quedan en el chat.

Una respuesta larga se lee hasta un buen punto para parar. Entonces StarkLLM pregunta **¿Leo el resto?** y el panel muestra **Leer el resto**. Púlselo para oír el resto de la respuesta. Para preguntar otra cosa, mantenga pulsado el botón. La respuesta completa siempre está escrita en el chat.

StarkLLM usa su propia voz para el idioma de la respuesta cuando esa voz está en este ordenador; si no, usa la voz del ordenador. Si no hay ninguna voz para ese idioma, la respuesta queda escrita y el panel lo indica. Puede añadir voces en **Ajustes** > **Apariencia e idioma** > **Idiomas**.

## Si algo no funciona {#problems}

- El panel dice que StarkLLM no tiene permiso para usar el micrófono: permita el micrófono para StarkLLM en la configuración de Windows (Privacidad > Micrófono) o en los Ajustes del Sistema del Mac (Privacidad y seguridad > Micrófono).
- No se encontró ningún micrófono: conecte un micrófono y vuelva a intentarlo.
- No se oyó nada: hable un poco más cerca del micrófono.
- No se pudo iniciar el micrófono: puede que otro programa lo esté usando. Cierre ese programa y vuelva a intentarlo. Si suelta el botón demasiado pronto, el panel se lo indica: mantenga pulsado el botón mientras habla.
- El modelo de voz todavía no está en este ordenador: se descarga una vez, la primera vez que habla mientras StarkLLM puede conectarse a internet.
- Todavía se está escribiendo una respuesta: espere a que termine y vuelva a preguntar.
- No llegó ninguna respuesta: vuelva a intentarlo.
