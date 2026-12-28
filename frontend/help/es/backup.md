---
title: Copia de seguridad y restauración
summary: Haga una copia de seguridad cifrada de todos sus documentos, conversaciones y ajustes, hágala automáticamente cada semana y restaure una copia.
keywords: copia de seguridad, respaldo, restaurar, copia cifrada, copia automática, frase de contraseña, memoria USB, disco USB, NAS, carpeta en la nube, starkbackup, zip, copiar, recuperar datos
---

Una copia de seguridad es un solo archivo con todos sus documentos, conversaciones y ajustes. Guárdela en una unidad USB, un NAS o una carpeta en la nube, lejos de este ordenador. Las copias de seguridad se hacen en **Ajustes** > **Protección y copia de seguridad** > **Copia de seguridad y restauración**. Solo el administrador de este StarkLLM puede crear o restaurar copias de seguridad.

## Crear y restaurar copias de seguridad {#backup}

### Crear una copia de seguridad cifrada

1. En **Copia de seguridad cifrada**, escriba dos veces una frase de contraseña de al menos 12 caracteres.
2. Haga clic en **Crear copia de seguridad**. StarkLLM crea la copia y la prueba en ese mismo momento: la restaura en una carpeta temporal y la compara con sus datos.
3. Cuando la prueba se haya superado, haga clic en **Guardar el archivo de copia de seguridad…** y elija dónde guardarlo.

Anote la frase de contraseña. Si la pierde, nadie podrá abrir la copia, tampoco nosotros.

Puede hacer una copia de seguridad mientras StarkLLM todavía lee documentos. Si el índice de búsqueda se está usando en ese momento, la página indica que no se hizo ninguna copia: inténtelo de nuevo un poco más tarde. Si indica que el índice de búsqueda parece estar dañado, cierre StarkLLM por completo y vuelva a abrirlo: entonces comprueba el índice de búsqueda e intenta repararlo. Si no es posible, la copia de seguridad cifrada se hace sin el índice de búsqueda y la página lo indica: contiene los documentos, conversaciones y ajustes, pero no los recuerdos guardados. Para volver a tener un índice de búsqueda que funcione, restaure esta copia: StarkLLM vuelve a leer entonces todos los documentos, lo que puede tardar un rato. Una copia sin el índice de búsqueda lleva «-no-index» en el nombre del archivo, y la copia automática conserva siempre la copia completa más reciente.

### Copia de seguridad automática

En la aplicación de escritorio, la **Copia de seguridad automática** crea una copia cifrada una vez por semana en la carpeta que usted elija, y la prueba.

1. En **Activar la copia de seguridad automática**, haga clic en **Elegir carpeta…** y escoja la carpeta, por ejemplo en una unidad USB o una carpeta de red.
2. En **Copias que conservar**, elija cuántas copias quiere guardar. Cuando hay más, se sustituyen los archivos de copia de seguridad más antiguos del propio StarkLLM. Nada más de la carpeta se toca.
3. Escriba dos veces una frase de contraseña y haga clic en **Activar la copia de seguridad automática**.

La frase de contraseña se guarda bloqueada en el almacén de claves de Windows de su cuenta, para que StarkLLM pueda hacer las copias sin preguntarle. Anótela también: después de reinstalar Windows o en otro ordenador la necesitará para abrir las copias. Una carpeta en la nube sirve, porque el archivo de copia de seguridad está cifrado.

La página muestra la última copia y la siguiente. **Hacer copia de seguridad ahora** crea una al momento y **Desactivar** detiene las copias semanales. Si una copia falla, por ejemplo porque la unidad USB no está conectada, la página indica el motivo y StarkLLM lo vuelve a intentar más tarde.

### Probar un archivo de copia de seguridad

En **Probar un archivo de copia de seguridad**, elija un archivo de copia, escriba su frase de contraseña y haga clic en **Probar la copia de seguridad**. StarkLLM la descomprime en una carpeta temporal y la comprueba. Sus datos no cambian.

### Restaurar desde una copia de seguridad

> **Nota:** La restauración sustituye todos sus documentos, conversaciones y ajustes actuales por los de la copia de seguridad.

1. En **Restaurar desde una copia de seguridad**, elija el archivo de copia y escriba su frase de contraseña.
2. Marque **Entiendo que esto reemplaza mis datos actuales.** y haga clic en **Restaurar**.
3. StarkLLM prueba primero el archivo. Un archivo dañado, un archivo modificado o una frase de contraseña incorrecta se rechazan, y no cambia nada.
4. Si StarkLLM se lo pide, ciérrelo por completo y vuelva a abrirlo para terminar la restauración.

Sus datos de antes de la restauración se guardan aparte en este ordenador. Cuando haya comprobado los datos restaurados, haga clic en **Eliminar los datos antiguos**. Si la protección está activada, StarkLLM puede mostrar una **Nueva clave de recuperación para este ordenador**: anótela, solo se muestra una vez.

### Copias de seguridad antiguas (.zip)

**Copia de seguridad antigua (.zip)** crea y restaura el tipo de copia anterior, sin frase de contraseña, con **Descargar copia de seguridad** y **Seleccionar el zip de la copia de seguridad**. Restaurar un archivo así sobrescribe todos sus datos actuales y no se puede deshacer. Es preferible la copia de seguridad cifrada. Trate un archivo así con la misma confidencialidad que sus documentos.
