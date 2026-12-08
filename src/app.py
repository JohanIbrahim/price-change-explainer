"""STEP 7: app.py - the procurement page. Run: streamlit run src/app.py

Choose a product -> see which items went up or down and by how much (code), each supplier's 2026 remark with
file > sheet > row, the AI summary (checked against the data, or a no-AI fallback), the 2027 outlook and the flags.
"""
import re
import time
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

import explain
import pipeline
import settings
from reasons import ai_changes
from money import rm
from ui import sap_layout
from ui.sap_theme import inject_sap_theme

st.set_page_config(page_title="Price change explainer", page_icon=":material/receipt_long:", layout="wide")
inject_sap_theme()  # SAP Fiori-like look: .streamlit/config.toml + assets/style.css

QUALITY = {"ok": "reason", "vague": "vague", "blank": "no reason recorded", "conflicting": "contradicts price move",
           "suspicious": "looks like an instruction - ignored", "no reply yet": "no reply yet"}


def short(folder) -> str:
    """The last two folder names, e.g. Capstone1_student\\exports."""
    path = pipeline.Path(folder)
    return f"{path.parent.name}\\{path.name}"


def side_row(label: str, value: str) -> None:
    """A small grey label above its value, for the sidebar sections."""
    st.markdown(f":gray[{label}]  \n{plain(value)}")


def plain(text) -> str:
    """Supplier text shown as text: Markdown characters are escaped so a remark cannot format or link anything."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~$])", r"\\\1", str(text or ""))


@st.cache_data(show_spinner="Reading the SAP exports and the company files…")
def load(exports: str, company: str, _key: str) -> dict:
    data = pipeline.load(pipeline.Path(exports), pipeline.Path(company))
    data["read_at"] = datetime.now()  # shown in the status bar
    return data


# ---- settings and data
values = settings.load()
environment = "Sample data" if values["USE_SAMPLE_DATA"] == "1" else "Company data"
sap_layout.header("Price change explainer", environment)
if not settings.is_configured(values) and not values["EXPORTS_DIR"]:
    st.warning("Not set up yet. Start the program from its shortcut (first-run window), or set EXPORTS_DIR and "
               "COMPANY_DIR in .env, or USE_SAMPLE_DATA=1.")
    st.stop()
exports_dir, company_dir = settings.data_folders(values)
try:
    data = load(str(exports_dir), str(company_dir), pipeline.fingerprint(exports_dir, company_dir))
except Exception as error:  # a missing or broken file: say which, keep the page up
    st.error(f"The legacy files could not be read: {error}. Check the two folders in Settings.")
    st.stop()

with st.sidebar:
    st.subheader("Product costing")
    labels = {p: f"{p} {name}" for p, name in sorted(data["products"].items())}
    codes = list(labels)
    wanted = st.query_params.get("product")  # a link such as ?product=200002 opens that product
    product = st.selectbox("Product", codes, format_func=labels.get,
                           index=codes.index(wanted) if wanted in codes else 0)
    st.query_params["product"] = product
    st.caption(f"{len(codes)} products in the files")

    with st.container(border=True, key="side-data"):
        st.markdown(f"**:material/folder_open: Data source** :blue-badge[{environment}]")
        # only the last two folder names: a full path would show the Windows user name in screenshots and videos
        side_row("SAP exports", "…\\" + short(exports_dir))
        side_row("Company files", "…\\" + short(company_dir))
        side_row("Files read", f"{data['read_at']:%d.%m.%Y %H:%M}")
        if st.button("Re-read the files", icon=":material/refresh:", width="stretch"):
            st.cache_data.clear()
            st.rerun()

    with st.container(border=True, key="side-ai"):
        st.markdown("**:material/auto_awesome: AI**")
        side_row("Model", values["LLM_MODEL"])
        if values["LLM_API_KEY"]:
            side_row("Key", settings.masked(values["LLM_API_KEY"]))
        else:
            st.markdown(":orange[No key: answers are shown without AI]")

started = time.perf_counter()
view = pipeline.product_view(data, product)
check = data["checks"][product]

# ---- headline numbers (all from code)
st.title(f"{product} {view['name']}")
st.caption("Material cost of one unit: last year's BOM (FY2025) compared with SAP's CS03 cost today. "
           "All numbers are calculated from the files; the AI is only used to summarise the reasons.")
if view["old_total"] is None:
    st.error("No Old Product Bom sheet for this product, so last year's cost is unknown.")
with st.container(horizontal=True, key="kpis"):
    st.metric(f"Material cost FY2025 ({view['old_date']:%d.%m.%Y})", f"RM {rm(view['old_total'])}",
              border=True, height="stretch")
    st.metric(f"Material cost now (CS03, {view['new_date']:%d.%m.%Y})", f"RM {rm(view['new_total'])}",
              f"{view['delta']:+.4f} MYR ({view['percent']:+.2f} %)" if view["delta"] is not None else None,
              delta_color="inverse", border=True, height="stretch")
    up = [r for r in view["rows"] if r["direction"] == "up"]
    down = [r for r in view["rows"] if r["direction"] == "down"]
    st.metric("Items up / down", f"{len(up)} / {len(down)}", border=True, height="stretch")
if check["rebuilt"] == check["sap"] and not check["lines_differ"]:
    st.success(f"Our re-costing reproduces SAP's CS03 cost exactly (RM {check['sap']}). Contributions add up to the "
               f"change: {'yes' if view['adds_up'] else 'NO'}.", icon=":material/verified:")
else:
    st.error(f"Our re-costing ({check['rebuilt']}) does not match CS03 ({check['sap']}) on {check['lines_differ']} "
             "lines: the figures below may not be trusted.")

answer_tab, items_tab, outlook_tab, quality_tab = st.tabs([
    ":material/lightbulb: Answer", ":material/list_alt: Items and suppliers", ":material/event_upcoming: 2027 outlook",
    ":material/rule: Data quality"])
by_id = {e["id"]: e for e in view["evidence"]}
rows = {r["item"]: r for r in view["rows"]}


def contribution_chart(moved: list[dict]) -> alt.Chart:
    """Each item's signed contribution, biggest increase on top. Red = cost up, blue = cost down
    (a red/blue pair stays apart for colour-blind readers; the side of the zero line says the same)."""
    frame = pd.DataFrame([{
        "Item": f"{r['item']} {r['name']}", "Contribution (MYR)": float(r["delta"]),
        "Direction": "Cost up" if r["delta"] > 0 else "Cost down", "Share of change (%)": float(r["share"] or 0),
        "Supplier prices (MYR)": float(r["price_effect"]), "Exchange rate (MYR)": float(r["fx_effect"])}
        for r in moved])
    bars = alt.Chart(frame).mark_bar(size=14, cornerRadiusEnd=4).encode(
        x=alt.X("Contribution (MYR):Q", title="Contribution to the change (MYR)"),
        y=alt.Y("Item:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
        color=alt.Color("Direction:N", title=None, legend=alt.Legend(orient="top"),
                        scale=alt.Scale(domain=["Cost up", "Cost down"], range=["#bb0000", "#0a6ed1"])),
        tooltip=["Item", alt.Tooltip("Contribution (MYR):Q", format="+.4f"),
                 alt.Tooltip("Share of change (%):Q", format=".1f"),
                 alt.Tooltip("Supplier prices (MYR):Q", format="+.4f"),
                 alt.Tooltip("Exchange rate (MYR):Q", format="+.4f")])
    zero = alt.Chart(pd.DataFrame({"x": [0]})).mark_rule(color="#6a6d70").encode(x="x:Q")
    return bars + zero


def show_source(evidence_id: str) -> None:
    e = by_id[evidence_id]
    st.markdown(f"> {plain(e['text'])}  \n:gray[{plain(e['supplier_text'])}, {e['date']:%d.%m.%Y} · "
                f"{plain(e['file'])} › {plain(e['sheet'])} › row {e['row']}]")


# ---- the answer
with answer_tab:
    st.subheader("Why did the cost change?")
    st.caption("Numbers are calculated by the program. The AI only groups this year's supplier remarks into themes; "
               "every quote is checked against the price lists before it is shown.")
    if st.button("Explain with AI", type="primary", icon=":material/auto_awesome:"):
        with st.status("Asking the AI (up to 30 seconds, then the no-AI answer is used)…", expanded=False) as status:
            result = explain.explain(f"{product} {view['name']}", ai_changes(view), set(), values)
            status.update(label="Done" if result["source"] == "ai" else "AI not available: showing remarks as written",
                          state="complete" if result["source"] == "ai" else "error")
        st.session_state[f"answer-{product}"] = result
    result = st.session_state.get(f"answer-{product}")
    if result is None:
        result = explain.fallback(explain.build_evidence(ai_changes(view))[0])
        st.info("Showing the supplier remarks as written. Press **Explain with AI** for a summary by theme.")
    elif result.get("status") == "key_rejected":
        st.error("The AI service rejected your key (revoked or out of credit). Open **Settings (key and folders)** "
                 "in the small program window to enter a new key. The comparison below is complete without AI.")
    elif result["source"] == "fallback":
        st.warning(f"The AI answer is not available ({result.get('status')}). The comparison and the raw reasons "
                   "below are complete without it.")
    if result.get("summary"):
        st.markdown(f"**Summary (AI):** {plain(result['summary'])}")
    if result["themes"]:
        theme_items = [(t["theme"], sorted({by_id[i]["item"] for i in t["evidence_ids"] if i in by_id}))
                       for t in result["themes"]]
        st.markdown("**Reasons given, by theme**  \n" + " ".join(
            f":blue-badge[{plain(theme)} · {len(items)} item{'s' if len(items) != 1 else ''}]"
            for theme, items in theme_items))
        with st.expander("Which items are in each theme"):
            for theme, items in theme_items:
                st.markdown(f"**{plain(theme)}:** {', '.join(items)}")
    explained = {i["item"]: i for i in result["items"]}
    for row in view["rows"]:
        if row["direction"] == "same":
            continue
        going_up = row["direction"] == "up"
        with st.container(border=True, key=f"card-{row['item']}"):
            with st.container(horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown(f"**{row['item']} {plain(row['name'])}**", width="content")
                st.badge("up" if going_up else "down", icon=":material/arrow_upward:" if going_up
                         else ":material/arrow_downward:", color="red" if going_up else "green")
                st.space("stretch")
                st.markdown(f"**{row['delta']:+.4f} MYR**", width="content")
            st.caption(f"{row['share']:.1f} % of the change · supplier prices {row['price_effect']:+.4f} MYR · "
                       f"exchange rate {row['fx_effect']:+.4f} MYR")
            item = explained.get(row["item"])
            if item:
                if result["source"] == "ai":
                    st.markdown(f"{plain(item['explanation'])}")
                for evidence_id in item["evidence_ids"]:
                    show_source(evidence_id)
            else:
                st.markdown(":orange[**No reason recorded** for this change in 2026 - unexplained.]")
            for flag in row["flags"]:
                st.caption(f":orange[⚠ {plain(flag)}]")
    for doubt in result.get("doubts", []):
        e = by_id.get(doubt["evidence_id"])
        if e:
            st.caption(f":orange[AI doubt on {e['item']} ({plain(e['supplier_text'])}): {plain(doubt['note'])}]")
    for problem in result.get("problems", []):
        st.caption(f":gray[Checked and corrected: {plain(problem)}]")

# ---- items and suppliers
with items_tab:
    moved = [r for r in view["rows"] if r["direction"] != "same"]
    if moved:
        st.markdown("**Where the change comes from**")
        st.altair_chart(contribution_chart(moved), height=max(140, 28 * len(moved) + 70))
    table = pd.DataFrame([{
        "Item": r["item"], "Description": r["name"], "Qty": str(r["new_qty"] or r["old_qty"]),
        "Unit cost FY2025": str(r["old_unit"]) if r["old_unit"] is not None else "-",
        "Unit cost now": str(r["new_unit"]) if r["new_unit"] is not None else "-",
        "Contribution (MYR)": float(r["delta"]), "Share of change (%)": float(r["share"] or 0),
        "Supplier prices": float(r["price_effect"]), "Exchange rate": float(r["fx_effect"]),
        "Flags": len(r["flags"]) + sum(m["quality"] != "ok" for m in r["remarks"]), "Note": r["label"],
    } for r in view["rows"]])
    st.dataframe(table, hide_index=True, column_config={
        "Contribution (MYR)": st.column_config.NumberColumn(format="%+.4f"),
        "Share of change (%)": st.column_config.NumberColumn(format="%.1f"),
        "Supplier prices": st.column_config.NumberColumn(format="%+.4f"),
        "Exchange rate": st.column_config.NumberColumn(format="%+.4f")})
    st.caption("Display uses rounded numbers; the sums are exact decimals in the program.")
    for row in view["rows"]:
        with st.expander(f"{row['item']} {row['name']}  {row['delta']:+.4f} MYR"):
            st.dataframe(pd.DataFrame([{
                "Supplier": s["name"], "Status": s["status"],
                "FY2025 price": f"{s['old']['price']} {s['old']['currency']} / {s['old']['per']}" if s["old"] else "-",
                "Price now": f"{s['new']['price']} {s['new']['currency']} / {s['new']['per']}" if s["new"] else "-",
                "Effect of own price (MYR)": f"{s.get('price_effect', 0):+.4f}",
                "Effect of exchange rate (MYR)": f"{s.get('fx_effect', 0):+.4f}"} for s in row["suppliers"]]),
                hide_index=True)
            if row["remarks"]:
                st.dataframe(pd.DataFrame([{
                    "Date": f"{m['date']:%d.%m.%Y}", "Supplier": m["supplier_text"], "Remark": m["text"],
                    "Reading": QUALITY.get(m["quality"], m["quality"]) + (" (uncertain ?)" if m.get("uncertain") else ""),
                    "Price move": str(m["price_move"]) if m["price_move"] is not None else "",
                    "Source": f"{m['file']} › {m['sheet']} › row {m['row']}"} for m in row["remarks"]]),
                    hide_index=True)
            else:
                st.caption("No 2026 rows in the price list for this item.")

# ---- 2027 outlook (forward-looking only)
with outlook_tab:
    st.caption("2027 quotes are what is likely to change next. They do not explain today's cost.")
    if view["outlook"]:
        st.dataframe(pd.DataFrame([{
            "Item": o["item"], "Description": o["item_name"], "Effective": f"{o['date']:%d.%m.%Y}",
            "Supplier": o["supplier_text"] + ("" if o["vendor"] else "  (not in SAP)"),
            "Quoted price": f"{o['price']} {o['currency']}" if o["price"] is not None else "-",
            "Remark": o["text"], "Reading": QUALITY.get(o["quality"], o["quality"]),
            "Source": f"{o['file']} › {o['sheet']} › row {o['row']}"} for o in view["outlook"]]), hide_index=True)
    else:
        st.info("No 2027 quotes for this product's items yet.")

# ---- data quality
with quality_tab:
    issues = [{"Item": "(product)", "Issue": f} for f in view["product_flags"]]
    issues += [{"Item": r["item"], "Issue": f} for r in view["rows"] for f in r["flags"]]
    issues += [{"Item": m["item"], "Issue": f"{QUALITY.get(m['quality'], m['quality'])}: "
                f"{m['supplier_text']} {m['date']:%d.%m.%Y} ({m['file']} › row {m['row']})"
                + (f" - {m['conflict']}" if m.get("conflict") else "")}
               for m in view["evidence"] if m["quality"] != "ok"]
    issues += [{"Item": "(files)", "Issue": p} for p in data["problems"]]
    if issues:
        st.dataframe(pd.DataFrame(issues), hide_index=True)
    else:
        st.success("No data problems found for this product.")

sap_layout.status_bar([
    f"Version {settings.VERSION}",
    f"{environment}: {len(data['products'])} products, files read {data['read_at']:%d.%m.%Y %H:%M}",
    f"AI: {values['LLM_MODEL']}" if values["LLM_API_KEY"] else "AI: no key, answers without AI",
    f"Page built in {(time.perf_counter() - started) * 1000:.0f} ms from the files (no AI)"])
