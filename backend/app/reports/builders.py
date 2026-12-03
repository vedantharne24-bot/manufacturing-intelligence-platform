"""PDF, Excel and CSV exports built only from stored records and model cards."""
import csv
import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

INK, AMBER, GREY, PALE = colors.HexColor("#17191C"), colors.HexColor("#B9770E"), colors.HexColor("#6B7178"), colors.HexColor("#F1EFEA")
H1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=18, leading=22, textColor=INK)
H2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=INK, spaceBefore=10, spaceAfter=4)
B = ParagraphStyle("b", fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=INK)
S = ParagraphStyle("s", parent=B, fontSize=7.5, leading=10, textColor=GREY)
n2 = lambda v, d=2: "-" if v is None else f"{v:,.{d}f}"


def safe_cell(v):
    """Neutralise spreadsheet formula injection."""
    return "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" else v


def _pdf(title, subtitle, story, cfg):
    buf = io.BytesIO()

    def frame(c, d):
        c.saveState()
        c.setFillColor(AMBER); c.rect(0, A4[1] - 5 * mm, A4[0], 5 * mm, 0, 1)
        c.setFont("Helvetica", 7); c.setFillColor(GREY)
        c.drawString(18 * mm, 10 * mm, f"{cfg['project_name']}  |  {cfg.get('organisation') or ''}".rstrip(" |"))
        c.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC  |  Page {d.page}")
        c.restoreState()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm, title=title).build(
        [Paragraph(escape(title), H1), Paragraph(escape(subtitle), S), Spacer(1, 6)] + story, onFirstPage=frame, onLaterPages=frame)
    return buf.getvalue()


def _t(rows, widths=None, head=True):
    t = Table([[Paragraph(escape(str(c)), B) for c in r] for r in rows], colWidths=widths, repeatRows=1 if head else 0)
    st = [("LINEBELOW", (0, 0), (-1, -1), .3, colors.HexColor("#D9D5CC")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), PALE))
    t.setStyle(TableStyle(st))
    return t


def _bars(rows, width=174 * mm):
    mx = max([abs(r[1]) for r in rows] + [1e-9]); h = 13 * len(rows) + 4
    d = Drawing(width, h)
    for i, (lab, v) in enumerate(rows):
        y = h - 13 * (i + 1)
        d.add(String(0, y + 3, lab, fontSize=7.5, fillColor=INK)); w = abs(v) / mx * (width - 190)
        d.add(Rect(110, y + 1, max(w, .5), 8, fillColor=AMBER, strokeColor=None)); d.add(String(114 + w, y + 3, n2(v), fontSize=7, fillColor=GREY))
    return d


def estimate_pdf(est, cfg):
    r = est.result; cur, t, e, c = r["currency"], r["time"], r["energy"], r["cost"]
    st = [Paragraph("Summary", H2), _t([["Measure", "Value", "Source"], ["Manufacturing process", r["process_name"], "input"], ["Material / machine", f"{r['material']['name']} / {r['machine']['name']}", "input"], ["Batch quantity", r["job"]["batch_qty"], "input"],
          ["Time per component", f"{n2(t['per_component_s'], 1)} s", r["sources"]["time"]], ["Batch completion", f"{n2(t['batch_completion_s'] / 3600)} h", r["sources"]["time"]], ["Machine occupancy / labour", f"{n2(t['machine_occupancy_s'] / 3600)} h / {n2(t['labour_s'] / 3600)} h", r["sources"]["time"]],
          ["Cost per component", f"{cur} {n2(c['per_component'])}", r["sources"]["cost"]], ["Job cost", f"{cur} {n2(c['total'])}", r["sources"]["cost"]], ["Selling price per component", f"{cur} {n2(c['selling_price'])} at {c['profit_pct']:g} % margin", "configured margin"],
          ["Electricity", f"{n2(e['batch_kwh'])} kWh, {cur} {n2(e['cost'])}, {n2(e['carbon_kg'])} kg CO2e", r["sources"]["energy"]], ["Feasible", "Yes" if r["feasible"] else "NO - see checks", "constraint check"]], [48 * mm, 80 * mm, 46 * mm]),
          Paragraph("Cost breakdown", H2), _bars([(x["label"], x["amount"]) for x in c["breakdown"] if abs(x["amount"]) > 1e-9]),
          Paragraph("Time", H2), _t([["Step (per component)", "Seconds", "Basis"]] + [[s["name"], n2(s["seconds"]), s["formula"]] for s in r["steps"]], [55 * mm, 25 * mm, 94 * mm]),
          Spacer(1, 4), _t([["Batch element", "Hours"]] + [[k.replace("_s", "").replace("_", " ").capitalize(), n2(t[k] / 3600, 3)] for k in ("setup_s", "changeover_s", "loading_s", "processing_s", "unloading_s", "tool_change_s", "inspection_s", "machine_occupancy_s", "labour_s")], [90 * mm, 40 * mm]),
          Paragraph("Input parameters", H2), _t([["Parameter", "Value"]] + [[k.replace("_", " "), v if v is not None else "not given"] for k, v in r["inputs"].items()], [90 * mm, 84 * mm]),
          Paragraph("Engineering results", H2), _t([["Quantity", "Value", "Formula"]] + [[m["label"], f"{n2(m['value'], 3)} {m['unit']}", m["formula"]] for m in r["metrics"]], [60 * mm, 45 * mm, 69 * mm]),
          Paragraph("Electricity", H2), Paragraph(escape(e["basis_label"]), B)]
    if r["checks"]:
        st += [Paragraph("Checks", H2), _t([["Level", "Message"]] + [[x["level"], x["message"]] for x in r["checks"]], [25 * mm, 149 * mm])]
    st += [Paragraph("Model information", H2)]
    ml = [x for x in r["ml"] if "error" not in x]
    st += [_t([["Model", "Prediction (90 % interval)", "Test R2", "In training range"]] + [[f"{x['target']} ({x['algorithm']} v{x['version']})", f"{n2(x['prediction'], 3)} {x['unit']} ({n2(x['low'], 3)} to {n2(x['high'], 3)})", n2(x["test_r2"], 3), "yes" if x["in_domain"] else "NO - extrapolation"] for x in ml], [62 * mm, 58 * mm, 20 * mm, 34 * mm])] if ml else [Paragraph("No trained model applies at quoting time for this process; results are engineering calculations.", B)]
    st += [Paragraph("Assumptions and limitations", H2)] + [Paragraph("- " + escape(a), S) for a in r["assumptions"]]
    return _pdf(f"Estimation report: {est.name}", f"Estimate #{est.id}, saved {est.created_at:%Y-%m-%d}", st, cfg)


def comparison_pdf(ests, cfg):
    rows = [["Measure"] + [e.name for e in ests]]
    add = lambda l, f: rows.append([l] + [f(e.result) for e in ests])
    add("Process", lambda r: r["process_name"]); add("Machine", lambda r: r["machine"]["name"]); add("Material", lambda r: r["material"]["name"]); add("Batch", lambda r: r["job"]["batch_qty"])
    add("Time per component (s)", lambda r: n2(r["time"]["per_component_s"], 1)); add("Batch completion (h)", lambda r: n2(r["time"]["batch_completion_s"] / 3600)); add("Cost per component", lambda r: f"{r['currency']} {n2(r['cost']['per_component'])}")
    add("Job cost", lambda r: n2(r["cost"]["total"])); add("kWh per component", lambda r: n2(r["energy"]["per_component_kwh"], 3)); add("kg CO2e per batch", lambda r: n2(r["energy"]["carbon_kg"])); add("Feasible", lambda r: "yes" if r["feasible"] else "NO")
    return _pdf("Process comparison report", f"{len(ests)} saved estimates", [_t(rows), Paragraph("Cost per component", H2), _bars([(e.name[:24], e.result["cost"]["per_component"]) for e in ests]), Paragraph("Time per component (s)", H2), _bars([(e.name[:24], e.result["time"]["per_component_s"]) for e in ests]),
                 Paragraph("Comparisons across processes are only meaningful when each estimate describes the same part.", S)], cfg)


def model_pdf(c, cfg):
    m = c["metrics"]
    f = lambda k: ["-" if m[s][k] is None else f"{m[s][k]:.4g}" for s in ("train", "validation", "test", "baseline_test")]
    pts = c["test_predictions"]; d = Drawing(100 * mm, 70 * mm)
    lo = min(min(p["actual"], p["predicted"]) for p in pts); hi = max(max(p["actual"], p["predicted"]) for p in pts); sp = hi - lo or 1
    X = lambda v: 30 + (v - lo) / sp * 220; Y = lambda v: 20 + (v - lo) / sp * 160
    d.add(Line(X(lo), Y(lo), X(hi), Y(hi), strokeColor=GREY, strokeWidth=.7))
    for p in pts[:400]:
        d.add(Circle(X(p["actual"]), Y(p["predicted"]), 1.6, fillColor=AMBER, strokeColor=None))
    d.add(String(90, 4, f"Actual ({c['unit']})", fontSize=7)); d.add(String(0, 185, f"Predicted ({c['unit']})", fontSize=7))
    st = [Paragraph("Overview", H2), _t([["Item", "Value"], ["Process", c["process"]], ["Algorithm", c["algorithm_label"]], ["Status", c["status"]], ["Version / trained", f"{c['version']} / {c['trained_at'][:19]} UTC"], ["Dataset", f"{c['dataset_name']} ({c['license']})"], ["Source", c["dataset_url"]],
          ["Records (train / validation / test)", f"{c['n_train']} / {c['n_validation']} / {c['n_test']}"], ["Split", c["split_method"]], ["Cross-validation", c["cv_method"]], ["Hyperparameters", ", ".join(f"{k}={v:.4g}" if isinstance(v, float) else f"{k}={v}" for k, v in c["hyperparameters"].items()) or "none"], ["Training duration", f"{c['training_seconds']} s"]], [55 * mm, 119 * mm]),
          Paragraph("Metrics", H2), _t([["Metric", "Train", "Validation", "Test", "Mean baseline (test)"]] + [[lab, *f(k)] for lab, k in (("R2", "r2"), ("MAE", "mae"), ("MSE", "mse"), ("RMSE", "rmse"), ("MAPE %", "mape_pct"))]),
          Paragraph("R2 is the coefficient of determination, not a classification accuracy.", S), Paragraph("Actual versus predicted, test set", H2), d,
          Paragraph("Candidates (selected by cross-validated RMSE)", H2), _t([["Algorithm", "CV RMSE", "Train R2", "Validation R2", "Tuned"]] + [[x["label"], f"{x['cv_rmse']:.4g}", f"{x['train']['r2']:.3f}", f"{x['validation']['r2']:.3f}", "yes" if x["tuned"] else "no"] for x in c["comparison"]]),
          Paragraph(f"Mean |SHAP| ({c['explain']['method']})", H2), _bars([(x["label"][:26], x["mean_abs_shap"]) for x in c["explain"]["importance"]]),
          Paragraph("Limitations", H2)] + [Paragraph("- " + escape(x), S) for x in c["limitations"] + ([c["note"]] if c["note"] else [])]
    return _pdf(f"Model evaluation: {c['target_label']}", f"{c['id']}", st, cfg)


def _sheet(ws, rows, widths):
    for r in rows:
        ws.append([safe_cell(x) for x in r])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="2A2E33"); c.alignment = Alignment(vertical="center")
    for i, w in enumerate(widths):
        ws.column_dimensions["ABCDEFGHIJKLMNOP"[i]].width = w
    ws.freeze_panes = "A2"


def estimate_xlsx(est, cfg):
    r = est.result; wb = Workbook(); ws = wb.active; ws.title = "Summary"; cur, t, e, c = r["currency"], r["time"], r["energy"], r["cost"]
    _sheet(ws, [["Item", "Value", "Unit"], ["Estimate", est.name, ""], ["Process", r["process_name"], ""], ["Material", r["material"]["name"], ""], ["Machine", r["machine"]["name"], ""], ["Batch quantity", r["job"]["batch_qty"], "pcs"], ["Time per component", t["per_component_s"], "s"],
                ["Machine occupancy", t["machine_occupancy_s"] / 3600, "h"], ["Labour", t["labour_s"] / 3600, "h"], ["Batch completion", t["batch_completion_s"] / 3600, "h"], ["Cost per component", c["per_component"], cur], ["Job cost", c["total"], cur], ["Selling price", c["selling_price"], cur], ["Energy", e["batch_kwh"], "kWh"], ["Energy basis", e["basis_label"], ""], ["Carbon", e["carbon_kg"], "kg CO2e"], ["Feasible", "yes" if r["feasible"] else "no", ""]], [28, 60, 12])
    w2 = wb.create_sheet("Cost"); rows = [["Component", f"Amount ({cur})", "Share"]] + [[x["label"], x["amount"], x["share"]] for x in c["breakdown"]]
    k = len(rows); rows.append(["Total", f"=SUM(B2:B{k})", ""])
    for x in rows: w2.append(x)
    for cell in w2[1]: cell.font = Font(bold=True)
    for i in range(2, k + 2): w2[f"B{i}"].number_format = "#,##0.00"; w2[f"C{i}"].number_format = "0.0%"
    w2.column_dimensions["A"].width = 26; w2.column_dimensions["B"].width = 18
    ch = BarChart(); ch.type = "bar"; ch.title = "Cost breakdown"; ch.legend = None; ch.add_data(Reference(w2, min_col=2, min_row=1, max_row=k), titles_from_data=True); ch.set_categories(Reference(w2, min_col=1, min_row=2, max_row=k)); w2.add_chart(ch, "E2")
    _sheet(wb.create_sheet("Time"), [["Step", "Seconds per component", "Formula"]] + [[s["name"], s["seconds"], s["formula"]] for s in r["steps"]], [30, 22, 60])
    _sheet(wb.create_sheet("Inputs"), [["Parameter", "Value"]] + [[k, v] for k, v in r["inputs"].items()], [32, 20])
    _sheet(wb.create_sheet("Engineering"), [["Quantity", "Value", "Unit", "Formula"]] + [[m["label"], m["value"], m["unit"], m["formula"]] for m in r["metrics"]], [34, 16, 12, 50])
    _sheet(wb.create_sheet("Limitations"), [["Assumption or limitation"]] + [[a] for a in r["assumptions"]] + [[x["message"]] for x in r["checks"]], [110])
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def energy_xlsx(ests, orders, cfg):
    wb = Workbook(); ws = wb.active; ws.title = "Estimates"
    _sheet(ws, [["Estimate", "Process", "Machine", "Basis", "kWh batch", "kWh component", "Active kWh", "Idle kWh", "Peak kW", f"Cost ({cfg['currency']})", "kg CO2e"]] + [[x.name, x.result["process_name"], x.result["machine"]["name"], x.result["energy"]["basis"], *[x.result["energy"][k] for k in ("batch_kwh", "per_component_kwh", "active_kwh", "idle_kwh", "peak_power_kw", "cost", "carbon_kg")]] for x in ests], [30, 22, 26, 12] + [14] * 7)
    _sheet(wb.create_sheet("Orders"), [["Order", "Process", "Status", "Estimated kWh", "Recorded kWh"]] + [[o.order_no, o.process, o.status, o.est_kwh, o.act_kwh] for o in orders], [16, 22, 14, 16, 16])
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def orders_csv(orders):
    b = io.StringIO(); w = csv.writer(b)
    cols = ["order_no", "title", "process", "quantity", "status", "due_date", "est_time_s", "est_labour_s", "est_cost", "est_kwh", "act_time_s", "act_cost", "act_kwh", "created_at", "completed_at", "notes"]
    w.writerow(cols)
    for o in orders:
        w.writerow([safe_cell(x) if isinstance(x := getattr(o, c), str) else x for c in cols])
    return b.getvalue().encode("utf-8-sig")
