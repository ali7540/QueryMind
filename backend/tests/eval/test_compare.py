from app.eval.compare import compare_results


def test_compare_extra_and_renamed_columns() -> None:
    gold = [["health_beauty", 100.0], ["watches_gifts", 200.0]]
    # Extra column 'extra_id' in middle + reordered columns
    gen = [[200.0, 999, "watches_gifts"], [100.0, 888, "health_beauty"]]
    assert compare_results(gold, gen, order_matters=False).match is True


def test_compare_numeric_tolerance_and_nulls() -> None:
    gold = [["a", 100.004, None], ["b", None, "2018-01-01T12:30:45+00:00"]]
    gen = [["a", 100.009, None], ["b", None, "2018-01-01T12:30:45"]]
    assert compare_results(gold, gen, order_matters=False).match is True

    far = [["a", 105.0, None], ["b", None, "2018-01-01T12:30:45"]]
    assert compare_results(gold, far, order_matters=False).match is False


def test_compare_order_matters() -> None:
    gold = [["first", 10], ["second", 5]]
    gen_swapped = [["second", 5], ["first", 10]]

    assert compare_results(gold, gen_swapped, order_matters=False).match is True
    res = compare_results(gold, gen_swapped, order_matters=True)
    assert res.match is False
    assert res.reason == "wrong_order"
