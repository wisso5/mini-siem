Conventions de contribution : [CONTRIBUTING.md](CONTRIBUTING.md)
## Lancer l'API en local

    python -m venv .venv
    source .venv/Scripts/activate   # Linux/macOS : source .venv/bin/activate
    pip install -r requirements.txt
    uvicorn app.main:app --port 8000

La documentation interactive est disponible sur http://localhost:8000/docs
## Lancer les tests

    pip install -r requirements-dev.txt
    pytest -v
    pytest --cov=app --cov-report=term-missing   # avec la couverture
