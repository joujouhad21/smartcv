# Composant React (déjà compilé dans build/ : Node n'est pas nécessaire pour l'utiliser)
from pathlib import Path

import streamlit.components.v1 as components

_component = components.declare_component(
    "smartcv_dashboard", path=str(Path(__file__).parent / "build")
)


def dashboard(candidates, key="dashboard"):
    _component(candidates=candidates, key=key, default=None)
