# micalcu · Calculadora Científica (FastAPI)

WebApp simple de calculadora científica: frontend HTML/CSS/JS servido por una API **FastAPI** que corre sobre **Uvicorn**, empaquetada con **Docker**.

## Características

- Trigonometría (DEG/RAD), inversas e hiperbólicas, logaritmos, raíces, potencias, factorial, nCr/nPr, `mod`, `Ans`.
- Tecla **2nd** para funciones secundarias (sin⁻¹, eˣ, 10ˣ, x³, ʸ√x, ∛, nCr, φ, |x|).
- Vista previa del resultado mientras escribes; multiplicación implícita (`2pi`, `3(4+1)`).
- Historial (clic para reutilizar), tema claro/oscuro, soporte de teclado y diseño responsive.
- Evaluador **seguro** basado en AST (sin `eval`), con límites contra expresiones abusivas.

## Estructura

```
calculadora-cientifica/
├── app/
│   ├── main.py          # API FastAPI + servido del frontend
│   ├── calculator.py    # Motor de cálculo seguro
│   └── static/          # index.html, styles.css, app.js
├── tests/test_api.py
├── requirements.txt
├── Dockerfile
└── .dockerignore
```

## Ejecutar en local

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Abre http://localhost:8000 · Documentación interactiva: http://localhost:8000/docs

## Ejecutar con Docker

```powershell
docker build -t calculadora-cientifica .
docker run --rm -p 8000:8000 calculadora-cientifica
```

## API

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/evaluate` | Evalúa `{"expression": "sin(30)+2^3", "angle_mode": "deg", "ans": 0}`. `?preview=true` no guarda en historial. |
| `GET` | `/api/history?limit=20` | Últimos cálculos (en memoria). |
| `DELETE` | `/api/history` | Limpia el historial. |
| `GET` | `/api/functions` | Funciones disponibles. |
| `GET` | `/api/constants` | Constantes (`pi`, `e`, `tau`, `phi`). |
| `GET` | `/api/health` | Estado del servicio. |

Ejemplo:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/evaluate -ContentType 'application/json' -Body '{"expression":"5! / ncr(5,2)"}'
```

## Tests

```powershell
pytest -q
```

## Licencia

Apache 2.0 — ver [LICENSE](LICENSE).
