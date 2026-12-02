from fastapi import APIRouter, HTTPException
from app.database import buscar_todos

router = APIRouter(tags=["Rotas"])

# a ordem vem desta lista fechada, nunca direto do que o usuário digita
ORDENACAO = {
    "sustentavel": "emissao_g_co2, custo_rs, tempo_min",
    "custo": "custo_rs, tempo_min, emissao_g_co2",
    "tempo": "tempo_min, custo_rs, emissao_g_co2",
}


@router.get("/rotas")
def buscar_rotas(origem: str, destino: str, ordenar: str = "sustentavel"):
    if ordenar not in ORDENACAO:
        raise HTTPException(
            status_code=400,
            detail="ordenar deve ser: sustentavel, custo ou tempo",
        )
    if origem == destino:
        raise HTTPException(
            status_code=400,
            detail="Origem e destino devem ser diferentes",
        )

    sql = f"""
        WITH opcoes AS (
            SELECT l.codigo, l.nome AS linha, m.nome AS modal,
                   m.sustentavel, m.fator_emissao_g_pkm AS fator,
                   t.valor AS custo_rs,
                   ABS(it_d.minutos_desde_origem - it_o.minutos_desde_origem) AS tempo_min,
                   ABS(it_d.ordem - it_o.ordem) AS qtd_paradas,
                   IF(it_d.ordem > it_o.ordem, 'ida', 'volta') AS sentido,
                   ST_Distance_Sphere(POINT(po.longitude, po.latitude),
                                      POINT(pd.longitude, pd.latitude)) / 1000 AS km_reta,
                   (po.integracao_sei OR pd.integracao_sei) AS integra_sei
            FROM ponto po
            JOIN itinerario it_o ON it_o.id_ponto = po.id_ponto
            JOIN itinerario it_d ON it_d.id_linha = it_o.id_linha
                                AND it_d.id_ponto <> it_o.id_ponto
            JOIN ponto pd ON pd.id_ponto = it_d.id_ponto
            JOIN linha l ON l.id_linha = it_o.id_linha AND l.ativa = TRUE
            JOIN modal m ON m.id_modal = l.id_modal
            JOIN tarifa t ON t.id_tarifa = l.id_tarifa
            WHERE po.nome = %s AND pd.nome = %s
        )
        SELECT codigo, linha, modal, sentido, qtd_paradas, tempo_min, custo_rs,
               ROUND(km_reta, 2) AS distancia_km,
               ROUND(km_reta * fator, 1) AS emissao_g_co2,
               CASE WHEN sustentavel THEN 'Mais sustentável'
                    WHEN integra_sei THEN 'Integrada (SEI)'
                    ELSE 'Convencional' END AS destaque
        FROM opcoes
        ORDER BY {ORDENACAO[ordenar]}
    """
    opcoes = buscar_todos(sql, (origem, destino))

    if not opcoes:
        raise HTTPException(
            status_code=404,
            detail="Nenhuma linha direta liga esses dois pontos",
        )
    return opcoes
