# Sanity check de embeddings

Modelo: `text-embedding-3-small` (1536 dimensiones). Medido con `scripts/compare.py` el 8 de diciembre de 2026.

| Pareja | Texto 1 | Texto 2 | Expectativa | Similitud |
|---|---|---|---|---|
| A, cercanos | OAuth 2.0 authentication backend with JWT tokens for fintech mobile app | Authorization service using JSON Web Tokens for a banking application | > 0.6 | **0.5956** |
| B, no relacionados | OAuth 2.0 authentication backend with JWT tokens for fintech mobile app | Database migration from MySQL to PostgreSQL with zero downtime | < 0.4 | **0.1920** |
| C, genéricos | Backend services | API development | sin expectativa | **0.5407** |

## Comentario

El orden es el esperado: A supera con claridad a B. A queda apenas por debajo de 0.6, así que ese umbral es orientativo y no debe usarse como regla fija. Lo más llamativo es C: dos frases genéricas se parecen casi tanto como los dos textos que sí describen lo mismo. Los textos cortos y vagos discriminan poco, lo que justifica anteponer a cada chunk el contexto de su presupuesto.
