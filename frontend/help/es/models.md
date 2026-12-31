---
title: Modelos de IA
summary: Elija, descargue y elimine modelos de IA en el Centro de modelos, vea cuáles caben en este ordenador y ajuste cómo se generan las respuestas.
keywords: modelo, modelos, modelo de IA, centro de modelos, descargar modelo, instalar, eliminar modelo, cambiar de modelo, ollama, nube, clave de API, temperatura, tarjeta gráfica, GPU, memoria, recomendado
---

StarkLLM responde con un modelo de IA que funciona en este ordenador. En el primer inicio, la aplicación de escritorio elige un modelo adecuado para su equipo, y el panel explica esa elección una vez. Puede cambiar de modelo en cualquier momento.

## El Centro de modelos {#hub}

Abra el Centro de modelos con el botón **Modelo de IA**, cerca de la parte inferior de la barra lateral (muestra el modelo en uso), o pulse `Ctrl+K` y elija **Centro de modelos y selector**.

Arriba, el centro muestra **Este ordenador** (memoria, tarjeta gráfica, espacio libre en disco) y qué modelo recomienda StarkLLM para él, y por qué. También puede indicar un modelo **Para preguntas sobre imágenes**.

En un ordenador con poca memoria, el modelo recomendado depende también de su idioma, porque algunos modelos pequeños escriben unos idiomas mejor que otros.

El centro tiene dos pestañas:

- **Modelos recomendados**: modelos que puede descargar. Fíltrelos por categoría (por ejemplo **Programación**, **Imágenes** o **Compactos**). Cada tarjeta muestra el tamaño de descarga y si cabe en este ordenador: **Cabe bien**, **Justo (más lento)** o **No cabe**, con el motivo en una línea. Los mejores llevan **Recomendado para este ordenador**.
- **Modelos locales instalados**: los modelos que ya están en este ordenador. El que está en uso aparece marcado como **Activo**.

Para descargar un modelo, elija **Instalar modelo** en su tarjeta. Una barra muestra el progreso y, al cabo de unos segundos, el tiempo restante. También puede escribir el nombre de cualquier modelo de Ollama en el cuadro de arriba y elegir **Descargar modelo**.

Para cambiar de modelo, elija **Seleccionar como activo** (primera pestaña) o **Usar este modelo** (segunda pestaña). Para liberar espacio en disco, elija **Eliminar** en un modelo instalado y confírmelo.

En la aplicación de escritorio, los modelos instalados también muestran si son adecuados para las tareas web.

> **Nota:** Para descargar hace falta que el interruptor de privacidad esté en **Conectado**. Los modelos que ya están en este ordenador funcionan en todos los modos. Solo el administrador de este StarkLLM puede instalar o eliminar modelos; las demás cuentas eligen entre los instalados.

## Modelos en la nube {#cloud}

Junto al nombre de algunos modelos verá la marca **Nube**. Pase el puntero por encima para leer: «Funciona en los servidores de Ollama, no en este PC». Un modelo así no responde en su PC: lo que usted pregunta, junto con el texto que lo acompaña, se envía a los servidores de Ollama. Un modelo sin la marca se ejecuta en este PC. La marca aparece en el Centro de modelos, en los ajustes, en la barra lateral y en el estado del sistema. Vea también [los tres modos de privacidad](help:privacy#levels).

## Modelos sin censura {#uncensored}

Al final del Centro de modelos hay una entrada cerrada, **Modelos sin censura**: «Modelos sin rechazos. Las notas y los modelos están en una página aparte.» Nada se abre por sí solo. Púlsela para abrir la página **Sin censura** («Sin filtro. Su responsabilidad.»). Contiene estas notas:

- **Qué es**: Son modelos a los que otras personas les quitaron las negativas. Responden a casi todo, también a cosas falsas, dañinas o ilegales.
- **Quién los hizo**: No StarkLLM. StarkLLM es solo el programa en el que funcionan. El autor figura en cada tarjeta. Ni nosotros ni el fabricante original revisamos estos modelos.
- **La ley**: Estos modelos se publican abiertamente, por ejemplo en Ollama y Hugging Face, con una licencia abierta. Eso no hace legal cualquier uso. La ley de su país decide qué puede hacer con las respuestas.
- **Su responsabilidad**: Usted decide qué pregunta y qué hace con las respuestas.
- **Solo para adultos**: Estos modelos son para adultos. No son para hogares donde los niños usan este PC.
- **Qué sigue activado**: Las preguntas propias de StarkLLM antes de enviar, pagar y borrar siguen activadas. El modelo funciona en su PC.

Debajo de las notas, **Los modelos** enumera los modelos que caben en este PC, cada uno con su fabricante y nuestra prueba. En un PC sin tarjeta gráfica o con menos de 8 GB de memoria gráfica, la página dice: «Aquí no hay un modelo así para PC sin tarjeta gráfica o con menos de 8 GB de memoria gráfica: el modelo pequeño que probamos dio respuestas que pueden poner la vida en peligro.»

StarkLLM nunca elige ni recomienda por sí solo un modelo así. Un modelo de este tipo lleva la marca **sin censura**. Para instalar uno, pulse **Instalar modelo**. StarkLLM pregunta entonces una vez más («¿Instalar un modelo sin censura?»), muestra el aviso «No sirven para preguntas sobre salud, medicina o conducción: en nuestra prueba, un modelo así dio consejos peligrosos.» y solo instala el modelo cuando usted haya marcado «Soy adulto, he leído esto y soy responsable de lo que haga con ello.» Después, el modelo lo elige usted mismo.

## Ajustes del modelo {#settings}

Abra **Ajustes** > **Respuestas y modelo de IA**.

El modelo se elige en **Modelo de IA**; la lista muestra si cada modelo cabe bien en este ordenador.

El interruptor **Elegir el modelo según el idioma de mi mensaje** está activado de forma predeterminada. Entonces StarkLLM responde con el modelo de IA de este ordenador que mejor escribe el idioma de su mensaje. Solo elige entre modelos que ya están aquí, no descarga nada y conserva un modelo que haya elegido usted mismo. Cuando su modelo comete muchos errores en el idioma de la conversación, una línea discreta encima de la conversación lo indica y nombra uno mejor.

Lo demás está en la parte **Para expertos**, que al principio está cerrada. En **Dónde funciona la IA** elija:

- **En este ordenador**: el modelo funciona en este ordenador.
- **En línea u otra**: un servicio en línea u otro programa que hable el mismo lenguaje. Escriba la **Dirección**, la **Clave** y el **Modelo**, o parta de uno de los **Preajustes rápidos**. Si la dirección no está en este ordenador, StarkLLM le advierte de que sus preguntas y los fragmentos de documentos encontrados para ellas se envían a ese servicio, y la conversación lo indica mientras esté activo. Los servicios en línea no funcionan mientras el [interruptor de privacidad](help:privacy#levels) está en Sin conexión o Confidencial. La aplicación de escritorio guarda la clave en el almacén de claves protegido de este equipo y no la vuelve a mostrar; no forma parte de una copia de seguridad. Nada cambia hasta que elija **Guardar y usar esta IA**.

Debajo puede afinar las respuestas:

- **Creatividad**: los valores altos dan respuestas más creativas; los bajos, más previsibles.
- **Variedad de palabras**: controla lo variada que es la elección de palabras.
- **Respuesta más larga**: la respuesta más larga permitida. Déjelo vacío para usar el límite del propio modelo.

Los cambios de estos valores se guardan enseguida. **Restablecer** vuelve a los valores habituales.

## Búsqueda web con su propia clave {#web-search-key}

Para usuarios con experiencia, también en la parte **Para expertos** y solo en la aplicación de escritorio. Puede hacer que un servicio de búsqueda oficial responda a sus [búsquedas web](help:chat#options): **Brave Search** o **Mojeek**. Necesita una clave de ese servicio; el enlace a su página está en los ajustes.

- Cuando la **Búsqueda web** está activada, StarkLLM pregunta primero a este servicio. Si la clave es incorrecta o está agotada, o el servicio no responde, la conversación lo dice y StarkLLM busca en la web sin su clave, como antes.
- El servicio recibe su pregunta y su clave, pero ningún documento ni nada más de la conversación. Puede cobrarle por ello. StarkLLM no gana nada con eso.
- Las páginas encontradas aparecen debajo de la respuesta. Los servicios no permiten guardarlas: cuando vuelva a abrir la conversación más tarde, solo estará la respuesta. Una exportación de la conversación tampoco las contiene.
- La clave se guarda en el almacén de claves protegido de este equipo. No se vuelve a mostrar y no forma parte de una copia de seguridad. **Quitar la clave** la borra.
- **Probar la clave** hace una búsqueda de la palabra «test». No se envía nada mientras el [interruptor de privacidad](help:privacy#levels) está en Sin conexión o Confidencial.
