---
title: Usar StarkLLM desde el teléfono
summary: Vincule la aplicación StarkLLM para Android con este ordenador para preguntar por sus documentos y enviar fotos de cartas, en casa o fuera de ella.
keywords: teléfono, móvil, celular, android, aplicación, app, vincular, emparejar, código QR, red doméstica, wifi, fuera de casa, relé, foto, cámara, aplicación complementaria
---

Con la aplicación StarkLLM para Android puede preguntar por sus documentos y enviar fotos de cartas desde el teléfono. Sus documentos y el modelo de IA se quedan en este ordenador: el teléfono se conecta a él, de forma cifrada, y solo después de haberlo vinculado. La conexión con el teléfono se configura en la aplicación de escritorio, en **Ajustes** > **Teléfono**.

## Vincular su teléfono {#phone}

1. Instale la aplicación StarkLLM en su teléfono Android. Por ahora la aplicación está en una prueba cerrada en Google Play; la página **Teléfono** explica cómo participar.
2. Conecte el teléfono a la misma red wifi que este ordenador.
3. En el ordenador, abra **Ajustes** > **Teléfono**. Junto a **Permitir un teléfono en la red doméstica**, haga clic en **Activar**. Si Windows pregunta si se puede acceder a StarkLLM desde las redes, permítalo solo para redes privadas (su casa).
4. En **Vincular un teléfono**, haga clic en **Mostrar código QR** y escanéelo con la aplicación StarkLLM. El código solo funciona una vez y durante poco tiempo; si ha caducado, muestre uno nuevo.
5. El teléfono y el ordenador muestran ahora los mismos seis dígitos. Si coinciden, pulse **Permitir** en el ordenador. Un teléfono solo queda vinculado después de que usted lo permita, y **No permitir** lo rechaza. Si no hace nada durante dos minutos, la vinculación se detiene.

Muestre el código QR solo a su propio teléfono: quien lo escanee puede usar StarkLLM desde su red doméstica. Se pueden vincular hasta diez teléfonos.

### Si el teléfono no lee el código {#qr-tips}

- Sujete el teléfono sin moverlo, con todo el código en la imagen, ni demasiado cerca ni demasiado lejos.
- Una pantalla muy brillante puede borrar el código. Baje un poco el brillo de la pantalla del ordenador.
- El código del ordenador es grande y tiene un borde blanco. Deje libre el borde: no lo tape y no haga la ventana tan estrecha que el código se vuelva pequeño.
- Si tras unos diez segundos no hay resultado, la app también lo sugiere. También puede cerrar la cámara y pulsar **Pegar el enlace**. En el ordenador, **Copiar enlace** debajo del código da el mismo enlace que el código. Sirve una sola vez, como el código, así que úselo solo para su propio teléfono.
- Si el ordenador no aceptó el teléfono, la app lo indica. Pulse **Escanear de nuevo** para abrir la cámara otra vez. Si el código ha caducado, muestre uno nuevo en el ordenador.
- La cámara solo se abre cuando pulsa el botón para escanear, no por sí sola.

### Qué puede hacer un teléfono

Cada teléfono vinculado aparece en **Teléfonos vinculados**. En **Este teléfono puede:**, elija:

- **Solo preguntar**: lee espacios de trabajo, conversaciones, la bandeja de entrada y los plazos, y hace preguntas. No cambia nada.
- **Preguntar y enviar documentos**: además envía fotos y documentos, elimina conversaciones y marca plazos como resueltos.
- **Preguntar, enviar y gestionar este ordenador**: además inicia una copia de seguridad y puede poner StarkLLM totalmente sin conexión. El teléfono le pide antes su huella dactilar.

**Quitar** desconecta un teléfono al instante. Ya no puede acceder a StarkLLM hasta que lo vuelva a vincular.

### Enviar una foto o un documento

El teléfono envía un documento o una foto a este ordenador, y el ordenador lo lee. La aplicación le dice cómo ha ido:

- Cuando el ordenador lo ha leído: «El ordenador lo ha leído. Ya puede preguntar sobre ello.»
- Cuando el ordenador no puede leerlo: «El ordenador no puede leer este archivo.» Este aviso permanece en la pantalla hasta que lo cierre, porque ninguna pregunta encontrará ese documento.
- Un archivo de más de 100 MB no se envía. La aplicación lo dice enseguida: «Este archivo supera los 100 MB; el ordenador no lo acepta.»
- En una conversación, un documento que adjunta aparece como una pequeña etiqueta con su nombre encima del cuadro de mensaje hasta que llega la respuesta a su siguiente pregunta. El documento va con esa pregunta, así que el ordenador lo mira primero.

Las fotos se leen en el ordenador, en los idiomas configurados en [Lectura de fotos y escaneos](help:letters-in#ocr). Cuando las cifras de una respuesta pueden proceder de una foto o un escaneo, la aplicación muestra una línea bajo la primera respuesta sobre ello y en la página de sus fuentes: «Leído de una imagen: compruebe los importes, las fechas y los números en el original.»

### Plazos y recordatorios en el teléfono

El teléfono muestra los plazos que encontró el ordenador. También guarda los plazos de los próximos 30 días, para que los recordatorios lleguen aunque el ordenador esté apagado. **Hecho** en el teléfono marca el plazo como resuelto también en el ordenador, en un teléfono que pueda enviar documentos. En la aplicación, en **Recordatorios de plazos**, puede activar los recordatorios. Cuando el teléfono está en casa, consulta al ordenador cada pocas horas. Cuando el ordenador está apagado, los recordatorios siguen llegando, a partir de la última lista que leyó el teléfono. No se usa ninguna cuenta en la nube.

### Fuera de casa

Cuando la conexión con el teléfono está activada, también puede activar **Teléfonos fuera de casa**. Después, marque **También fuera de casa (directamente o a través del relé)** en cada teléfono que pueda usarlo. El teléfono llega entonces a este ordenador desde otras redes: directamente donde las redes lo permiten y, si no, a través del relé de StarkLLM. La conexión sigue cifrada desde el teléfono hasta este ordenador; el relé solo transmite datos cifrados y nunca ve una pregunta, una respuesta ni un documento.

Aparecen dos opciones más: **Intentar primero una conexión directa (más rápida; el relé sigue como respaldo)** y **Abrir un puerto en el router para conexiones directas (UPnP / NAT-PMP)**, que está desactivada a menos que usted la active.

### Cuando el teléfono no puede conectarse

- El teléfono solo llega a StarkLLM mientras este ordenador está encendido y StarkLLM está en marcha.
- En los modos de privacidad Sin conexión y Confidencial, la conexión con el teléfono está cerrada. Vuelva a **Conectado** para usarla de nuevo. Consulte [Interruptor de privacidad](help:privacy).
- Haga clic en **Desactivar** junto a **Permitir un teléfono en la red doméstica** para cerrar la conexión para todos los teléfonos.
- Una aplicación abierta nota en unos 15 segundos cuando el ordenador ya no está, cuando vuelve o cuando ha quitado el teléfono. Si el ordenador ha quitado el teléfono, la aplicación dice que ya no está vinculado, y usted lo vincula de nuevo.
