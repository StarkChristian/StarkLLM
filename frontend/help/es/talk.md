---
title: Hablar
summary: Pregunte con su voz y escuche la respuesta, con cada importe, fecha y número de cuenta leído tal como está escrito.
keywords: hablar, voz, micrófono, escuchar, oír, leer en voz alta, conversación, auriculares, manos libres, leer el resto
---

En el modo Hablar usted pregunta con su voz y StarkLLM le lee la respuesta. Es la misma respuesta que recibiría al escribir, y se guarda en el chat como una pregunta escrita.

## Empezar a hablar {#start}

1. Abra un chat y pulse **Hablar** en el cuadro de mensaje, o pulse `Ctrl+Mayús+Espacio` (en un Mac `Cmd+Mayús+Espacio`) desde cualquier lugar de la ventana.
2. Mantenga pulsado **Mantener pulsado para hablar** (o la barra espaciadora) y diga su pregunta. El botón indica entonces **Suelte para enviar**.
3. Suelte. Sus palabras se escriben en este ordenador y se muestran un momento antes de enviarse. Pulse **Cancelar** o `Esc` si no son lo que quería decir.
4. StarkLLM responde en el chat y le lee la respuesta.

Para la siguiente pregunta, mantenga pulsado el botón otra vez. Si lo mantiene pulsado mientras se lee la respuesta, la voz se detiene: el botón indica entonces **Interrumpir y hablar**. `Esc` detiene lo que está pasando. Cuando no pasa nada, `Esc` o **Cerrar** sale del modo Hablar.

## Opciones del panel {#options}

- **Tocar para empezar y terminar**: pulse una vez para empezar y otra vez para enviar, en lugar de mantener pulsado el botón.
- **Enviar cuando deje de hablar**: solo con **Tocar para empezar y terminar**. Su pregunta se envía cuando hace una pausa.
- **Confirmar siempre antes de enviar**: sus palabras esperan en el panel hasta que pulse **Enviar**.
- **Leer las respuestas en voz alta**: desactívelo para recibir las respuestas solo como texto.
- **Interrumpir hablando**: si habla mientras se lee la respuesta, la voz se detiene. Use auriculares para esto. Sin ellos, el micrófono puede oír la propia voz y detener la respuesta.
- **Mostrar las palabras mientras hablo**: sus palabras aparecen en el panel mientras todavía habla.

## Cómo se lee la respuesta {#reading}

StarkLLM lee la misma respuesta que está escrita en el chat. No la acorta ni deja que el modelo de IA la diga de nuevo con otras palabras. Así, la respuesta que oye tiene los mismos datos que la respuesta que ve.

- Los importes, las fechas, los números de referencia y los números de teléfono se leen exactamente como están escritos en la respuesta.
- Un número de cuenta (IBAN) se lee en grupos de cuatro, para que pueda anotarlo.
- Una tabla se lee fila por fila: primero la primera columna y después cada valor con el nombre de su columna.
- Las listas se leen como frases, sin los signos de formato.
- Los enlaces y el código de programas no se leen. Se quedan en el chat.

Una respuesta larga se lee hasta un buen punto para parar. Entonces StarkLLM pregunta **¿Leo el resto?** y el panel muestra **Leer el resto**. Púlselo para oír el resto de la respuesta. Para preguntar otra cosa, mantenga pulsado el botón. La respuesta completa siempre está escrita en el chat.

StarkLLM usa su propia voz para el idioma de la respuesta cuando esa voz está en este ordenador; si no, usa la voz del ordenador. Si no hay ninguna voz para ese idioma, la respuesta queda escrita y el panel lo indica. Puede añadir voces en **Ajustes** > **Apariencia e idioma** > **Idiomas**.

## Su voz y el aviso de IA {#privacy}

Su voz se escribe en este ordenador y no se guarda. La conversación se guarda como un chat escrito. Cuando empieza a hablar, StarkLLM dice que está hablando con una IA y no con una persona. Cuando sus palabras pueden salir de este ordenador, por ejemplo hacia un servicio de IA en línea, un servicio de búsqueda web o herramientas que ha conectado, el panel lo indica.

## Si algo no funciona {#problems}

- El panel dice que StarkLLM no tiene permiso para usar el micrófono: permita el micrófono para StarkLLM en la configuración de Windows (Privacidad > Micrófono) o en los Ajustes del Sistema del Mac (Privacidad y seguridad > Micrófono).
- No se encontró ningún micrófono: conecte un micrófono y vuelva a intentarlo.
- No se oyó nada: hable un poco más cerca del micrófono.
- El modelo de voz todavía no está en este ordenador: se descarga una vez, la primera vez que habla mientras StarkLLM puede conectarse a internet.
- Todavía se está escribiendo una respuesta: espere a que termine y vuelva a preguntar.
- No llegó ninguna respuesta: vuelva a intentarlo.
