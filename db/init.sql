-- Schema inicial — Ford FIAP 2026: Inteligência Competitiva Automotiva

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE IF NOT EXISTS veiculos (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  marca            VARCHAR(100) NOT NULL,   -- ex: Ford
  modelo           VARCHAR(100) NOT NULL,   -- ex: Ranger
  versao           VARCHAR(100) NOT NULL,   -- ex: Raptor
  ano              INTEGER,
  preco_brl        NUMERIC,
  url_fonte        TEXT,                    -- URL de onde vieram os dados
  coletado_em      TIMESTAMP DEFAULT NOW(),
  especificacoes   JSONB NOT NULL           -- todos os atributos técnicos padronizados
);

-- Índice para buscas por marca/modelo/versão
CREATE INDEX IF NOT EXISTS idx_veiculos_marca_modelo_versao
  ON veiculos (marca, modelo, versao);

-- Índice GIN para queries dentro do JSONB
CREATE INDEX IF NOT EXISTS idx_veiculos_especificacoes
  ON veiculos USING GIN (especificacoes);
