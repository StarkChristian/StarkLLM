---
title: Documentos
summary: Añada cartas, escaneos, fotos y grabaciones a un espacio de trabajo, gestiónelos y grabe una reunión en este ordenador.
keywords: documentos, subir, añadir archivo, carta, escaneo, foto, PDF, Word, grabación, audio, reunión, transcripción, reindexar, estado del documento, eliminar, página web, YouTube, nota
---

Los documentos son las cartas, escaneos, fotos y archivos que StarkLLM lee por usted. Cada documento pertenece a un espacio de trabajo. StarkLLM lo lee en este ordenador y después puede responder preguntas sobre él.

## Añadir un documento {#add}

Puede añadir archivos de varias formas:

- En el **Panel**, pulse **Añadir una carta o un documento**.
- En la conversación, pulse **+** y luego **Añadir un archivo**.
- Suelte archivos en cualquier parte de la ventana de StarkLLM.
- En **Gestionar documentos**, pulse **Subir archivos**.
- En Windows, haga clic con el botón derecho en un archivo y elija **Abrir con** y luego **StarkLLM**. Vea [Abrir con StarkLLM](help:documents#open-with).

Los archivos se añaden al espacio de trabajo abierto.

StarkLLM lee archivos PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), EPUB, de texto, Markdown, CSV, HTML, JSON, XML y de registro (log), además de imágenes (PNG, JPEG, WebP, TIFF). Un archivo puede tener hasta 100 MB.

Un correo guardado (archivo .eml) se puede añadir como cualquier otro archivo. Sus adjuntos también se leen y aparecen como documentos propios.

Las grabaciones como MP3, M4A, WAV, OGG, FLAC, MP4, MOV o WebM se transcriben en este ordenador, con marcas de tiempo. Una grabación puede tener hasta 500 MB y cuatro horas de duración.

Mientras se lee un archivo, puede seguir conversando.

## Gestionar sus documentos {#manage}

En la conversación, abra la sección **Documentos** de la barra lateral y pulse **Gestionar documentos**. La ventana **Documentos del espacio de trabajo** muestra todos los documentos de este espacio de trabajo.

- Escriba en **Buscar documentos por nombre...** o use las pestañas (**Archivos**, **Web**, **YouTube**, **GitHub**, **Notas**) para encontrar un documento.
- Cada documento muestra su estado, por ejemplo **Indexado** (listo), **Fallido** o **Falta**.
- Seleccione un documento para ver sus detalles y el texto que ha leído StarkLLM.

Con el documento seleccionado puede:

- **Abrir**: verlo página a página, buscar en él o pulsar **Descargar archivo original**.
- **Estado del documento**: ver qué ha podido leer StarkLLM y qué puede faltar.
- **Reindexar**: volver a leer el archivo y actualizar la búsqueda.
- **Mover a la papelera** o **Eliminar para siempre**: vea [Papelera](help:documents#trash).

También puede añadir **+ URL web**, **+ Video de YouTube**, **+ Repositorio de GitHub** y **+ Nueva nota**. Los tres primeros necesitan internet, así que solo funcionan cuando el interruptor de privacidad está en **Conectado**.

## Tablas en un PDF {#tables}

Si un PDF tiene una tabla con líneas, StarkLLM puede mostrarla como tabla y guardarla como archivo.

1. En **Gestionar documentos**, seleccione el PDF y pulse **Abrir**.
2. Pulse **Tablas** en la parte superior. El número que aparece al lado indica cuántas tablas se encontraron. **Texto** vuelve a mostrar la página.
3. Las columnas tienen letras y las filas números, como en una hoja de cálculo. **Descargar como CSV** o **Descargar como Excel (XLSX)** guarda una tabla; **Todas las tablas como Excel (XLSX)** las guarda todas en un solo archivo.

Una respuesta sobre un valor de una tabla indica su celda, por ejemplo «Tabla 1, B2»: columna B, fila 2. Así puede encontrar el valor en la tabla y comprobarlo.

Para un PDF que añadió antes de la versión 2.9.0, pulse una vez **Reindexar** para que las respuestas puedan indicar las celdas. Una tabla sin líneas se lee como texto sin formato.

## Abrir con StarkLLM {#open-with}

En la aplicación de escritorio para Windows puede abrir un archivo directamente desde su carpeta: haga clic en él con el botón derecho, elija **Abrir con** y luego **StarkLLM**. Funciona con PDF, Word (.docx), texto, Markdown e imágenes de hasta 100 MB. StarkLLM muestra el nombre del archivo y pregunta qué hacer; antes no se lee ni se añade nada.

- **Añadir y preguntar**: una copia va al espacio de trabajo que usted elija. La encontrará allí y en respuestas posteriores.
- **Solo preguntar**: pregunta sobre el archivo en esta ventana. No se guardan ni el archivo ni las respuestas, y se lee solo en este ordenador. De un archivo largo, StarkLLM usa el principio y las partes que encajan con su pregunta; para buscar en todo el archivo, añádalo.

Copie primero a este ordenador un archivo que esté en otro ordenador o en la red.

## Papelera {#trash}

Las conversaciones y los documentos que elimina van primero a la papelera. Puede eliminar un documento en **Gestionar documentos**, en su fila de la bandeja de entrada o en su vista previa, y una conversación en la barra lateral. Si fue un error, pulse enseguida **Deshacer**.

El botón **Papelera**, abajo en la barra lateral, muestra lo que hay y desde cuándo. Lo que está en la papelera sigue en este ordenador, pero StarkLLM no lo usa: ni en listas, búsquedas o respuestas, ni para los plazos, ni en su teléfono.

- **Restaurar** devuelve una conversación o un documento con todo lo que usted decidió sobre él.
- **Eliminar para siempre** y **Vaciar la papelera** lo quitan de este ordenador, y lo que StarkLLM guardó de él se sobrescribe. StarkLLM pregunta antes; no se puede deshacer. Las copias de seguridad anteriores aún pueden contenerlo.
- Nada se elimina de la papelera por sí solo: solo usted la vacía.

Si guardó datos de una conversación en la memoria a largo plazo, StarkLLM pregunta antes de eliminarla para siempre: **Conservarlos en la memoria** u **Olvidarlos también**. Cada cuenta ve solo su propia papelera. Una conversación que elimina en el teléfono va a la papelera del ordenador. En un espacio de trabajo compartido, la lista de actividad muestra «un documento eliminado» en lugar del nombre de un documento eliminado para siempre. El primer inicio después de una actualización puede tardar unos minutos: StarkLLM reescribe sus datos una vez, después de hacer una copia de ellos, y la pantalla de inicio lo indica.

## Grabar una reunión {#meeting}

1. En **Gestionar documentos**, pulse **Grabar una reunión**.
2. Elija el **Espacio de trabajo para el documento**.
3. En la aplicación de escritorio para Windows puede marcar **Grabar también el sonido de este ordenador (una llamada en línea en este ordenador)**.
4. Avise a todos de que está grabando y marque **Confirmo que todos los participantes de esta reunión han aceptado ser grabados.**
5. Pulse **Iniciar grabación**. Use **Pausar** y **Continuar** cuando lo necesite, y al final **Detener y transcribir**.

La grabación se guarda cada 15 segundos. Si se interrumpió, la ventana le ofrece **Transcribir** la próxima vez. La reunión transcrita aparece entonces como documento en el espacio de trabajo.

Seleccione la reunión en **Gestionar documentos** y pulse **Resumir la reunión** para obtener **Decisiones**, **Puntos abiertos** y **Tareas**. Revise cada tarea y pulse **Añadir a la lista** para incluirla en la lista de plazos de la bandeja de entrada, u **Omitir**. **Eliminar audio, conservar texto** borra la grabación pero conserva el texto.

> **Nota:** Todo se queda en este ordenador: la grabación, el texto y el resumen.

## Traducir una carta {#translate}

Para leer una carta entera en su idioma, ábrala en la vista previa y pulse **Traducir**. El original y una traducción en palabras sencillas, en el idioma de StarkLLM, quedan lado a lado, párrafo por párrafo. En persa y árabe, la traducción va de derecha a izquierda.

- Un texto largo va al modelo por partes. Una barra muestra cuántas están hechas, por ejemplo «Traduciendo: 3 de 8 partes». **Detener**, o cerrar la vista, lo detiene; lo traducido se queda.
- Tras cada parte, StarkLLM revisa cada párrafo: importes, fechas, horas, IBAN, números de referencia, nombres tras un título, nombres de empresa con su forma jurídica, direcciones de correo y web deben estar en la traducción como en el original. Un párrafo que falla, o que el modelo omitió, se vuelve a pedir una vez por separado. Si sigue mal, una línea debajo dice «Compruébelo en el original: …» y muestra los valores. No se adivina nada.
- Una línea sin palabras, como un número de cuenta, se copia sin el modelo.

**Copiar la traducción** copia la traducción; también puede guardarla como Word o PDF. Lleva la nota «Traducción automática con palabras sencillas. Vale el original.» **Traducir de nuevo** empieza de nuevo.

Solo traduce un modelo que funciona en este ordenador, nunca un modelo en la nube. Sin uno, lee «Para traducir hace falta un modelo que funcione en este ordenador.» De la traducción no se guarda nada.

## Rellenar un formulario PDF {#forms}

Abra un formulario PDF en el visor: sus casillas aparecen en **Casillas de este formulario**. Elija una casilla y pulse **¿Qué pongo aquí?** para que se la expliquen con palabras sencillas. Si tiene dudas, pregunte a la oficina que le envió el formulario.

Pulse **Rellenar** para que StarkLLM proponga valores. Solo propone un valor cuando lo tiene de su propia memoria, y dice de dónde viene, por ejemplo «De su memoria: …». Donde no sabe nada, la casilla dice «No se sabe: escríbalo usted». Los números fiscales, de seguro, de identidad y bancarios nunca los pone por sí solo: aparecen como «Compruébelo: …», y usted pulsa **Usar** para aceptar uno. Una casilla sobre otra persona dice «Es de otra persona: escríbalo usted». Puede cambiar cada valor. No se escribe nada en el original y nunca se rellenan las firmas. **Guardar copia rellenada** guarda el resultado como un documento nuevo y **Abrir la copia rellenada** lo muestra. Rellenar un formulario se queda en este ordenador: la explicación viene del modelo de IA de este ordenador, aunque en los Ajustes se haya elegido un servicio en línea, y los demás pasos no usan ningún modelo de IA.

### Guardarlo para el próximo formulario {#form-memory}

Después de **Guardar copia rellenada**, el formulario enumera lo que ha escrito sobre usted, bajo **¿Guardarlo para el próximo formulario?**. Cada línea es corta y usa las palabras del formulario, por ejemplo «Fecha de nacimiento: 12/08/1964».

- Todas las líneas están marcadas. Desmarque lo que no quiera conservar. No se guarda nada hasta que pulse **Guardar los marcados**.
- Los documentos de identidad, los números fiscales y de seguro, los datos bancarios (IBAN), las casillas sobre otras personas y los valores que vinieron de su memoria nunca se ofrecen.
- Si la memoria está desactivada (**Usar la memoria**), no se ofrece nada.
- Una línea guardada es un recuerdo normal. La ve en **Memoria a largo plazo** (vea [Memoria a largo plazo](help:memory#memory)) y puede quitarla allí con **Eliminar recuerdo**. El siguiente formulario la propone.

### Imprimir el formulario {#form-print}

Pulse **Imprimir** para imprimir el formulario con los valores que ve en sus casillas, también antes de guardar una copia. StarkLLM prepara las páginas en este ordenador y abre la ventana de impresión de su sistema. Las páginas permanecen en la memoria de la ventana mientras imprime y se descartan después; no se crea ningún archivo para ellas. Se imprimen como máximo las primeras 50 páginas. Si el formulario tiene más, aparece «Solo se imprimen las primeras 50 páginas.»
