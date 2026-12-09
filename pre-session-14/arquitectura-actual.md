# Diagnóstico arquitectónico — Sesión 09 (pre-work)

> Plantilla del entregable. Rellena las cuatro secciones obligatorias y guarda el resultado como
> `arquitectura-actual.md` en la raíz del repositorio. Tus observaciones van en español; los
> comandos, payloads y nombres de campo van en inglés.

---

## 1. Diagrama de la arquitectura actual

> Las tres capas (frontend, backend de negocio, servicio IA) con los módulos del servicio IA que
> existen al cierre de Sesión 08. Baja un nivel en el servicio IA y marca **dónde acaba** lo
> implementado. No dibujes lo que falta — eso es la sección 4.

```mermaid
flowchart LR
  subgraph F[Frontend]
    UI[Streamlit<br/>conversación y adjuntos]
    CLI[Scripts y Swagger<br/>ingest_corpus, query_examples]
  end
  B[Backend de negocio<br/>no existe en este repositorio]
  subgraph S[Servicio IA - FastAPI]
    SES[/POST /sessions<br/>GET /sessions/id<br/>POST /sessions/id/estimate/]
    EST[/POST /estimate/]
    ING[/POST /embeddings/ingest/]
    SEA[/POST /search/]
    APP[application + prompts Jinja2<br/>ejemplos estáticos, memoria en proceso]
    ADJ[infrastructure/attachments]
    EMB[embedding_pipeline<br/>chunker y embedder]
    DB[db: modelos y sesión]
  end
  PG[(PostgreSQL + pgvector<br/>documents, chunks)]
  LLM[OpenAI gpt-6-luna]
  OE[OpenAI text-embedding-3-small]

  UI -->|transcripción y adjuntos| SES --> APP
  SES --> ADJ
  CLI --> EST --> APP
  APP -->|mensajes| LLM
  CLI -->|presupuesto JSON| ING --> EMB
  CLI -->|consulta de texto| SEA --> EMB
  EMB -->|texto| OE
  ING --> DB
  SEA --> DB --> PG
```

**Dónde acaba lo implementado:** hay dos caminos que no se tocan. La estimación (`/sessions`, `/estimate`) usa ejemplos fijos del prompt y nunca consulta la base. La búsqueda (`/search`) devuelve fragmentos y termina ahí: nadie los usa para estimar.

Respecto a los nombres del enunciado: la ingesta y el cálculo de vectores están en `embedding_pipeline/`, y el almacenamiento en `db/`; no hay módulos `ingest/` ni `storage/` separados.

---

## 2. Trace anotado de `02_ambiguous.txt`

Requiere `OPENAI_API_KEY` en `.env`. Comandos para reproducirlo:

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
uv run --locked python scripts/ingest_corpus.py
uv run --locked python scripts/trace_s09.py
```

La respuesta completa queda en `trace_s09_output.txt`. Ejecutado el 8 de diciembre de 2026 con 17 presupuestos cargados.

### Paso 1 — Embeber la transcripción completa

Llamada: `OpenAIEmbedder.embed_one(transcript)` desde `scripts/trace_s09.py`.

```text
chars=2854 tokens=890 dimension=1536 norm=1.000350 first=0.00624847412109375 last=0.0190277099609375
```

**Observación:** 890 tokens (saludos, historia de la tienda, dudas y requisitos) se reducen a un único vector. Ese vector representa el tema promedio de la reunión, no cada necesidad del cliente.

### Paso 2 — Búsqueda semántica (top-5)

Llamada: `POST /search` con `{"query": <transcripción>, "k": 5}`. El endpoint recibe texto y vuelve a embeberlo.

```json
{
  "query": "<transcripción completa, 2854 caracteres>",
  "k": 5,
  "search_time_ms": 539,
  "results": [
    {
      "chunk_id": 16,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\nComponent: Product catalog API\nDescription: GraphQL catalog API with faceted search, inventory availability and multi-currency pricing backed by Elasticsearch.\nTech stack: node, graphql, elasticsearch\nComplexity: medium\nEstimated hours: 150",
      "distance": 0.6117987694687972,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "medium",
        "component_id": "CATALOG-001",
        "technologies": [
          "node",
          "graphql",
          "elasticsearch"
        ],
        "client_sector": "ecommerce",
        "estimated_hours": 150,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 17,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\nComponent: Cart and checkout service\nDescription: Stateless cart service with promotion engine, tax calculation and a checkout orchestration that integrates the payment provider.\nTech stack: node, redis, postgresql\nComplexity: high\nEstimated hours: 140",
      "distance": 0.6178533750032711,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "high",
        "component_id": "CART-002",
        "technologies": [
          "node",
          "redis",
          "postgresql"
        ],
        "client_sector": "ecommerce",
        "estimated_hours": 140,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 18,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\nComponent: Personalized recommendations\nDescription: Collaborative-filtering recommendations served from a feature store and exposed as a low-latency API for product and cart pages.\nTech stack: node, redis\nComplexity: medium\nEstimated hours: 110",
      "distance": 0.6433515171045374,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "medium",
        "component_id": "RECO-003",
        "technologies": [
          "node",
          "redis"
        ],
        "client_sector": "ecommerce",
        "estimated_hours": 110,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 19,
      "document_id": 5,
      "chunk_type": "budget_component",
      "content": "[Project: Headless e-commerce storefront with personalized recommendations]\n[Client sector: ecommerce | Year: 2024 | Main tech: node]\nComponent: Storefront PWA\nDescription: Progressive web app storefront consuming the headless APIs with server-side rendering for SEO.\nTech stack: next_js, react\nComplexity: low\nEstimated hours: 60",
      "distance": 0.6464809324680603,
      "metadata": {
        "year": 2024,
        "budget_id": "BUD-2024-005",
        "complexity": "low",
        "component_id": "STORE-004",
        "technologies": [
          "next_js",
          "react"
        ],
        "client_sector": "ecommerce",
        "estimated_hours": 60,
        "main_technology": "node"
      }
    },
    {
      "chunk_id": 27,
      "document_id": 8,
      "chunk_type": "budget_component",
      "content": "[Project: Fashion returns management and resale portal]\n[Client sector: ecommerce | Year: 2023 | Main tech: dotnet]\nComponent: Returns portal\nDescription: Self-service returns portal with label generation, reason capture and automatic restock or resale routing.\nTech stack: dotnet, sqlserver\nComplexity: medium\nEstimated hours: 140",
      "distance": 0.6496562933191243,
      "metadata": {
        "year": 2023,
        "budget_id": "BUD-2024-008",
        "complexity": "medium",
        "component_id": "RET-001",
        "technologies": [
          "dotnet",
          "sqlserver"
        ],
        "client_sector": "ecommerce",
        "estimated_hours": 140,
        "main_technology": "dotnet"
      }
    }
  ]
}
```

**Observación:** las cinco distancias caen entre 0.612 y 0.650, un margen de 0.038. No hay ningún resultado claramente mejor que los demás.

### Paso 3 — Lectura de los chunks devueltos

| Chunk | Presupuesto y componente | Sector | ¿Relevante? |
|---|---|---|---|
| 16 | BUD-2024-005, API de catálogo (150 h) | ecommerce | Parcial: necesita catálogo, pero no GraphQL, Elasticsearch ni varias monedas |
| 17 | BUD-2024-005, carrito y pago (140 h) | ecommerce | Sí, aunque con promociones e impuestos que no pidió |
| 18 | BUD-2024-005, recomendaciones (110 h) | ecommerce | No: nadie pidió recomendaciones |
| 19 | BUD-2024-005, tienda PWA (60 h) | ecommerce | Parcial: es la parte visible de la tienda |
| 27 | BUD-2024-008, portal de devoluciones (140 h) | ecommerce | No: no habló de devoluciones |

### Comprobaciones adicionales: una consulta corta por necesidad

Mejor resultado de `POST /search` (`k=3`) para cada necesidad, en inglés y en español:

| Necesidad | Consulta en inglés | Consulta en español |
|---|---|---|
| Tienda | 005 CATALOG-001, **0.4799** | 005 CART-002, 0.6249 |
| Puntos de fidelización | 005 CART-002, 0.7175 | 008 RET-001, 0.7857 |
| Panel de ventas y stock | 003 DASH-004, **0.5611** | 011 STOCK-002, 0.6623 |
| Pago con tarjeta | 017 MVP-004, **0.4900** | 017 MVP-004, 0.6740 |
| Correo del pedido | 017 MVP-005, **0.5192** | 017 MVP-005, 0.6228 |

Consultas: "online store with product catalog and shopping cart", "loyalty points program that customers redeem", "sales and stock dashboard with charts", "secure card payments at checkout", "order confirmation email to the customer" y sus traducciones.

---

## 3. Diagnóstico: cinco fallos identificados

### Fallo 1 — La transcripción completa diluye lo que pide el cliente
- **Problema observado:** con la transcripción entera las distancias van de 0.612 a 0.650; con una frase corta sobre la tienda se llega a 0.480.
- **Causa probable:** un solo vector mezcla requisitos con saludos, anécdotas y dudas.
- **Propuesta de solución:** extraer primero la lista de necesidades y buscar una por una.

### Fallo 2 — El mejor presupuesto de referencia no aparece
- **Problema observado:** BUD-2024-017 (tienda básica, 160 h) tiene pago con tarjeta y correo del pedido, pero no está en el top-5. Con consultas separadas sale primero en ambas.
- **Causa probable:** top-5 global sobre un vector promedio; un solo presupuesto (005) ocupa cuatro de los cinco puestos.
- **Propuesta de solución:** recuperar por necesidad y combinar los resultados limitando cuántos puede aportar cada presupuesto.

### Fallo 3 — La diferencia de idioma empeora las distancias
- **Problema observado:** las cinco consultas dan distancias mayores en español que en inglés (por ejemplo, pago: 0.674 frente a 0.490).
- **Causa probable:** la reunión es en español coloquial y el corpus está en inglés técnico.
- **Propuesta de solución:** reformular cada necesidad en inglés técnico antes de buscar.

### Fallo 4 — Siempre devuelve k resultados, sean útiles o no
- **Problema observado:** devuelve recomendaciones y devoluciones, que nadie pidió. Para fidelización no hay nada parecido (mejor distancia 0.7175) y aun así responde.
- **Causa probable:** no hay umbral de relevancia ni evaluación posterior de los resultados.
- **Propuesta de solución:** filtrar o reordenar los resultados y marcar las necesidades sin referencia histórica.

### Fallo 5 — La búsqueda no produce una estimación
- **Problema observado:** la respuesta son componentes con sus horas, pensados para otros proyectos. No hay total, supuestos ni preguntas, y el cliente pide "un número".
- **Causa probable:** `/search` y la estimación no están conectados; la estimación usa ejemplos fijos.
- **Propuesta de solución:** una etapa que genere la estimación usando los componentes recuperados, citando su origen.

### Otros
- Faltan datos que el cliente no sabe (volumen, número de productos, Francia) y nada los pregunta.
- Cada fragmento llega sin el total de su presupuesto de origen (por ejemplo, el chunk de carrito de BUD-2024-005 no dice que ese presupuesto suma 460 h). Sin ese dato no se puede comparar la escala del proyecto histórico con la del cliente.
- No se distingue lo prioritario ("lo del panel lo veo clarísimo") de lo dudoso.

---

## 4. Propuesta de evolución arquitectónica

```mermaid
flowchart LR
  UI[Frontend Streamlit] -->|transcripción| ORQ
  B[Backend de negocio<br/>no existe en este repositorio]
  subgraph S[Servicio IA - FastAPI]
    ORQ[NUEVO: orquestador de estimación]
    EXT[NUEVO: extractor de necesidades]
    SEL[NUEVO: selección de evidencia]
    SEA[búsqueda semántica actual]
    GEN[NUEVO: generador de estimación]
  end
  PG[(PostgreSQL + pgvector)]
  ORQ --> EXT
  EXT -->|necesidades en inglés técnico| SEA --> PG
  SEA -->|candidatos por necesidad| SEL
  SEL -->|referencias válidas y huecos| GEN
  GEN -->|horas, supuestos, fuentes, preguntas| ORQ --> UI
  classDef nuevo fill:#ffe08a,stroke:#b8860b,color:#000
  class ORQ,EXT,SEL,GEN nuevo
```

El **extractor** convierte la transcripción en necesidades breves en inglés técnico, con su prioridad. El **orquestador** busca cada una con la búsqueda actual. La **selección de evidencia** descarta lo irrelevante, evita que un presupuesto acapare y marca huecos. El **generador** produce horas, supuestos, fuentes y preguntas pendientes.
**La pieza más crítica es el extractor:** las consultas cortas en inglés mejoraron las distancias e hicieron aparecer el presupuesto 017, y sin buena evidencia el generador estimaría mal.
