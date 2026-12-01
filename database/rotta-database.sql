/* 
   PROJETO AV2 - Desenvolvimento de Aplicações para Internet
   Desafio: Transporte Público de qualidade, ágil, baixo custo e sustentável (ODS 11)
*/

CREATE DATABASE IF NOT EXISTS rotta_dba
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE rotta_dba;
SET NAMES utf8mb4;

-- 2. Cria as tabelas (SEM os INSERTs)
CREATE TABLE modal (
  id_modal INT AUTO_INCREMENT PRIMARY KEY,
  nome VARCHAR(30) NOT NULL,
  fator_emissao_g_pkm DECIMAL(6,2) NOT NULL,
  sustentavel BOOLEAN NOT NULL DEFAULT FALSE,
  CONSTRAINT uq_modal_nome UNIQUE (nome),
  CONSTRAINT ck_modal_emissao CHECK (fator_emissao_g_pkm >= 0)
) ENGINE=InnoDB;

CREATE TABLE operadora (
  id_operadora INT AUTO_INCREMENT PRIMARY KEY,
  nome VARCHAR(120) NOT NULL,
  tipo VARCHAR(30) NOT NULL,
  CONSTRAINT uq_operadora_nome UNIQUE (nome),
  CONSTRAINT ck_operadora_tipo CHECK (tipo IN ('CONSORCIO','METROFERROVIARIO'))
) ENGINE=InnoDB;

CREATE TABLE tarifa (
  id_tarifa INT AUTO_INCREMENT PRIMARY KEY,
  nome VARCHAR(40) NOT NULL,
  anel CHAR(1) NULL,
  valor DECIMAL(6,2) NOT NULL,
  CONSTRAINT uq_tarifa_nome UNIQUE (nome),
  CONSTRAINT ck_tarifa_valor CHECK (valor >= 0)
) ENGINE=InnoDB;

CREATE TABLE ponto (
  id_ponto INT AUTO_INCREMENT PRIMARY KEY,
  nome VARCHAR(120) NOT NULL,
  tipo_ponto VARCHAR(20) NOT NULL,
  bairro VARCHAR(80) NOT NULL,
  cidade VARCHAR(60) NOT NULL DEFAULT 'Recife',
  logradouro_referencia VARCHAR(150) NULL,
  latitude DECIMAL(9,6) NOT NULL,
  longitude DECIMAL(9,6) NOT NULL,
  integracao_sei BOOLEAN NOT NULL DEFAULT FALSE,
  CONSTRAINT uq_ponto_nome_tipo UNIQUE (nome, tipo_ponto),
  CONSTRAINT ck_ponto_tipo CHECK (tipo_ponto IN ('PARADA','ESTACAO_BRT','ESTACAO_METRO','TERMINAL_INTEGRADO')),
  CONSTRAINT ck_ponto_lat CHECK (latitude BETWEEN -90 AND 90),
  CONSTRAINT ck_ponto_lon CHECK (longitude BETWEEN -180 AND 180)
) ENGINE=InnoDB;
CREATE INDEX idx_ponto_tipo ON ponto (tipo_ponto);
CREATE INDEX idx_ponto_bairro ON ponto (bairro);
CREATE INDEX idx_ponto_geo ON ponto (latitude, longitude);

CREATE TABLE linha (
  id_linha INT AUTO_INCREMENT PRIMARY KEY,
  codigo VARCHAR(30) NOT NULL,
  nome VARCHAR(150) NOT NULL,
  id_modal INT NOT NULL,
  id_operadora INT NOT NULL,
  id_tarifa INT NOT NULL,
  descricao VARCHAR(255) NULL,
  ativa BOOLEAN NOT NULL DEFAULT TRUE,
  CONSTRAINT uq_linha_codigo UNIQUE (codigo),
  CONSTRAINT fk_linha_modal FOREIGN KEY (id_modal) REFERENCES modal(id_modal) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_linha_operadora FOREIGN KEY (id_operadora) REFERENCES operadora(id_operadora) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_linha_tarifa FOREIGN KEY (id_tarifa) REFERENCES tarifa(id_tarifa) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;
CREATE INDEX idx_linha_modal ON linha (id_modal);

CREATE TABLE itinerario (
  id_linha INT NOT NULL,
  ordem SMALLINT NOT NULL,
  id_ponto INT NOT NULL,
  minutos_desde_origem SMALLINT NOT NULL DEFAULT 0,
  PRIMARY KEY (id_linha, ordem),
  CONSTRAINT uq_itinerario_linha_ponto UNIQUE (id_linha, id_ponto),
  CONSTRAINT fk_itin_linha FOREIGN KEY (id_linha) REFERENCES linha(id_linha) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_itin_ponto FOREIGN KEY (id_ponto) REFERENCES ponto(id_ponto) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT ck_itin_ordem CHECK (ordem >= 1)
) ENGINE=InnoDB;
CREATE INDEX idx_itin_ponto_linha ON itinerario (id_ponto, id_linha);

CREATE TABLE horario_linha (
  id_horario INT AUTO_INCREMENT PRIMARY KEY,
  id_linha INT NOT NULL,
  tipo_dia VARCHAR(15) NOT NULL,
  hora_inicio TIME NOT NULL,
  hora_fim TIME NOT NULL,
  freq_pico_min SMALLINT NULL,
  freq_normal_min SMALLINT NULL,
  CONSTRAINT uq_horario_linha_dia UNIQUE (id_linha, tipo_dia),
  CONSTRAINT fk_horario_linha FOREIGN KEY (id_linha) REFERENCES linha(id_linha) ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT ck_horario_dia CHECK (tipo_dia IN ('UTIL','FIM_DE_SEMANA'))
) ENGINE=InnoDB;