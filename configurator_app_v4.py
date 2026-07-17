"""Solarix panel configurator v4 — final structure per validated 16 July source.

Run:  streamlit run configurator_app_v4.py   (solarix_configurator_v4.db alongside)

Selection flow: Category > Design > Appearance > Glass (+face) > Thickness > Cell > Size.
Black designs are the glass (option A): appearance/glass steps are shown read-only.
Size validation is orientation-agnostic: a panel may be rotated, so the sorted
dimension pair is compared against the sorted envelope pair.
"""
import sqlite3
import streamlit as st

DB = "solarix_configurator_v4.db"
INTERNAL_MODE = st.sidebar.toggle("Internal view (Operations)", value=False)


@st.cache_resource
def get_con():
    return sqlite3.connect(DB, check_same_thread=False)


def q(sql, params=()):
    return get_con().execute(sql, params).fetchall()


st.title("Solarix panel configurator")

# ---- 1. Design ----
cats = [r[0] for r in q("SELECT name FROM colour_category ORDER BY category_id")]
category = st.selectbox("Colour category", cats)
designs = q("""SELECT DISTINCT design_code, colour FROM valid_combination
               WHERE colour_category=? ORDER BY design_code""", (category,))
dmap = dict(designs)
design = st.selectbox("Design", list(dmap),
                      format_func=lambda c: f"{c} — {dmap[c] or 'custom'}")

info = q("""SELECT colour, colour_details, design_details, design_options,
                   transparency, notification_tag, collection
            FROM valid_combination WHERE design_code=? LIMIT 1""", (design,))[0]
colour, col_det, des_det, des_opt, transp, tag, coll = info
bits = [b for b in [coll, colour, col_det, des_det, des_opt] if b]
st.caption(" · ".join(bits)
           + (f" · transparency {transp:.0%}" if transp is not None else ""))
if tag:
    st.info(f"🏷️ {tag}")

linked = q("SELECT linked_glass_type_id FROM design WHERE design_code=?",
           (design,))[0][0] is not None

# ---- 2+3. Appearance and glass (skipped/read-only when the design IS the glass)
if linked:
    appearance, glass1, face = q(
        """SELECT DISTINCT appearance, glass_type_1, colouring_face
           FROM valid_combination WHERE design_code=?""", (design,))[0]
    st.caption("Appearance and glass follow from this design (it is designed "
               "with its glass type).")
else:
    apps = [r[0] for r in q(
        """SELECT DISTINCT appearance FROM valid_combination
           WHERE design_code=? ORDER BY 1""", (design,))]
    appearance = st.selectbox("Appearance", apps)
    glasses = [r[0] for r in q(
        """SELECT DISTINCT glass_type_1 FROM valid_combination
           WHERE design_code=? AND appearance=? ORDER BY 1""", (design, appearance))]
    glass1 = st.selectbox("Glass type 1", glasses)
    faces = [r[0] for r in q(
        """SELECT DISTINCT colouring_face FROM valid_combination
           WHERE design_code=? AND appearance=? AND glass_type_1=?
           ORDER BY 1""", (design, appearance, glass1))]
    face = faces[0] if len(faces) == 1 else st.selectbox("Colouring face", faces)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Appearance", appearance)
c2.metric("Glass 1", glass1)
c3.metric("Glass 2", "Flat (transparent)")
c4.metric("Colouring face", face)

thicknesses = [r[0] for r in q(
    """SELECT DISTINCT thickness_mm FROM valid_combination
       WHERE design_code=? AND glass_type_1=? AND colouring_face=?
       ORDER BY 1""", (design, glass1, face))]
thickness = st.selectbox("Glass thickness (mm — both panes)", thicknesses)

# ---- 4. Cell type ----
cell = st.selectbox("Cell type",
                    [r[0] for r in q("SELECT name FROM cell_type WHERE is_active=1")])

# ---- Resolution ----
(code, bucket, mn_l, mn_w, mx_l, mx_w, stock, price,
 method) = q("""SELECT combination_code, bucket_no, min_length_mm, min_width_mm,
                       max_length_mm, max_width_mm, stock_dependent, price_eur_m2,
                       colour_method
                FROM valid_combination
                WHERE design_code=? AND glass_type_1=? AND colouring_face=?
                  AND thickness_mm=?""", (design, glass1, face, thickness))[0]

st.divider()
m1, m2, m3, m4 = st.columns(4)
m1.metric("Combination", code)
m2.metric("Price bucket", bucket)
m3.metric("Price", f"€ {price:.2f}/m²" if price is not None else "not set")
m4.metric("Colour method", method)

# ---- 5. Dimensions (orientation-agnostic validation) ----
st.subheader("Panel dimensions")
if mx_l is None:
    st.warning("Minimum/maximum sizes for this glass are not yet known — "
               "dimensions cannot be validated automatically. Check with "
               "Operations before quoting.")
else:
    env_lo, env_hi = sorted((mx_l, mx_w))
    min_lo, min_hi = sorted((mn_l, mn_w))
    st.caption(f"Envelope (rotatable): min {mn_l} × {mn_w} mm, "
               f"max {mx_l} × {mx_w} mm — one side may reach {env_hi} mm "
               f"only if the other stays within {env_lo} mm.")
    col_l, col_w = st.columns(2)
    length = col_l.number_input("Length (mm)", min_value=1, value=min(1200, env_hi))
    width = col_w.number_input("Width (mm)", min_value=1, value=min(600, env_lo))
    p_lo, p_hi = sorted((length, width))

    errors = []
    if p_lo > env_lo or p_hi > env_hi:
        errors.append(f"exceeds maximum envelope {mx_l} × {mx_w} mm "
                      "(in either orientation)")
    if p_lo < min_lo or p_hi < min_hi:
        errors.append(f"below minimum {mn_l} × {mn_w} mm")
    if p_lo > 2250:
        errors.append("length and width cannot both exceed 2250 mm "
                      "(40HQ container)")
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
    prod, batch, pname, manuf = q(
        """SELECT producer, production_detail_batch, production_name, manufacturer
           FROM valid_combination
           WHERE design_code=? AND glass_type_1=? AND colouring_face=? LIMIT 1""",
        (design, glass1, face))[0]
    st.write({"Producer": prod or "—",
              "Design_production_detail_batch": batch or "—",
              "Glass_types_production": pname or "—",
              "Glass_manufacturer": manuf or "—"})
