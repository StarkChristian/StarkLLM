---
title: Conversación
summary: Haga preguntas sobre sus cartas y documentos, use las opciones del cuadro de mensaje y haga preguntas al margen.
keywords: conversación, chat, preguntar, pregunta, respuesta, mensaje, enviar, voz, micrófono, imagen, fuentes, exportar, resumir, comparar modelos, búsqueda web, pregunta al margen, recordar
---

Pregunte a StarkLLM sobre sus documentos con sus propias palabras. Cada conversación pertenece a un espacio de trabajo y usa sus documentos.

## Hacer una pregunta {#ask}

1. Haga clic en **Conversación** en la barra lateral. Una conversación nueva muestra sugerencias como **¿Qué quiere esta carta de mí?**. Haga clic en una o escriba su propia pregunta.
2. Escriba en el cuadro **Escriba a StarkLLM o suelte un archivo aquí...** y pulse `Enter` para enviar. `Shift+Enter` o `Ctrl+Enter` empieza una línea nueva.
3. Para hablar en lugar de escribir, pulse el micrófono (**Grabar mensaje de voz**), hable y luego pulse **Detener**. Sus palabras se escriben en el cuadro, aquí en este ordenador.
4. Mientras se escribe una respuesta, pulse **Detener la generación** para terminarla.

Si una respuesta tarda demasiado en este ordenador, no se pierde: lo que ya estaba escrito se queda, y StarkLLM dice en su idioma que el ordenador fue demasiado lento. Haga entonces una pregunta más corta o más sencilla, o pulse **Abrir el centro de modelos de StarkLLM** y elija un modelo más rápido.

Debajo de una respuesta, **Documentos** o **Base de conocimiento** indica los archivos que ha usado. Haga clic para ver los fragmentos y abrir la página. Use los botones que hay debajo de un mensaje para **Copiar al portapapeles**, **Editar mensaje**, **Regenerar respuesta**, **Recordar esto**, **Reproducir audio** o **Guardar esta respuesta como Word o PDF**.

**Reproducir audio** lee la respuesta en el idioma en que está escrita. Si este ordenador no tiene una voz para ese idioma, StarkLLM lo dice debajo de la respuesta y, si existe una, la ofrece con su tamaño. Todas las voces están en **Ajustes** > **Apariencia e idioma** > **Idiomas**; allí también puede quitarlas.

Las fechas y los días de la semana de una respuesta se comprueban: si el modelo de IA indica una fecha límite o un día de la semana incorrectos, StarkLLM añade una línea con el dato correcto. Cuando usted pregunta si debe pagar una carta o un mensaje de texto pegado que muestra señales de estafa, la respuesta empieza con la advertencia y no repite el número de cuenta ni el beneficiario que aparecen en él. Cuando usted pregunta por un documento con señales de estafa, por ejemplo si debe introducir los datos de su tarjeta en su página, la respuesta no le aconseja hacer lo que pide el documento: StarkLLM pone una advertencia en lugar de ese consejo.

¿Hay un contrato entre sus documentos? Entonces puede preguntar: «¿Hasta cuándo puedo cancelar?» Si el contrato exige avisar con cierta antelación a su fin, StarkLLM cuenta hacia atrás desde la fecha de fin que figura en el contrato, no desde hoy. Si el contrato no indica una fecha de fin clara, StarkLLM no calcula ningún día: consulte entonces usted mismo el contrato.

Si una respuesta escribe un día en el calendario persa y en el gregoriano, los dos son el mismo día. Cuando el día gregoriano procede de sus documentos, de su mensaje o de una fecha que StarkLLM ha calculado para esta pregunta, al lado figura el día persa que le corresponde, y la fecha gregoriana queda como está. Cuando el día persa procede de sus mensajes o documentos y el día gregoriano que lo acompaña es otro, StarkLLM omite la fecha gregoriana.

StarkLLM calcula las fechas por sí mismo y no lo deja al modelo de IA: los días entre dos fechas, los días que faltan hasta una fecha, un plazo como «en un plazo de 14 días desde la recepción», los días laborables y las fechas del calendario persa. No conoce los días festivos, así que cuentan como días laborables. Compruebe una fecha importante en la carta.

Encima de la conversación encontrará **Preguntas al margen**, **Resumir esta conversación** y **Exportar conversación**. Sitúe el puntero sobre uno de estos botones, o llegue a él con `Tab`, para leer qué hace. Para renombrar, fijar, mover o eliminar una conversación, sitúe el puntero sobre ella en la barra lateral.

Los botones del cuadro de mensaje también se explican solos: sitúe el puntero sobre uno, llegue a él con `Tab` o manténgalo pulsado en una pantalla táctil, y un texto corto dice qué hace.

Debajo del cuadro de mensaje, una línea recuerda siempre que las respuestas las genera una IA y pueden contener errores.

A partir de tres preguntas aparecen pequeños puntos al lado de la conversación, uno por pregunta. Señale un punto para ver la pregunta y el principio de la respuesta, y haga clic en él para ir allí. El botón encima de los puntos, **Preguntas de este chat**, abre una lista de todas las preguntas con un buscador. En una ventana estrecha solo se muestra este botón.

## Dictar {#dictation}

La primera vez, StarkLLM descarga un modelo de voz una sola vez (unos 150 MB) y muestra el progreso. Después, sus palabras se quedan en este ordenador y no hace falta internet. El modelo se inicia mientras usted todavía habla.

- Antes del primer dictado, StarkLLM le pregunta una sola vez qué idiomas habla. Los idiomas de la aplicación, de este ordenador con sus teclados y de sus últimas conversaciones ya están marcados; basta un clic. Puede cambiarlo en **Ajustes** > **Apariencia e idioma** > **Idiomas**, en **Idiomas que hablo**. Si son varios, después de cada dictado unos botones ofrecen la misma grabación en los demás.
- Los nombres del espacio de trabajo abierto y de sus documentos ayudan a escribir bien los nombres. Se quedan en este ordenador.
- En un ordenador lo bastante rápido, StarkLLM puede ofrecer un modelo de voz más grande que comete menos errores. Solo se descarga si usted acepta; se muestra el tamaño. También puede elegir el modelo en esos mismos ajustes.
- Persa, árabe e hindi: el modelo de voz estándar comete muchos errores en estos idiomas. StarkLLM lo dice antes del primer dictado y ofrece uno mejor. En un ordenador potente es el modelo grande: comete menos errores que los demás, pero la transcripción tarda más. Con el modelo mediano, el persa todavía tiene muchos errores.

## Encontrar algo en una conversación {#find}

Pulse `Ctrl+F` y escriba una palabra en **Buscar en esta conversación**. Se buscan sus preguntas y las respuestas; las flechas llevan al **Resultado siguiente** y al **Resultado anterior**, y `Esc` cierra la búsqueda.

Si se ha desplazado hacia arriba, **Ir a lo más reciente** le devuelve al final.

No tiene que esperar a una respuesta larga: en la aplicación de escritorio, un breve aviso de su ordenador le dice cuándo está lista una respuesta que ha tardado más de 10 segundos, si StarkLLM no está en primer plano. No muestra ni su pregunta ni la respuesta. Puede desactivarlo con **Avisarme cuando una respuesta esté lista** en **Ajustes** > **Respuestas y modelo de IA**.

## Opciones para su pregunta {#options}

El botón **+** del cuadro de mensaje ofrece **Añadir un archivo**, **Añadir una imagen** y **Añadir una plantilla de prompt**. También puede soltar archivos en la ventana o pegar una captura de pantalla en el cuadro. Una imagen se envía a un modelo de visión en este ordenador.

Dos pequeños interruptores en el cuadro de mensaje eligen de dónde sale la respuesta:

- **Base de conocimiento**: busca también en las carpetas de su base de conocimiento. Cuando está activada, un pequeño engranaje a su lado muestra en qué carpetas se busca y le permite elegirlas. Consulte [Espacios de trabajo](help:workspaces#folders).
- **Búsqueda web**: su pregunta se envía a DuckDuckGo (o, si no responde, a Startpage, Mojeek o Wikipedia). La búsqueda web y las tareas web están desactivadas mientras el interruptor de privacidad está en **Sin conexión** o **Confidencial**. Consulte [Interruptor de privacidad](help:privacy#levels). Los usuarios con experiencia pueden usar [su propia clave de un servicio de búsqueda](help:models#web-search-key).

En **Modos**, el menú **+** ofrece además formas de trabajar. Un modo activado aparece como una etiqueta de color en el cuadro de mensaje; su **x** lo desactiva:

- **Tarea web** y **Terminal**: en la aplicación de escritorio para Windows, StarkLLM trabaja en sitios web con su propio navegador, o en una carpeta de proyecto que usted elija. Le pregunta antes de reservar o enviar algo, y antes de cada comando o cambio de archivo. Pagar, comprar, hacer transferencias e iniciar sesión son siempre pasos que hace usted. El **Terminal** aparece en el menú solo después de activar **Mostrar el terminal en el menú +** en **Ajustes** > **Privacidad y permisos**. Consulte [Tareas web](help:web-tasks#start).
- **Comparar modelos**: hace la misma pregunta a un segundo modelo de este ordenador. Después usted elige **Conservar la primera respuesta** o **Conservar la segunda respuesta**.

Si en Ajustes hay elegido un proveedor en la nube, un aviso indica qué servicio recibe su pregunta.

## Abrir o leer una página web {#open-page}

Escriba por ejemplo «Abre starkllm.com» o «¿Qué dice starkllm.com?», también por voz («stark l l m punto com»).

1. La conversación muestra la dirección y el botón **Abrir starkllm.com**. Si pregunta por el contenido, aparece también **Leer starkllm.com y responder**.
2. No se abre, lee ni envía nada antes de que haga clic. En Windows la página se abre en la ventana de navegador propia de StarkLLM; en un Mac, en su navegador habitual.
3. Cuando la página está abierta en la ventana de StarkLLM, **Usar esta página para la respuesta** responde a su pregunta con lo que muestra la ventana.

Si una búsqueda web no da resultados, **Buscar en el navegador** abre la búsqueda con su pregunta. Si el servicio de búsqueda pregunta si es una persona, responda allí.

StarkLLM no ofrece una dirección que aparece en una carta que parece una estafa. En los modos **Sin conexión** y **Confidencial** no se abre ninguna página.

## Preguntas al margen {#side-question}

Una pregunta al margen le permite preguntar por un fragmento sin cambiar la conversación.

1. Seleccione un texto en una respuesta o en un documento abierto.
2. Pulse **Preguntar sobre esto**, que aparece debajo de la selección. También puede pulsar el botón **Preguntas al margen** que hay encima de la conversación.
3. Escriba una pregunta breve y pulse `Enter`.

Se responde en este ordenador a partir del texto seleccionado y de la conversación que hay en pantalla; no se vuelve a buscar en sus documentos. Las preguntas al margen se guardan con la conversación, y StarkLLM las conoce con su siguiente mensaje. Pulse `Esc` para cerrar el panel.

## Chat temporal {#temporary}

Para una pregunta que nada debe conservar, por ejemplo sobre deudas o salud, use un chat temporal.

1. Abra un chat nuevo que aún esté vacío. También sirve la página de inicio vacía de un espacio de trabajo: crea un chat temporal nuevo.
2. Active **Chat temporal**. Su indicación dice: «Activar para un chat que no se guarda y desaparece al cerrarlo.»
3. Haga sus preguntas. Una nota sobre el chat dice: «Chat temporal: no se guarda ni se recuerda. Desaparece al cerrarlo.»

Elíjalo antes de la primera pregunta: una vez que ha preguntado, el chat sigue siendo lo que es. Un chat temporal no aparece en la lista de chats, en la búsqueda, en el panel ni en **Consultar chats anteriores**. No lee ni escribe la memoria, y no se ofrece **Recordar esto**.

Cuando lo cierra (abrir otro chat, pulsar **+**, cambiar de espacio de trabajo, o cerrar o recargar la ventana), el chat, sus mensajes y sus preguntas al margen se eliminan para siempre, y también el texto que había escrito pero no enviado. No va a la **Papelera**. Si la ventana se cerró de golpe, el chat se elimina en el siguiente arranque de StarkLLM.

Mientras el chat está abierto, sus mensajes están en este ordenador solo para que StarkLLM pueda responder; las copias de seguridad nunca contienen un chat temporal. Una tarea web que inicie desde un chat temporal no deja ninguna página en el historial de la ventana del navegador, y al cerrar el chat termina la tarea.

## Volver atrás en un chat {#rewind}

Bajo cada pregunta y cada respuesta completa hay un menú, «Volver atrás o empezar un chat nuevo desde aquí», con dos opciones.

- **Volver hasta aquí**: los mensajes posteriores salen del chat. En una pregunta, también se va la pregunta y su texto vuelve al cuadro de mensaje para que pueda cambiarlo. No se pierde nada: los mensajes retirados pasan, como un chat aparte, a la **Papelera**.
- **Chat nuevo desde aquí**: un chat nuevo en el mismo espacio de trabajo y carpeta, con copias de los mensajes hasta aquí, con sus fuentes, y de las preguntas al margen y los mensajes fijados entre ellos. Su título es «… (copia)». El chat antiguo se queda como está.

Tras volver atrás, el chat muestra la nota «Aquí se quitaron mensajes. Están en la papelera.» con el botón **Recuperarlos**. Cuando ya ha preguntado algo nuevo, la nota dice «El chat ha seguido desde entonces. Los mensajes quitados están en la papelera.» Entonces puede restaurarlos desde la **Papelera** como un chat aparte, o eliminarlos para siempre.

Lo que pertenecía a los mensajes retirados (preguntas al margen, mensajes fijados, sugerencias para la memoria) se va con ellos y vuelve con ellos. **Consultar chats anteriores** nunca encuentra la parte retirada.

## Contraseñas y números de tarjeta {#secrets}

Antes de enviar un mensaje, StarkLLM mira lo que ha escrito. Si parece una contraseña, un PIN, un código o un número de tarjeta, una ventana muestra «Esto parece una contraseña, un PIN o un código». StarkLLM no lo necesita en la conversación: lo que envía aquí va al modelo de IA y se guarda con la conversación. Si un sitio web se lo pide, escríbalo solo en la ventana del sitio web. Pulse **Cambiar el mensaje** para volver al cuadro, o **Enviar de todos modos** para enviarlo.

Un número de cuenta bancaria (IBAN) no detiene un mensaje, porque mucha gente pregunta por el que aparece en una factura, pero StarkLLM nunca lo guarda en la memoria. La comprobación no puede encontrar todos los secretos, así que revise su mensaje antes de enviarlo.

Debajo del cuadro de mensaje, una línea dice: «Está hablando con una IA, no con una persona. Las respuestas pueden contener errores.»

> **Nota:** Las respuestas las genera una IA y pueden contener errores. Compruebe los datos importantes en el documento original.
