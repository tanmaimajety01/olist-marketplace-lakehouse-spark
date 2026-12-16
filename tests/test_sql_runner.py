from olist_lakehouse.sql_runner import render, split_statements


def test_split_strips_comments_and_empty_statements():
    sql = """
    -- header comment; with a semicolon
    SELECT 1;   -- trailing
    SELECT 2;

    """
    assert split_statements(sql) == ["SELECT 1", "SELECT 2"]


def test_render_substitutes_window_params():
    out = render("WHERE ts >= '${start}' AND ts < '${end}'", {"start": "2017-01-01", "end": "2018-09-01"})
    assert out == "WHERE ts >= '2017-01-01' AND ts < '2018-09-01'"
