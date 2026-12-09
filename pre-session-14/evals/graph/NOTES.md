# Grafo de estimación: notas de la ejecución

Ejecución real del 9 de diciembre de 2026 sobre `sample_transcript_complex.txt`, con `gpt-6-luna` en los nodos con modelo y `estimation_id` = `estimation-demo-001` (ese es el `thread_id`). Traza en `trace_complex.txt`.

## Qué se comprobó

- **Grafo secuencial de principio a fin:** `extract_requirements`, `classify_components`, `search_budgets`, `generate_estimate`, `validate_and_consolidate`. 12 requisitos, 4 componentes, unos 7 s en total.
- **Estado tipado con acumuladores:** `budget_matches` y `errors` usan `operator.add`.
- **Persistencia:** el checkpointer asíncrono usa el mismo Postgres del proyecto. Tras la ejecución hay 8 checkpoints bajo el `thread_id` `estimation-demo-001`, en las tablas `checkpoints`, `checkpoint_blobs` y `checkpoint_writes`, que crea el propio checkpointer.
- **Observabilidad con Logfire:** un span por nodo, con las llamadas a OpenAI (httpx) y las consultas a Postgres (asyncpg) anidadas dentro. Sin `LOGFIRE_TOKEN` las trazas solo se muestran en la consola del servicio y no salen de la máquina. Para verlas en la nube de Logfire hay que poner un token en `.env`; esa traza en línea no se ha generado.
- **Nivel 3 (opcional):** la arista tras la validación es condicional. Si falla, pasa por `flag_for_review` y termina en `needs_review`; si pasa, termina en `validated`.

## Resultado

Estado final `needs_review`, con 258,7 h en total: dos componentes (SAP y app móvil) no tienen referencia en el corpus y cuentan como 0 h, igual que ocurrió con el agente de la sesión 12. El total subestima el proyecto, y por eso la validación lo marca para revisión.

## Para el directo

- **Búsqueda secuencial:** `search_budgets` tardó 1,5 s de los 7 s (4 componentes, uno tras otro); es el candidato a paralelizar.
- **Referencias dudosas:** el backend se costeó con presupuestos de un marketplace y de reparto de comestibles. El nodo `generate_estimate` solo filtra por criterio del modelo, sin umbral de distancia.
- **Fallo encontrado y corregido durante las pruebas:** si el mismo fragmento se recuperaba para dos componentes, se descartaba para uno. Ahora se indexa por componente y fragmento (`tests/test_graph.py`).
