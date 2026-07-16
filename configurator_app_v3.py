"""Solarix panel configurator v3 — built from 20260715 Design & glass input.

Run:  streamlit run configurator_app_v3.py   (solarix_configurator_v3.db alongside)
"""
import sqlite3
import streamlit as st

DB = "solarix_configurator_v3.db"
INTERNAL_MODE = st.sidebar.toggle("Internal view (Operations)", value=False)


@st.cache_resource
def get_con():
    return sqlite3.connect(DB, check_same_thread=False)


def q(sql, params=()):
    return get_con().execute(sql, params).fetchall()


st.title("Solarix panel configurator")

# ---- 1. Design ----
cats = [r[0] for r in q(
    """SELECT name FROM colour_category
       WHERE category_id IN (SELECT DISTINCT category_id FROM design)
       ORDER BY category_id""")]
category = st.selectbox("Colour category", cats)
designs = q("""SELECT DISTINCT design_code, colour FROM valid_combination
               WHERE colour_category=? ORDER BY design_code""", (category,))
dmap = dict(designs)
design = st.selectbox("Design", list(dmap),
                      format_func=lambda c: f"{c} — {dmap[c] or 'custom'}")

info = q("""SELECT colour, colour_details, design_details, design_options,
                   transparency, colouring_face, notification_tag, collection
            FROM valid_combination WHERE design_code=? LIMIT 1""", (design,))[0]
colour, col_det, des_det, des_opt, transp, face, tag, coll = info
bits = [b for b in [coll, colour, col_det, des_det, des_opt] if b]
st.caption(" · ".join(bits) +
           (f" · transparency {transp:.0%}" if transp is not None else ""))
if tag:
    st.info(f"🏷️ {tag}")

# ---- 2. Appearance ----
apps = [r[0] for r in q("""SELECT DISTINCT appearance FROM valid_combination
                           WHERE design_code=? ORDER BY 1""", (design,))]
appearance = st.selectbox("Appearance", apps)

# ---- 3. Glass type 1 (limited by appearance) + fixed transparent counterpart
glasses = [r[0] for r in q(
    """SELECT DISTINCT glass_type_1 FROM valid_combination
       WHERE design_code=? AND appearance=? ORDER BY 1""", (design, appearance))]
glass1 = st.selectbox("Glass type 1", glasses)
g2 = q("""SELECT DISTINCT glass_type_2 FROM valid_combination
          WHERE design_code=? AND glass_type_1=?""", (design, glass1))[0][0]

c1, c2, c3 = st.columns(3)
c1.metric("Glass 1", glass1)
c2.metric("Glass 2 (transparent)", g2)
c3.metric("Colouring face", face or "—")

thicknesses = [r[0] for r in q(
    """SELECT DISTINCT thickness_mm FROM valid_combination
       WHERE design_code=? AND glass_type_1=? ORDER BY 1""", (design, glass1))]
thickness = st.selectbox("Glass thickness (mm — both panes)", thicknesses)

# ---- 4. Cell type ----
cell = st.selectbox("Cell type",
                    [r[0] for r in q("SELECT name FROM cell_type WHERE is_active=1")])

# ---- Resolution + dimensions ----
code, bucket, mn_l, mn_w, mx_l, mx_w, stock, price, tech = q(
    """SELECT combination_code, bucket_no, min_length_mm, min_width_mm,
              max_length_mm, max_width_mm, stock_dependent, price_eur_m2,
              print_technology
       FROM valid_combination
       WHERE design_code=? AND glass_type_1=? AND thickness_mm=?""",
    (design, glass1, thickness))[0]

st.divider()
m1, m2, m3, m4 = st.columns(4)
m1.metric("Combination", code)
m2.metric("Price bucket", bucket)
m3.metric("Price", f"€ {price:.2f}/m²" if price is not None else "not set")
m4.metric("Technology", tech or "—")

st.subheader("Panel dimensions")
if mx_l is None:
    st.warning("No size envelope defined for this glass type / production route "
               "yet — dimensions cannot be validated automatically.")
else:
    st.caption(f"Allowed: {mn_l} × {mn_w} mm up to {mx_l} × {mx_w} mm")
    col_l, col_w = st.columns(2)
    length = col_l.number_input("Length (mm)", min_value=1, value=min(1200, mx_l))
    width = col_w.number_input("Width (mm)", min_value=1, value=min(600, mx_w))
    errors = []
    if length > mx_l or width > mx_w:
        errors.append(f"exceeds maximum {mx_l} × {mx_w} mm")
    if mn_l and (length < mn_l or width < mn_w):
        errors.append(f"below minimum {mn_l} × {mn_w} mm")
    if length > 2250 and width > 2250:
        errors.append("length and width cannot both exceed 2250 mm (40HQ container)")
    if errors:
        st.error("Invalid panel size: " + "; ".join(errors))
    else:
        st.success(f"Panel {length} × {width} mm is producible.")
        if stock:
            st.info("Stock-dependent size: longer delivery possible; "
                    "larger sizes upon request.")

# ---- Internal (Operations) — never client-visible ----
if INTERNAL_MODE:
    st.divider()
    st.subheader("Internal — Operations")
    batch = q("SELECT production_detail_batch FROM design WHERE design_code=?",
              (design,))[0][0]
    prod_name, supplier = q(
        """SELECT g.production_name, cc.supplier
           FROM glass_type g, design d
           JOIN colour_category cc ON cc.category_id = d.category_id
           WHERE d.design_code=? AND g.sales_name=?""", (design, glass1))[0]
    st.write({"Design_production_detail_batch": batch or "—",
              "Glass_types_production": prod_name or "—",
              "Supplier": supplier or "—"})
