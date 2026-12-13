"""PitchMap: a custom Dash component (React + D3) that draws a football pitch.

The JavaScript lives in pitch_map.js. Dash serves the files listed in
_js_dist from this package, and the renderer looks up the component as
window.pitch_map.PitchMap.
"""
from dash.development.base_component import Component, _explicitize_args

__version__ = "1.0.0"

_js_dist = [
    {"relative_package_path": "d3.min.js", "namespace": "pitch_map"},
    {"relative_package_path": "pitch_map.js", "namespace": "pitch_map"},
]
_css_dist = []


class PitchMap(Component):
    """Football pitch with one circle per position.

    Props
    -----
    id : str
    data : list of dict
        Each item: {"pos": "ST", "count": 120, "avg_overall": 66.2,
        "median_value_m": 1.1}
    selectedPosition : str or None
        Set by the component when the user clicks a position (click again
        to clear). Use it as a callback Input to filter other charts.
    style, className : usual Dash styling props
    """

    _children_props = []
    _base_nodes = ["children"]
    _namespace = "pitch_map"
    _type = "PitchMap"

    @_explicitize_args
    def __init__(
        self,
        id=Component.UNDEFINED,
        data=Component.UNDEFINED,
        selectedPosition=Component.UNDEFINED,
        style=Component.UNDEFINED,
        className=Component.UNDEFINED,
        **kwargs
    ):
        self._prop_names = ["id", "data", "selectedPosition", "style", "className"]
        self._valid_wildcard_attributes = []
        self.available_properties = list(self._prop_names)
        self.available_wildcard_properties = []
        _explicit_args = kwargs.pop("_explicit_args")
        _locals = locals()
        _locals.update(kwargs)
        args = {k: _locals[k] for k in _explicit_args}
        super(PitchMap, self).__init__(**args)
