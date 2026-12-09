---
title: Base de conocimiento
summary: Deje que StarkLLM lea carpetas enteras de documentos de este PC, las mantenga disponibles para buscar y las use en sus respuestas.
keywords: base de conocimiento, carpeta, carpetas, índice, indexar, indexación, sincronizar, documentos, archivos, buscar en mis archivos, añadir carpeta, tipos de archivo, kb
---

La base de conocimiento es un conjunto de carpetas de este PC que StarkLLM lee y mantiene disponibles para buscar. Cuando la activa en la conversación, las respuestas pueden usar lo que está escrito en esos documentos.

## Añadir y gestionar carpetas {#kb}

Abra **Base de conocimiento** en la navegación principal.

Arriba, el cuadro **Su carpeta de la base de conocimiento** muestra la carpeta que StarkLLM ha creado para usted. Ponga documentos en ella: StarkLLM lee por sí solo los archivos nuevos y modificados. **Copiar ruta** copia su ubicación y, en la aplicación de escritorio, **Abrir carpeta** la abre. StarkLLM añade esta carpeta a la lista por sí mismo la primera vez; si la quitó, **Añadir esta carpeta** la vuelve a añadir.

> **Nota:** Si esta carpeta se sincroniza con un servicio en la nube, StarkLLM se lo advierte: los archivos que ponga en ella también se suben a ese servicio.

Para añadir una de sus subcarpetas como entrada propia:

1. Elija **Añadir carpeta**.
2. Escoja la carpeta en la lista (con doble clic se abre una carpeta y con **Subir un nivel** se vuelve atrás), o elija **Introducir la ruta manualmente** y escriba la ruta. En la aplicación de escritorio puede usar **Elegir carpeta…**.
3. Si quiere, escriba un **Nombre de la carpeta** y luego elija **Añadir carpeta**.

Aquí solo se pueden añadir carpetas que estén dentro de su carpeta de la base de conocimiento. Para cartas que estén en otras carpetas, use [Cartas desde una carpeta](help:letters-in#folder).

Abra una carpeta de la lista para ver sus documentos. Al abrirla se comprueba discretamente si hay cambios en el disco. Los botones de una carpeta:

- **Sincronizar ahora**: busca archivos añadidos, modificados y eliminados.
- **Indexar todo**: lee todos los documentos que aún están en espera.
- **Eliminar carpeta**: quita la carpeta de la base de conocimiento. Los archivos de su ordenador no se eliminan.

Cada documento muestra su estado (**Indexado**, **Pendiente**, **Indexación** o **Fallido**). **Vista previa** muestra su texto e **Índice** vuelve a leer ese documento. Use **Filtrar documentos…** para encontrar un archivo y **Buscar carpetas…**, arriba, para encontrar una carpeta.

## Usarla en la conversación {#use}

1. En la conversación, elija **Base de conocimiento** encima del cuadro de mensaje. Cambia a **Base de conocimiento activada**.
2. Al lado, un segundo botón muestra en qué carpetas se busca, por ejemplo **Buscando en todas las carpetas de la base de conocimiento**. Elíjalo para escoger las carpetas que usa este espacio de trabajo y luego **Guardar ajustes**.

Los documentos que haya añadido a un espacio de trabajo pertenecen a ese espacio de trabajo de todos modos; esta elección solo afecta a las carpetas de la base de conocimiento.

## Ajustes de la base de conocimiento {#settings}

Abra **Ajustes** > **Documentos y cartas** > **Base de conocimiento**. La página muestra los **Tipos de archivo admitidos**: PDF, TXT, MD, MARKDOWN, CSV, DOCX, XLSX, EPUB, PPTX, HTML, JSON, XML, LOG, PNG, JPG, JPEG, WEBP, TIF y TIFF. Los demás formatos no se indexan. La página también tiene el interruptor **Indexar automáticamente al subir**; elija **Guardar ajustes de la base de conocimiento** después de un cambio.

Cómo se busca en los documentos se configura en otra página: consulte [Búsqueda de documentos](help:document-search#rag).
