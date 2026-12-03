import pymysql
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.routers import linhas, pontos, rotas

app = FastAPI(
    title="Rotta API",
    description="Mobilidade que conecta pessoas, cidades e o futuro.",
    version="0.1.0",
)

# libera o front-end da equipe para chamar a API (depois dá para restringir)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(linhas.router, prefix="/api")
app.include_router(pontos.router, prefix="/api")
app.include_router(rotas.router, prefix="/api")


@app.exception_handler(pymysql.MySQLError)
def erro_no_banco(request, erro):
    return JSONResponse(
        status_code=503,
        content={"detail": "Não foi possível acessar o banco de dados."},
    )


@app.get("/health")
def health():
    return {"status": "ok"}
