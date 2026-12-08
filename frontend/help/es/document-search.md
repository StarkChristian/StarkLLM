---
title: Ajustes de búsqueda de documentos
summary: Ajuste cómo encuentra StarkLLM los fragmentos adecuados en sus documentos y añada el reranker opcional para obtener mejores resultados de búsqueda.
keywords: búsqueda de documentos, ajustes de búsqueda, recuperación, RAG, búsqueda híbrida, búsqueda por palabras clave, reescritura de la consulta, compresión del contexto, fragmentación semántica, reranker, reordenación, fragmentos, mejores respuestas
---

Antes de responder a una pregunta sobre sus documentos, StarkLLM busca en ellos los fragmentos que mejor encajan y se los entrega al modelo de IA. En esta página puede ajustar esa búsqueda. La configuración estándar sirve para la mayoría de las personas.

## Ajustes de búsqueda {#rag}

Abra **Ajustes** > **Documentos y cartas** > **Búsqueda de documentos**. Todos los interruptores están activados hasta que usted los cambie:

- **Fragmentación semántica**: divide los documentos donde cambia el sentido, en lugar de hacerlo cada cierto número fijo de caracteres.
- **Búsqueda híbrida (vectores + TF-IDF)**: combina una búsqueda por significado con una búsqueda de sus palabras exactas. Ayuda con nombres, números y palabras poco frecuentes.
- **Reescritura de la consulta**: el modelo de IA escribe algunas versiones distintas de su pregunta, para encontrar también fragmentos redactados de otra manera. Esto tarda un poco más. No se usa mientras la búsqueda web está activada.
- **Compresión del contexto**: elimina las frases que aparecen más de una vez en los fragmentos encontrados, antes de que lleguen al modelo de IA.

Elija **Guardar** después de un cambio. Estos ajustes se guardan en este PC y se aplican a sus próximas preguntas.

Si las respuestas tardan en llegar en un PC antiguo, pruebe a desactivar **Reescritura de la consulta**. Si a las respuestas les faltan datos que están en sus documentos, compruebe que **Búsqueda híbrida** está activada.

## El reranker {#reranker}

Más abajo en la página está **Mejor búsqueda con un reranker (opcional)**. Un reranker es un segundo paso de búsqueda en este PC: un modelo pequeño que entiende muchos idiomas lee los mejores fragmentos junto con su pregunta y pone primero los que mejor encajan.

1. Elija **Descargar** (el botón muestra el tamaño). Solo hace falta una vez y solo funciona mientras el [interruptor de privacidad](help:privacy#levels) está en Conectado.
2. Cuando esté listo, la página indica **Instalado y en uso** y muestra cuánto tardó la última búsqueda.

Después de la descarga, el reranker funciona totalmente sin conexión y no se envía nada sobre usted ni sobre sus documentos. Sin él, la búsqueda funciona exactamente igual que antes.

Si en ese momento el PC va demasiado lento para el reranker, StarkLLM busca sin él y lo vuelve a intentar más tarde. Si no se puede iniciar, la página lo indica: elija **Quitar** y vuelva a descargarlo. **Quitar** también lo elimina si ya no lo quiere.

> **Nota:** El reranker es común a todas las cuentas de este PC. Solo el propietario del PC (una cuenta de administrador) puede descargarlo o quitarlo.

Para las carpetas en las que se busca, consulte [Base de conocimiento](help:knowledge-base#kb).
