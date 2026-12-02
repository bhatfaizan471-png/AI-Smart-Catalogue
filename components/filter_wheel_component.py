from pathlib import Path
import streamlit.components.v1 as components

_DIST_DIR = Path(__file__).resolve().parent / "filter_wheel" / "dist"
_filter_wheel_func = components.declare_component("filter_wheel", path=str(_DIST_DIR))


def filter_wheel(
    filters: list[str],
    selected_filter: str,
    icons: dict[str, str] | None = None,
    label: str = "Adjustments",
    dark_mode: bool = False,
    is_loading: bool = False,
    key: str | None = None,
) -> str:
    """Render the React + Framer Motion Radial Wheel and return the selected item."""
    value = _filter_wheel_func(
        filters=filters,
        selectedFilter=selected_filter,
        icons=icons or {},
        label=label,
        darkMode=dark_mode,
        isLoading=is_loading,
        default=selected_filter,
        key=key,
    )
    if isinstance(value, str) and value in filters:
        return value
    return selected_filter
