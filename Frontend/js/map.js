"use strict";

(() => {
  const CENTRO_GRANDE_RECIFE = [-8.0631, -34.8711];

  const ESTILOS_MODAL = {
    metro: { color: "#c62828", weight: 5, opacity: 0.92 },
    brt: { color: "#1565c0", weight: 4, opacity: 0.88 },
    onibus: { color: "#12654e", weight: 3, opacity: 0.78 }
  };

  // Dados iniciais de exemplo para teste visual no Grande Recife (substituir/complementar pela API)
  const REDE_EXEMPLO = {
    rotas: [
      {
        id: "metro-sul",
        codigo: "SUL",
        nome: "Linha Sul (Recife ↔ Cajueiro Seco)",
        modal: "metro",
        coords: [
          [-8.0685, -34.8812],
          [-8.0815, -34.8965],
          [-8.1182, -34.9041],
          [-8.1658, -34.9189]
        ]
      },
      {
        id: "brt-leste-oeste",
        codigo: "BRT",
        nome: "Corredor Leste-Oeste (Boa Vista ↔ Camaragibe)",
        modal: "brt",
        coords: [
          [-8.0618, -34.8785],
          [-8.0542, -34.9154],
          [-8.0468, -34.9521],
          [-8.0235, -34.9805]
        ]
      },
      {
        id: "onibus-cruz-cabuga",
        codigo: "2480",
        nome: "TI Camaragibe / Derby (via Cruz Cabugá)",
        modal: "onibus",
        coords: [
          [-8.0235, -34.9805],
          [-8.0390, -34.9350],
          [-8.0515, -34.8955],
          [-8.0568, -34.8792]
        ]
      }
    ],
    integracoes: [
      {
        nome: "TI Joana Bezerra",
        lat: -8.0744,
        lng: -34.8926,
        modais: ["Metrô", "Ônibus"]
      },
      {
        nome: "Estação Recife",
        lat: -8.0686,
        lng: -34.8811,
        modais: ["Metrô", "Ônibus"]
      },
      {
        nome: "TI Camaragibe",
        lat: -8.0235,
        lng: -34.9805,
        modais: ["Metrô", "BRT", "Ônibus"]
      },
      {
        nome: "TIP (Terminal Integrado de Passageiros)",
        lat: -8.0628,
        lng: -34.9675,
        modais: ["Metrô", "Ônibus"]
      }
    ]
  };

  let mapa = null;
  let camadas = null;

  function escapar(texto) {
    if (window.RottaUI && typeof window.RottaUI.escapeHtml === "function") {
      return window.RottaUI.escapeHtml(texto);
    }
    return String(texto ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function garantirMapa(container) {
    if (!container || typeof window.L === "undefined") return null;

    if (!container.style.minHeight) {
      container.style.minHeight = "300px";
    }

    if (!mapa) {
      mapa = window.L.map(container).setView(CENTRO_GRANDE_RECIFE, 12);

    window.L.tileLayer("https://{s}.tile.openstreetmap.fr/osmfr/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap France &copy; OpenStreetMap contributors",
        maxZoom: 20
}).addTo(mapa);

      camadas = {
        metro: window.L.layerGroup().addTo(mapa),
        brt: window.L.layerGroup().addTo(mapa),
        onibus: window.L.layerGroup().addTo(mapa),
        integracao: window.L.layerGroup().addTo(mapa)
      };
    } else if (mapa.getContainer() !== container) {
      const elementoMapa = mapa.getContainer();
      container.innerHTML = "";
      container.appendChild(elementoMapa);
    }

    window.setTimeout(() => {
      if (mapa) mapa.invalidateSize();
    }, 60);

    return mapa;
  }

  function limparCamadas() {
    if (!camadas) return;
    Object.values(camadas).forEach((grupo) => grupo.clearLayers());
  }

  function renderizarRede({
    rotas = REDE_EXEMPLO.rotas,
    integracoes = REDE_EXEMPLO.integracoes,
    modaisSelecionados = ["onibus", "metro", "brt"],
    mostrarIntegracoes = true
  } = {}) {
    const container = document.querySelector("[data-map-container]");
    if (!garantirMapa(container)) return;

    limparCamadas();

    const ativos = Array.isArray(modaisSelecionados) && modaisSelecionados.length
      ? modaisSelecionados.map((m) => String(m).toLowerCase())
      : ["onibus", "metro", "brt"];

    rotas.forEach((rota) => {
      const modal = String(rota.modal || "").toLowerCase();
      if (!camadas[modal] || !ativos.includes(modal)) return;
      if (!Array.isArray(rota.coords) || rota.coords.length < 2) return;

      const estilo = ESTILOS_MODAL[modal] || { color: "#4b5563", weight: 3, opacity: 0.8 };
      const linha = window.L.polyline(rota.coords, estilo);

      linha.bindPopup(
        `<strong>${rota.codigo ? `${escapar(rota.codigo)} — ` : ""}${escapar(rota.nome)}</strong><br>` +
        `Modal: ${escapar(modal.toUpperCase())}`
      );
      linha.addTo(camadas[modal]);
    });

    if (mostrarIntegracoes) {
      integracoes.forEach((ponto) => {
        if (typeof ponto.lat !== "number" || typeof ponto.lng !== "number") return;

        const marcador = window.L.circleMarker([ponto.lat, ponto.lng], {
          radius: 7,
          fillColor: "#e7b24a",
          color: "#18332a",
          weight: 2,
          opacity: 1,
          fillOpacity: 0.95
        });

        const conexoes = Array.isArray(ponto.modais) ? ponto.modais.map(escapar).join(" • ") : "";
        marcador.bindPopup(
          `<strong>Integração: ${escapar(ponto.nome)}</strong>` +
          (conexoes ? `<br>Modais: ${conexoes}` : "")
        );
        marcador.addTo(camadas.integracao);
      });
    }
  }

  window.RottaMap = Object.freeze({
    garantirMapa,
    renderizarRede
  });
})();