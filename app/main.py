from fastapi import FastAPI

app = FastAPI(title="Mini-SIEM")


@app.get("/health")
def health():
    return {"status": "ok"}