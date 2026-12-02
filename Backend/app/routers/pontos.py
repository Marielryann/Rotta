from fastapi import APIRouter
from app.database import buscar_todos

router = APIRouter(tags=["Pontos"])


@router.get("/pontos")
def listar_pontos(tipo: str = None, busca: str = None):
    texto = None
    if busca:
        texto = "%" + busca + "%"

    sql = """
        SELECT id_ponto, nome, tipo_ponto, bairro, cidade,
               latitude, longitude, integracao_sei
        FROM ponto
        WHERE (%s IS NULL OR tipo_ponto = %s)
          AND (%s IS NULL OR nome LIKE %s)
        ORDER BY nome
    """
    pontos = buscar_todos(sql, (tipo, tipo, texto, texto))
    for ponto in pontos:
        ponto["integracao_sei"] = bool(ponto["integracao_sei"])
    return pontos
