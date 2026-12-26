---
title: Teclado, lector de pantalla y colores
summary: Use StarkLLM solo con el teclado, con un lector de pantalla y con alto contraste: lo que hace la aplicación por usted.
keywords: accesibilidad, teclado, lector de pantalla, NVDA, Narrador, VoiceOver, tabulador, foco, alto contraste, contraste, tamaño del texto
---

StarkLLM se puede usar sin ratón y con un lector de pantalla. Esta página dice qué puede esperar. Las teclas están en [Búsqueda y atajos de teclado](help:search#shortcuts). No se han probado todos los lectores de pantalla ni todas las configuraciones: si algo le resulta difícil, díganoslo ([Enviar una pregunta o una sugerencia](help:support#support)).

## Solo con el teclado {#keyboard}

- `Tab` y `Shift+Tab` recorren los botones y los campos. El que tiene el foco aparece enmarcado.
- Una ventana se queda delante mientras está abierta: `Tab` no sale de ella. `Esc` cierra solo la ventana de arriba, y el foco vuelve al botón que usó.
- Mientras se graba una reunión, `Esc` no hace nada: la grabación continúa, y el grabador y la ventana de Documentos que hay debajo siguen abiertos. Para pausar o detener, use los botones del grabador.
- En **Buscar en todo** (`Ctrl+K`), `Enter` sobre un resultado al que llegó con `Tab` abre ese resultado.
- Después de cambiar el nombre, mover, marcar como hecha o tirar una conversación o una carta, el foco pasa a esa fila o a la contigua, para que pueda seguir desde ahí.
- Cuando una tarea web le hace una pregunta, la pregunta recibe el foco (no uno de sus botones, para que un `Enter` pensado para el cuadro de mensaje no la responda por error). Tras su respuesta, el foco sigue al cuadro de mensaje. `Esc` cancela la edición de un mensaje enviado.
- En una ventana estrecha el menú lateral se abre desde el botón de menú; cuando elige una página o una conversación, el foco vuelve a ese botón.
- Para hablar con el teclado, pulse `Ctrl+Shift+Space` para abrir **Hablar** (véase [Hablar](help:talk#start)); mantenga pulsada la barra espaciadora sobre **Mantener pulsado para hablar**, pulse `Enter` una vez para empezar y otra para enviar, o active **Tocar para empezar y terminar**. `Esc` detiene y un segundo `Esc` cierra el panel. Con **Confirmar siempre antes de enviar**, el foco va a **Enviar**: `Enter` envía, `Esc` cancela.

## Con un lector de pantalla {#screen-reader}

- Una respuesta nueva se lee una vez, cuando está terminada, no palabra por palabra mientras se escribe. Un arranque lento (se carga el modelo, se resumen mensajes antiguos) se anuncia una vez.
- Una respuesta lleva su propio idioma y dirección: una respuesta en persa en una ventana en español se lee en persa. Los nombres de las listas de idiomas se leen en su propio idioma.
- Mientras graba su voz, se avisa una vez al lector de pantalla de que StarkLLM escucha; el reloj que cuenta los segundos solo se muestra, no se lee.
- Los botones de las listas de conversaciones, cartas y plazos se describen con el título de su fila, así oye a cuál pertenece cada botón.
- Cada campo tiene una etiqueta, también el de la contraseña cuando añade una cuenta de correo. En **Preguntar a Lucy**, el cuadro de la respuesta permanece en silencio mientras se escribe la respuesta, y la respuesta terminada se lee una vez.

## Colores, contraste y tamaño {#contrast}

- Los campos de texto, las listas y los cuadros de búsqueda tienen un borde que destaca de la página en todos los temas, y las palabras de aviso en ámbar son lo bastante oscuras para leerse sobre cualquier superficie.
- En una ventana estrecha, los paneles se ajustan al ancho. Una tabla ancha en una respuesta se desplaza dentro de su propio cuadro, no la página.
- El tamaño del texto y el tema se explican en [Temas y tamaño del texto](help:appearance#themes). Una línea en persa o en árabe mantiene su orden, también con fechas.
- Con el alto contraste de Windows, los interruptores conservan sus propios colores, así que el botón y el estado «activado» siguen visibles.
