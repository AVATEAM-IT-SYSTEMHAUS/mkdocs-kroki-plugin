import pytest

from kroki.diagram_types import KrokiDiagramTypes
from kroki.styles import StyleInjector


def _diagram_types() -> KrokiDiagramTypes:
    return KrokiDiagramTypes(
        "kroki-",
        ["svg"],
        {},
        blockdiag_enabled=True,
        bpmn_enabled=True,
        excalidraw_enabled=True,
        mermaid_enabled=True,
        diagramsnet_enabled=False,
    )


@pytest.mark.parametrize("diagram_type", ["dot", "goat", "lini"])
def test_diagram_type_is_recognized(diagram_type: str) -> None:
    diagram_types = _diagram_types()

    assert diagram_types.get_kroki_type(f"kroki-{diagram_type}") == diagram_type
    assert diagram_types.get_file_ext(diagram_type) == "svg"


def test_dot_is_styled_like_graphviz() -> None:
    injector = StyleInjector({"box": {"fill": "#fff"}})
    source = "digraph { a -> b }"

    styled = injector.inject("dot", source)

    assert styled != source
    assert styled == injector.inject("graphviz", source)
