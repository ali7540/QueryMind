from app.pipeline.chart import ChartHint, select_chart


def test_chart_single_number() -> None:
    cols = [{"name": "total_orders", "type": "number"}]
    rows = [[99441]]
    spec = select_chart(cols, rows, ChartHint(type="table"))
    assert spec.type == "number"
    assert spec.y == ["total_orders"]


def test_chart_line_for_date_series() -> None:
    cols = [{"name": "month", "type": "date"}, {"name": "revenue", "type": "number"}]
    rows = [
        ["2018-01-01", 100.0],
        ["2018-02-01", 200.0],
        ["2018-03-01", 150.0],
    ]
    spec = select_chart(cols, rows, ChartHint(type="bar"))  # bad hint overridden
    assert spec.type == "line"
    assert spec.x == "month"
    assert spec.y == ["revenue"]


def test_chart_bar_and_pie_for_categories() -> None:
    cols = [{"name": "status", "type": "string"}, {"name": "cnt", "type": "number"}]
    rows = [["delivered", 100], ["shipped", 10], ["canceled", 5]]

    bar_spec = select_chart(cols, rows, ChartHint(type="line"))
    assert bar_spec.type == "bar"
    assert bar_spec.x == "status"

    pie_spec = select_chart(cols, rows, ChartHint(type="pie"))
    assert pie_spec.type == "pie"

    # Pie rejected if negative value present -> falls back to bar
    neg_rows = [["a", 10], ["b", -5]]
    neg_spec = select_chart(cols, neg_rows, ChartHint(type="pie"))
    assert neg_spec.type == "bar"

    # Pie rejected if > 6 rows -> falls back to bar
    seven_rows = [[f"k{i}", i] for i in range(7)]
    seven_spec = select_chart(cols, seven_rows, ChartHint(type="pie"))
    assert seven_spec.type == "bar"


def test_chart_scatter_for_two_numeric_cols() -> None:
    cols = [{"name": "price", "type": "number"}, {"name": "freight", "type": "number"}]
    rows = [[10, 2], [20, 4], [30, 6], [40, 8], [50, 10]]
    spec = select_chart(cols, rows, ChartHint(type="scatter"))
    assert spec.type == "scatter"
    assert spec.x == "price"
    assert spec.y == ["freight"]


def test_chart_table_for_many_categories_or_empty() -> None:
    cols = [{"name": "cat", "type": "string"}, {"name": "cnt", "type": "number"}]
    many_rows = [[f"c{i}", i] for i in range(26)]
    assert select_chart(cols, many_rows, ChartHint(type="bar")).type == "table"
    assert select_chart(cols, [], ChartHint(type="bar")).type == "table"
