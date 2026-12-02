from fastapi import APIRouter, HTTPException
from app.database import buscar_todos

router = APIRouter(tags=["Linhas"])


@router.get("/modais")
def listar_modais():
    sql = """
        SELECT id_modal, nome, fator_emissao_g_pkm, sustentavel
        FROM modal
        ORDER BY id_modal
    """
    modais = buscar_todos(sql)
    for modal in modais:
        modal["sustentavel"] = bool(modal["sustentavel"])
    return modais


@router.get("/linhas")
def listar_linhas(modal: str = None):
    sql = """
        SELECT l.codigo, l.nome, m.nome AS modal, o.nome AS operadora,
               t.valor AS tarifa,
               TIME_FORMAT(h.hora_inicio, '%%H:%%i') AS inicio,
               TIME_FORMAT(h.hora_fim, '%%H:%%i') AS fim,
               h.freq_pico_min, h.freq_normal_min
        FROM linha l
        JOIN modal m ON m.id_modal = l.id_modal
        JOIN operadora o ON o.id_operadora = l.id_operadora
        JOIN tarifa t ON t.id_tarifa = l.id_tarifa
        LEFT JOIN horario_linha h
               ON h.id_linha = l.id_linha AND h.tipo_dia = 'UTIL'
        WHERE l.ativa = TRUE
          AND (%s IS NULL OR m.nome = %s)
        ORDER BY l.codigo
    """
    return buscar_todos(sql, (modal, modal))


@router.get("/linhas/{codigo}")
def detalhar_linha(codigo: str):
    sql_linha = """
        SELECT l.codigo, l.nome, l.descricao, m.nome AS modal,
               o.nome AS operadora, t.nome AS tarifa, t.valor AS valor_tarifa
        FROM linha l
        JOIN modal m ON m.id_modal = l.id_modal
        JOIN operadora o ON o.id_operadora = l.id_operadora
        JOIN tarifa t ON t.id_tarifa = l.id_tarifa
        WHERE l.codigo = %s AND l.ativa = TRUE
    """
    resultado = buscar_todos(sql_linha, (codigo,))
    if not resultado:
        raise HTTPException(status_code=404, detail="Linha não encontrada")
    linha = resultado[0]

    sql_itinerario = """
        SELECT it.ordem, p.nome AS ponto, p.tipo_ponto, p.bairro,
               p.latitude, p.longitude, it.minutos_desde_origem,
               p.integracao_sei
        FROM linha l
        JOIN itinerario it ON it.id_linha = l.id_linha
        JOIN ponto p ON p.id_ponto = it.id_ponto
        WHERE l.codigo = %s
        ORDER BY it.ordem
    """
    itinerario = buscar_todos(sql_itinerario, (codigo,))
    for parada in itinerario:
        parada["integracao_sei"] = bool(parada["integracao_sei"])

    sql_horarios = """
        SELECT h.tipo_dia,
               TIME_FORMAT(h.hora_inicio, '%%H:%%i') AS inicio,
               TIME_FORMAT(h.hora_fim, '%%H:%%i') AS fim,
               h.freq_pico_min, h.freq_normal_min
        FROM linha l
        JOIN horario_linha h ON h.id_linha = l.id_linha
        WHERE l.codigo = %s
        ORDER BY h.tipo_dia
    """
    linha["itinerario"] = itinerario
    linha["horarios"] = buscar_todos(sql_horarios, (codigo,))
    return linha
