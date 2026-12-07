"""
Tienda Aurora · Dashboard POS e Inventario
==========================================
Tecnologías: Streamlit (interfaz), Pandas (datos) y Plotly Express (gráficos).
Los datos viven en `st.session_state`, por lo que no hace falta base de datos.

Ejecutar:   pip install -r requirements.txt
            streamlit run app.py

Estructura del archivo:
  1. Configuración y constantes
  2. Datos iniciales (semilla realista)
  3. Funciones de negocio (CRUD de ventas y productos)
  4. Barra lateral (navegación + filtros)
  5. Vistas: Resumen General · Punto de Venta · Inventario
"""
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

# ----------------------------------------------------------------------------
# 1. CONFIGURACIÓN DE PÁGINA Y CONSTANTES
# ----------------------------------------------------------------------------
st.set_page_config(page_title="Tienda Aurora · POS", page_icon="🛍️", layout="wide")

STOCK_CRITICO = 5  # productos con MENOS de 5 unidades se marcan como críticos
CATEGORIAS = ["Electrónica", "Ropa", "Hogar", "Accesorios"]
COLORES = {"Electrónica": "#6366f1", "Ropa": "#ec4899", "Hogar": "#10b981", "Accesorios": "#f59e0b"}
CLIENTES = ["Mostrador (público general)", "Valeria Hernández", "Carlos Mendoza", "Sofía Ramírez",
            "Diego Castillo", "Mariana López", "Andrés Navarro", "Fernanda Ortega"]

# Un poco de CSS para tarjetas de métricas más limpias
st.markdown(
    """
    <style>
      [data-testid="stMetric"] {background:#fff;border:1px solid #e2e8f0;border-radius:16px;
                                padding:16px 20px;box-shadow:0 1px 3px rgba(0,0,0,.05);}
      @media (prefers-color-scheme: dark){[data-testid="stMetric"]{background:#1e293b;border-color:#334155;}}
      .block-container {padding-top:1.6rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ----------------------------------------------------------------------------
# 2. DATOS INICIALES (se crean una sola vez por sesión)
# ----------------------------------------------------------------------------
def crear_datos_iniciales():
    """Genera el inventario y 7 días de ventas de prueba."""
    productos = pd.DataFrame(
        [
            (1, "Audífonos Bluetooth Pro", "Electrónica", 1299, 24),
            (2, "Smartwatch Fit 2", "Electrónica", 2499, 3),      # crítico
            (3, "Cargador Rápido 65W", "Electrónica", 549, 41),
            (4, "Bocina Portátil Mini", "Electrónica", 899, 15),
            (5, "Chamarra de Mezclilla", "Ropa", 1190, 12),
            (6, "Playera Algodón Básica", "Ropa", 299, 4),        # crítico
            (7, "Sudadera con Capucha", "Ropa", 749, 28),
            (8, "Lámpara LED de Escritorio", "Hogar", 429, 19),
            (9, "Set de Sábanas Queen", "Hogar", 899, 9),
            (10, "Cafetera Prensa Francesa", "Hogar", 379, 2),    # crítico
            (11, "Mochila Urbana", "Accesorios", 849, 17),
            (12, "Cartera de Piel", "Accesorios", 459, 33),
            (13, "Lentes de Sol Polarizados", "Accesorios", 590, 21),
        ],
        columns=["id", "producto", "categoria", "precio", "stock"],
    )

    # Ventas históricas: entre 5 y 9 por día durante los 6 días previos + las de hoy
    rng = np.random.default_rng(42)  # semilla fija = mismos datos en cada exposición
    filas, vid = [], 1
    for dias_atras in range(6, -1, -1):
        dia = date.today() - timedelta(days=dias_atras)
        n = rng.integers(5, 10) if dias_atras else 8
        for i in range(n):
            p = productos.sample(1, random_state=int(rng.integers(0, 10_000))).iloc[0]
            cant = int(rng.integers(1, 4))
            hora = datetime.combine(dia, datetime.min.time()) + timedelta(hours=9 + i, minutes=int(rng.integers(0, 59)))
            filas.append((vid, hora, p.producto, p.categoria, cant, float(p.precio * cant),
                          str(rng.choice(CLIENTES)), "Pendiente" if rng.random() < .12 else "Completado"))
            vid += 1
    ventas = pd.DataFrame(filas, columns=["id", "fecha", "producto", "categoria", "cantidad", "total", "cliente", "estado"])
    return productos, ventas


def inicializar_estado():
    """Carga los datos en st.session_state solo si aún no existen."""
    if "productos" not in st.session_state:
        st.session_state.productos, st.session_state.ventas = crear_datos_iniciales()


inicializar_estado()


# ----------------------------------------------------------------------------
# 3. FUNCIONES DE NEGOCIO (CRUD)
# ----------------------------------------------------------------------------
def siguiente_id(df):
    return int(df["id"].max()) + 1 if len(df) else 1


def registrar_venta(producto_id, cantidad, cliente, estado):
    """CREATE venta: descuenta stock y agrega la fila a `ventas`."""
    prods = st.session_state.productos
    i = prods.index[prods.id == producto_id][0]
    p = prods.loc[i]
    if cantidad > p.stock:
        return False, f"Stock insuficiente: solo hay {int(p.stock)} unidades de «{p.producto}»."
    prods.loc[i, "stock"] -= cantidad                       # ← descuento automático de stock
    nueva = pd.DataFrame([{
        "id": siguiente_id(st.session_state.ventas), "fecha": datetime.now(), "producto": p.producto,
        "categoria": p.categoria, "cantidad": cantidad, "total": float(p.precio * cantidad),
        "cliente": cliente, "estado": estado,
    }])
    st.session_state.ventas = pd.concat([st.session_state.ventas, nueva], ignore_index=True)
    return True, f"Venta registrada: {cantidad} × {p.producto} — ${p.precio * cantidad:,.0f}"


def anular_venta(venta_id):
    """DELETE venta: devuelve las unidades al inventario y elimina la fila."""
    v = st.session_state.ventas
    fila = v[v.id == venta_id].iloc[0]
    prods = st.session_state.productos
    prods.loc[prods.producto == fila.producto, "stock"] += int(fila.cantidad)
    st.session_state.ventas = v[v.id != venta_id].reset_index(drop=True)


def cambiar_estado_venta(venta_id, estado):
    """UPDATE venta: cambia entre Pendiente y Completado."""
    st.session_state.ventas.loc[st.session_state.ventas.id == venta_id, "estado"] = estado


def hoy(df):
    """Filtra solo las ventas del día actual."""
    return df[df.fecha.dt.date == date.today()]


# ----------------------------------------------------------------------------
# 4. BARRA LATERAL: navegación y filtros rápidos
# ----------------------------------------------------------------------------
with st.sidebar:
    st.title("🛍️ Tienda Aurora")
    st.caption("Sistema de gestión · POS e Inventario")
    vista = st.radio("Navegación", ["📊 Resumen General", "🛒 Punto de Venta / Registrar", "📦 Inventario"],
                     label_visibility="collapsed")
    st.divider()
    cats_sel = st.multiselect("Filtrar por categoría", CATEGORIAS, default=CATEGORIAS)
    st.divider()
    if st.button("↺ Restablecer datos de demo", width="stretch"):
        for k in ("productos", "ventas"):
            st.session_state.pop(k, None)
        st.rerun()
    st.caption(f"📅 {date.today():%d/%m/%Y}")

# Notificación pendiente de una venta recién registrada (sobrevive al st.rerun)
if "aviso" in st.session_state:
    aviso = st.session_state.pop("aviso")
    st.toast(aviso, icon="✅")
    st.success(aviso)

# Aplicamos el filtro de categoría una sola vez: todas las vistas usan estas copias
productos = st.session_state.productos[st.session_state.productos.categoria.isin(cats_sel)]
ventas = st.session_state.ventas[st.session_state.ventas.categoria.isin(cats_sel)]
ventas_hoy = hoy(ventas)


# ----------------------------------------------------------------------------
# Componentes reutilizables
# ----------------------------------------------------------------------------
def kpis():
    """Fila de 4 tarjetas con st.metric."""
    ingresos = ventas_hoy.total.sum()
    pedidos = len(ventas_hoy)
    ticket = ingresos / pedidos if pedidos else 0
    criticos = productos[productos.stock < STOCK_CRITICO]
    ayer = ventas[ventas.fecha.dt.date == date.today() - timedelta(days=1)].total.sum()
    delta = f"{(ingresos - ayer) / ayer * 100:+.1f}% vs ayer" if ayer else None

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💰 Ingresos del día", f"${ingresos:,.0f}", delta)
    c2.metric("🧾 Pedidos realizados", pedidos)
    c3.metric("🎟️ Ticket promedio", f"${ticket:,.0f}")
    c4.metric("🚨 Alertas de stock bajo", len(criticos), "requieren reabasto" if len(criticos) else "todo en orden",
              delta_color="inverse" if len(criticos) else "off")
    if len(criticos):
        st.warning("**Stock crítico (menos de 5 unidades):** " +
                   ", ".join(f"{r.producto} ({r.stock})" for r in criticos.itertuples()))


def graficos():
    """Evolución de 7 días (barras/líneas) + dona por categoría."""
    izq, der = st.columns([3, 2])

    # --- Ingresos por día (últimos 7 días, rellenando días sin ventas con 0) ---
    dias = pd.date_range(date.today() - timedelta(days=6), date.today()).date
    por_dia = (ventas.assign(dia=ventas.fecha.dt.date).groupby("dia").total.sum()
               .reindex(dias, fill_value=0).rename_axis("Día").reset_index(name="Ingresos"))
    por_dia["Día"] = pd.to_datetime(por_dia["Día"]).dt.strftime("%a %d/%m")
    with izq:
        st.subheader("Ingresos de los últimos 7 días")
        tipo = st.radio("Tipo", ["Barras", "Líneas"], horizontal=True, label_visibility="collapsed")
        if tipo == "Barras":
            fig = px.bar(por_dia, x="Día", y="Ingresos", text_auto=",.0f", color_discrete_sequence=["#6366f1"])
        else:
            fig = px.line(por_dia, x="Día", y="Ingresos", markers=True, color_discrete_sequence=["#6366f1"])
            fig.update_traces(line_width=3, fill="tozeroy")
        fig.update_layout(height=360, margin=dict(l=0, r=0, t=10, b=0), yaxis_tickprefix="$", yaxis_title=None, xaxis_title=None)
        st.plotly_chart(fig, width="stretch")

    # --- Dona de ingresos por categoría ---
    por_cat = ventas.groupby("categoria", as_index=False).total.sum()
    with der:
        st.subheader("Ingresos por categoría")
        if por_cat.empty:
            st.info("Sin ventas para las categorías seleccionadas.")
        else:
            fig2 = px.pie(por_cat, names="categoria", values="total", hole=0.4,
                          color="categoria", color_discrete_map=COLORES)
            fig2.update_traces(textinfo="percent+label", hovertemplate="%{label}: $%{value:,.0f}<extra></extra>")
            fig2.update_layout(height=395, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h", y=-0.05))
            st.plotly_chart(fig2, width="stretch")


def tabla_ventas(df, limite=None, key="tv"):
    """Tabla de ventas con buscador por producto/cliente y filtro de estado."""
    c1, c2 = st.columns([3, 1])
    q = c1.text_input("🔎 Buscar producto o cliente", key=f"{key}_q", placeholder="Ej. audífonos, Sofía…")
    est = c2.selectbox("Estado", ["Todos", "Completado", "Pendiente"], key=f"{key}_e")
    d = df.sort_values("fecha", ascending=False)
    if q:
        d = d[d.producto.str.contains(q, case=False) | d.cliente.str.contains(q, case=False)]
    if est != "Todos":
        d = d[d.estado == est]
    if limite:
        d = d.head(limite)
    vista_df = d.assign(pedido=d.id.map(lambda x: f"#V-{x}"), hora=d.fecha.dt.strftime("%d/%m %H:%M"))
    vista_df = vista_df[["pedido", "hora", "producto", "categoria", "cantidad", "total", "cliente", "estado"]]
    st.dataframe(
        vista_df.style.map(lambda v: "color:#b45309;font-weight:600" if v == "Pendiente" else "", subset=["estado"]),
        width="stretch", hide_index=True,
        column_config={"total": st.column_config.NumberColumn("Total", format="$%d")},
    )
    return d


def resaltar_critico(fila):
    """Pinta de rojo claro las filas con stock crítico (< 5 unidades)."""
    return ["background-color:#fee2e2;color:#991b1b;font-weight:600" if fila.stock < STOCK_CRITICO else "" for _ in fila]


# ----------------------------------------------------------------------------
# 5A. VISTA: RESUMEN GENERAL
# ----------------------------------------------------------------------------
if vista.startswith("📊"):
    st.title("📊 Resumen General")
    kpis()
    st.divider()
    graficos()
    st.divider()
    st.subheader("Ventas recientes")
    tabla_ventas(ventas, limite=8, key="res")


# ----------------------------------------------------------------------------
# 5B. VISTA: PUNTO DE VENTA  (Create / Update / Delete de ventas)
# ----------------------------------------------------------------------------
elif vista.startswith("🛒"):
    st.title("🛒 Punto de Venta")
    kpis()
    st.divider()

    col_form, col_info = st.columns([2, 3])
    disponibles = st.session_state.productos[st.session_state.productos.stock > 0]

    # --- Formulario de nueva venta (st.form) ---
    with col_form:
        st.subheader("Registrar nueva venta")
        with st.form("form_venta", clear_on_submit=False):
            prod = st.selectbox(
                "Producto", disponibles.id.tolist(),
                format_func=lambda i: (lambda r: f"{r.producto} — ${r.precio:,.0f} ({r.stock} disp.)")(disponibles[disponibles.id == i].iloc[0]),
            )
            cant = st.number_input("Cantidad vendida", min_value=1, value=1, step=1)
            cliente = st.selectbox("Cliente", CLIENTES)
            estado = st.radio("Pago", ["Completado", "Pendiente"], horizontal=True)
            enviar = st.form_submit_button("➕ Registrar Venta", type="primary", width="stretch")

        if enviar:
            ok, msg = registrar_venta(prod, int(cant), cliente, estado)
            if ok:
                st.session_state.aviso = msg   # se mostrará tras recargar, ya con KPIs y gráficos nuevos
                st.rerun()
            else:
                st.error(msg)

    # --- Gestión de ventas del día: cambiar estado / anular ---
    with col_info:
        st.subheader("Ventas de hoy")
        hoy_df = hoy(st.session_state.ventas).sort_values("fecha", ascending=False)
        st.dataframe(
            hoy_df.assign(pedido=hoy_df.id.map(lambda x: f"#V-{x}"), hora=hoy_df.fecha.dt.strftime("%H:%M"))
            [["pedido", "hora", "producto", "cantidad", "total", "cliente", "estado"]],
            width="stretch", hide_index=True, height=300,
            column_config={"total": st.column_config.NumberColumn("Total", format="$%d")},
        )
        if len(hoy_df):
            with st.expander("✏️ Editar o anular una venta"):
                sel = st.selectbox("Pedido", hoy_df.id.tolist(), format_func=lambda i: f"#V-{i} · {hoy_df[hoy_df.id == i].iloc[0].producto}")
                a, b = st.columns(2)
                if a.button("Marcar como Completado", width="stretch"):
                    cambiar_estado_venta(sel, "Completado"); st.toast("Estado actualizado", icon="✏️"); st.rerun()
                if b.button("🗑️ Anular venta (devuelve stock)", width="stretch"):
                    anular_venta(sel); st.toast("Venta anulada y stock restituido", icon="↩️"); st.rerun()


# ----------------------------------------------------------------------------
# 5C. VISTA: INVENTARIO  (Create / Read / Update / Delete de productos)
# ----------------------------------------------------------------------------
else:
    st.title("📦 Inventario")
    n_crit = int((productos.stock < STOCK_CRITICO).sum())
    c1, c2, c3 = st.columns(3)
    c1.metric("Productos", len(productos))
    c2.metric("Unidades en stock", int(productos.stock.sum()))
    c3.metric("Stock crítico", n_crit, "< 5 unidades" if n_crit else None, delta_color="inverse")

    # --- READ: tabla con buscador y resaltado de stock crítico ---
    q = st.text_input("🔎 Buscar producto por nombre", placeholder="Ej. smartwatch")
    d = productos[productos.producto.str.contains(q, case=False)] if q else productos
    st.dataframe(
        d.drop(columns="id").style.apply(resaltar_critico, axis=1),
        width="stretch", hide_index=True,
        column_config={"precio": st.column_config.NumberColumn("Precio", format="$%d"),
                       "stock": st.column_config.ProgressColumn("Stock", min_value=0, max_value=50, format="%d")},
    )
    st.caption("🔴 Las filas en rojo tienen menos de 5 unidades.")

    # --- CREATE / UPDATE / DELETE en pestañas ---
    t1, t2, t3 = st.tabs(["➕ Nuevo producto", "✏️ Editar / Reabastecer", "🗑️ Eliminar"])

    with t1:
        with st.form("nuevo_prod", clear_on_submit=True):
            a, b = st.columns(2)
            nombre = a.text_input("Nombre del producto")
            cat = b.selectbox("Categoría", CATEGORIAS)
            c, e = st.columns(2)
            precio = c.number_input("Precio ($)", min_value=1, value=299)
            stock = e.number_input("Stock inicial", min_value=0, value=10)
            if st.form_submit_button("Agregar producto", type="primary"):
                if not nombre.strip():
                    st.error("Escribe un nombre.")
                else:
                    nuevo = pd.DataFrame([{"id": siguiente_id(st.session_state.productos), "producto": nombre.strip(),
                                           "categoria": cat, "precio": precio, "stock": stock}])
                    st.session_state.productos = pd.concat([st.session_state.productos, nuevo], ignore_index=True)
                    st.toast(f"Producto «{nombre}» agregado", icon="✅"); st.rerun()

    todos = st.session_state.productos
    with t2:
        if todos.empty:
            st.info("No hay productos.")
        else:
            pid = st.selectbox("Producto a editar", todos.id.tolist(), key="edit_sel",
                               format_func=lambda i: todos[todos.id == i].iloc[0].producto)
            p = todos[todos.id == pid].iloc[0]
            with st.form(f"editar_{pid}"):
                a, b = st.columns(2)
                n_nombre = a.text_input("Nombre", p.producto)
                n_cat = b.selectbox("Categoría", CATEGORIAS, index=CATEGORIAS.index(p.categoria))
                c, e = st.columns(2)
                n_precio = c.number_input("Precio ($)", min_value=1, value=int(p.precio))
                n_stock = e.number_input("Stock", min_value=0, value=int(p.stock))
                if st.form_submit_button("Guardar cambios", type="primary"):
                    i = todos.index[todos.id == pid][0]
                    st.session_state.productos.loc[i, ["producto", "categoria", "precio", "stock"]] = [n_nombre, n_cat, n_precio, n_stock]
                    st.toast("Producto actualizado", icon="✏️"); st.rerun()
            r1, r2 = st.columns([1, 3])
            extra = r1.number_input("Unidades a sumar", min_value=1, value=10, key="reabasto")
            if r2.button("📥 Reabastecer", key="btn_reab"):
                st.session_state.productos.loc[todos.id == pid, "stock"] += extra
                st.toast(f"+{extra} unidades de {p.producto}", icon="📥"); st.rerun()

    with t3:
        if todos.empty:
            st.info("No hay productos.")
        else:
            pid = st.selectbox("Producto a eliminar", todos.id.tolist(), key="del_sel",
                               format_func=lambda i: todos[todos.id == i].iloc[0].producto)
            seguro = st.checkbox("Confirmo que quiero eliminar este producto del inventario")
            if st.button("Eliminar producto", disabled=not seguro):
                st.session_state.productos = todos[todos.id != pid].reset_index(drop=True)
                st.toast("Producto eliminado", icon="🗑️"); st.rerun()
