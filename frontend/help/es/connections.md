---
title: Conexiones, herramientas locales y otras aplicaciones
summary: Conecte StarkLLM con aplicaciones de este PC, añada sus propios servidores de herramientas (MCP) y deje que otros programas usen StarkLLM con una clave.
keywords: conexiones, aplicaciones, MCP, servidor de herramientas, herramientas, herramientas locales, mcpb, paquete, instalar, Obsidian, Zotero, Blender, otras aplicaciones, API, VS Code, Cursor, clave, integración, n8n
---

StarkLLM puede trabajar junto con otros programas de este PC. Para ello hay tres páginas en **Ajustes** > **Aplicaciones y conexiones**: **Conexiones**, **Herramientas locales** y **Otras aplicaciones**. Las conexiones y los servidores de herramientas requieren la aplicación de escritorio, y se detienen mientras el interruptor de privacidad está en Sin conexión o Confidencial.

## Conectar una aplicación {#connections}

**Conexiones** muestra conexiones ya preparadas para aplicaciones populares. StarkLLM instala por sí mismo lo que hace falta.

1. Abra **Ajustes** > **Aplicaciones y conexiones** > **Conexiones**.
2. Busque la aplicación y haga clic en **Instalar**. Lea **Antes de empezar**: algunas aplicaciones necesitan primero un paso por su parte.
3. Rellene el formulario, por ejemplo elija una carpeta con **Elegir carpeta…**, y haga clic en **Instalar y conectar**.
4. Después de instalarla, todas las herramientas de la conexión están desactivadas. Active solo las que quiera usar.

Cuando la IA quiere usar una herramienta en la conversación, primero se lo pregunta. Las herramientas que solo leen se pueden permitir para una sesión. Las herramientas que modifican, ejecutan, envían o eliminan preguntan cada vez y muestran todo lo que enviarían. Las contraseñas y claves se guardan en el Administrador de credenciales de Windows.

También puede instalar una conexión empaquetada (un archivo .mcpb) con **Elegir un archivo .mcpb…** o soltándola en la página. StarkLLM muestra primero lo que contiene; instálela solo si confía en su origen.

**Mostrar el registro de llamadas** muestra todas las llamadas a herramientas. **Detener todas las conexiones** cierra a la vez todas las conexiones en marcha y olvida las herramientas que permitió para esta sesión.

## Herramientas locales {#local-tools}

**Ajustes** > **Aplicaciones y conexiones** > **Herramientas locales** sirve para los servidores de herramientas (MCP) que añada usted mismo.

- **Activar el host MCP local** permite a la IA solicitar las herramientas propias de StarkLLM, que solo leen, como listar los archivos de un espacio de trabajo o buscar en la base de conocimiento. Cada llamada necesita su confirmación.
- En **Servidores de herramientas (MCP) en este PC**, haga clic en **Añadir un servidor de herramientas**. Póngale un **Nombre** y elija **Un programa que StarkLLM inicia** o **Un servidor que ya funciona en este PC (dirección)**. Haga clic en **Añadir e iniciar**.

Un servidor de herramientas es un programa independiente: funciona con sus permisos y puede usar internet. Añada solo servidores de confianza. Cada servidor se puede detener con **Detener**, iniciar con **Iniciar** y eliminar con **Quitar**. Si cambian las herramientas de un servidor, quedan desactivadas hasta que haga clic en **He revisado los cambios**.

## Dejar que otras aplicaciones usen StarkLLM {#other-apps}

**Ajustes** > **Aplicaciones y conexiones** > **Otras aplicaciones** permite que programas de este PC, como VS Code, Cursor, asistentes de IA compatibles con MCP o sus propios scripts, busquen en sus documentos y hagan preguntas sobre ellos. No pueden cambiar ni eliminar nada.

1. Active **Permitir otras aplicaciones**. Solo el administrador puede cambiar esto.
2. En **Claves**, escriba un nombre como «VS Code» y haga clic en **Crear clave**. Copie la clave ahora: StarkLLM no puede volver a mostrarla.
3. En **Configurar un programa**, copie la configuración preparada para su programa.

> **Nota:** Lo que lee un programa sale de StarkLLM. Un asistente en la nube envía a su empresa los fragmentos que lee. Conecte solo programas de confianza.

Para cortar el acceso a un programa, elimine su clave (**Eliminar clave**) o desactive **Permitir otras aplicaciones**.

## Su propio n8n {#n8n}

**Ajustes** > **Aplicaciones y conexiones** > **Herramientas locales** > **Su propio n8n** conecta StarkLLM con su propio n8n a través del acceso MCP de n8n. El asistente trabaja entonces en n8n por usted, sin hacer clic en la página de n8n.

1. En n8n, abra **Settings › AI › Instance level MCP** y haga clic en **Enable**.
2. En cada flujo de trabajo que el asistente pueda ver, active **Available in MCP** en los ajustes del flujo de trabajo. Los flujos de trabajo nuevos que crea el asistente lo tienen. Si el asistente no encuentra flujos de trabajo, aún no hay ninguno disponible en MCP; no hay nada roto.
3. En StarkLLM, escriba la dirección de n8n (normalmente http://127.0.0.1:5678) y haga clic en **Iniciar sesión con n8n**. Su navegador abre n8n: inicie sesión allí y permita el acceso a StarkLLM. Esta conexión sigue funcionando cuando n8n se reinicia. O use un token de acceso: en n8n, en **Connect a client**, elija el token de acceso, cópielo (n8n lo muestra solo una vez), péguelo en StarkLLM y haga clic en **Conectar**; todo el JSON que n8n muestra allí también funciona en el campo de dirección. Después de reiniciar n8n hay que crear un token nuevo.

En el chat ya puede pedir al asistente que liste, explique, cree, cambie y pruebe flujos de trabajo. Esto ocurre sin preguntar. Activar un flujo de trabajo y eliminarlo siempre esperan su **Confirmar y ejecutar** en el chat.

- **Copias de seguridad:** antes de cada cambio, eliminación o restauración, StarkLLM guarda el flujo de trabajo como archivo en su carpeta de datos (las últimas 20 versiones de cada flujo de trabajo). Bajo el resultado en el chat, **Restaurar la versión de antes de este cambio** lo devuelve. Un flujo de trabajo eliminado está en el archivo de n8n; n8n puede sacarlo de ahí.
- **Comprobado:** después de cada cambio, StarkLLM vuelve a leer el flujo de trabajo desde n8n e informa solo de lo que leyó.
- **Dónde:** solo una dirección en este PC o en su red doméstica, o un host que añada en **Otros hosts** (solo https). El token, o el inicio de sesión con n8n, se guarda en el Administrador de credenciales de Windows.

> **Nota:** n8n es un programa independiente de sus propios creadores. StarkLLM no lo incluye ni lo instala; usted ejecuta su propio n8n.
