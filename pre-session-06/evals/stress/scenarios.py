"""Tres conversaciones de 20 turnos. Los puntos N = 1, 3, 6, 10 y 20 son sus prefijos.

Cada turno es (turn_index, transcript, fact). Un fact puede sustituir a otro anterior
(pivote o contradicción): el antiguo deja de esperarse y se vigila como obsoleto.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Scenario:
    name: str
    turns: list[tuple[int, str, str | None]]
    replaces: dict[str, str] = field(default_factory=dict)  # fact nuevo -> fact antiguo

    def expected_facts(self, turn: int) -> tuple[list[str], list[str]]:
        """Facts vigentes y obsoletos antes del turno dado (declarados en turnos k < turn)."""
        declared = [fact for index, _, fact in self.turns if index < turn and fact]
        obsolete = [self.replaces[fact] for fact in declared if fact in self.replaces]
        return [fact for fact in declared if fact not in obsolete], obsolete


FILLER = [
    ("Se necesita autenticación con correo y contraseña.", "autenticación"),
    ("Habrá varios clientes aislados entre sí (multi-tenant).", "multi-tenant"),
    ("Hace falta un registro de auditoría de los cambios.", "auditoría"),
    ("Los listados deben exportarse a CSV.", "CSV"),
    ("Queremos notificaciones por correo.", "notificaciones"),
    ("Debe haber un panel con indicadores.", "panel"),
    ("Se integrará con Stripe para los cobros.", "Stripe"),
    ("La interfaz estará en español e inglés.", "inglés"),
    ("Se requiere una API pública documentada.", "API pública"),
    ("Las búsquedas deben admitir filtros guardados.", "filtros"),
    ("Habrá carga masiva desde Excel.", "Excel"),
    ("Los usuarios tendrán roles y permisos.", "permisos"),
    ("Se guardarán copias de seguridad diarias.", "copias de seguridad"),
    ("Debe cumplir el RGPD.", "RGPD"),
    ("Se añadirá un modo oscuro.", "modo oscuro"),
    ("Habrá webhooks para sistemas externos.", "webhooks"),
    ("Los archivos se guardarán en S3.", "S3"),
    ("Se quiere monitorización con alertas.", "monitorización"),
    ("Habrá un asistente de ayuda dentro de la aplicación.", "asistente"),
]


def _build(name: str, special: dict[int, tuple[str, str]], replaces: dict[str, str] | None = None) -> Scenario:
    filler = iter(FILLER)
    turns = [(index, *(special.get(index) or next(filler))) for index in range(1, 21)]
    return Scenario(name, turns, replaces or {})


SCENARIOS = {
    scenario.name: scenario
    for scenario in (
        _build("growing", {1: ("El proyecto se llama Nimbus: un SaaS de gestión de pedidos.", "Nimbus")}),
        _build(
            "pivot",
            {
                1: ("El proyecto se llama Boreal. El cliente web será en React.", "React"),
                5: ("Cambio de tecnología: descartamos React y usaremos Flutter.", "Flutter"),
            },
            {"Flutter": "React"},
        ),
        _build(
            "contradiction",
            {
                1: ("El proyecto se llama Cierzo: un portal de reservas.", "Cierzo"),
                3: ("El presupuesto aprobado es de 30000 EUR.", "30000"),
                8: ("Corrección: el presupuesto aprobado es de 80000 EUR.", "80000"),
            },
            {"80000": "30000"},
        ),
    )
}
