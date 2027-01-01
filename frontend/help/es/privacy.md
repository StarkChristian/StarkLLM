---
title: Interruptor de privacidad y red
summary: Elija Conectado, Sin conexión o Confidencial, vea qué bloquea cada modo y compruebe cada conexión que hace StarkLLM.
keywords: privacidad, sin conexión, offline, totalmente sin conexión, confidencial, conectado, internet, red, conexiones, telemetría, cookies, reglas de sitios, herramientas locales, registro de red, exportar
---

StarkLLM no envía nada salvo que usted active una función en línea. Las pocas excepciones se nombran aquí: las descargas de modelos del primer inicio, la comprobación de actualizaciones (si usted la permite), las tareas web que usted inicia y el enlace con el teléfono fuera de casa a través del relé de StarkLLM. El interruptor de privacidad de la barra superior le permite cortar todas las conexiones a la vez, y **Ajustes** > **Privacidad y permisos** muestra cada conexión que ha hecho la aplicación.

## Los tres modos de privacidad {#levels}

El interruptor está al final de la barra superior, en todas las páginas. Tiene tres posiciones:

- **Conectado**: se permiten las funciones de internet que usted ha activado, por ejemplo la búsqueda web, las tareas web, las actualizaciones, la descarga de modelos, los proveedores de IA en línea y la conexión con el teléfono.
- **Sin conexión**: StarkLLM no envía nada a internet. La búsqueda web, las tareas web, las actualizaciones, las descargas, los proveedores de IA en línea, los servidores de herramientas y la conexión con el teléfono están desactivados. Todo lo que hay en este ordenador sigue funcionando: la conversación, los documentos, la búsqueda y el modelo de IA.
- **Confidencial**: como Sin conexión, y además StarkLLM no ejecuta tareas en una carpeta de proyecto y sus botones de copiar no ponen nada en el portapapeles. StarkLLM nunca envía sus documentos fuera de este ordenador.

Sitúe el puntero sobre una posición para leer qué permite. Un modo más privado se aplica al instante. Un modo menos privado pregunta antes: elija **Cambiar a «Conectado»** (o **Cambiar a «Sin conexión»**) para confirmarlo, o **Seguir en privado** para mantener el modo actual. Sin conexión y Confidencial también detienen lo que está en curso en ese momento: las descargas y las respuestas en línea se paran al instante. Dos excepciones: una búsqueda web ya iniciada puede tardar unos segundos más y, con Docker, una descarga ya iniciada del propio motor continúa hasta el final. El interruptor es también una insignia: su palabra muestra en todo momento en qué modo está StarkLLM, **Conectado**, **Sin conexión** o **Confidencial**. Su texto emergente dice: «Conectado: se permiten las funciones de internet que usted activó (búsqueda web, tareas web, actualizaciones, descargas de modelos, proveedores de IA en línea, enlace con el teléfono). Todas las conexiones aparecen en Ajustes > Privacidad y permisos.» «Sin conexión: nada sale a internet. Sin búsqueda web, tareas web, actualizaciones, descargas, proveedores de IA en línea, servidores de herramientas ni enlace con el teléfono. Todo lo que está en este PC sigue funcionando.» «Confidencial: como Sin conexión, y además StarkLLM no ejecuta tareas en una carpeta de proyecto ni copia nada al portapapeles. Sus documentos nunca salen de este PC.»

El modo se mantiene después de reiniciar y lo aplican la aplicación y su motor, no solo la página. Mientras está en Sin conexión o Confidencial, el interruptor **Búsqueda web** y el modo **Tarea web** de la conversación aparecen desactivados; lo que tenía activado vuelve cuando regresa a Conectado.

> **Nota:** El primer inicio necesita internet una vez, para descargar el motor y un modelo de IA. Hágalo antes de cambiar a Sin conexión.

En la aplicación de escritorio, el menú de la bandeja del sistema también muestra el modo actual.

## La página Privacidad y permisos {#settings}

Abra **Ajustes** > **Privacidad y permisos**. Allí encontrará:

- **Modo de privacidad**: el mismo interruptor que en la barra superior, con una breve explicación.
- **Qué bloquea cada modo**: una tabla que muestra, función por función, qué está **Permitido** y qué está **Desactivado** en cada modo.
- En la aplicación de escritorio, la sección de **Lucy by StarkLLM**, la ventana de navegador que se usa para las tareas web: **Borrar sus cookies e inicios de sesión**, su elección para los **Avisos de cookies en las tareas web** (**Aceptar**, **Solo las necesarias** o todavía sin decidir), las reglas de sitios que haya establecido («siempre permitido» o «nunca», cada una con **Quitar**), **Herramientas locales de este ordenador** y **Tareas web programadas**. Consulte [Tareas web](help:web-tasks).
- **Conexiones**: la lista de todas las conexiones salientes de la aplicación y su motor, con la hora, el destino, la finalidad, el tamaño y el resultado.

Encima de la lista puede mostrar **Todas** las conexiones, solo las que **Salieron del ordenador** o solo las que fueron **Bloqueadas**. Desmarque **En vivo** para que la lista deje de actualizarse, use **Actualizar** para actualizarla a mano, expórtela como **CSV** o **JSON**, o bórrela con **Vaciar la lista**.

La lista muestra el servidor y el tamaño, nunca la dirección de una página, un término de búsqueda ni un nombre de archivo. Solo se guarda en este ordenador. StarkLLM no envía datos de uso (telemetría) en ningún modo.

Los programas que StarkLLM no controla, como el propio Ollama, Docker o su navegador, no aparecen en esta lista.

El registro del motor de StarkLLM nombra un documento solo con un número, no con su nombre ni su carpeta. El registro del motor sin Docker guarda solo sus tres últimos arranques.
