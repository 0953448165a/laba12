import base64
import io
import dash
from dash import Dash, dcc, html, dash_table
from dash.dependencies import Input, Output, State
import pandas as pd
import plotly.express as px
def parse_contents(contents: str, filename: str) -> pd.DataFrame:
    """
    Розбір файла, який прийшов з dcc.Upload.
    contents має вигляд "data:text/csv;base64,...."
    """
    try:
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)
        if filename.lower().endswith('.csv'):
            df = pd.read_csv(io.StringIO(decoded.decode('utf-8')))
        else:
            raise ValueError("Підтримуються тільки файли CSV.")
        return df
    except Exception as e:
        raise ValueError(f"Помилка при читанні файлу: {e}")
def get_numeric_columns(df: pd.DataFrame):
    """Повертає список числових колонок."""
    return df.select_dtypes(include="number").columns.tolist()
app: Dash = dash.Dash(__name__)
app.title = "Інтерактивна панель аналізу даних (Dash)"
app.layout = html.Div(
    style={"margin": "20px"},
    children=[
        html.H1("Інтерактивна панель аналізу даних (Dash)"),
        html.P(
            "1. Завантажте CSV-файл. "
            "2. Оберіть параметри фільтрації та візуалізації. "
            "3. Перегляньте таблицю та графік, збережіть результати."
        ),
        dcc.Upload(
            id="upload-data",
            children=html.Div([
                "Перетягніть файл сюди або ",
                html.A("оберіть CSV")
            ]),
            style={
                "width": "100%",
                "height": "60px",
                "lineHeight": "60px",
                "borderWidth": "1px",
                "borderStyle": "dashed",
                "borderRadius": "5px",
                "textAlign": "center",
                "margin-bottom": "10px",
            },
            multiple=False
        ),
        html.Div(id="file-info", style={"margin-bottom": "10px", "color": "darkblue"}),
        dcc.Store(id="stored-data"),
        dcc.Store(id="stored-filtered"),
        html.Hr(),
        html.H2("Огляд даних"),
        html.Div(id="head-table"),
        html.Br(),
        html.Div(id="df-info"),
        html.Br(),
        html.Div(id="df-describe"),
        html.Hr(),
        html.H2("Фільтрація та візуалізація"),
        html.Div([
            html.Label("Числова колонка для фільтрації:"),
            dcc.Dropdown(id="filter-column", placeholder="Оберіть колонку"),
        ], style={"margin-bottom": "10px"}),
        html.Div([
            html.Label("Діапазон значень:"),
            dcc.RangeSlider(
                id="filter-range",
                tooltip={"always_visible": True, "placement": "bottom"},
            ),
        ], style={"margin-bottom": "20px"}),
        html.Div([
            html.Label("Колонки для візуалізації:"),
            dcc.Dropdown(
                id="plot-columns",
                multi=True,
                placeholder="Оберіть одну або кілька колонок"
            ),
        ], style={"margin-bottom": "10px"}),
        html.Div([
            html.Label("Тип графіка:"),
            dcc.RadioItems(
                id="chart-type",
                options=[
                    {"label": "Лінійний", "value": "line"},
                    {"label": "Стовпчастий", "value": "bar"},
                ],
                value="line",
                inline=True
            )
        ], style={"margin-bottom": "10px"}),
        html.Button("Застосувати фільтрацію та побудувати графік",
                    id="apply-button", n_clicks=0),

        html.Hr(),
        html.H2("Результати фільтрації"),
        html.Div(id="filtered-table"),
        html.H2("Графік"),
        dcc.Graph(id="graph"),
        html.Br(),
        html.Button("Завантажити відфільтровані дані (CSV)",
                    id="download-btn", n_clicks=0),
        dcc.Download(id="download-filtered"),
    ]
)
@app.callback(
    Output("stored-data", "data"),
    Output("file-info", "children"),
    Output("head-table", "children"),
    Output("df-info", "children"),
    Output("df-describe", "children"),
    Input("upload-data", "contents"),
    State("upload-data", "filename"),
    prevent_initial_call=True
)
def load_file(contents, filename):
    """
    Завантаження та первинний аналіз файлу.
    """
    if contents is None:
        return dash.no_update, "Файл не завантажено.", "", "", ""

    try:
        df = parse_contents(contents, filename)

        info_text = [
            html.P(f"Файл: {filename}"),
            html.P(f"Розмір: {df.shape[0]} рядків, {df.shape[1]} стовпців")
        ]

        head_table = dash_table.DataTable(
            data=df.head().to_dict("records"),
            columns=[{"name": c, "id": c} for c in df.columns],
            page_size=5,
            style_table={"overflowX": "auto"},
        )
        # Інформація про типи даних
        dtypes_str = "<br>".join(
            [f"{col}: {str(dtype)}" for col, dtype in df.dtypes.items()]
        )
        info_block = html.Div([
            html.H4("Типи даних:"),
            html.P(dtypes_str, style={"whiteSpace": "pre-line"})
        ])
        # Описова статистика для числових колонок
        describe = df.select_dtypes(include="number").describe()
        describe_table = dash_table.DataTable(
            data=describe.reset_index().to_dict("records"),
            columns=[{"name": c, "id": c} for c in describe.reset_index().columns],
            style_table={"overflowX": "auto"},
        )
        return df.to_json(date_format="iso", orient="split"), info_text, head_table, info_block, describe_table
    except Exception as e:
        return None, html.Div(str(e), style={"color": "red"}), "", "", ""
@app.callback(
    Output("filter-column", "options"),
    Output("plot-columns", "options"),
    Output("filter-range", "min"),
    Output("filter-range", "max"),
    Output("filter-range", "value"),
    Input("stored-data", "data"),
)
def update_controls(json_data):
    """
    Оновлення списків колонок та слайдера після завантаження файлу.
    """
    if not json_data:
        return [], [], 0, 0, [0, 0]

    df = pd.read_json(json_data, orient="split")
    numeric_cols = get_numeric_columns(df)

    if not numeric_cols:
        # Немає числових стовпців
        return [], [], 0, 0, [0, 0]

    options = [{"label": col, "value": col} for col in numeric_cols]
    first_col = numeric_cols[0]
    col_min = float(df[first_col].min())
    col_max = float(df[first_col].max())

    return options, options, col_min, col_max, [col_min, col_max]


@app.callback(
    Output("stored-filtered", "data"),
    Output("filtered-table", "children"),
    Output("graph", "figure"),
    Input("apply-button", "n_clicks"),
    State("stored-data", "data"),
    State("filter-column", "value"),
    State("filter-range", "value"),
    State("plot-columns", "value"),
    State("chart-type", "value"),
    prevent_initial_call=True
)
def apply_filter(n_clicks, json_data, filter_column, range_values,
                 plot_columns, chart_type):
    """
    Фільтрація даних та побудова графіка.
    """
    if not json_data:
        raise dash.exceptions.PreventUpdate

    df = pd.read_json(json_data, orient="split")

    if not filter_column or not range_values:
        # Немає колонки або діапазону для фільтрації
        return None, html.Div("Оберіть колонку та діапазон для фільтрації.",
                              style={"color": "red"}), {}

    min_val, max_val = range_values

    try:
        filtered = df[(df[filter_column] >= min_val) & (df[filter_column] <= max_val)]
    except Exception as e:
        return None, html.Div(f"Помилка при фільтрації: {e}",
                              style={"color": "red"}), {}

    if filtered.empty:
        return None, html.Div("Після фільтрації немає даних. Змініть параметри.",
                              style={"color": "orange"}), {}
    table = dash_table.DataTable(
        data=filtered.to_dict("records"),
        columns=[{"name": c, "id": c} for c in filtered.columns],
        page_size=10,
        style_table={"overflowX": "auto"},
    )
    if not plot_columns:
        fig = px.scatter()  # порожня фігура
    else:
        plot_df = filtered[plot_columns]

        if chart_type == "line":
            fig = px.line(plot_df)
        else:
            fig = px.bar(plot_df)

        fig.update_layout(
            xaxis_title="Індекс рядка",
            yaxis_title="Значення",
            legend_title="Колонки"
        )

    return filtered.to_json(date_format="iso", orient="split"), table, fig


@app.callback(
    Output("download-filtered", "data"),
    Input("download-btn", "n_clicks"),
    State("stored-filtered", "data"),
    prevent_initial_call=True
)
def download_filtered(n_clicks, json_data):
    """
    Завантаження відфільтрованих даних як CSV.
    """
    if not json_data:
        return dash.no_update

    df = pd.read_json(json_data, orient="split")

    return dcc.send_data_frame(df.to_csv, "filtered_data.csv", index=False)


# ----------------- Запуск ----------------- #

if __name__ == "__main__":
    app.run(debug=True)
