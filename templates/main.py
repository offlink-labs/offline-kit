from fastapi import FastAPI
import duckdb

app = FastAPI(title="OFFLINE-KIT")

@app.get('/health')
def health():
    return {"status": "ok", "duckdb": duckdb.sql('SELECT 1').fetchone()[0]}