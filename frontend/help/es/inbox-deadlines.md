---
title: Bandeja de entrada y plazos
summary: Vea lo que StarkLLM ha leído en sus cartas, márquelas como resueltas, controle los plazos con recordatorios y archivos de calendario, y redacte cartas de respuesta.
keywords: bandeja de entrada, cartas, correo, plazos, fecha de vencimiento, vencimiento, pago, recordatorio, calendario, ics, expedientes, estafa, carta de respuesta, asesor fiscal, gestor, exportar, zip
---

La **Bandeja de entrada** muestra lo que StarkLLM ha leído en cada carta o documento nuevo: remitente, tipo, fecha, números de referencia, importes y fechas. Todo se lee en este ordenador con reglas fijas, literalmente a partir de sus documentos. Compruebe la carta antes de actuar.

## Revisar su bandeja de entrada {#inbox}

Abra **Bandeja de entrada** en la barra lateral. Tiene cuatro pestañas: **Nueva**, **Expedientes**, **Plazos** y **Todos los documentos**.

1. En **Nueva**, cada carta muestra lo que StarkLLM ha encontrado en ella. Haga clic en un valor para verlo resaltado en la página de la carta.
2. Cuando haya resuelto una carta, haga clic en **Listo**. Para recuperarla, haga clic en **Nueva** en esa carta. Si hay más de una carta nueva, puede usar **Marcar todo como resuelto**.
3. Para dar a una carta su propio título, haga clic en el lápiz (**Renombrar**), escriba el título y guárdelo.

**Expedientes** agrupa las cartas del mismo remitente, con sus números de referencia y la próxima fecha. Haga clic en un expediente para abrir sus cartas.

Algunas cartas llevan una etiqueta de advertencia, por ejemplo **Posible estafa: no pague antes de comprobarlo con el remitente**. Póngase en contacto con ese remitente solo a través de una dirección o un número de teléfono que ya conozca.

### Redactar una carta de respuesta

En muchas cartas aparece el botón **Carta de respuesta**. Elija qué debe conseguir la carta, por ejemplo **Dar de baja un contrato o una suscripción** o **Solicitar un aplazamiento o un plan de pagos**. El modelo de IA local redacta un borrador a partir de los datos de la carta y de sus datos en **Sus datos para cartas**. Complete las partes entre corchetes, revise los plazos que se muestran al lado y luego use **Copiar**, **Word** o **PDF**. StarkLLM nunca envía cartas: imprímala o guárdela, fírmela y envíela usted. El borrador no es asesoramiento jurídico.

### Exportar para su asesor fiscal

**Exportar para mi asesor fiscal** reúne en un archivo ZIP las cartas y los recibos financieros de un año, con nombres nuevos y ordenados en carpetas, junto con una tabla resumen. Elija el año y los espacios de trabajo, revise la lista y luego **Guardar ZIP…**. Si quiere, puede poner una contraseña al ZIP. No se envía nada a ninguna parte.

## Plazos y recordatorios {#deadlines}

La pestaña **Plazos** muestra todos los plazos, fechas de pago, fechas de preaviso y citas encontrados en sus cartas, con la frase, el archivo, la página y la línea de donde proceden. Sigue el espacio de trabajo que esté abierto. Aquí también aparecen las tareas de las reuniones.

- **Recordarme**: elija **7 días antes**, **3 días antes**, **1 día antes** o **El mismo día**. Los recordatorios que toca ver y los plazos vencidos aparecen en **Plazos a revisar** en el **Panel**, donde puede hacer clic en **Listo** o **Entendido**.
- **Listo** marca un plazo como resuelto; la carta sigue en la bandeja de entrada. **No completado** lo vuelve a abrir. Marque **Mostrar completados** para volver a verlos.
- **Añadir al calendario** (el icono del calendario) guarda un plazo como archivo de calendario. Marque varios y use **Añadir la selección al calendario**, o use **Añadir todos al calendario** para todos los plazos a partir de hoy. Abra el archivo con Outlook, Google Calendar o su teléfono.

También puede preguntar en el chat hasta cuándo puede dar de baja un contrato. Si el contrato indica un fin claro y un plazo de preaviso claro, la respuesta muestra el fin, el plazo y el último día, para que usted pueda comprobarlos. Si el contrato deja lugar a dudas, StarkLLM no indica ningún día y remite a la cláusula del contrato. La lista de plazos no muestra el fin de un contrato como último día para avisar. La respuesta puede ser errónea, así que compruebe un plazo importante en el contrato.

Los recordatorios y los archivos de calendario se quedan en este ordenador hasta que usted mismo los abra o los comparta.

## Revisar mi carta {#check-letter}

**Revisar mi carta** repasa una carta que usted escribe o pega, antes de enviarla. Solo señala lugares que conviene mirar de nuevo: nunca cambia su carta y nunca dice que una carta esté bien.

1. En la bandeja de entrada, haga clic en **Revisar mi carta**.
2. Pegue o escriba su carta en el cuadro.
3. Si su carta responde a una de su bandeja de entrada, elíjala en **La carta a la que responde**. Con **Ninguna: solo se revisan los días de la semana**, StarkLLM solo mira si cada día de la semana corresponde a su fecha.
4. Haga clic en **Revisar la carta**. No se revisa nada antes de hacer clic.

El panel **Segunda revisión** enumera los lugares que hay que mirar: una fecha, un importe, un IBAN o un número que no está en la carta a la que responde, o un día de la semana que no corresponde a su fecha. Cada lugar tiene dos botones. **Mostrar** selecciona sus palabras en su carta. **Ya lo he revisado** solo oculta el aviso; StarkLLM nunca confirma que un texto esté bien. Si no se encuentra nada, el panel dice que eso no significa que todo esté bien.

**Leer otra vez** añade una segunda lectura por un modelo de IA de este ordenador. Lo que nota se marca con «Una segunda lectura notó esto; revíselo, por favor.» Si la carta es demasiado larga, el ordenador demasiado lento o ningún modelo puede hacerlo, el panel lo dice y conserva la revisión rápida.

Los mismos avisos aparecen también debajo del borrador de una [carta de respuesta](help:inbox-deadlines#inbox).
