---
title: Cartas, escaneos y correo electrónico
summary: Lea fotos y escaneos en su idioma, importe cartas desde la carpeta del escáner o desde el correo electrónico e introduzca sus datos para las cartas de respuesta.
keywords: OCR, escaneo, escáner, escanear, foto, imagen, reconocimiento de texto, idioma de lectura, carpeta vigilada, carpeta del escáner, correo electrónico, email, IMAP, Gmail, contraseña de aplicación, adjuntos, cartas, carta de respuesta, dirección, remitente
---

StarkLLM puede leer las cartas que usted fotografía o escanea, y puede recoger por sí mismo cartas nuevas desde una carpeta o desde el correo electrónico. Todas estas páginas están en **Ajustes** > **Documentos y cartas**.

## Lectura de fotos y escaneos {#ocr}

Abra **Lectura de fotos y escaneos**. StarkLLM lee las fotos y los escaneos en este ordenador. Diez idiomas vienen incluidos con el programa: inglés, chino, español, árabe, francés, alemán, japonés, turco, persa e italiano. Mientras usted no elija, están marcados el inglés, el alemán y el idioma de la aplicación.

1. Marque los idiomas de sus cartas, como máximo cuatro a la vez. Cuantos más haya, más lenta e insegura es la lectura.
2. Si un idioma no está instalado, elija primero **Descargar** junto a él. Solo esta descarga usa internet, y no se envía nada sobre usted ni sobre sus documentos.
3. Elija **Guardar idiomas**.

Un documento que ya se ha leído solo se vuelve a leer después de **Reindexar**. Si parece que una carta está en un idioma que no está activado, el documento muestra un botón como **Activar español** o **Descargar polaco**.

Lo que mejor se lee es una foto nítida, recta y con buena luz. Las cartas en árabe y en persa se leen con menos fiabilidad que las cartas en inglés y en alemán: compare, por favor, los nombres, los importes y las fechas con la carta.

Si no se puede reconocer el texto, un modelo de IA lee la imagen, y StarkLLM no toma de ella ninguna fecha, importe ni plazo.

Cuando las cifras de una respuesta pueden venir de una foto o de un escaneo, aparece una línea bajo la primera respuesta sobre esa imagen y en la ventana de las fuentes: «Leído de una imagen: compruebe los importes, las fechas y los números en el original.» Hágalo con todo lo importante: una cifra mal leída tiene el mismo aspecto que una correcta.

> **Nota:** Solo el administrador de este StarkLLM (su primera cuenta) puede añadir idiomas o elegir cuáles se leen.

## Cartas desde una carpeta {#folder}

Abra **Cartas desde una carpeta** para vigilar una carpeta, por ejemplo aquella en la que guarda su escáner.

1. Escriba la **Carpeta** o, en la aplicación de escritorio, use **Elegir carpeta…**.
2. Elija el **Espacio de trabajo** cuya bandeja de entrada recibe las cartas.
3. Si quiere, marque **Importar también los archivos que ya están en la carpeta** y **Mover los archivos importados a una subcarpeta «imported»**. Sin la segunda opción, sus archivos se quedan donde están.
4. Elija **Añadir carpeta**.

Se importan los PDF, las imágenes y los archivos de Word que estén directamente en esa carpeta (los de más de 100 MB no). Las cartas que llegan mientras StarkLLM está cerrado se importan en el siguiente inicio. **Historial de importaciones** muestra todos los archivos (**Intentar de nuevo** repite uno que falló); **Dejar de vigilar** quita una carpeta.

## Cartas del correo electrónico {#mail}

Abra **Cartas del correo electrónico**. StarkLLM toma los adjuntos (PDF, imágenes, Word) de los correos nuevos y los añade a un espacio de trabajo. Solo lee: nunca mueve, elimina ni envía un correo, y el texto del correo no se guarda. Las cuentas solo se pueden añadir en la aplicación de escritorio, que guarda la contraseña en el almacén de claves de Windows.

1. Elija **Añadir una cuenta de correo**.
2. Escriba el **Servidor de correo (IMAP)**, el **Cifrado**, el **Puerto**, el **Nombre de usuario**, la **Contraseña o contraseña de aplicación** y el **Espacio de trabajo**. Para Gmail, use una contraseña de aplicación. Outlook.com y Microsoft 365 todavía no se pueden usar.
3. Si quiere, cambie **Carpetas que vigilar** (**Mostrar carpetas** las muestra), los filtros de remitente y asunto, y **Comprobar cada (minutos)**.
4. Elija **Guardar cuenta**.

Solo se importan los correos que llegan después de añadir la cuenta. **Importar mensajes anteriores** recoge los anteriores a partir del día que usted elija. **Comprobar ahora** comprueba al momento. **Marcar como leídos los correos importados** está desactivado de forma predeterminada, así que no cambia nada en su buzón. Cuando el modo totalmente sin conexión está activado, no se comprueba ningún correo.

## Sus datos para cartas {#details}

Abra **Sus datos para cartas** y rellene **Nombre y apellidos**, **Calle y número**, **Código postal**, **Ciudad o localidad** y, si quiere, **País (opcional)**. Elija **Guardar**. Las cartas de respuesta de la [bandeja de entrada](help:inbox-deadlines#inbox) usan estos datos como remitente. Se guardan solo en este ordenador, cifrados cuando la protección está activada. StarkLLM nunca envía cartas.
