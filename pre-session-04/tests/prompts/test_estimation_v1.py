from app.prompts.loader import render_estimation_prompt
from app.schemas import DetailLevel, EstimationRequest, OutputFormat, ProjectType


def request_for(**options) -> EstimationRequest:
    defaults = {
        "description": "Portal para aprobar compras.\nEl campo {{ importe }} se muestra en euros.",
        "project_type": ProjectType.INTERNAL_TOOL,
        "detail_level": DetailLevel.MEDIUM,
        "output_format": OutputFormat.LINE_ITEMS,
    }
    return EstimationRequest(**(defaults | options))


def test_description_is_rendered_verbatim_inside_its_block():
    request = request_for()
    system, user = render_estimation_prompt(request)
    assert f"<project_description>\n{request.description}\n</project_description>" in user
    assert request.description not in system
    assert "internal_tool" in user


def test_output_format_selects_the_correct_instructions():
    table, _ = render_estimation_prompt(request_for(output_format=OutputFormat.PHASES_TABLE))
    narrative, _ = render_estimation_prompt(request_for(output_format=OutputFormat.NARRATIVE))
    assert "phases_table" in table
    assert "phases_table" not in narrative
    assert "Formato narrative" in narrative


def test_detail_level_selects_the_correct_instructions():
    detailed, _ = render_estimation_prompt(request_for(detail_level=DetailLevel.DETAILED))
    summary, _ = render_estimation_prompt(request_for(detail_level=DetailLevel.SUMMARY))
    assert "Lista los supuestos por fase." in detailed
    assert "Lista los supuestos por fase." not in summary


def test_system_includes_both_examples():
    system, _ = render_estimation_prompt(request_for())
    assert "Aplicación móvil para inspección de obras" in system
    assert "Canal de datos para consolidar lecturas de energía" in system

