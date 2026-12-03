"use strict";

(() => {
  // Ajuste a porta/URL conforme o seu uvicorn / FastAPI
  const API_BASE_URL = "http://127.0.0.1:8000";

  async function buscarRede({ modais = [], linha = "", origem = "", destino = "" } = {}) {
    const params = new URLSearchParams();

    if (Array.isArray(modais) && modais.length) {
      params.set("modais", modais.join(","));
    }
    if (linha && linha.trim()) {
      params.set("linha", linha.trim());
    }
    if (origem && origem.trim()) {
      params.set("origem", origem.trim());
    }
    if (destino && destino.trim()) {
      params.set("destino", destino.trim());
    }

    const queryString = params.toString();
    const url = `${API_BASE_URL}/api/rotas${queryString ? `?${queryString}` : ""}`;

    const resposta = await fetch(url);
    if (!resposta.ok) {
      throw new Error(`Erro ao consultar API (${resposta.status})`);
    }

    // Espera algo no formato: { rotas: [...], integracoes: [...] }
    return resposta.json();
  }

  window.RottaAPI = Object.freeze({
    buscarRede
  });
})();