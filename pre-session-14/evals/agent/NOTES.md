# Agente de estimación: notas de la ejecución

Traza completa: `trace_complex.txt` (transcripción `sample_transcript_complex.txt`, `gpt-5` con esfuerzo medio, 9 de diciembre de 2026). La mecánica se depuró antes con `gpt-5-mini` y la transcripción simple: 3 iteraciones, una búsqueda y un cálculo.

## Resultado con la transcripción compleja

- Identificó los cuatro componentes (backend de negocio, integración con SAP, app móvil, panel de analítica).
- Hizo 11 búsquedas y 1 llamada a `calculate_estimate`; terminó solo en la iteración 10. El límite de seguridad era 10, así que subí el valor por defecto a 15.
- Tokens: unos 80.000 de entrada y 4.000 de salida.
- El total final (115 h) coincide con el calculado por la herramienta.

## Lo que hay que saber de los números

- **Solo uno de los cuatro componentes tiene referencia.** El corpus no contiene nada de logística, SAP ni apps móviles de campo, y el agente lo dijo en lugar de forzar un parecido: marcó el backend, SAP y la app móvil como "sin presupuesto". Es el comportamiento correcto, pero el total de 115 h **subestima el proyecto** porque tres componentes cuentan como 0 h. Quien consuma el resultado debe mirar `unbudgeted`, no solo el total.
- Lanzó primero cuatro búsquedas en paralelo, una por componente, y luego reformuló al ver que los resultados no encajaban (backend: 4 búsquedas en total, SAP: 3, app móvil: 3, panel: 1). El bucle decide según lo que observa, que es lo que un pipeline fijo no hace.
- Las referencias del panel mezclan sectores (un panel clínico y uno de almacén). El agente lo justifica en las notas.
- El resumen de razonamiento no llega siempre (el paso 8 no lo trae; en la prueba simple, el paso 1 tampoco): la API no lo garantiza. Las llamadas paralelas de una misma decisión comparten el resumen del primer paso.

## Decisiones

- `search_budgets` envuelve la búsqueda vectorial sin reranking: es la configuración que ganó en la sesión 10 por precisión y latencia. Con reranking cada búsqueda costaría unos 11 s. Los filtros son `sector` y `from_year`.
- `calculate_estimate` usa la mediana de las referencias más un 15 % fijo de contingencia, sin multiplicadores ocultos.
- El bucle usa `previous_response_id`; las salidas de herramientas con error vuelven al modelo como datos para que se corrija.
