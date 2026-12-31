---
title: Conexiones, herramientas locales y otras aplicaciones
summary: Conecte StarkLLM con aplicaciones de este ordenador, añada sus propios servidores de herramientas (MCP) y deje que otros programas usen StarkLLM con una clave.
keywords: conexiones, aplicaciones, MCP, servidor de herramientas, herramientas, herramientas locales, mcpb, paquete, instalar, Obsidian, Zotero, Blender, otras aplicaciones, API, VS Code, Cursor, clave, integración, n8n
---

StarkLLM puede trabajar junto con otros programas de este ordenador. Para ello hay tres páginas en **Ajustes** > **Aplicaciones y herramientas**: **Conexiones**, **Herramientas locales** y **Otras aplicaciones**. Las conexiones y los servidores de herramientas requieren la aplicación de escritorio, y se detienen mientras el interruptor de privacidad está en Sin conexión o Confidencial.

## Conectar una aplicación {#connections}

**Conexiones** muestra conexiones ya preparadas para aplicaciones populares. StarkLLM instala por sí mismo lo que hace falta. Cada entrada muestra los sistemas en los que funciona, y la lista incluye, por ejemplo, Paperless-ngx, Nextcloud, Time, MarkItDown y Docling. Una conexión que lee archivos solo recibe los archivos de las carpetas que usted eligió. Un Nextcloud en internet solo se permite con https.

1. Abra **Ajustes** > **Aplicaciones y herramientas** > **Conexiones**.
2. Busque la aplicación y haga clic en **Instalar**. Lea **Antes de empezar**: algunas aplicaciones necesitan primero un paso por su parte.
3. Rellene el formulario, por ejemplo elija una carpeta con **Elegir carpeta…**, y haga clic en **Instalar y conectar**.
4. Después de instalarla, todas las herramientas de la conexión están desactivadas. Active solo las que quiera usar.

Cuando la IA quiere usar una herramienta en la conversación, primero se lo pregunta. Las herramientas que solo leen se pueden permitir para una sesión. Las herramientas que modifican, ejecutan, envían o eliminan preguntan cada vez y muestran todo lo que enviarían. Las contraseñas y claves se guardan en el Administrador de credenciales de Windows.

Si una respuesta de una conversación ha usado sus documentos, una página web o una búsqueda web, StarkLLM pregunta con más cuidado en esa conversación: una herramienta que modifica, ejecuta, envía o elimina algo necesita además que marque la casilla **He revisado los argumentos y quiero que se ejecute.**, y una herramienta que solo lee vuelve a preguntar, aunque la haya permitido para la sesión. Desde la versión 2.9.1 esto también vale para una respuesta que acaba de recibir, no solo para las conversaciones que abra de nuevo más tarde.

También puede instalar una conexión empaquetada (un archivo .mcpb) con **Elegir un archivo .mcpb…** o soltándola en la página. StarkLLM muestra primero lo que contiene; instálela solo si confía en su origen.

**Mostrar el registro de llamadas** muestra todas las llamadas a herramientas. **Detener todas las conexiones** cierra a la vez todas las conexiones en marcha y olvida las herramientas que permitió para esta sesión.

## Herramientas locales {#local-tools}

**Ajustes** > **Aplicaciones y herramientas** > **Herramientas locales** sirve para los servidores de herramientas (MCP) que añada usted mismo.

- **La IA puede pedir herramientas** permite a la IA solicitar las herramientas propias de StarkLLM, que solo leen, como listar los archivos de un espacio de trabajo o buscar en la base de conocimiento. Cada llamada necesita su confirmación.
- En **Servidores de herramientas (MCP) en este ordenador**, haga clic en **Añadir un servidor de herramientas**. Póngale un **Nombre** y elija **Un programa que StarkLLM inicia** o **Un servidor que ya funciona en este ordenador (dirección)**. Haga clic en **Añadir e iniciar**.

Un servidor de herramientas es un programa independiente: funciona con sus permisos y puede usar internet. Añada solo servidores de confianza. Cada servidor se puede detener con **Detener**, iniciar con **Iniciar** y eliminar con **Quitar**. Si cambian las herramientas de un servidor, quedan desactivadas hasta que haga clic en **He revisado los cambios**.

## Dejar que otras aplicaciones usen StarkLLM {#other-apps}

**Ajustes** > **Aplicaciones y herramientas** > **Otras aplicaciones** permite que programas de este ordenador, como VS Code, Cursor, asistentes de IA compatibles con MCP o sus propios scripts, busquen en sus documentos y hagan preguntas sobre ellos. No pueden cambiar ni eliminar nada.

1. Active **Permitir otras aplicaciones**. Solo el administrador puede cambiar esto.
2. En **Claves**, escriba un nombre como «VS Code» y haga clic en **Crear clave**. Copie la clave ahora: StarkLLM no puede volver a mostrarla.
3. En **Configurar un programa**, copie la configuración preparada para su programa.

> **Nota:** Lo que lee un programa sale de StarkLLM. Un asistente en la nube envía a su empresa los fragmentos que lee. Conecte solo programas de confianza.

Para cortar el acceso a un programa, elimine su clave (**Eliminar clave**) o desactive **Permitir otras aplicaciones**.

## Su propio n8n {#n8n}

**Ajustes** > **Aplicaciones y herramientas** > **Herramientas locales** > **Su propio n8n** conecta StarkLLM con su propio n8n a través del acceso MCP de n8n. El asistente trabaja entonces en n8n por usted, sin hacer clic en la página de n8n.

1. En n8n, abra **Settings › AI › Instance level MCP** y haga clic en **Enable**. En **Connect a client**, elija el token de acceso (API key), no OAuth, y cópielo. n8n lo muestra solo una vez.
2. En cada flujo de trabajo que el asistente pueda ver, active **Available in MCP** en los ajustes del flujo de trabajo. Los flujos de trabajo nuevos que crea el asistente lo tienen. Si el asistente no encuentra flujos de trabajo, aún no hay ninguno disponible en MCP; no hay nada roto.
3. En StarkLLM, escriba la dirección de n8n (normalmente http://127.0.0.1:5678) y el token, y haga clic en **Conectar**. También puede pegar en el campo de dirección todo el JSON que n8n muestra en **Connect a client**; StarkLLM toma de él la dirección y el token.

En la conversación ya puede pedir al asistente que liste, explique, cree, cambie, ejecute y pruebe flujos de trabajo. Listar, explicar, crear y cambiar ocurren sin preguntar. Ejecutar un flujo de trabajo, ejecutarlo de prueba, activarlo y eliminarlo siempre esperan su **Confirmar y ejecutar** en la conversación. La tarjeta muestra el nombre del flujo de trabajo y dice qué va a pasar: una ejecución usa sus servicios reales y puede enviar, publicar, pagar o cambiar datos; una ejecución de prueba usa datos de prueba para los disparadores, los inicios de sesión y las solicitudes web, y sus demás pasos se ejecutan de verdad.

- **Copias de seguridad:** antes de cada cambio, eliminación o restauración, StarkLLM guarda el flujo de trabajo como archivo en su carpeta de datos (las últimas 20 versiones de cada flujo de trabajo). Bajo el resultado en la conversación, **Restaurar la versión de antes de este cambio** lo devuelve. La página lista las copias de seguridad de cada flujo de trabajo con su hora; **Restaurar** devuelve una después de que usted confirme. Un flujo de trabajo eliminado vuelve como un flujo nuevo, desactivado; el antiguo queda en el archivo de n8n.
- **Comprobado:** después de cada cambio, StarkLLM vuelve a leer el flujo de trabajo desde n8n e informa solo de lo que leyó.
- **Conexión:** al abrir esta página, StarkLLM comprueba que n8n responde; **Volver a conectar** lo comprueba de nuevo. Si n8n no estaba en marcha, la conexión vuelve sola en pocos minutos. Si n8n rechaza el token guardado (ocurre cuando n8n se reinicia), StarkLLM lo quita: cree un token nuevo en n8n y péguelo aquí.
- **Dónde:** solo una dirección en este ordenador o en su red doméstica, o un host que añada en **Otros hosts** (solo https). El token se guarda en el Administrador de credenciales de Windows.

> **Nota:** n8n es un programa independiente de sus propios creadores. StarkLLM no lo incluye ni lo instala; usted ejecuta su propio n8n. Use una versión actual de n8n (2.50.19 o posterior, 3.7.5 o posterior, o 3.8.1 o posterior) y manténgala actualizada: sus creadores publican correcciones con regularidad.
