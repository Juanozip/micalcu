import math

import pytest
from fastapi.testclient import TestClient

from app.calculator import CalculationError, evaluate, format_result
from app.main import app

client = TestClient(app)


@pytest.mark.parametrize(
    "expr, mode, expected",
    [
        ("2+3*4", "deg", 14),
        ("2^10", "deg", 1024),
        ("sin(30)", "deg", 0.5),
        ("cos(pi)", "rad", -1),
        ("sin(180)", "deg", 0),
        ("√(16)+∛(27)", "deg", 7),
        ("5!", "deg", 120),
        ("(2+1)!", "deg", 6),
        ("2pi", "rad", 2 * math.pi),
        ("3(4+1)", "deg", 15),
        ("log(1000)", "deg", 3),
        ("log(8, 2)", "deg", 3),
        ("ln(e)", "deg", 1),
        ("root(27, 3)", "deg", 3),
        ("ncr(5, 2)", "deg", 10),
        ("10 ÷ 4 × 2 − 1", "deg", 4),
        ("1.5e3 + 1", "deg", 1501),
        ("asin(1)", "deg", 90),
        ("ans*2", "deg", 20),
    ],
)
def test_evaluate(expr, mode, expected):
    assert evaluate(expr, mode, {"ans": 10}) == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize(
    "expr",
    ["1/0", "sqrt(-1)", "__import__('os')", "foo(2)", "2**99999", "fact(500)",
     "tan(90)", "(1+2", "", "x.y", "[1,2]", "'a'*3"],
)
def test_invalid(expr):
    with pytest.raises(CalculationError):
        evaluate(expr, "deg")


def test_format():
    assert format_result(4.0) == "4"
    assert format_result(1 / 3) == "0.333333333333"
    assert format_result(1e20) == "1e20"


def test_api_flow():
    client.delete("/api/history")
    r = client.post("/api/evaluate", json={"expression": "sin(30)*2", "angle_mode": "deg"})
    assert r.status_code == 200
    assert r.json()["formatted"] == "1"

    r = client.post("/api/evaluate?preview=true", json={"expression": "1+1"})
    assert r.status_code == 200

    hist = client.get("/api/history").json()
    assert len(hist) == 1 and hist[0]["expression"] == "sin(30)*2"

    r = client.post("/api/evaluate", json={"expression": "1/0"})
    assert r.status_code == 400
    assert "cero" in r.json()["detail"]


def test_reference_and_ui():
    assert client.get("/api/health").json()["status"] == "ok"
    assert any(f["name"] == "sin" for f in client.get("/api/functions").json())
    assert "pi" in client.get("/api/constants").json()
    assert "Calculadora" in client.get("/").text
