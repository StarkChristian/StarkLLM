---
title: Tareas web y el terminal
summary: Deje que StarkLLM haga una tarea en sitios web con su propio navegador, la repita de forma programada o trabaje en una carpeta de proyecto, preguntando siempre antes de los pasos arriesgados.
keywords: tarea web, navegador, Lucy by StarkLLM, sitio web, vuelos, precios, comparar precios, tomar el control, detener, programar, repetir, terminal, carpeta de proyecto, comandos, archivos, aviso de cookies
---

Con una tarea web, StarkLLM trabaja en sitios web por usted, por ejemplo para comparar precios. Usa su propia ventana de navegador, **Lucy by StarkLLM**, nunca su navegador personal. Las tareas web y el terminal solo funcionan en la aplicación de escritorio para Windows, todavía no en Mac. Las tareas web necesitan que el interruptor de privacidad esté en **Conectado**.

## Iniciar una tarea web {#start}

1. En la conversación, abra el menú **+** y elija **Tarea web** en **Modos**. Aparece una etiqueta azul **Tarea web** en el cuadro de mensaje.
2. Escriba la tarea, por ejemplo «Busca el tren más barato de Berlín a Hamburgo el próximo viernes», y envíela.
3. StarkLLM abre su ventana de navegador. Una tarjeta en la conversación muestra los pasos.

Mientras la IA trabaja, un marco violeta rodea la página y sus clics no llegan a ella. Para hacer algo usted mismo, elija **Tomar el control**; cuando termine, elija **Devolver a StarkLLM**. **Detener** en la ventana del navegador termina la tarea, y cerrar la ventana también.

StarkLLM pregunta antes de actuar:

- Antes de un clic que pueda reservar, enviar o eliminar, la tarjeta le pide que elija **Permitir este clic** o **No permitir**.
- Pagar, comprar, hacer transferencias e iniciar sesión son siempre pasos que hace usted. StarkLLM no pulsa un botón que reconoce como pagar, comprar o mover dinero, ni siquiera después de un sí: la tarea se detiene antes y le dice qué paso le queda por hacer. Si no está seguro, primero le pregunta.
- StarkLLM también mira la propia página y, en caso de duda, pregunta en lugar de detenerse. Cuando se juntan varias señales de pago (por ejemplo, una página de pago con un campo para una tarjeta, o un formulario con un número de cuenta y un importe), no pulsa ningún botón que actúe ni envía nada del formulario, diga lo que diga el botón; la tarea se detiene ahí y le dice qué paso le queda por hacer a usted. Cuando hay una sola señal (por ejemplo, una tarjeta guardada o un total con una forma de pagar), le pregunta primero. Elija **Permitir este clic** solo si el clic no paga, no compra y no inicia sesión; si no, elija **No permitir** y hágalo usted mismo. Un botón cuyo nombre entero es una palabra de pago, como «Comprar ahora», sigue deteniendo la tarea.
- StarkLLM nunca escribe contraseñas, datos de pago ni códigos, nunca responde a una comprobación de que es una persona y nunca marca una casilla que acepte condiciones. Haga usted esos pasos en la ventana y luego pulse **Continuar** (u **Omitir**).
- Antes de trabajar en un sitio de un banco, de pagos, de salud o de la Administración, pregunta: **Permitir para esta tarea**, **Permitir siempre este sitio**, **Ahora no** o **Nunca en este sitio**. Los sitios para adultos están bloqueados.
- En el primer aviso de cookies, pregunta una vez si quiere aceptar las cookies (**Aceptar**) o **Solo las necesarias**, y recuerda su respuesta para todos los sitios web.

Cuando la tarea termina, la respuesta se queda en la conversación. Puede usar **Guardar esta página en el espacio de trabajo** y preguntar sobre ella más tarde. **Abrir Lucy by StarkLLM** abre el navegador para su propio uso. Las tareas web funcionan mucho mejor con un modelo local más grande (14B o más).

## El navegador para usted {#browser}

El botón grande **Abrir el navegador**, encima del menú, abre la ventana del navegador en cualquier momento. También avisa cuando Lucy le necesita; su pregunta está en la conversación.

- Escriba arriba una dirección web o una búsqueda. Las búsquedas van a DuckDuckGo, y solo cuando pulsa `Enter`.
- Puede abrir varias pestañas, guardar páginas en **Favoritos** y encontrar las páginas visitadas en **Historial**. Ambos se guardan cifrados y solo en este ordenador.
- La página de inicio muestra **Más usados** y **Siga donde lo dejó**. **Borrar el historial** vacía ambos.

El navegador está apagado en el modo **Sin conexión** y **Confidencial**.

## Tareas web programadas {#scheduled}

Después de una tarea web terminada, elija **Repetir esta tarea**, escoja **a diario** o **cada semana**, un día y una hora, y haga clic en **Programar**. Una tarea programada se ejecuta sola mientras StarkLLM está en marcha y con conexión. Solo mira: a todas las preguntas se responde «no», así que nunca compra, reserva ni envía nada. Solo usa sus inicios de sesión si marca **Puede usar sus inicios de sesión de Lucy by StarkLLM**. Una notificación le avisa cuando una respuesta ha cambiado. Si una ejecución se detiene antes de un paso que le toca a usted, no cuenta como terminada: la última respuesta se queda como estaba.

Gestiónelas en **Ajustes** > **Privacidad y permisos**, en **Tareas web programadas**: **Ejecutar ahora**, **Pausar**, **Quitar** y **Última respuesta**.

## Trabajar en una carpeta de proyecto {#project-folder}

Primero active **Mostrar el terminal en el menú +** en **Ajustes** > **Privacidad y permisos**. Luego abra el menú **+** en la conversación, elija **Terminal** en **Modos** y elija una carpeta de proyecto (no una unidad entera, su carpeta de usuario ni una carpeta del sistema). Entonces StarkLLM puede leer y cambiar sus archivos y ejecutar comandos en ella. Esto también funciona en el modo Sin conexión, pero no en el modo Confidencial.

- Cada cambio en un archivo se muestra primero: **Aplicar este cambio**, **Aplicar todos los cambios de esta tarea** o **No cambiar**.
- Cada comando pregunta: **Ejecutar una vez** o **No ejecutar**. Solo con `git status`, `git diff`, `git log`, `git show` y `git branch` aparece también **Permitir este comando para la tarea**. Las pruebas, los scripts, los comandos que usan internet y los comandos encadenados (varios comandos en una línea) preguntan siempre. La pregunta muestra el comando exactamente como se ejecuta: los caracteres que no se ven aparecen como `⟨U+200B⟩` y cada parte de un comando encadenado se muestra en una línea aparte. Algunos comandos que solo consultan se ejecutan sin preguntar.
- Puede que StarkLLM vuelva a preguntar en una ventana propia. Si no la ve, haga clic en StarkLLM en la barra de tareas.
- Después de la tarea, **Deshacer los cambios de archivos** deja los archivos como estaban. Los cambios hechos por comandos, como los paquetes instalados, no se deshacen.

Para dejar de usar la carpeta, haga clic en la **x** (**Dejar de usar esta carpeta**) de la etiqueta **Terminal** en el cuadro de mensaje.
