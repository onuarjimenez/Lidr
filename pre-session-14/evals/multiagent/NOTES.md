# Sistema multi-agente con pausa humana: notas de la ejecución

Ejecución real del 9 de diciembre de 2026 con `gpt-6-luna` y la transcripción `sample_transcript_edge_case.txt` (`estimation_id` = `edge-001`). Traza completa, con la pausa y la reanudación, en `trace_edge_case.txt`.

## Qué pasó

1. `POST /api/v1/estimate/multiagent`: el supervisor enrutó por los cuatro especialistas (cada decisión aparece como un span `supervisor decision` con su motivo) y el sistema respondió `status = awaiting_human_review`. Confianza 0,056 frente a un umbral de 0,5; motivos: `low_confidence_estimate` y `estimate_out_of_historical_range` (69 h para 8 componentes). Solo 1 de los 8 componentes tenía referencia.
2. El estado quedó en Postgres: 11 checkpoints bajo `edge-001`.
3. `POST .../edge-001/resume` con `{"decision": "adjust", ...}`: el grafo continuó desde el checkpoint y terminó en `adjusted_by_human` con 1.069 h. **Las 600 h y 400 h de esa decisión son un ajuste ilustrativo para la demostración, no una estimación.**
4. Casos de error: un `estimation_id` desconocido da 404 y reanudar algo que ya terminó da 409.

Con `sample_transcript_simple.txt` el sistema no pausa: confianza 0,666 y `status = validated`.

## Decisiones

- **Mínimo privilegio** (`app/multiagent/tools.py`): el extractor y el supervisor no pueden llamar a ninguna herramienta; el buscador solo `search_budgets`, el generador solo `calculate_estimate` y el validador solo `validate_estimate`. Un intento fuera de privilegio lanza `PrivilegeError` y queda registrado (nivel 3, probado en `tests/test_multiagent.py`).
- **Auditoría** (nivel 3): cada acción registra agente, herramienta, entrada y resultado con structlog, correlacionado por `request_id`.
- **Supervisor determinista:** enruta al primer especialista que aún no ha contribuido. El flujo es fijo, así que un supervisor con modelo añadiría una llamada por salto y aleatoriedad sin cambiar ninguna decisión. Cada decisión se guarda en `route` y en la traza, y la función puede sustituirse por una política más inteligente sin tocar los agentes.
- **Confianza:** media, por componente, de `1 - distancia` de la mejor referencia elegida (0 si no hay referencia). Es una heurística y el umbral (`CONFIDENCE_THRESHOLD`, 0,5) no está calibrado con datos.
- **`validate_estimate`** no existía (era opcional en la sesión 12): lo escribí como función determinista. Comprueba que no falten referencias, rangos por componente y total frente al rango histórico.

## Límites

- La señal "fuera de rango" compara el total con los presupuestos históricos (160-600 h, con margen de 1,5): una estimación mínima por falta de referencias también salta como fuera de rango.
- Quedan para el directo, como pide el enunciado: la competición conservador/agresivo, el sandboxing y más transcripciones límite.
