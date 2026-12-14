# FIFA 22 Recruitment Explorer

An interactive Dash web app that helps **club recruitment analysts** decide where to look for players, what they will cost, and which candidates fill a skill gap. Built for DS 650 Data Visualization (NJIT).

**Live app:** https://fifa22-recruitment-explorer.onrender.com

## What's in the app

| # | Chart | Question it answers | Interaction |
|---|-------|--------------------|-------------|
| 1 | Scatter: overall rating vs market value (log scale), color = position group, size = wage | How much more does a better player cost? | Tooltip, box/lasso select → updates chart 4 |
| 2 | Choropleth map: players per nationality | Which countries supply the most talent? | Tooltip, click a country → filters charts 1, 3, 4 |
| 3 | **Custom D3 Pitch Map** (Dash component in `pitch_map/`) | Which positions have the deepest / strongest pool? | Tooltip, click a position → filters charts 1, 2, 4 |
| 4 | Grouped bar: average skill profile, selection vs filtered pool | What are the selected players better at? | Tooltip, driven by chart 1 selection |

Global controls (Dash callbacks): CSV upload, position-group checklist, age range slider, league dropdown, reset button. Every chart is computed from the uploaded file (the bundled `data/players_22.csv` is used until you upload one).

### Uploading your own file
Upload any CSV in the Kaggle "FIFA 22 Complete Player Dataset" format (e.g. `players_15.csv` … `players_22.csv` or a filtered subset). Required columns: `short_name, overall, value_eur, wage_eur, age, player_positions, nationality_name`. Optional: `league_name, club_name, pace, shooting, passing, dribbling, defending, physic`.

### Custom component
`pitch_map/` is a hand-written Dash component: `pitch_map.js` is a React function component that draws with D3 v7 (`d3.min.js` is bundled), and `__init__.py` defines the Python `PitchMap` class and registers the JS files through `_js_dist`. Clicking a circle calls `setProps({selectedPosition})`, which Dash callbacks use as an Input. No webpack/npm build step is required.

## Run locally
```bash
git clone <this repo>
cd <repo>
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
# open http://127.0.0.1:8050
```

## Deploy (Render, free tier)
1. Push this folder to a public GitHub repo.
2. On render.com → New → Web Service → connect the repo (Render reads `render.yaml`).
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:server --workers 1 --threads 4 --timeout 120`
3. Free instances sleep after inactivity, so the first load can take ~1 minute.

## Data
FIFA 22 Complete Player Dataset by Stefano Leone, Kaggle (https://www.kaggle.com/datasets/stefanoleone992/fifa-22-complete-player-dataset), scraped from sofifa.com. 19,239 players × 110 columns. See the license on the Kaggle page.

Cleaning (done in `clean()` in `app.py`): numeric type fixes; drop 74 players with no market value (free agents); derive `main_position` (first listed position), `position_group`, `value_m`, `wage_k`, ISO-3 country codes (England/Scotland/Wales/N. Ireland mapped to the UK for the map); missing league → "Unknown league"; goalkeeper face stats left empty and excluded from skill averages.

## Project structure
```
app.py              Dash app (layout + callbacks + cleaning)
pitch_map/          custom React + D3 Dash component
assets/style.css    styling
assets/topojson/    world map shapes served locally
data/players_22.csv dataset
requirements.txt
render.yaml         Render deployment config
```
