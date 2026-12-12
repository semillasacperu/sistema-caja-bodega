const state = {
    usuario: null,
    productos: [],
    categorias: [],
    categoriaActiva: "TODAS",
    carrito: [],
    ultimaNota: null,
};

const fmtSoles = (num) =>
    `S/ ${Number(num || 0).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

function showToast(el, msg, ok = true) {
    el.textContent = msg;
    el.className = `toast ${ok ? "ok" : "err"}`;
}

async function api(url, options = {}) {
    const res = await fetch(url, {
        headers: { "Content-Type": "application/json", ...(options.headers || {}) },
        ...options,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Error en la operación");
    return data;
}

async function cargarTurno() {
    const data = await api("/api/turno/estado");
    const elTurno = document.getElementById("stat-turno");
    const elEf = document.getElementById("stat-efectivo");
    const elDig = document.getElementById("stat-digital");
    const elTot = document.getElementById("stat-total");
    const elOps = document.getElementById("stat-ops");

    if (!data.abierto) {
        elTurno.textContent = "CERRADO";
        elEf.textContent = "S/ 0.00";
        elDig.textContent = "S/ 0.00";
        elTot.textContent = "S/ 0.00";
        elOps.textContent = "Sin turno activo";
        return;
    }

    elTurno.textContent = `ABIERTO (#${data.turno.id})`;
    elEf.textContent = data.arqueo.efectivo_esperado_fmt;
    elDig.textContent = data.arqueo.digital_neto_fmt;
    elTot.textContent = data.arqueo.total_neto_fmt;
    elOps.textContent = `${data.arqueo.operaciones} operaciones • Saldo ini: ${data.turno.saldo_inicial_fmt}`;
}

function renderCategorias() {
    const cont = document.getElementById("category-buttons");
    const todas = ["TODAS", ...state.categorias];
    cont.innerHTML = "";
    todas.forEach((cat) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `btn btn-outline btn-sm ${state.categoriaActiva === cat ? "active" : ""}`;
        btn.textContent = cat;
        btn.onclick = async () => {
            state.categoriaActiva = cat;
            renderCategorias();
            await cargarCatalogo();
        };
        cont.appendChild(btn);
    });
}

function renderProductos() {
    const grid = document.getElementById("products-grid");
    grid.innerHTML = "";
    if (!state.productos.length) {
        grid.innerHTML = `<p style="color:#64748b;">No se encontraron productos con ese filtro.</p>`;
        return;
    }

    state.productos.forEach((p) => {
        const card = document.createElement("article");
        card.className = "prod-card";
        const imgSrc = p.image_url || "https://via.placeholder.com/300x160?text=Bodega";
        card.innerHTML = `
      <img class="prod-img" src="${imgSrc}" alt="${p.nombre}" loading="lazy" onerror="this.src='https://via.placeholder.com/300x160?text=Producto'" />
      <div class="prod-body">
        <div class="prod-sku">${p.sku} • ${p.categoria}</div>
        <div class="prod-name">${p.nombre}</div>
        <div class="prod-meta">
          <span class="prod-price">${p.precio_formateado}</span>
          <span class="prod-stock">Stock: ${p.stock_actual}</span>
        </div>
        <button type="button" class="btn btn-primary btn-sm" style="width:100%;" ${p.stock_actual <= 0 ? "disabled" : ""}>
          ${p.stock_actual > 0 ? "Agregar al carrito" : "Sin stock"}
        </button>
      </div>
    `;
        const btn = card.querySelector("button");
        btn.onclick = () => agregarAlCarrito(p);
        grid.appendChild(card);
    });
}

function agregarAlCarrito(prod) {
    const actual = state.carrito.find((i) => i.sku === prod.sku);
    const cantActual = actual ? actual.cantidad : 0;
    if (cantActual + 1 > prod.stock_actual) {
        showToast(document.getElementById("global-msg"), `Stock insuficiente para ${prod.nombre} (máx: ${prod.stock_actual}).`, false);
        return;
    }
    if (actual) {
        actual.cantidad += 1;
    } else {
        state.carrito.push({
            sku: prod.sku,
            nombre: prod.nombre,
            precio: Number(prod.precio_unitario),
            cantidad: 1,
            stock: prod.stock_actual,
        });
    }
    renderCarrito();
}

function renderCarrito() {
    const cont = document.getElementById("cart-items");
    const subEl = document.getElementById("cart-subtotal");
    cont.innerHTML = "";
    let subtotal = 0;

    if (!state.carrito.length) {
        cont.innerHTML = `<p style="color:#64748b; font-size:0.88rem;">Carrito vacío. Selecciona productos del catálogo.</p>`;
        subEl.textContent = "S/ 0.00";
        return;
    }

    state.carrito.forEach((item, idx) => {
        const linea = item.precio * item.cantidad;
        subtotal += linea;
        const row = document.createElement("div");
        row.className = "cart-item";
        row.innerHTML = `
      <div>
        <div style="font-weight:700;">${item.nombre}</div>
        <div style="font-size:0.78rem; color:#64748b;">${item.sku} • ${fmtSoles(item.precio)} x ${item.cantidad}</div>
      </div>
      <div style="display:flex; align-items:center; gap:6px;">
        <strong>${fmtSoles(linea)}</strong>
        <button type="button" class="btn btn-danger btn-sm" aria-label="Quitar">✕</button>
      </div>
    `;
        row.querySelector("button").onclick = () => {
            state.carrito.splice(idx, 1);
            renderCarrito();
        };
        cont.appendChild(row);
    });

    subEl.textContent = fmtSoles(subtotal);
}

async function cargarCatalogo() {
    const buscar = document.getElementById("search-prod").value.trim();
    const params = new URLSearchParams();
    if (state.categoriaActiva && state.categoriaActiva !== "TODAS") {
        params.set("categoria", state.categoriaActiva);
    }
    if (buscar) params.set("buscar", buscar);
    const data = await api(`/api/catalogo?${params.toString()}`);
    state.categorias = data.categorias || [];
    state.productos = data.productos || [];
    renderCategorias();
    renderProductos();
}

// Eventos
document.getElementById("btn-login").onclick = async () => {
    const msgEl = document.getElementById("login-msg");
    try {
        const u = document.getElementById("login-user").value.trim();
        const p = document.getElementById("login-pass").value;
        const data = await api("/api/auth/login", {
            method: "POST",
            body: JSON.stringify({ username: u, password: p }),
        });
        state.usuario = data.usuario;
        document.getElementById("login-section").classList.add("hidden");
        document.getElementById("app-section").classList.remove("hidden");
        document.getElementById("user-bar").classList.remove("hidden");
        document.getElementById("user-info").textContent = `${state.usuario.nombre_completo} [${state.usuario.rol}]`;
        await cargarTurno();
        await cargarCatalogo();
        renderCarrito();
    } catch (err) {
        showToast(msgEl, err.message, false);
    }
};

document.getElementById("btn-logout").onclick = () => {
    state.usuario = null;
    state.carrito = [];
    document.getElementById("app-section").classList.add("hidden");
    document.getElementById("user-bar").classList.add("hidden");
    document.getElementById("login-section").classList.remove("hidden");
};

document.getElementById("btn-abrir-turno").onclick = async () => {
    const gMsg = document.getElementById("global-msg");
    try {
        const saldo = document.getElementById("input-saldo-inicial").value;
        const res = await api("/api/turno/abrir", {
            method: "POST",
            body: JSON.stringify({ username: state.usuario.username,
          medio_pago: document.getElementById("medio-pago").value,
          cliente_nombre: document.getElementById("cliente-nombre").value,
          items: state.carrito.map((i) => ({ sku: i.sku, cantidad: i.cantidad })),
        }),
      });
      resetearFormularioVenta();
      state.ultimaNota = res;
resetearFormularioVenta();
await cargarCatalogo();
await cargarTurno();

document.getElementById("last-nota-box").classList.remove("hidden");
document.getElementById("last-nota-resumen").textContent =
    `Nota ${res.numero_nota} emitida • Neto: ${res.monto_neto_fmt}`;
document.getElementById("last-nota-links").innerHTML = `
      <a href="${res.archivos.pdf}" target="_blank">Descargar PDF</a>
      <a href="${res.archivos.txt}" target="_blank">Ver TXT</a>
    `;
document.getElementById("comp-links").innerHTML = "";
showToast(gMsg, `Venta registrada: ${res.numero_nota} (${res.monto_neto_fmt}).`, true);
    } catch (err) {
    showToast(gMsg, err.message, false);
}
};

function resetearFormularioVenta() {
  state.carrito = [];
  if (typeof renderCarrito === "function") {
    renderCarrito();
  }

  const clienteInput = document.getElementById("cliente-nombre");
  if (clienteInput) clienteInput.value = "CLIENTE VARIOS";

  const medioPagoSelect = document.getElementById("medio-pago");
  if (medioPagoSelect && medioPagoSelect.options.length > 0) {
    medioPagoSelect.selectedIndex = 0;
  }

  [
    "comprobante-doc",
    "doc-cliente",
    "ruc-dni",
    "comprobante-nombre",
    "razon-social",
    "comprobante-direccion",
    "direccion-cliente",
    "comp-doc",
    "comp-razon",
    "comp-dir",
  ].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.value = "";
  });
}
window.resetearFormularioVenta = resetearFormularioVenta;

document.getElementById("btn-registrar-venta").onclick = async () => {
  const gMsg = document.getElementById("global-msg");
  try {
    if (!state.carrito || !state.carrito.length) {
      throw new Error("Agrega al menos un producto al carrito.");
    }
    const medioEl = document.getElementById("medio-pago");
    const clienteEl = document.getElementById("cliente-nombre");
    const res = await api("/api/ventas", {
      method: "POST",
      body: JSON.stringify({
        username: state.usuario && state.usuario.username ? state.usuario.username : "admin",
        medio_pago: medioEl ? medioEl.value : "1",
        cliente_nombre: clienteEl && clienteEl.value.trim() ? clienteEl.value.trim() : "CLIENTE VARIOS",
        items: state.carrito.map((i) => ({ sku: i.sku, cantidad: i.cantidad })),
      }),
    });
    state.ultimaNota = res;
    resetearFormularioVenta();
    if (typeof cargarCatalogo === "function") await cargarCatalogo();
    if (typeof cargarTurno === "function") await cargarTurno();
    const notaBox = document.getElementById("last-nota-box");
    if (notaBox) notaBox.classList.remove("hidden");
    const notaRes = document.getElementById("last-nota-resumen");
    if (notaRes) {
      notaRes.textContent = `Nota ${res.numero_nota} emitida • Neto: ${res.monto_neto_fmt}`;
    }
    if (typeof showToast === "function" && gMsg) {
      showToast(gMsg, `Nota de venta ${res.numero_nota} registrada.`, true);
    }
  } catch (err) {
    if (typeof showToast === "function" && gMsg) {
      showToast(gMsg, err.message, false);
    } else {
      alert(err.message);
    }
  }
};

document.getElementById("btn-emitir-comp").onclick = async () => {
    const gMsg = document.getElementById("global-msg");
    try {
        if (!state.ultimaNota) throw new Error("Primero registra una Nota de Venta.");
        const res = await api("/api/comprobantes/emitir", {
            method: "POST",
            body: JSON.stringify({
                username: state.usuario.username,
                numero_nota: state.ultimaNota.numero_nota,
                tipo_comprobante: document.getElementById("comp-tipo").value,
                documento_cliente: document.getElementById("comp-doc").value,
                nombre_o_razon_social: document.getElementById("comp-razon").value,
                direccion_cliente: document.getElementById("comp-dir").value,
            }),
        });
        document.getElementById("comp-links").innerHTML = `
      <a href="${res.archivos.pdf}" target="_blank">PDF ${res.serie_correlativo}</a>
      <a href="${res.archivos.txt}" target="_blank">TXT</a>
      <a href="${res.archivos.json}" target="_blank">JSON UBL</a>
    `;
        showToast(
            gMsg,
            `Comprobante ${res.serie_correlativo} • Base: ${res.subtotal_fmt} | IGV: ${res.igv_fmt} | Total: ${res.total_fmt}`,
            true
        );
      resetearFormularioVenta();
    } catch (err) {
        showToast(gMsg, err.message, false);
    }
};

document.getElementById("btn-consultar-rep").onclick = async () => {
    const resBox = document.getElementById("rep-resultado");
    const gMsg = document.getElementById("global-msg");
    try {
        const tipo = document.getElementById("rep-tipo").value;
        const valor = document.getElementById("rep-valor").value;
        const data = await api(`/api/reportes?tipo=${encodeURIComponent(tipo)}&valor=${encodeURIComponent(valor)}`);
        resBox.innerHTML = `
      <strong>${data.periodo}</strong> — Operaciones: <strong>${data.operaciones}</strong> |
      Efectivo: <strong>${data.efectivo_neto_fmt}</strong> |
      Digital Neto: <strong>${data.digital_neto_fmt}</strong> |
      Comisiones: <strong>${data.comisiones_fmt}</strong> |
      Total Neto: <strong>${data.total_neto_fmt}</strong>
    `;
    } catch (err) {
        showToast(gMsg, err.message, false);
    }
};

