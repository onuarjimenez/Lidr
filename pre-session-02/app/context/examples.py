ESTIMATION_EXAMPLES = (
    {
        "meeting_summary": (
            "Una distribuidora necesita registrar productos y movimientos de inventario "
            "y consultar el stock con dos roles de usuario."
        ),
        "estimation": """## Plataforma de inventario
- Diseño UI/UX: 24 h
- API de productos y movimientos: 56 h
- Autenticación y roles: 20 h
- Pantalla de stock y alertas: 40 h
- Pruebas y despliegue: 20 h
- Total: 160 h. A 40 USD/h: 6 400 USD.
- Equipo: dos desarrolladores y apoyo de diseño. Duración: 4 semanas.
- Supuesto: catálogo disponible en CSV. Riesgo: calidad de los datos iniciales.""",
    },
    {
        "meeting_summary": (
            "Una clínica requiere reservas de citas en línea, horarios por profesional "
            "y confirmaciones por correo electrónico."
        ),
        "estimation": """## Portal de citas
- Diseño del flujo de reserva: 16 h
- Disponibilidad y prevención de reservas duplicadas: 40 h
- Pantalla de reservas y panel de administración: 36 h
- Confirmaciones por correo: 12 h
- Pruebas y despliegue: 16 h
- Total: 120 h. A 50 USD/h: 6 000 USD.
- Equipo: un desarrollador y apoyo de QA. Duración: 4 semanas.
- Supuesto: una sede y una zona horaria. Riesgo: cambios en reglas de cancelación.""",
    },
)

