---
title: Instrucciones y plantillas de prompts
summary: Cuente a StarkLLM quién es usted y cómo debe responder, dé a un espacio de trabajo su propio papel y reutilice prompts con plantillas.
keywords: instrucciones personalizadas, perfil, personaje, prompt de sistema, instrucciones del espacio de trabajo, papel, rol, tono, estilo, plantilla de prompt, plantillas, variables, reutilizar prompt
---

Las instrucciones cambian cómo responde StarkLLM sin que tenga que repetirse en cada mensaje. Las instrucciones personalizadas se aplican en todas partes; las instrucciones del espacio de trabajo, solo en un espacio de trabajo.

## Instrucciones personalizadas {#instructions}

Abra **Ajustes** > **Respuestas y modelo de IA** > **Sobre usted y cómo responder**. Hay dos campos:

- **Sobre usted**: lo que StarkLLM debe saber de usted, por ejemplo su profesión o la ciudad donde vive.
- **Cómo debe responder StarkLLM**: por ejemplo «Sé siempre conciso», «Usa viñetas» o «Usa un tono formal».

Elija **Guardar instrucciones**. Se usan en las respuestas de su cuenta en todos los espacios de trabajo.

## Instrucciones para un espacio de trabajo {#workspace}

Un espacio de trabajo puede tener su propio papel, por ejemplo asistente de programación, analista jurídico o profesor de idiomas.

1. Cambie al espacio de trabajo que quiera modificar. La página siempre trabaja con el espacio de trabajo activo y muestra su nombre.
2. Abra **Ajustes** > **Respuestas y modelo de IA** > **Instrucciones para este espacio de trabajo**.
3. Escriba las instrucciones en **Prompt de sistema del espacio de trabajo**.
4. Elija **Guardar instrucciones**.

Las instrucciones se aplican a todos los mensajes nuevos de este espacio de trabajo. Sus instrucciones personalizadas siguen aplicándose también. Para volver al comportamiento normal de StarkLLM, vacíe el campo y vuelva a elegir **Guardar instrucciones**.

Si no hay ningún espacio de trabajo activo, la página le pide que primero cambie a uno.

## Mis palabras {#glossary}

Sus propias traducciones de palabras de sus cartas, por ejemplo «Nebenkosten» = «gastos de comunidad». StarkLLM las usa cuando esa palabra aparece en su pregunta o en el documento, también al traducir.

**Ajustes** > **Respuestas y modelo de IA** > **Mis palabras**: **Palabra de la carta**, **Su traducción**, **Añadir**. **Cargar desde archivo** / **Guardar como archivo**.

También puede decirlo en el chat: «Traduce siempre Nebenkosten como gastos de comunidad». StarkLLM pregunta antes de guardar.

Se guarda solo en este PC y se cifra cuando la protección está activada (Ajustes, Protección).

## Plantillas de prompts {#templates}

Una plantilla de prompt es un texto que usa a menudo, guardado para poder insertarlo con dos clics.

1. En la conversación, elija el botón **+** junto al cuadro de mensaje y luego **Añadir una plantilla de prompt**.
2. En **Plantillas de prompts**, elija **Crear**.
3. Escriba un **Título**, el **Contenido del prompt** y, si quiere, **Etiquetas (opcional)** separadas por comas.
4. Elija **Guardar plantilla**.

Para usar una plantilla, haga clic en ella en la lista. Su texto se añade al cuadro de mensaje, detrás de lo que ya haya escrito. Todavía puede cambiarlo antes de enviarlo.

Las plantillas pueden contener huecos entre llaves dobles, por ejemplo `{{cliente}}` o `{{fecha}}`. Cuando elige una plantilla así, StarkLLM le pide que rellene cada hueco (**Rellenar las variables de la plantilla**); elija **Insertar prompt** para añadir el texto terminado.

Use **Buscar plantillas...** para encontrar una plantilla por su título o sus etiquetas. **Editar** modifica una plantilla; **Eliminar** la borra después de que usted lo confirme.
