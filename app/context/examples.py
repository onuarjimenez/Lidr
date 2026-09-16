"""Contexto estatico del sistema (el "conocimiento" en arquitectura CAG).

Estos ejemplos viajan integros dentro del system prompt en CADA llamada al
modelo. No hay retrieval, no hay embeddings, no hay indice: el corpus completo
cabe en la ventana de contexto.

Cuando este modulo crezca mas alla de ~15 ejemplos, el coste por peticion deja
de ser trivial y toca migrar a RAG.
"""

ESTIMATION_EXAMPLES: list[dict[str, str]] = [
    {
        "meeting_summary": (
            "El cliente, una distribuidora mayorista de repuestos, necesita una "
            "plataforma web de gestion de inventario. Pide control de stock por "
            "bodega, alertas de minimos, carga masiva de productos via Excel, "
            "roles diferenciados (bodeguero, supervisor, gerencia) y un dashboard "
            "de rotacion. No tienen diseno previo. Integracion futura con su ERP, "
            "fuera de alcance en esta fase."
        ),
        "estimation": """## Estimacion: Plataforma de Gestion de Inventario

### Desglose de tareas
| # | Tarea | Horas |
|---|-------|-------|
| 1 | Descubrimiento y definicion de alcance | 12 |
| 2 | Diseno UI/UX (wireframes + alta fidelidad) | 40 |
| 3 | Modelo de datos y migraciones | 16 |
| 4 | Backend API - CRUD productos y bodegas | 60 |
| 5 | Autenticacion, roles y permisos | 20 |
| 6 | Carga masiva Excel con validacion de errores | 18 |
| 7 | Motor de alertas de stock minimo | 14 |
| 8 | Dashboard de rotacion y metricas | 30 |
| 9 | Testing automatizado y QA | 25 |
| 10 | Despliegue, CI/CD y documentacion | 15 |

**Total estimado: 250 horas**
**Equipo recomendado: 2 desarrolladores full-stack + 1 disenador UX (50%)**
**Duracion estimada: 8-9 semanas**

### Supuestos
- La integracion con el ERP queda fuera de alcance.
- El cliente aporta el catalogo de productos ya normalizado.
- Un unico idioma (espanol), sin multi-tenant.

### Riesgos
- **Alto**: la calidad del Excel de carga inicial es desconocida; puede anadir 10-20h de limpieza.
- **Medio**: el alcance del dashboard no esta cerrado y tiende a crecer.
""",
    },
    {
        "meeting_summary": (
            "Startup fintech necesita un onboarding digital de clientes con "
            "verificacion de identidad. Requiere captura de cedula y selfie, "
            "validacion contra un proveedor externo de KYC, firma electronica del "
            "contrato y panel de back-office para revision manual de los casos "
            "rechazados automaticamente. Tienen diseno en Figma ya aprobado. "
            "Plazo objetivo: 6 semanas."
        ),
        "estimation": """## Estimacion: Onboarding Digital con Verificacion KYC

### Desglose de tareas
| # | Tarea | Horas |
|---|-------|-------|
| 1 | Maquetacion del flujo desde Figma | 28 |
| 2 | Captura de documento y selfie (web + movil) | 32 |
| 3 | Integracion con proveedor KYC externo | 36 |
| 4 | Maquina de estados del onboarding | 22 |
| 5 | Integracion de firma electronica | 24 |
| 6 | Panel back-office de revision manual | 40 |
| 7 | Auditoria y trazabilidad regulatoria | 18 |
| 8 | Testing, incluido pruebas con sandbox del proveedor | 30 |
| 9 | Hardening de seguridad y despliegue | 20 |

**Total estimado: 250 horas**
**Equipo recomendado: 1 backend senior + 1 frontend + 1 QA (50%)**
**Duracion estimada: 8 semanas**

### Supuestos
- El proveedor de KYC ya esta contratado y expone sandbox.
- El diseno de Figma esta cerrado y no cambia durante el desarrollo.
- La firma electronica usa un proveedor SaaS, no implementacion propia.

### Riesgos
- **Alto**: el plazo pedido (6 semanas) es inferior a la estimacion (8). Hay que negociar alcance o equipo.
- **Alto**: las integraciones con terceros son la principal fuente de desviacion; el sandbox rara vez refleja produccion.
- **Medio**: requisitos regulatorios pueden anadir campos de auditoria no previstos.
""",
    },
    {
        "meeting_summary": (
            "Agencia de marketing pide una landing page corporativa con formulario "
            "de contacto, integracion con HubSpot y una seccion de blog con editor "
            "WYSIWYG. Diseno ya existe en Figma. Plazo ideal 4 semanas."
        ),
        "estimation": """## Estimacion: Landing Corporativa con Blog

### Desglose de tareas
| # | Tarea | Horas |
|---|-------|-------|
| 1 | Maquetacion responsive desde Figma | 24 |
| 2 | Formulario de contacto con validacion y antispam | 10 |
| 3 | Integracion con HubSpot (creacion de contactos) | 14 |
| 4 | CMS de blog con editor WYSIWYG | 32 |
| 5 | SEO tecnico, metadatos y sitemap | 10 |
| 6 | Testing cross-browser y accesibilidad basica | 14 |
| 7 | Despliegue, dominio y analitica | 8 |

**Total estimado: 112 horas**
**Equipo recomendado: 1 desarrollador full-stack + 1 QA (25%)**
**Duracion estimada: 3-4 semanas**

### Supuestos
- Se usa un CMS headless existente, no desarrollo propio de cero.
- El cliente aporta los contenidos y las imagenes.
- La cuenta de HubSpot ya existe y permite acceso via API.

### Riesgos
- **Medio**: "editor WYSIWYG" es un requisito ambiguo; si piden constructor de bloques el coste se duplica.
- **Bajo**: dependencia de que el cliente entregue contenidos a tiempo.
""",
    },
]


def render_examples() -> str:
    """Serializa los ejemplos al formato que se inyecta en el system prompt.

    Se usan delimitadores XML porque los modelos de Anthropic segmentan el
    contexto con mas fiabilidad cuando las secciones estan etiquetadas.
    """
    bloques = []
    for i, ejemplo in enumerate(ESTIMATION_EXAMPLES, start=1):
        bloques.append(
            f"<ejemplo id=\"{i}\">\n"
            f"<resumen_reunion>\n{ejemplo['meeting_summary'].strip()}\n</resumen_reunion>\n"
            f"<estimacion_generada>\n{ejemplo['estimation'].strip()}\n</estimacion_generada>\n"
            f"</ejemplo>"
        )
    return "\n\n".join(bloques)
