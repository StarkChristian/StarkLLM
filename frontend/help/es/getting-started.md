---
title: Primeros pasos
summary: Qué ocurre en el primer inicio, cómo funciona la visita guiada, dónde encontrar ayuda y quién es Lucy.
keywords: inicio, primer inicio, instalación, configuración, bienvenida, visita guiada, tour, guía, ayuda, centro de ayuda, F1, Lucy, robot, introducción, principiante
---

StarkLLM es un asistente privado para sus cartas y documentos. Funciona en este ordenador: sus archivos, conversaciones y respuestas se quedan aquí.

## El primer inicio {#first-start}

Cuando StarkLLM se abre por primera vez, la página **Le damos la bienvenida a StarkLLM** comprueba que todo lo necesario está listo: el **Servidor API del backend**, el **Motor de Ollama**, un modelo de texto y un modelo de embeddings. La primera vez, el motor puede tardar uno o dos minutos en arrancar. La página espera y abre la aplicación por sí sola en cuanto todo está listo.

- **Volver a comprobar el estado** repite la comprobación.
- **Omitir / Continuar de todos modos** abre la aplicación aunque alguna parte aún no esté lista.

Después, StarkLLM crea su primer espacio de trabajo, llamado «Mis documentos», para que pueda añadir una carta enseguida. Una breve tarjeta, **Modelo de IA elegido para este ordenador**, explica una sola vez qué modelo de IA se ha elegido para su ordenador. Más adelante puede elegir otro en el Centro de modelos.

## La visita guiada {#tour}

La visita le muestra los lugares más importantes en ocho pasos breves: conversar, añadir documentos, los espacios de trabajo, el interruptor de privacidad, los plazos y la bandeja de entrada, las tareas web, su teléfono, y los ajustes y temas.

1. Lea el paso y mire la parte de la ventana que señala.
2. Pulse **Siguiente** para continuar, o **Atrás** para volver a ver el paso anterior.
3. Pulse **Omitir** para cerrar la visita. Después ya no se abre sola; puede volver a iniciarla en el Centro de ayuda.
4. Pulse **No volver a mostrar** si no quiere que la visita se abra sola.

Puede volver a ver la visita en cualquier momento: abra el Centro de ayuda y pulse **Volver a iniciar la visita guiada**.

## StarkLLM en un Mac {#mac}

Desde la versión 2.9.0 existe StarkLLM para Mac. Es la primera versión para Mac.

- **Necesita**: un Mac con chip de Apple (M1 o posterior), macOS 15 o posterior, 8 GB de memoria (mejor 16 GB o más), 15 GB de espacio libre y Ollama, que ejecuta los modelos de IA. Los Mac con Intel no son compatibles.
- **Instalar**: abra el archivo .dmg y arrastre StarkLLM a la carpeta Aplicaciones.
- **El primer inicio**: macOS puede avisar de que StarkLLM es una app descargada de internet y preguntar si quiere abrirla. Añade que Apple comprobó la app en busca de software malicioso y no encontró ninguno. Pulse **Abrir**. macOS lo pregunta solo la primera vez. StarkLLM está firmada y comprobada por Apple, así que no hace falta cambiar ningún ajuste de macOS.
- **El llavero**: macOS puede preguntar si StarkLLM puede usar su clave del llavero («StarkLLM Safe Storage»). StarkLLM se abre sin esperar su respuesta. Hasta que elija «Permitir», no puede abrir ni guardar contraseñas y claves, y se lo dice.
- **Aún no disponible en el Mac**: las tareas web en la ventana de navegador propia de StarkLLM, el terminal, las conexiones que inician un programa, grabar el sonido del propio Mac en una reunión e instalar las actualizaciones por sí solo. StarkLLM le avisa cuando hay una versión nueva y ofrece abrir la página de descarga.

## Obtener ayuda {#help}

El Centro de ayuda explica cada parte de StarkLLM. Hay tres formas de abrirlo:

- el botón **?** en la parte inferior de la barra lateral,
- el botón **?** de una página o de un cuadro de diálogo, que abre la ayuda justo de ese lugar,
- la tecla `F1`.

La página de inicio del Centro de ayuda también tiene una tarjeta **¿Qué más puedo hacer?**: además de sus documentos, StarkLLM puede hacer tareas en sitios web, trabajar con su n8n y responder en su teléfono. Cada título abre su artículo de ayuda. El Centro de ayuda forma parte de la aplicación y funciona sin conexión a internet. Use su cuadro de búsqueda para encontrar un artículo: escriba unas palabras, por ejemplo «plazo» o «copia de seguridad».

También puede [preguntar a Lucy](help:support#ask-lucy) «¿Cómo hago…?» o [enviar una pregunta al soporte](help:support#support).

## Lucy, la robot ayudante {#lucy}

Lucy es la pequeña robot azul de StarkLLM. Cuando el recorrido guiado termina por primera vez, le saluda una sola vez en el **Panel** con un breve consejo: las preguntas como «¿Cómo hago…?» tienen respuesta en la ayuda, con el botón **?** o `F1`. Pulse **Entendido** para cerrar su mensaje; no vuelve a aparecer. Después solo aparece en las páginas vacías, por ejemplo cuando todavía no tiene documentos, con un breve consejo sobre qué hacer allí.

Lucy nunca tapa botones y nunca aparece en los mensajes de error. Para ocultarla, pulse **Ocultar a Lucy** en su bocadillo. Para que vuelva, vaya a **Ajustes** > **Apariencia e idioma** y active **Mostrar a Lucy, la robot ayudante**.

> **Nota:** StarkLLM es un asistente de IA. Sus respuestas pueden contener errores, así que compruebe la información importante en el documento original.

Siguientes pasos: [Haga su primera pregunta](help:chat#ask) o [añada un documento](help:documents#add).
