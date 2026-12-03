#!/usr/bin/env python3
"""
Importa dados de Rotta_Pacote_GTFS_Organizado.zip para o MySQL (rotta_dba)
usando pandas e respeitando as tabelas e restrições do esquema Rotta.
"""

from __future__ import annotations

import argparse
import io
import os
import re
import zipfile
from pathlib import Path

import pandas as pd
import pymysql


def ler_csv_zip(zf: zipfile.ZipFile, nome_arquivo: str) -> pd.DataFrame:
    with zf.open(nome_arquivo, "r") as f:
        return pd.read_csv(io.TextIOWrapper(f, encoding="utf-8-sig"), dtype=str)


def parse_segundos_gtfs(hora_str: str | None) -> int | None:
    """Converte HH:MM:SS (inclusive >= 24h) para segundos desde 00:00:00."""
    if not hora_str or not str(hora_str).strip():
        return None
    partes = str(hora_str).strip().split(":")
    if len(partes) != 3:
        return None
    try:
        h, m, s = int(partes[0]), int(partes[1]), int(partes[2])
        return h * 3600 + m * 60 + s
    except ValueError:
        return None


def normalizar_hora_sql(hora_str: str | None, padrao: str) -> str:
    """Garante formato HH:MM:SS compatível com TIME do MySQL."""
    if not hora_str or not str(hora_str).strip():
        return padrao
    texto = str(hora_str).strip()
    if re.match(r"^\d{1,2}:\d{2}:\d{2}$", texto):
        h, m, s = texto.split(":")
        h_int = int(h)
        if h_int >= 24:
            h_int = h_int % 24
        return f"{h_int:02d}:{m}:{s}"
    return padrao


def executar_inserts(
    conn: pymysql.Connection,
    sql: str,
    registros: list[tuple],
    tamanho_lote: int = 2000,
) -> int:
    if not registros:
        return 0
    total = 0
    with conn.cursor() as cur:
        for i in range(0, len(registros), tamanho_lote):
            lote = registros[i : i + tamanho_lote]
            cur.executemany(sql, lote)
            total += len(lote)
    conn.commit()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Importa Rotta_Pacote_GTFS_Organizado.zip para o MySQL (rotta_dba)."
    )
    parser.add_argument(
        "--zip",
        default="Rotta_Pacote_GTFS_Organizado.zip",
        help="Caminho do arquivo ZIP GTFS organizado.",
    )
    parser.add_argument("--host", default=os.getenv("DB_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("DB_PORT", "3306")))
    parser.add_argument("--user", default=os.getenv("DB_USER", "root"))
    parser.add_argument("--password", default=os.getenv("DB_PASSWORD", ""))
    parser.add_argument("--database", default=os.getenv("DB_NAME", "rotta_dba"))
    parser.add_argument(
        "--cidade-padrao",
        default="Recife",
        help="Cidade padrão quando ausente em 05_pontos_staging.csv.",
    )
    parser.add_argument(
        "--bairro-padrao",
        default="Não informado",
        help="Bairro padrão quando ausente em 05_pontos_staging.csv.",
    )
    args = parser.parse_args()

    caminho_zip = Path(args.zip)
    if not caminho_zip.is_file():
        raise FileNotFoundError(f"ZIP não encontrado: {caminho_zip}")

    conn = pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database,
        charset="utf8mb4",
        autocommit=False,
    )

    try:
        with zipfile.ZipFile(caminho_zip, "r") as zf:
            df_modais = ler_csv_zip(zf, "01_modais_staging.csv")
            df_operadoras = ler_csv_zip(zf, "02_operadoras.csv")
            df_tarifas = ler_csv_zip(zf, "03_tarifas.csv")
            df_linhas = ler_csv_zip(zf, "04_linhas.csv")
            df_pontos = ler_csv_zip(zf, "05_pontos_staging.csv")
            df_horarios = ler_csv_zip(zf, "07_horarios_resumo.csv")
            df_itinerarios = ler_csv_zip(zf, "12_itinerarios_exemplo_por_sentido.csv")

        # 1. MODAL (valores provisórios seguros para emissão/sustentabilidade quando vazios)
        emissao_padrao = {"ONIBUS": 95.0, "METRO": 20.0, "VLT": 25.0}
        sustentavel_padrao = {"ONIBUS": 0, "METRO": 1, "VLT": 1}

        modais_rows = []
        for _, r in df_modais.iterrows():
            nome = str(r.get("nome", "")).strip().upper()
            if not nome:
                continue
            emissao_raw = pd.to_numeric(r.get("fator_emissao_g_pkm"), errors="coerce")
            fator = (
                float(emissao_raw)
                if pd.notna(emissao_raw) and float(emissao_raw) >= 0
                else emissao_padrao.get(nome, 80.0)
            )
            sust_raw = str(r.get("sustentavel", "")).strip().lower()
            if sust_raw in {"1", "true", "sim", "yes"}:
                sust = 1
            elif sust_raw in {"0", "false", "nao", "não", "no"}:
                sust = 0
            else:
                sust = sustentavel_padrao.get(nome, 0)
            modais_rows.append((nome, fator, sust))

        n_modais = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO modal (nome, fator_emissao_g_pkm, sustentavel)
            VALUES (%s, %s, %s)
            """,
            modais_rows,
        )

        # 2. OPERADORA
        op_rows = []
        for _, r in df_operadoras.iterrows():
            nome = str(r.get("nome", "")).strip()
            tipo = str(r.get("tipo", "")).strip().upper()
            if tipo not in {"CONSORCIO", "METROFERROVIARIO"}:
                tipo = "CONSORCIO"
            if nome:
                op_rows.append((nome, tipo))

        n_op = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO operadora (nome, tipo)
            VALUES (%s, %s)
            """,
            op_rows,
        )

        # 3. TARIFA
        tarifa_rows = []
        for _, r in df_tarifas.iterrows():
            nome = str(r.get("nome") or r.get("fare_id") or "").strip()
            anel = str(r.get("anel", "")).strip()
            anel_val = anel[0].upper() if anel else None
            valor_num = pd.to_numeric(r.get("valor"), errors="coerce")
            valor = float(valor_num) if pd.notna(valor_num) and float(valor_num) >= 0 else 0.0
            if nome:
                tarifa_rows.append((nome, anel_val, valor))

        n_tarifas = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO tarifa (nome, anel, valor)
            VALUES (%s, %s, %s)
            """,
            tarifa_rows,
        )

        # Mapas de referência do banco para resolver chaves estrangeiras com segurança
        with conn.cursor() as cur:
            cur.execute("SELECT id_modal, UPPER(nome) AS nome FROM modal")
            map_modal = {row[1]: row[0] for row in cur.fetchall()}

            cur.execute("SELECT id_operadora, nome FROM operadora")
            map_op = {row[1]: row[0] for row in cur.fetchall()}

            cur.execute("SELECT id_tarifa, nome FROM tarifa")
            map_tarifa = {row[1]: row[0] for row in cur.fetchall()}

        # 4. PONTO
        tipos_validos = {"PARADA", "ESTACAO_BRT", "ESTACAO_METRO", "TERMINAL_INTEGRADO"}
        pontos_rows = []
        for _, r in df_pontos.iterrows():
            nome = str(r.get("nome", "")).strip()
            tipo_ponto = str(r.get("tipo_ponto", "")).strip().upper()
            if tipo_ponto not in tipos_validos:
                tipo_ponto = "PARADA"

            bairro = str(r.get("bairro", "")).strip() or args.bairro_padrao
            cidade = str(r.get("cidade", "")).strip() or args.cidade_padrao
            logradouro = str(r.get("logradouro_referencia", "")).strip() or None

            lat = pd.to_numeric(r.get("latitude"), errors="coerce")
            lon = pd.to_numeric(r.get("longitude"), errors="coerce")
            if pd.isna(lat) or pd.isna(lon) or not (-90 <= float(lat) <= 90) or not (-180 <= float(lon) <= 180):
                continue

            integ_raw = str(r.get("integracao_sei", "")).strip().lower()
            integ = 1 if integ_raw in {"1", "true", "sim", "yes"} else 0

            pontos_rows.append((
                nome[:120],
                tipo_ponto,
                bairro[:80],
                cidade[:60],
                logradouro[:150] if logradouro else None,
                round(float(lat), 6),
                round(float(lon), 6),
                integ,
            ))

        n_pontos = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO ponto
                (nome, tipo_ponto, bairro, cidade, logradouro_referencia, latitude, longitude, integracao_sei)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            pontos_rows,
        )

        # Mapa de operadora por agency_id do CSV
        agency_to_op_nome = {
            str(r.get("agency_id", "")).strip(): str(r.get("nome", "")).strip()
            for _, r in df_operadoras.iterrows()
        }
        fare_to_tarifa_nome = {
            str(r.get("fare_id", "")).strip(): str(r.get("nome") or r.get("fare_id") or "").strip()
            for _, r in df_tarifas.iterrows()
        }

        # 5. LINHA
        linhas_rows = []
        for _, r in df_linhas.iterrows():
            codigo = str(r.get("codigo") or r.get("route_id") or "").strip()
            nome = str(r.get("nome", "")).strip() or codigo
            modal_nome = str(r.get("modal_nome", "")).strip().upper()
            id_modal = map_modal.get(modal_nome)

            op_nome = agency_to_op_nome.get(str(r.get("agency_id", "")).strip(), "")
            id_operadora = map_op.get(op_nome)

            tarifa_nome = fare_to_tarifa_nome.get(str(r.get("fare_id", "")).strip(), "")
            id_tarifa = map_tarifa.get(tarifa_nome)

            if not codigo or not id_modal or not id_operadora or not id_tarifa:
                continue

            ativa_raw = str(r.get("ativa_em_2026_12_02", "True")).strip().lower()
            ativa = 1 if ativa_raw in {"1", "true", "sim", "yes"} else 0
            descricao = str(r.get("descricao", "")).strip()[:255] or None

            linhas_rows.append((codigo[:30], nome[:150], id_modal, id_operadora, id_tarifa, descricao, ativa))

        n_linhas = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO linha
                (codigo, nome, id_modal, id_operadora, id_tarifa, descricao, ativa)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            linhas_rows,
        )

        # Mapas reais gerados pelo MySQL para linha e ponto
        with conn.cursor() as cur:
            cur.execute("SELECT id_linha, codigo FROM linha")
            map_linha_id = {row[1]: row[0] for row in cur.fetchall()}

            cur.execute("SELECT id_ponto, nome, tipo_ponto FROM ponto")
            map_ponto_id = {(row[1], row[2]): row[0] for row in cur.fetchall()}

        # Mapa de staging route_id -> codigo e stop_id -> (nome, tipo_ponto)
        route_id_to_codigo = {
            str(r.get("route_id", "")).strip(): str(r.get("codigo") or r.get("route_id") or "").strip()
            for _, r in df_linhas.iterrows()
        }
        stop_id_to_chave_ponto = {}
        for _, r in df_pontos.iterrows():
            sid = str(r.get("stop_id", "")).strip()
            pnome = str(r.get("nome", "")).strip()
            ptipo = str(r.get("tipo_ponto", "")).strip().upper()
            if ptipo not in tipos_validos:
                ptipo = "PARADA"
            if sid:
                stop_id_to_chave_ponto[sid] = (pnome[:120], ptipo)

        # 6. HORARIO_LINHA (1 registro por id_linha e tipo_dia)
        horarios_vistos = set()
        horarios_rows = []
        for _, r in df_horarios.iterrows():
            tipo_dia = str(r.get("tipo_dia", "")).strip().upper()
            if tipo_dia not in {"UTIL", "FIM_DE_SEMANA"}:
                continue

            cod_linha = route_id_to_codigo.get(str(r.get("route_id", "")).strip(), "")
            id_linha = map_linha_id.get(cod_linha)
            if not id_linha or (id_linha, tipo_dia) in horarios_vistos:
                continue

            horarios_vistos.add((id_linha, tipo_dia))
            h_ini = normalizar_hora_sql(r.get("hora_inicio"), "05:00:00")
            h_fim = normalizar_hora_sql(r.get("hora_fim"), "23:00:00")

            pico_num = pd.to_numeric(r.get("freq_pico_min"), errors="coerce")
            norm_num = pd.to_numeric(r.get("freq_normal_min"), errors="coerce")
            freq_pico = int(round(float(pico_num))) if pd.notna(pico_num) else None
            freq_norm = int(round(float(norm_num))) if pd.notna(norm_num) else None

            horarios_rows.append((id_linha, tipo_dia, h_ini, h_fim, freq_pico, freq_norm))

        n_horarios = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO horario_linha
                (id_linha, tipo_dia, hora_inicio, hora_fim, freq_pico_min, freq_normal_min)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            horarios_rows,
        )

        # 7. ITINERARIO (sem duplicar id_ponto na mesma linha e renumerando ordem >= 1)
        df_it = df_itinerarios.copy()
        df_it["seq_num"] = pd.to_numeric(df_it["stop_sequence"], errors="coerce").fillna(0).astype(int)
        df_it = df_it.sort_values(["route_id", "trip_id", "seq_num"])

        pontos_usados_por_linha: dict[int, set[int]] = {}
        ordem_atual_por_linha: dict[int, int] = {}
        inicio_seg_por_linha: dict[int, int] = {}
        itinerario_rows = []

        for _, r in df_it.iterrows():
            cod_linha = route_id_to_codigo.get(str(r.get("route_id", "")).strip(), "")
            id_linha = map_linha_id.get(cod_linha)
            if not id_linha:
                continue

            chave_p = stop_id_to_chave_ponto.get(str(r.get("stop_id", "")).strip())
            id_ponto = map_ponto_id.get(chave_p) if chave_p else None
            if not id_ponto:
                continue

            usados = pontos_usados_por_linha.setdefault(id_linha, set())
            if id_ponto in usados:
                continue

            usados.add(id_ponto)
            ordem = ordem_atual_por_linha.get(id_linha, 0) + 1
            ordem_atual_por_linha[id_linha] = ordem

            seg = parse_segundos_gtfs(r.get("arrival_time") or r.get("departure_time"))
            if seg is not None:
                if id_linha not in inicio_seg_por_linha:
                    inicio_seg_por_linha[id_linha] = seg
                min_desde_origem = max(0, (seg - inicio_seg_por_linha[id_linha]) // 60)
            else:
                min_desde_origem = (ordem - 1) * 2

            itinerario_rows.append((id_linha, ordem, id_ponto, min_desde_origem))

        n_itinerario = executar_inserts(
            conn,
            """
            INSERT IGNORE INTO itinerario
                (id_linha, ordem, id_ponto, minutos_desde_origem)
            VALUES (%s, %s, %s, %s)
            """,
            itinerario_rows,
        )

        print("Carga concluída no banco:", args.database)
        print(f"  modal:          {n_modais}")
        print(f"  operadora:      {n_op}")
        print(f"  tarifa:         {n_tarifas}")
        print(f"  ponto:          {n_pontos}")
        print(f"  linha:          {n_linhas}")
        print(f"  horario_linha:  {n_horarios}")
        print(f"  itinerario:     {n_itinerario}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()