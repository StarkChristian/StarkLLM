---
title: Escanear cartas
summary: Escanee una carta con un escáner de su red doméstica, haga que su escáner guarde en una carpeta o fotografíela con el teléfono, y consiga páginas que se leen bien.
keywords: escaneo, escáner, escanear una carta, escáner de red, impresora, multifunción, alimentador, cristal, ambas caras, doble cara, páginas, PDF, foto, teléfono, cámara, dpi, dirección, dirección IP
---

Hay tres maneras de traer una carta en papel a StarkLLM. Todas terminan en la **Bandeja de entrada**, donde la carta se lee como cualquier otro documento.

1. **Escanear una carta** en la **Bandeja de entrada**: un escáner de su red doméstica escanea directamente en StarkLLM, sin instalar ningún controlador.
2. **Cartas desde una carpeta**: su escáner, o su propia aplicación, guarda en una carpeta, y StarkLLM recoge allí las cartas.
3. **Una foto con el teléfono**: la aplicación StarkLLM para Android envía la foto a este ordenador.

## Escanear con el botón de escaneo {#scan}

Muchos escáneres de red e impresoras multifunción de los últimos diez años pueden escanear directamente en StarkLLM. El escáner y este ordenador deben estar en la misma red doméstica, y el interruptor de privacidad debe estar en **Conectado**.

1. Abra la **Bandeja de entrada** y elija **Escanear una carta**.
2. StarkLLM busca escáneres en su red doméstica durante unos segundos. Elija el suyo de la lista. La primera vez, un escáner encontrado en la red se añade a la lista para la próxima vez.
3. En **¿Dónde está la carta?** elija **En el cristal** o **En el alimentador**. Con el alimentador puede marcar **Ambas caras** si su escáner puede escanear las dos caras. Elija **Gris (lo mejor para leer)** o **Color** y el **Espacio de trabajo** que recibirá la carta.
4. Ponga la carta como indica la ventana y elija **Escanear**. Las páginas aparecen como imágenes pequeñas.
5. Compruebe las páginas. **Girar** gira una página, **Mover antes** y **Mover después** cambian el orden, **Quitar** saca una página. **Escanear más páginas** añade las páginas siguientes a la misma carta.
6. Elija **Añadir a la bandeja de entrada**. Todas las páginas se convierten en un solo PDF, y StarkLLM empieza a leerlo.

Si cierra la ventana antes de **Añadir a la bandeja de entrada**, las páginas se descartan. De un escaneo sin terminar no se guarda nada.

### Si no se encuentra ningún escáner {#find}

Algunos escáneres no responden a la búsqueda, o su red doméstica no la transmite. Entonces escriba la dirección del escáner en **Dirección del escáner, por ejemplo 192.168.1.40** y elija **Añadir escáner**. La dirección aparece en la pantalla del escáner o en su página de red, o en la lista de dispositivos de su router. Si su escáner usa otro puerto, añádalo después de dos puntos, por ejemplo `192.168.1.40:8080`.

Compruebe también que el escáner está encendido y conectado a la misma red que este ordenador, y que no es una red de invitados. Si su escáner no puede escanear por la red, use en su lugar [Cartas desde una carpeta](help:letters-in#folder).

Solo el administrador de este StarkLLM (su primera cuenta) puede añadir un escáner o quitarlo de la lista con **Quitar escáner** (la papelera junto a su nombre). Todos pueden escanear con un escáner que está en la lista.

### Mensajes del escáner {#messages}

- **El alimentador está vacío**: ponga las páginas en el alimentador y elija **Escanear** otra vez.
- **Atasco de papel en el escáner** o **La tapa o el alimentador del escáner está abierto**: retire el atasco o cierre la tapa en el propio escáner y vuelva a escanear.
- **El escáner está ocupado**: otra persona está escaneando o imprimiendo. Espere un momento.
- **El escáner no responde**: puede estar apagado, en reposo o en otra red. Actívelo e inténtelo de nuevo.
- **El escáner se identifica de forma distinta a antes**: si cambió el escáner o lo restableció, quítelo de la lista y añádalo de nuevo. Si no, pregunte a quien se ocupa de su red antes de continuar.

> **Nota:** el botón de escaneo solo habla con el escáner de su red doméstica. Sus páginas van del escáner a este ordenador y a ningún otro sitio. StarkLLM rechaza las direcciones de internet. En **Sin conexión** y **Confidencial** el botón de escaneo está desactivado; cambie a **Conectado** para usarlo.

## Escanear a una carpeta {#folder}

Casi todos los escáneres pueden guardar en una carpeta, ya sea con sus propios botones («escanear a carpeta» o «escanear a PC») o con el programa o la aplicación que venía con él. Configúrelo para guardar archivos PDF en una carpeta de este ordenador, abra después **Ajustes** > **Documentos y cartas** > **Cartas desde una carpeta** y añada esa carpeta. Cada escaneo nuevo que haya en ella aparece solo en la **Bandeja de entrada**. Vea [Cartas desde una carpeta](help:letters-in#folder).

## Fotografiar una carta con el teléfono {#phone}

Con la aplicación StarkLLM para Android vinculada a este ordenador, puede fotografiar una carta y enviarla. El ordenador lee la foto; vea [Enviar una foto o un documento](help:phone#phone).

## Páginas que se leen bien {#tips}

StarkLLM lee cada palabra en este ordenador. Cuanto mejor es la página, menos errores hay en nombres, importes y fechas.

- Escanee en gris a 300 dpi. El color solo hace falta para formularios en color; hace el archivo más grande sin leerse mejor.
- Escanee la página entera con un pequeño margen blanco, plana y sin pliegues sobre el texto.
- Una carta por escaneo. Una carta con varias páginas no es problema: escanee todas sus páginas juntas.
- Para una foto: luz de día de lado, sin flash, el teléfono sujeto recto sobre la página y la página sobre una mesa oscura para que se vean bien sus bordes.

Las cartas en árabe y persa se leen con menos fiabilidad que las en inglés y alemán. Compare, por favor, nombres, importes y fechas con la carta en papel, como explica [Lectura de fotos y escaneos](help:letters-in#ocr).
