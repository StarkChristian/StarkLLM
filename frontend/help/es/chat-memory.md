---
title: Conversaciones largas y la memoria de la conversación
summary: Vea cuánto de la memoria de la IA llena una conversación, resuma una conversación larga y decida cuándo lo hace StarkLLM por sí mismo.
keywords: tokens, contexto, tamaño de contexto, memoria de la conversación, conversación larga, chat largo, resumen, resumir, comprimir, olvidar, indicador, ajustes de la conversación
---

Un modelo de IA solo puede leer una cantidad limitada de texto de una vez: su tamaño de contexto, contado en tokens (unas tres cuartas partes de una palabra cada uno). Su pregunta, las instrucciones, los pasajes de sus documentos y la conversación hasta ahora tienen que caber en él.

## El indicador de memoria {#meter}

Debajo del modelo de IA en la barra lateral, una pequeña barra muestra cuánto del tamaño de contexto del modelo actual llenó la conversación en la última respuesta, por ejemplo «6.2k / 16k · 38 %». Pase el puntero por encima para ver qué lo llena: historial de la conversación, documentos, el resumen de la conversación e instrucciones. Haga clic para abrir el resumen de la conversación.

## El resumen de una conversación larga {#summary}

Cuando la memoria se llena, StarkLLM escribe para la IA un breve resumen de la parte más antigua de la conversación: lo que usted le pidió mantener, los datos que dio, objetivos, decisiones, documentos y preguntas abiertas. Sus mensajes se quedan en la conversación; solo cambia lo que lee la IA. Una línea en la conversación muestra dónde termina el resumen.

- Bajo una respuesta, elija **Resumir todo hasta aquí** para hacerlo usted.
- En la ventana del resumen puede leerlo y corregirlo, retirarlo con **Deshacer el resumen** o elegir **Empezar una conversación nueva con este resumen**.

StarkLLM compara las cifras y las fechas del resumen con sus mensajes. «(?)» detrás de una cifra significa que no se encontró allí: compruébela, por favor. Si un mensaje de la conversación parecía una estafa, el resumen lo conserva en **Advertencias**. Aun así, a un resumen le puede faltar algo; por eso, fije lo que sea importante.

¿Está trabajando en un discurso o una carta en una conversación larga? Escriba: «Muéstrame el discurso completo tal como está». StarkLLM muestra entonces la versión más reciente palabra por palabra, tal como está en la conversación; la IA no la vuelve a escribir. Los cambios que usted pidió y que aún faltan se indican debajo. Esto funciona si la conversación contiene al menos dos versiones del texto, el espacio de trabajo no tiene documentos y usted no pregunta nada más. Si no, responde la IA y el texto puede variar: compárelo con la versión anterior.

## Fijar lo que debe quedarse {#pins}

Algunas cosas deben llegar a la IA palabra por palabra, como una cláusula de un contrato o una dirección exacta. Elija el alfiler bajo un mensaje: así se queda completo en lo que lee la IA, también en una conversación muy larga. En la ventana del resumen puede ver los mensajes fijados, desfijarlos y fijar un documento del espacio de trabajo: la IA lo conoce en cada pregunta y sus pasajes tienen preferencia cuando StarkLLM busca. En una conversación se pueden fijar hasta 10 mensajes y 5 documentos.

## Ajustes de las conversaciones {#settings}

Abra **Ajustes** > **Respuestas y modelo de IA**. Allí decide con **Resumir automáticamente las conversaciones largas** si StarkLLM lo hace por sí mismo. Las demás opciones están en la parte **Para expertos**:

- **Cuándo se resume un chat largo**: cuánto debe haberse llenado la memoria (75 % por defecto).
- **Últimas preguntas que se guardan palabra por palabra**: ese número de preguntas con sus respuestas no se resume nunca (3 por defecto).
- **Cuánto lee la IA de una vez**: el tamaño de contexto del modelo actual. StarkLLM nunca supera lo que este ordenador permite para él. Más grande significa que la IA lee más de una vez, pero necesita más memoria y responde más despacio.
