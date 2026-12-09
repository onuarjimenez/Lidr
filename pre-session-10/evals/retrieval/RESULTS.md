# Búsqueda híbrida y reranking: resultados

Medido el 8 de diciembre de 2026 en CPU local (12 núcleos), con 17 presupuestos (un chunk por componente), `RECALL_K=50`, `RRF_K=60`, modelo `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Latencia: mediana de 5 repeticiones por consulta, incluida la llamada de embedding a OpenAI; la descarga y carga del modelo no se miden.

| Config | Search | Rerank | Q1 | Q2 | Q3 | Q4 | Q5 | Mean P@5 | Median ms |
|---|---|---|---|---|---|---|---|---|---|
| A | vector | no | 1.0 | 0.8 | 1.0 | 1.0 | 0.8 | **0.92** | 422 |
| B | hybrid | no | 1.0 | 0.8 | 1.0 | 0.8 | 0.8 | **0.88** | 455 |
| C | vector | yes | 1.0 | 0.8 | 1.0 | 1.0 | 0.8 | **0.92** | 11404 |
| D | hybrid | yes | 1.0 | 0.8 | 1.0 | 1.0 | 0.8 | **0.92** | 11367 |

## Cómo leer la precisión

P@5 es la fracción de los 5 chunks devueltos cuyo presupuesto está marcado como relevante en `golden_set.json`. En Q2 y Q5 solo hay un presupuesto relevante, con 4 componentes, así que su máximo posible es 0.8. **El máximo de la media es 0.92**, y la configuración A ya lo alcanza: este golden set no tiene margen para mostrar una mejora.

## Conclusión

Usaría la **configuración A (vectorial, sin reranking)**. C y D no mejoran la precisión y pasan de unos 0,4 s a unos 11,4 s por consulta en esta máquina. La híbrida sin reranking (B) fue peor en Q4: la coincidencia de palabras como "dashboards" metió un panel clínico (010) en una consulta industrial. El reranking sí cambia el orden dentro del top-5, pero eso no lo mide P@5.

## Limitaciones

- Corpus muy pequeño: recuperar 50 candidatos es casi recorrerlo entero.
- Consultas limpias y en inglés, igual que el corpus. Con transcripciones en español (sesión 9) el resultado puede ser distinto.
- Convendría repetir la medición con consultas más difíciles, menos candidatos o GPU antes de descartar el reranking.

## Configuración de texto

La columna `content_tsv` usa `english` porque el corpus está en inglés, aunque el enunciado diga español.

## Detalle por consulta

```text
A Q1 P@5=1.0  005:CART-002, 017:MVP-005, 005:CATALOG-001, 017:MVP-004, 017:MVP-003
A Q2 P@5=0.8  006:DISP-004, 006:PAYOUT-003, 006:ORDER-002, 006:VENDOR-001, 008:RET-001
A Q3 P@5=1.0  009:VIDEO-003, 010:CARE-003, 010:ALERT-002, 009:APPT-002, 010:INGEST-001
A Q4 P@5=1.0  013:SCADA-003, 013:TELE-001, 013:PRED-002, 015:METER-001, 015:FORECAST-003
A Q5 P@5=0.8  003:DASH-004, 003:GATE-001, 003:RECON-003, 003:FRAUD-002, 006:PAYOUT-003
B Q1 P@5=1.0  005:CART-002, 005:CATALOG-001, 017:MVP-005, 005:RECO-003, 017:MVP-003
B Q2 P@5=0.8  006:DISP-004, 006:PAYOUT-003, 006:ORDER-002, 006:VENDOR-001, 003:DASH-004
B Q3 P@5=1.0  009:VIDEO-003, 009:APPT-002, 010:CARE-003, 010:ALERT-002, 009:FHIR-001
B Q4 P@5=0.8  013:SCADA-003, 013:TELE-001, 013:PRED-002, 015:METER-001, 010:CARE-003
B Q5 P@5=0.8  003:FRAUD-002, 003:GATE-001, 003:DASH-004, 003:RECON-003, 016:MONO-001
C Q1 P@5=1.0  005:CATALOG-001, 005:CART-002, 005:RECO-003, 017:MVP-005, 017:MVP-004
C Q2 P@5=0.8  006:DISP-004, 006:ORDER-002, 006:VENDOR-001, 003:DASH-004, 006:PAYOUT-003
C Q3 P@5=1.0  009:VIDEO-003, 009:FHIR-001, 009:APPT-002, 009:CONSENT-004, 010:ALERT-002
C Q4 P@5=1.0  013:SCADA-003, 013:PRED-002, 013:TELE-001, 015:METER-001, 015:FORECAST-003
C Q5 P@5=0.8  003:DASH-004, 003:RECON-003, 003:GATE-001, 003:FRAUD-002, 006:PAYOUT-003
D Q1 P@5=1.0  005:CATALOG-001, 005:CART-002, 005:RECO-003, 017:MVP-005, 017:MVP-004
D Q2 P@5=0.8  006:DISP-004, 006:ORDER-002, 006:VENDOR-001, 003:DASH-004, 006:PAYOUT-003
D Q3 P@5=1.0  009:VIDEO-003, 009:FHIR-001, 009:APPT-002, 009:CONSENT-004, 010:ALERT-002
D Q4 P@5=1.0  013:SCADA-003, 013:PRED-002, 013:TELE-001, 015:METER-001, 015:FORECAST-003
D Q5 P@5=0.8  003:DASH-004, 003:RECON-003, 003:GATE-001, 003:FRAUD-002, 006:PAYOUT-003
```
