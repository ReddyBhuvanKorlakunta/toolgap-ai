from toolgap_ai.builtin.calculator import CalculatorError, calculator


def test_calculator_arithmetic():
    assert calculator("12 * (8 + 2)") == 120
    assert calculator("10 / 4") == 2.5
    assert calculator("-3 + 7") == 4


def test_calculator_rejects_unsafe():
    import pytest

    with pytest.raises(CalculatorError):
        calculator("__import__('os').system('echo hi')")
