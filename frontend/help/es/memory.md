---
title: Memoria a largo plazo
summary: Deje que StarkLLM recuerde los datos que usted elija, como preferencias o nombres, y véalos, cámbielos, fíjelos o elimínelos.
keywords: memoria, memoria a largo plazo, recordar, recordar esto, datos, hechos, preferencias, sugerencias, fijar, olvidar, eliminar memoria, exportar memoria
---

La memoria a largo plazo guarda datos breves que StarkLLM debe tener presentes en conversaciones posteriores, por ejemplo «Mi casero es el señor Weber» o «Responde con frases cortas». La memoria pertenece a un espacio de trabajo: cada espacio de trabajo tiene la suya.

## Cómo funciona la memoria {#memory}

StarkLLM solo guarda lo que usted elige. El texto de documentos, páginas web, correos o herramientas nunca se convierte en memoria por sí solo. Hay tres formas de añadir un recuerdo:

- **Desde un mensaje.** Debajo de un mensaje de la conversación, pulse **Recordar esto**. Revise o acorte el texto y luego pulse **Guardar en la memoria**. Si el texto procede de una respuesta, conserve solo lo que sepa que es cierto, porque las respuestas pueden repetir documentos o páginas web.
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

> **Nota:** La memoria se guarda en este PC. Cuando la protección está activada, el texto de sus recuerdos se guarda cifrado. Consulte [Cuenta y protección](help:account-protection#protection).
