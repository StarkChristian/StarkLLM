---
title: Ajustes de búsqueda de documentos
summary: Ajuste cómo encuentra StarkLLM los fragmentos adecuados en sus documentos y añada el reranker opcional para obtener mejores resultados de búsqueda.
keywords: búsqueda de documentos, ajustes de búsqueda, recuperación, RAG, búsqueda híbrida, búsqueda por palabras clave, reescritura de la consulta, compresión del contexto, reranker, reordenación, fragmentos, mejores respuestas
---

Antes de responder a una pregunta sobre sus documentos, StarkLLM busca en ellos los fragmentos que mejor encajan y se los entrega al modelo de IA. En esta página puede ajustar esa búsqueda. La configuración estándar sirve para la mayoría de las personas.

## Ajustes de búsqueda {#rag}

Abra **Ajustes** > **Documentos y cartas** > **Búsqueda de documentos**. Abra la parte **Para expertos**. Todos los interruptores están activados hasta que usted los cambie:

- **Buscar por palabras y por significado**: combina una búsqueda por significado con una búsqueda de sus palabras exactas. Ayuda con nombres, números y palabras poco frecuentes.
- **Formular la pregunta con otras palabras**: el modelo de IA escribe algunas versiones distintas de su pregunta, para encontrar también fragmentos redactados de otra manera. Esto tarda un poco más. No se usa mientras la búsqueda web está activada.
- **Omitir frases repetidas**: elimina las frases que aparecen más de una vez en los fragmentos encontrados, antes de que lleguen al modelo de IA.

Los cambios valen enseguida. Estos ajustes se guardan en este ordenador y se aplican a sus próximas preguntas.

Si las respuestas tardan en llegar en un ordenador antiguo, pruebe a desactivar **Formular la pregunta con otras palabras**. Si a las respuestas les faltan datos que están en sus documentos, compruebe que **Buscar por palabras y por significado** está activada.

## El reranker {#reranker}

Arriba en la página está **Mejor búsqueda con un reranker (opcional)**. Un reranker es un segundo paso de búsqueda en este ordenador: un modelo pequeño que entiende muchos idiomas lee los mejores fragmentos junto con su pregunta y pone primero los que mejor encajan.

1. Elija **Descargar** (el botón muestra el tamaño). Solo hace falta una vez y solo funciona mientras el [interruptor de privacidad](help:privacy#levels) está en Conectado.
2. Cuando esté listo, la página indica **Instalado y en uso** y muestra cuánto tardó la última búsqueda.

Después de la descarga, el reranker funciona totalmente sin conexión y no se envía nada sobre usted ni sobre sus documentos. Sin él, la búsqueda funciona exactamente igual que antes.

Si en ese momento el ordenador va demasiado lento para el reranker, StarkLLM busca sin él y lo vuelve a intentar más tarde. Si no se puede iniciar, la página lo indica: elija **Quitar** y vuelva a descargarlo. **Quitar** también lo elimina si ya no lo quiere.

> **Nota:** El reranker es común a todas las cuentas de este ordenador. Solo el propietario del ordenador (una cuenta de administrador) puede descargarlo o quitarlo.

Para las carpetas en las que se busca, consulte [Base de conocimiento](help:knowledge-base#kb).
