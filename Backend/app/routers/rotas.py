from fastapi import APIRouter, HTTPException, Query
from app.database import buscar_todos

router = APIRouter(tags=["Rotas"])

# A ordem vem desta lista fechada, nunca direto do que o usuário digita
ORDENACAO = {
    "sustentavel": "emissao_g_co2, custo_rs, tempo_min",
    "custo": "custo_rs, tempo_min, emissao_g_co2",
    "tempo": "tempo_min, custo_rs, emissao_g_co2",
}


def _buscar_rede_mapa(modais: str | None = None, linha: str | None = None) -> dict:
    filtros_linha = ["l.ativa = TRUE"]
    params_linha: list = []

    if modais:
        lista_modais = [m.strip().lower() for m in modais.split(",") if m.strip()]
        if lista_modais:
            placeholders = ", ".join(["%s"] * len(lista_modais))
            filtros_linha.append(f"LOWER(m.nome) IN ({placeholders})")
            params_linha.extend(lista_modais)

    if linha and linha.strip():
        filtros_linha.append("(LOWER(l.codigo) = %s OR LOWER(l.nome) LIKE %s)")
        termo = linha.strip().lower()
        params_linha.extend([termo, f"%{termo}%"])

    sql_linhas = f"""
        SELECT l.id_linha, l.codigo, l.nome, LOWER(m.nome) AS modal
        FROM linha l
        JOIN modal m ON m.id_modal = l.id_modal
        WHERE {" AND ".join(filtros_linha)}
        ORDER BY l.codigo
    """
    linhas = buscar_todos(sql_linhas, tuple(params_linha))

    rotas = []
    for item in linhas:
        sql_coords = """
            SELECT p.latitude, p.longitude
            FROM itinerario it
            JOIN ponto p ON p.id_ponto = it.id_ponto
            WHERE it.id_linha = %s
            ORDER BY it.ordem ASC
        """
        pontos_rota = buscar_todos(sql_coords, (item["id_linha"],))
        coords = [
            [float(p["latitude"]), float(p["longitude"])]
            for p in pontos_rota
        ]
        if len(coords) >= 2:
            rotas.append({
                "id": item["id_linha"],
                "codigo": item["codigo"],
                "nome": item["nome"],
                "modal": item["modal"],
                "coords": coords,
            })

    sql_integracoes = """
        SELECT p.id_ponto, p.nome, p.bairro, p.cidade,
               p.latitude AS lat, p.longitude AS lng,
               GROUP_CONCAT(DISTINCT LOWER(m.nome) ORDER BY m.nome SEPARATOR ',') AS modais_str
        FROM ponto p
        LEFT JOIN itinerario it ON it.id_ponto = p.id_ponto
        LEFT JOIN linha l ON l.id_linha = it.id_linha AND l.ativa = TRUE
        LEFT JOIN modal m ON m.id_modal = l.id_modal
        WHERE p.integracao_sei = TRUE
           OR p.tipo_ponto IN ('TERMINAL_INTEGRADO', 'ESTACAO_METRO', 'ESTACAO_BRT')
        GROUP BY p.id_ponto, p.nome, p.bairro, p.cidade, p.latitude, p.longitude
        ORDER BY p.nome
    """
    rows_integracoes = buscar_todos(sql_integracoes)

    integracoes = []
    for row in rows_integracoes:
        modais_lista = [
            m.strip() for m in (row.get("modais_str") or "").split(",") if m.strip()
        ]
        integracoes.append({
            "nome": row["nome"],
            "bairroOuCidade": f"{row['bairro']}, {row['cidade']}",
            "lat": float(row["lat"]),
            "lng": float(row["lng"]),
            "modais": modais_lista,
        })

    return {
        "rotas": rotas,
        "integracoes": integracoes,
    }


@router.get("/rotas")
def buscar_rotas(
    origem: str | None = Query(default=None),
    destino: str | None = Query(default=None),
    modais: str | None = Query(default=None),
    linha: str | None = Query(default=None),
    linhas: str | None = Query(default=None),
    ordenar: str = Query(default="sustentavel"),
):
    if ordenar not in ORDENACAO:
        raise HTTPException(
            status_code=400,
            detail="ordenar deve ser: sustentavel, custo ou tempo",
        )

    # Modo mapa / filtro geral (quando origem e destino não são informados)
    if not origem and not destino:
        return _buscar_rede_mapa(modais=modais, linha=linha or linhas)

    if not origem or not destino:
        raise HTTPException(
            status_code=400,
            detail="Informe origem e destino juntos para buscar rota direta",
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
                   ST_Distance_Sphere(
                       ST_SRID(POINT(po.longitude, po.latitude), 4326),
                       ST_SRID(POINT(pd.longitude, pd.latitude), 4326)
                   ) / 1000 AS km_reta,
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