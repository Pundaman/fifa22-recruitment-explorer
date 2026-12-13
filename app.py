"""FIFA 22 Recruitment Explorer - Dash app for club recruitment analysts.

Run locally:  python app.py   ->  http://127.0.0.1:8050
Production:   gunicorn app:server --workers 1 --threads 4
"""
import base64
import io
import uuid

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import pycountry
from dash import Dash, Input, Output, State, ctx, dcc, html, no_update

from pitch_map import PitchMap

# --------------------------------------------------------------------------
# Data loading and cleaning
# --------------------------------------------------------------------------
REQUIRED = ["short_name", "overall", "value_eur", "wage_eur", "age",
            "player_positions", "nationality_name"]
SKILLS = ["pace", "shooting", "passing", "dribbling", "defending", "physic"]

POSITION_GROUP = {
    "GK": "Goalkeeper",
    "CB": "Defender", "LB": "Defender", "RB": "Defender",
    "LWB": "Defender", "RWB": "Defender",
    "CDM": "Midfielder", "CM": "Midfielder", "CAM": "Midfielder",
    "LM": "Midfielder", "RM": "Midfielder",
    "LW": "Forward", "RW": "Forward", "CF": "Forward", "ST": "Forward",
}
GROUPS = ["Defender", "Midfielder", "Forward", "Goalkeeper"]
GROUP_COLORS = {"Defender": "#4C78A8", "Midfielder": "#54A24B",
                "Forward": "#F58518", "Goalkeeper": "#E45756"}

# FIFA uses football-association names; map the ones ISO lookup can't resolve.
COUNTRY_OVERRIDES = {
    "England": "GBR", "Scotland": "GBR", "Wales": "GBR", "Northern Ireland": "GBR",
    "China PR": "CHN", "Korea Republic": "KOR", "Korea DPR": "PRK",
    "Republic of Ireland": "IRL", "Congo DR": "COD", "Congo": "COG",
    "Kosovo": "XKX", "Cape Verde Islands": "CPV", "Guinea Bissau": "GNB",
    "Chinese Taipei": "TWN", "Curacao": "CUW", "Russia": "RUS", "Iran": "IRN",
    "Syria": "SYR", "Venezuela": "VEN", "Bolivia": "BOL", "Tanzania": "TZA",
    "Vietnam": "VNM", "Moldova": "MDA", "Palestine": "PSE", "Turkey": "TUR",
    "Czech Republic": "CZE", "Côte d'Ivoire": "CIV", "Ivory Coast": "CIV",
}
_iso_cache = {}


def to_iso3(name):
    if name in COUNTRY_OVERRIDES:
        return COUNTRY_OVERRIDES[name]
    if name not in _iso_cache:
        try:
            _iso_cache[name] = pycountry.countries.lookup(name).alpha_3
        except LookupError:
            try:
                _iso_cache[name] = pycountry.countries.search_fuzzy(name)[0].alpha_3
            except LookupError:
                _iso_cache[name] = None
    return _iso_cache[name]


def map_country_name(iso):
    if iso == "GBR":
        return "United Kingdom (ENG/SCO/WAL/NIR)"
    if iso == "XKX":
        return "Kosovo"
    c = pycountry.countries.get(alpha_3=iso)
    return c.name if c else iso


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Cleaning steps (also described in the report)."""
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError("Missing required column(s): " + ", ".join(missing))
    df = raw.copy()
    # 1. type fixes
    for c in ["overall", "value_eur", "wage_eur", "age"] + [s for s in SKILLS if s in df]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # 2. drop rows without a market value / rating (free agents have no value)
    df = df.dropna(subset=["overall", "value_eur", "age"])
    df = df[df["value_eur"] > 0]
    # 3. derived columns
    df["main_position"] = df["player_positions"].astype(str).str.split(",").str[0].str.strip()
    df["position_group"] = df["main_position"].map(POSITION_GROUP).fillna("Other")
    df["value_m"] = df["value_eur"] / 1e6
    df["wage_k"] = df["wage_eur"].fillna(0) / 1e3
    df["marker_size"] = np.sqrt(df["wage_k"]) + 3     # keeps low-wage players visible
    df["league_name"] = (df["league_name"].fillna("Unknown league")
                         if "league_name" in df else "Unknown league")
    df["club_name"] = df["club_name"].fillna("No club") if "club_name" in df else "n/a"
    df["iso3"] = df["nationality_name"].astype(str).map(to_iso3)
    for s in SKILLS:          # goalkeepers have no outfield face stats -> NaN
        if s not in df:
            df[s] = np.nan
    df = df.reset_index(drop=True)
    df["rid"] = df.index
    return df


DEFAULT_PATH = "data/players_22.csv"
DATA = {"default": clean(pd.read_csv(DEFAULT_PATH, low_memory=False))}


def get_df(key):
    return DATA.get(key or "default", DATA["default"])


def apply_filters(df, groups, age, leagues, country, position):
    m = df["position_group"].isin(groups or GROUPS)
    if age:
        m &= df["age"].between(age[0], age[1])
    if leagues:
        m &= df["league_name"].isin(leagues)
    if country:
        m &= df["iso3"] == country
    if position:
        m &= df["main_position"] == position
    return df[m]


def empty_fig(msg):
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(size=15))
    fig.update_layout(xaxis_visible=False, yaxis_visible=False,
                      plot_bgcolor="white", margin=dict(l=10, r=10, t=10, b=10))
    return fig


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------
app = Dash(__name__, title="FIFA 22 Recruitment Explorer")
server = app.server


def card(title_id, body, hint=None):
    kids = [html.H3(id=title_id, className="chart-title"), body]
    if hint:
        kids.append(html.P(hint, className="hint"))
    return html.Div(kids, className="card")


def league_options(df):
    top = df["league_name"].value_counts().index.tolist()
    return [{"label": l, "value": l} for l in top]


df0 = DATA["default"]
app.layout = html.Div([
    dcc.Store(id="data-key", data="default"),
    dcc.Store(id="country-filter", data=None),

    html.Header([
        html.H1("FIFA 22 Recruitment Explorer"),
        html.P("For club recruitment analysts: find where talent comes from, "
               "what it costs, and which players fit the gap in your squad."),
    ]),

    html.Div([
        html.Div([
            html.Label("1. Data file"),
            dcc.Upload(id="upload", children=html.Div(
                ["Drag & drop or ", html.A("select a FIFA players CSV")]),
                className="upload", multiple=False, accept=".csv"),
            html.Div(id="upload-status", className="hint",
                     children=f"Using bundled players_22.csv ({len(df0):,} players with a market value)."),
        ], className="control wide"),
        html.Div([
            html.Label("2. Position group"),
            dcc.Checklist(id="groups", options=GROUPS, value=GROUPS, inline=True),
            html.P("Which positions am I recruiting for?", className="hint"),
        ], className="control"),
        html.Div([
            html.Label("3. Age range"),
            dcc.RangeSlider(id="age", min=int(df0.age.min()), max=int(df0.age.max()),
                            step=1, value=[int(df0.age.min()), int(df0.age.max())],
                            marks=None, tooltip={"always_visible": True, "placement": "bottom"}),
            html.P("Is the talent I want young enough to resell later?", className="hint"),
        ], className="control"),
        html.Div([
            html.Label("4. Leagues"),
            dcc.Dropdown(id="leagues", options=league_options(df0), multi=True,
                         placeholder="All leagues"),
            html.P("Which markets can my club realistically buy from?", className="hint"),
        ], className="control"),
        html.Div([
            html.Button("Reset map / pitch / scatter selections", id="reset", n_clicks=0),
            html.Div(id="active-filters", className="hint"),
        ], className="control"),
    ], className="controls"),

    html.Div([
        card("scatter-title",
             dcc.Graph(id="scatter", config={"displaylogo": False}),
             "Box- or lasso-select players to compare their skills in the bottom-right chart."),
        card("map-title",
             dcc.Graph(id="map", config={"displaylogo": False,
                                        "topojsonURL": "/assets/topojson/"}),
             "Click a country to filter every other chart to that nationality (click again to clear)."),
        card("pitch-title",
             PitchMap(id="pitch", data=[], selectedPosition=None, className="pitch-map"),
             "Custom D3 chart. Hover for details, click a position to filter the other charts."),
        card("skills-title",
             dcc.Graph(id="skills", config={"displaylogo": False}),
             "Compares the selected players (or the top 25 by rating) with the filtered pool."),
    ], className="grid"),

    html.Footer("Data: FIFA 22 Complete Player Dataset (S. Leone, Kaggle, scraped from sofifa.com). "
                "DS 650 Data Visualization project, NJIT."),
])


# --------------------------------------------------------------------------
# Callbacks
# --------------------------------------------------------------------------
@app.callback(
    Output("data-key", "data"), Output("upload-status", "children"),
    Output("leagues", "options"), Output("leagues", "value"),
    Output("age", "min"), Output("age", "max"), Output("age", "value"),
    Input("upload", "contents"), State("upload", "filename"),
    prevent_initial_call=True)
def on_upload(contents, filename):
    """Parse the uploaded CSV, clean it, and point every chart at it."""
    try:
        _, b64 = contents.split(",", 1)
        raw_bytes = base64.b64decode(b64)
        try:
            raw = pd.read_csv(io.BytesIO(raw_bytes), low_memory=False)
        except UnicodeDecodeError:
            raw = pd.read_csv(io.BytesIO(raw_bytes), low_memory=False, encoding="latin-1")
        df = clean(raw)
        if df.empty:
            raise ValueError("No rows left after cleaning.")
    except Exception as e:  # show the problem instead of crashing
        return (no_update, f"Could not use {filename}: {e}", no_update, no_update,
                no_update, no_update, no_update)
    key = str(uuid.uuid4())
    if len(DATA) > 20:                       # keep memory bounded on a free host
        for k in [k for k in DATA if k != "default"][:10]:
            DATA.pop(k)
    DATA[key] = df
    lo, hi = int(df.age.min()), int(df.age.max())
    return (key, f"Loaded {filename}: {len(df):,} players after cleaning.",
            league_options(df), [], lo, hi, [lo, hi])


@app.callback(
    Output("country-filter", "data"), Output("pitch", "selectedPosition"),
    Input("map", "clickData"), Input("reset", "n_clicks"), Input("data-key", "data"),
    State("country-filter", "data"), prevent_initial_call=True)
def on_map_click_or_reset(click, _n, _key, current):
    if ctx.triggered_id in ("reset", "data-key"):
        return None, None
    iso = click["points"][0]["location"] if click else None
    return (None if iso == current else iso), no_update


@app.callback(
    Output("scatter", "figure"), Output("scatter-title", "children"),
    Output("map", "figure"), Output("map-title", "children"),
    Output("pitch", "data"), Output("pitch-title", "children"),
    Output("active-filters", "children"),
    Input("data-key", "data"), Input("groups", "value"), Input("age", "value"),
    Input("leagues", "value"), Input("country-filter", "data"),
    Input("pitch", "selectedPosition"), Input("reset", "n_clicks"))
def update_main(key, groups, age, leagues, country, position, _reset):
    df = get_df(key)

    # active filter text
    parts = []
    if country:
        parts.append("Country: " + map_country_name(country))
    if position:
        parts.append("Position: " + position)
    active = ("Chart filters -> " + " | ".join(parts)) if parts else "No chart-click filters active."

    # ---- Chart 1: value vs rating (all filters) ---------------------------
    d1 = apply_filters(df, groups, age, leagues, country, position)
    if d1.empty:
        sc, sc_title = empty_fig("No players match these filters"), "No players match these filters"
    else:
        sc = px.scatter(
            d1, x="overall", y="value_m", color="position_group", size="marker_size",
            size_max=16, log_y=True, render_mode="webgl", opacity=0.65,
            color_discrete_map=GROUP_COLORS, category_orders={"position_group": GROUPS},
            custom_data=["rid"],
            hover_name="short_name",
            hover_data={"club_name": True, "age": True, "main_position": True,
                        "overall": True, "value_m": ":.2f", "wage_k": ":.0f",
                        "position_group": False, "marker_size": False},
            labels={"overall": "Overall rating", "value_m": "Market value (EUR millions, log scale)",
                    "position_group": "Position group", "wage_k": "Wage (EUR k/week)",
                    "club_name": "Club", "main_position": "Position", "age": "Age"})
        sc.update_layout(dragmode="lasso", modebar_orientation="v",
                         legend=dict(orientation="h", y=1.08, x=0),
                         margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white", height=430)
        sc.update_xaxes(gridcolor="#eee")
        sc.update_yaxes(gridcolor="#eee")
        hi = d1.loc[d1.overall >= 80, "value_m"].median()
        mid = d1.loc[d1.overall.between(70, 79), "value_m"].median()
        if pd.notna(hi) and pd.notna(mid) and mid > 0:
            sc_title = (f"Value grows exponentially with rating: players rated 80+ are worth "
                        f"about {hi / mid:.0f}x more than those rated 70-79")
        else:
            sc_title = "Market value rises steeply with overall rating"

    # ---- Chart 2: nationality map (all filters except country) -------------
    d2 = apply_filters(df, groups, age, leagues, None, position).dropna(subset=["iso3"])
    if d2.empty:
        mp, mp_title = empty_fig("No players match these filters"), "No players match these filters"
    else:
        agg = (d2.groupby("iso3")
               .agg(players=("rid", "size"), avg_overall=("overall", "mean"),
                    median_value=("value_m", "median"))
               .reset_index())
        agg["country"] = agg["iso3"].map(map_country_name)
        line_w = [3 if i == country else 0.4 for i in agg["iso3"]]
        mp = go.Figure(go.Choropleth(
            locations=agg["iso3"], z=agg["players"], colorscale="Blues",
            marker_line_color=["#d62728" if i == country else "#999" for i in agg["iso3"]],
            marker_line_width=line_w,
            colorbar=dict(title="Players", thickness=12),
            customdata=np.stack([agg["country"], agg["avg_overall"], agg["median_value"]], axis=-1),
            hovertemplate=("<b>%{customdata[0]}</b><br>Players: %{z:,}<br>"
                           "Avg overall: %{customdata[1]:.1f}<br>"
                           "Median value: EUR %{customdata[2]:.2f}M<extra></extra>")))
        mp.update_geos(showframe=False, showcoastlines=False, projection_type="natural earth",
                       showcountries=True, countrycolor="#ccc")
        mp.update_layout(margin=dict(l=0, r=0, t=0, b=0), height=430, clickmode="event")
        top = agg.nlargest(5, "players")
        share = top.players.sum() / agg.players.sum() * 100
        names = ", ".join(top.country.str.replace(r" \(.*\)", "", regex=True))
        mp_title = f"Five countries supply {share:.0f}% of these players: {names}"

    # ---- Chart 3: custom pitch (all filters except position) ---------------
    d3 = apply_filters(df, groups, age, leagues, country, None)
    d3 = d3[d3.main_position.isin(POSITION_GROUP.keys())]
    pitch_data = []
    if not d3.empty:
        pa = (d3.groupby("main_position")
              .agg(count=("rid", "size"), avg_overall=("overall", "mean"),
                   median_value_m=("value_m", "median"))
              .reset_index().rename(columns={"main_position": "pos"}))
        pa["avg_overall"] = pa["avg_overall"].round(2)
        pa["median_value_m"] = pa["median_value_m"].round(3)
        pitch_data = pa.to_dict("records")
        deep = pa.loc[pa["count"].idxmax()]
        pa_ok = pa[pa["count"] >= 20] if (pa["count"] >= 20).any() else pa
        best = pa_ok.loc[pa_ok["avg_overall"].idxmax()]
        pitch_title = (f"Deepest pool: {deep.pos} ({int(deep['count']):,} players); "
                       f"highest average rating: {best.pos} ({best.avg_overall:.1f})")
    else:
        pitch_title = "No players match these filters"

    return sc, sc_title, mp, mp_title, pitch_data, pitch_title, active


@app.callback(
    Output("skills", "figure"), Output("skills-title", "children"),
    Input("scatter", "selectedData"),
    Input("data-key", "data"), Input("groups", "value"), Input("age", "value"),
    Input("leagues", "value"), Input("country-filter", "data"),
    Input("pitch", "selectedPosition"))
def update_skills(selected, key, groups, age, leagues, country, position):
    df = get_df(key)
    pool = apply_filters(df, groups, age, leagues, country, position)
    outfield = pool.dropna(subset=SKILLS, how="all")
    if outfield.empty:
        return (empty_fig("No outfield players in this filter (goalkeepers have no face stats)"),
                "Skill profile")
    ids = [p["customdata"][0] for p in selected["points"]] if (
        selected and selected.get("points") and ctx.triggered_id == "scatter") else []
    chosen = outfield[outfield.rid.isin(ids)] if ids else pd.DataFrame()
    if chosen.empty:
        chosen = outfield.nlargest(25, "overall")
        label = "Top 25 by rating"
    else:
        label = f"Selected players (n={len(chosen)})"
    a = chosen[SKILLS].mean()
    b = outfield[SKILLS].mean()
    names = [s.capitalize() for s in SKILLS]
    fig = go.Figure([
        go.Bar(y=names, x=b.values, name=f"Filtered pool (n={len(outfield):,})",
               orientation="h", marker_color="#BAB0AC",
               hovertemplate="%{y}: %{x:.1f}<extra>Pool average</extra>"),
        go.Bar(y=names, x=a.values, name=label, orientation="h", marker_color="#4C78A8",
               hovertemplate="%{y}: %{x:.1f}<extra>" + label + "</extra>"),
    ])
    fig.update_layout(barmode="group", height=430, plot_bgcolor="white", modebar_orientation="v",
                      margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.08, x=0),
                      xaxis=dict(title="Average attribute score (0-99)", range=[0, 100],
                                 gridcolor="#eee"),
                      yaxis=dict(autorange="reversed"))
    gap = (a - b).dropna()
    if gap.empty:
        return fig, "Skill profile"
    top_skill = gap.idxmax()
    title = (f"{label.split(' (')[0]} beat the pool most on {top_skill.capitalize()} "
             f"(+{gap.max():.0f} points)")
    return fig, title


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8050)
