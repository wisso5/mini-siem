import os

# Pas d'export de traces pendant les tests
os.environ.setdefault("OTEL_SDK_DISABLED", "true")