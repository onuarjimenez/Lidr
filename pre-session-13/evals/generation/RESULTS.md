# Generación con citación verificable: resultados

Medido el 9 de diciembre de 2026 con `gpt-6-luna` como generador y como juez, `text-embedding-3-small` para los embeddings, 8 chunks recuperados por consulta (búsqueda vectorial). Se ejecuta con `scripts/eval_ragas.py`; el detalle completo está en `ragas_run.json`.

## Tabla RAGAS (baseline)

Judge: `gpt-6-luna`; embeddings: `text-embedding-3-small`.

| Query | Faithfulness | Answer relevancy | Context precision | Context recall |
|---|---|---|---|---|
| Q1 | 0.27 | 0.51 | 0.67 | 0.56 |
| Q2 | 0.82 | 0.40 | 0.58 | 1.00 |
| Q3 | 0.80 | 0.43 | 0.80 | 1.00 |
| Q4 | 0.94 | 0.54 | 1.00 | 1.00 |
| Q5 | 0.75 | 0.45 | 0.50 | 1.00 |
| **Mean** | **0.72** | **0.47** | **0.71** | **0.91** |

## Informe de verificación de citaciones sobre una estimación real (Q3)

Request `c8857f5a5fa246f7bbfa8da21681a231`: 5 líneas fundamentadas, 0 con citación colgante, 1 sin datos suficientes.

| Línea | Estado | Chunk inválido |
|---|---|---|
| Appointment scheduling | grounded | - |
| Video consultations | grounded | - |
| Home vital-sign ingestion | grounded | - |
| Vital-sign alerting | grounded | - |
| Care team monitoring dashboard | grounded | - |
| Patient-facing booking interface | insufficient_data | - |

En las cinco consultas reales no apareció ninguna citación colgante. El caso se prueba a propósito en `tests/test_citations.py` (un `chunk_id` inventado, y un chunk real con el documento equivocado) y en `tests/test_rag_router.py` (el endpoint lo informa con su `request_id`).

## Nota sobre los números

Lo que más chirría: **faithfulness de Q1 (0,27) a pesar de que sus cuatro citaciones son válidas.** Que el chunk exista no garantiza que la frase de la justificación se sostenga: el modelo escribe cosas como "es la coincidencia más cercana" que el juez no encuentra en el contexto. Además esa consulta recupera el MVP de 160 h y estima 96 h, frente a las 140-160 h de la referencia. La relevancia de la respuesta es baja en todas (0,40-0,54) porque la respuesta es una lista de componentes y no una frase que repita la pregunta; conviene no sobreinterpretarla. Context recall es alto (0,91 de media), pero context precision cae en Q5 (0,50) y Q2 (0,58) porque entre los 8 chunks entran presupuestos de otros dominios.

## Limitaciones

- Una sola ejecución: el generador y el juez no son deterministas. En una ejecución previa, Q1 dio faithfulness 0,47 y Q4 0,75.
- Las respuestas de referencia las escribí a partir de los componentes del corpus; conviene que un experto las revise.
- Generador y juez son el mismo modelo, lo que puede favorecer la puntuación.
- No se comprueba que `evidence` sea una copia literal del chunk; sería el siguiente paso.
