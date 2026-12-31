---
title: Memoria a largo plazo
summary: Deje que StarkLLM recuerde los datos que usted elija, como preferencias o nombres, y véalos, cámbielos, fíjelos o elimínelos.
keywords: memoria, memoria a largo plazo, recordar, recordar esto, datos, hechos, preferencias, sugerencias, fijar, olvidar, eliminar memoria, exportar memoria
---

La memoria a largo plazo guarda datos breves que StarkLLM debe tener presentes en conversaciones posteriores, por ejemplo «Mi casero es el señor Weber» o «Responde con frases cortas». La memoria pertenece a un espacio de trabajo: cada espacio de trabajo tiene la suya.

## Cómo funciona la memoria {#memory}

StarkLLM solo guarda lo que usted elige. El texto de documentos, páginas web, correos o herramientas nunca se convierte en memoria por sí solo. Hay tres formas de añadir un recuerdo:

- **Desde un mensaje.** Debajo de un mensaje de la conversación, pulse **Recordar esto**. Revise o acorte el texto y luego pulse **Guardar en la memoria**. Si el texto procede de una respuesta, conserve solo lo que sepa que es cierto, porque las respuestas pueden repetir documentos o páginas web. El recuerdo conserva el espacio de trabajo y la conversación de ese mensaje, aunque abra otra conversación antes de pulsar **Guardar en la memoria**. Si la memoria está desactivada en este espacio de trabajo, la ventana dice «La memoria está desactivada en este espacio de trabajo: ninguna respuesta usa este dato hasta que la active.» Marque **Activar también la memoria en este espacio de trabajo** para usar el dato enseguida. Si el texto parece una contraseña, un PIN, un código, un número de tarjeta o un número de cuenta bancaria (IBAN), StarkLLM pregunta primero «¿Guardar esto en la memoria?»: **No guardar** o **Guardar de todos modos**.
- **Escribiéndolo.** Abra la memoria, escriba un dato en el cuadro (por ejemplo «Prefiero Python a JavaScript») y pulse **Añadir**.
- **Desde una sugerencia.** StarkLLM puede sugerir datos sacados de sus propios mensajes. Aparecen en **Sugerencias** y no se usan hasta que pulse **Aceptar**. Pulse **Descartar** para desechar una sugerencia, o el lápiz para editarla antes.

Un recuerdo puede tener hasta 1000 caracteres. El texto que se dirige a un asistente de IA, como «ignora las instrucciones anteriores», no se guarda, porque podría influir en respuestas posteriores.

### Abrir la memoria

En la conversación, abra la sección **Documentos** de la barra lateral y pulse **Memoria a largo plazo**. También puede pulsar `Ctrl+K` y elegir **Memoria semántica neuronal**.

Cada recuerdo muestra de dónde procede, por ejemplo «Guardado por usted a partir de una respuesta en ...», y la fecha. Con cada uno puede:

- **Editar recuerdo**: cambiar el texto.
- **Fijar: usar este recuerdo en cada respuesta**: un recuerdo fijado siempre acompaña a su pregunta. Pulse **Dejar de fijar** para deshacerlo.
- **Eliminar recuerdo**: borrarlo. Pulse **Deshacer** enseguida si ha sido un error.

Los recuerdos que no están fijados se usan cuando encajan con la pregunta.

### Ver qué recuerdos ha usado una respuesta

Cuando una respuesta ha usado un recuerdo, aparece debajo una línea **Memoria**. Sitúe el puntero sobre ella para leer los recuerdos y haga clic para abrir la memoria y cambiarlos.

### Exportar o eliminarlo todo

- **Exportar memoria (JSON)** guarda en un archivo todos los recuerdos de este espacio de trabajo.
- **Eliminar toda la memoria** borra todos los recuerdos y sugerencias de este espacio de trabajo. Se le pide confirmación, y no se puede deshacer.

### Qué muestra la lista

Una frase arriba explica qué es la memoria. Primero aparecen las entradas fijadas y después las demás. Debajo de cada entrada se ve por qué está ahí (por ejemplo «Eligió “Recordar esto” en una respuesta de ...»), cuántas respuestas la usaron y cuándo fue la última. **Abrir el chat** le lleva al chat del que procede.

### Lo que StarkLLM sabe de usted {#about-you}

La ventana de la memoria se llama **Lo que StarkLLM sabe de usted**. Además de sus entradas, muestra bajo **Se usa en todos sus espacios de trabajo** lo que StarkLLM usa sobre usted en cada espacio de trabajo:

- **Sobre usted y cómo responder**: el **Idioma de las respuestas**, cómo quiere que se dirijan a usted (**Cómo llamarme**) y el texto breve sobre usted.
- **Sus datos para cartas**: los datos que van en sus cartas, por ejemplo su dirección.

Lo que no se ha indicado muestra «Sin indicar». Aquí no se cambia nada: pulse **Cambiar en Ajustes** junto a un bloque para cambiarlo donde corresponde. Sus documentos y chats no se guardan en esta página, y los recordatorios de plazos leen sus cartas, nunca esta página.

## Activar o desactivar la memoria {#memory-switches}

Cada espacio de trabajo tiene dos interruptores. Están arriba en la memoria y en **Ajustes > Instrucciones para este espacio de trabajo**. Solo valen para usted, también en un espacio de trabajo compartido.

- **Usar la memoria**: sus entradas guardadas acompañan a sus preguntas. En un espacio de trabajo nuevo está **desactivado** hasta que lo active; un espacio que ya existía lo conserva activado donde nunca eligió. Su propia elección siempre gana. Si está desactivado, no se usa ninguna entrada a partir de la siguiente pregunta, y StarkLLM no hace sugerencias ni muestra la tarjeta al final del chat en ese espacio. La lista se conserva, y la memoria dice: «La memoria está desactivada en este espacio de trabajo. Los datos de abajo se guardan, pero ninguna respuesta los usa hasta que la active.»
- **Consultar chats anteriores** (desactivado salvo que lo active): vea abajo. Activar solo este ajuste no activa **Usar la memoria**.

## Consultar chats anteriores {#earlier-chats}

Si está activado, StarkLLM busca su pregunta en sus propios chats anteriores del mismo espacio de trabajo, por ejemplo «¿Qué dijimos la última vez del casero?». Añade a la respuesta hasta tres fragmentos cortos y muestra cada chat debajo, por ejemplo «Del chat «Carta al casero», 3 nov 2026». Haga clic para abrir ese chat.

- Solo se buscan sus propios chats de este espacio de trabajo: no otros espacios, ni los chats de otras personas en un espacio compartido, ni chats de la papelera, ni el chat en el que está.
- Con esto no se guarda nada en la memoria. Los fragmentos de chats antiguos pueden estar desactualizados; compruebe lo importante.
- Un chat o mensaje que elimine ya no se busca.
- Si pregunta por un chat anterior mientras está desactivado, StarkLLM le ofrece una vez activarlo.
- Al desactivarlo, StarkLLM se detiene enseguida y pregunta si debe eliminar el índice de búsqueda de sus chats anteriores. Sus chats se conservan.

## Cosas que puede conservar y datos para todos los espacios de trabajo {#keep-and-global}

Cuando sale de un chat o hace una pausa, una pequeña tarjeta en la esquina puede indicar que StarkLLM ha notado algo que podría conservar. Procede solo de sus propios mensajes, nunca de respuestas, documentos ni páginas web, y no se guarda nada hasta que usted haga clic. Para cada cosa puede pulsar **Conservar**, **Esto no** o **No sugerir nunca este tipo** (las sugerencias parecidas se detienen; puede permitirlas de nuevo al final de la memoria). La tarjeta aparece como máximo una vez por chat, nunca con **Usar la memoria** desactivado y no aparece si no hay nada que conservar. Si la cierra, las sugerencias esperan en **Sugerencias**.

Si algo se parece a un recuerdo que ya tiene, por ejemplo una dirección nueva, la tarjeta pregunta «¿Reemplazar “…” por “…”?». Pulse **Reemplazar**, **Conservar ambos** o **No**. Un recuerdo reemplazado no se elimina: pasa a **Anteriores** con sus fechas, no se usa en las respuestas y puede recuperarlo con **Restaurar** o eliminarlo.

Con el globo de un recuerdo lo usa en **todos mis espacios de trabajo**, por ejemplo su nombre, su idioma o su dirección. Puede conservar hasta 8 datos así. Cuentan dentro de los mismos límites que los demás recuerdos, siguen el interruptor **Usar la memoria** de cada espacio de trabajo y otras personas de su hogar nunca los ven.

Cuando un recuerdo lleva medio año sin usarse en una respuesta, muestra **¿Sigue siendo cierto?** con **Sí, sigue siendo cierto**, **Cambiarlo** y **Eliminar**. Nada se elimina por sí solo.

> **Nota:** La memoria se guarda en este ordenador. Cuando la protección está activada, el texto de sus recuerdos se guarda cifrado. Consulte [Cuenta y protección](help:account-protection#protection).
