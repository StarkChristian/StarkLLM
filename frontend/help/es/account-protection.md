---
title: Cuenta y protección
summary: Cambie su contraseña y bloquee sus documentos y conversaciones en este ordenador con la Protección, una clave de recuperación y una frase de contraseña opcional.
keywords: cuenta, contraseña, cambiar contraseña, nombre de usuario, protección, cifrado, bloquear, desbloquear, clave de recuperación, frase de contraseña, BitLocker, seguridad, portátil perdido, portátil robado
---

Su cuenta es con lo que inicia sesión en StarkLLM. La **Protección** bloquea sus documentos y el texto que StarkLLM guarda sobre ellos, de modo que quien copie los archivos de este ordenador solo vea datos ilegibles.

## Su cuenta {#account}

Abra **Ajustes** > **Cuenta**.

- **Nombre de usuario** muestra el nombre con el que inició sesión. No se puede cambiar después del registro.
- Para cambiar la contraseña, escriba su **Contraseña actual**, luego dos veces la **Nueva contraseña** y haga clic en **Cambiar contraseña**. La contraseña nueva debe tener al menos 6 caracteres.

## Proteja sus datos {#protection}

Abra **Ajustes** > **Protección y copia de seguridad** > **Protección**. La protección requiere la aplicación de escritorio, y solo el administrador de este StarkLLM puede cambiarla. La clave se guarda en el almacén de claves de Windows de su cuenta, así que no tiene que escribir una contraseña cada día.

### Activar la protección

1. Haga clic en **Activar la protección**.
2. StarkLLM muestra **Su clave de recuperación** una sola vez. Anótela o cópiela y guárdela lejos de este ordenador. Es la única forma de volver a entrar si reinstala Windows o se cambia a un ordenador nuevo.
3. Marque **He anotado la clave de recuperación y la guardo en un lugar seguro.** y haga clic en **Continuar**.
4. En **Compruebe antes de activar**, StarkLLM indica cuántos documentos y textos se van a bloquear. Haga clic en **Bloquear todo ahora**.
5. Mantenga StarkLLM abierto mientras trabaja. Si se detiene, vuelva a iniciarlo: no se pierde nada y puede continuar.

Antes de bloquear, StarkLLM guarda una **Copia de seguridad provisional** de sus datos. Cuando haya comprobado que sus conversaciones y documentos se abren, haga clic en **Eliminar la copia provisional**.

La sección **Qué significa esto para usted** indica qué queda protegido y qué no. Los archivos de su carpeta de la base de conocimiento, por ejemplo, son sus propios archivos y se quedan como están.

### Más opciones

- **Frase de contraseña de inicio**: StarkLLM puede pedirle una frase de contraseña (de al menos 12 caracteres) cada vez que se inicia. Así, quien use su cuenta de Windows abierta también necesita la frase. Nunca se guarda; si la olvida, su clave de recuperación abre StarkLLM.
- **Índice de búsqueda bloqueado**: **Bloquear el índice de búsqueda** oculta también los datos de búsqueda y los nombres de archivo guardados con ellos. Necesita más memoria mientras StarkLLM está en marcha.
- **Cifrado de unidad de Windows (también recomendado)**: active BitLocker o el Cifrado de dispositivo en la Configuración de Windows. Cubre lo que StarkLLM no puede cubrir, como los nombres de archivo y los propios programas.

### Desbloquear StarkLLM

Si **Protección** muestra **Bloqueado**, haga clic en **Desbloquear con el almacén de claves de Windows**. Si configuró una frase de contraseña de inicio, escríbala y haga clic en **Desbloquear con frase de contraseña**. En un ordenador nuevo o con una cuenta de Windows nueva, escriba su clave de recuperación y haga clic en **Desbloquear con la clave de recuperación**.

> **Nota:** Sin la clave de recuperación y sin su cuenta de Windows, nadie puede abrir los documentos protegidos.

**Desactivar la protección** vuelve a guardar sus documentos y conversaciones como archivos y texto normales.

## Bloquear StarkLLM con Windows Hello {#app-lock}

En la aplicación de escritorio puede bloquear el propio StarkLLM, para que sus chats y documentos queden ocultos cuando otra persona se siente ante su ordenador. Viene desactivado.

1. Abra **Ajustes** > **Protección y copia de seguridad** > **Protección**.
2. Active **Bloquear StarkLLM con Windows Hello**. Se abre Windows Hello y le pide que confirme. Para desactivarlo también hay que confirmar.
3. En **Volver a bloquear después de** elija **1 minuto**, **5 minutos**, **15 minutos** o **1 hora**.

StarkLLM pide Windows Hello al arrancar y después de que usted se haya ausentado: cuando no ha usado el ordenador durante el tiempo elegido o la ventana estaba minimizada o cerrada. Cuando el ordenador se bloquea o pasa a suspensión, StarkLLM se bloquea de inmediato. Hasta que confirme, StarkLLM sigue bloqueado; el botón de la página de bloqueo vuelve a pedirlo.

Mientras StarkLLM está bloqueado, una página con el título «StarkLLM está bloqueado» cubre toda la ventana: «Los chats y documentos permanecen ocultos hasta que se desbloquee.» Pulse **Desbloquear con Windows Hello** para seguir. La aplicación sigue funcionando bajo la página y no se pierde nada de lo que había escrito. Su teléfono emparejado no puede usar StarkLLM durante ese tiempo: avisa de que StarkLLM en el ordenador está bloqueado y de que debe desbloquearlo allí, y conserva una pregunta en espera.

StarkLLM nunca guarda su PIN, su contraseña ni su huella; quien pregunta es Windows Hello. Si Windows Hello no está configurado en este ordenador, el ajuste explica cómo hacerlo y sigue desactivado. Este bloqueo oculta StarkLLM y deja fuera al teléfono; no cifra nada. El cifrado de sus datos es la **Protección** descrita más arriba. Si Windows Hello deja de funcionar mientras StarkLLM está bloqueado, bloquee el equipo (tecla Windows + L) y vuelva a iniciar sesión en Windows: StarkLLM se abre.
