import os
import time
import json
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, "data")

@st.cache_data(show_spinner=False)
def load_regime():
    p = os.path.join(DATA_DIR, "regime_qm.csv")
    df = pd.read_csv(p)
    for c in ["区间开始", "区间结束"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    if "区间收益率" in df.columns:
        df["区间收益率"] = pd.to_numeric(df["区间收益率"], errors="coerce")
    return df

@st.cache_data(show_spinner=False)
def load_dists():
    p = os.path.join(DATA_DIR, "dists_all_with_funda.csv")
    df = pd.read_csv(
        p,
        dtype={
            "stock_code": str,
            "shares": float,
            "total_market_value": float,
            "fund_count": float,
            "report_date": str,
            "market_cap": float,
            "pe_ratio": float,
            "pb_ratio": float,
            "close": float,
        },
    )
    if "report_date" in df.columns:
        df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce")
    return df

@st.cache_data(show_spinner=False)
def load_dists_monthly():
    candidates = [
        os.path.join(BASE_DIR, "dists_m.csv"),
        os.path.join(DATA_DIR, "dists_m.csv"),
    ]
    path = None
    for c in candidates:
        if os.path.exists(c):
            path = c
            break
    if not path:
        return pd.DataFrame()
    try:
        df = pd.read_csv(path)
    except Exception:
        return pd.DataFrame()
    rename_map = {}
    if "股票代码" in df.columns:
        rename_map["股票代码"] = "stock_code"
    if "报告期" in df.columns:
        rename_map["报告期"] = "report_date"
    if "持股数量" in df.columns:
        rename_map["持股数量"] = "shares"
    if "持仓市值" in df.columns:
        rename_map["持仓市值"] = "total_market_value"
    if "收盘价" in df.columns:
        rename_map["收盘价"] = "close"
    if "市值" in df.columns:
        rename_map["市值"] = "market_cap"
    if "市盈率" in df.columns:
        rename_map["市盈率"] = "pe_ratio"
    if rename_map:
        df = df.rename(columns=rename_map)
    for c in ["report_date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df

def echarts_line_crosshair(
    df,
    x_field: str,
    y_field: str,
    category_field: str | None = None,
    title: str | None = None,
    height: int = 420,
    y_min: float | None = None,
    y_max: float | None = None,
    percent: bool = False,
):
    x_vals = df[x_field]
    xs = []
    for x in x_vals:
        try:
            v = pd.to_datetime(x, errors="coerce")
            xs.append(v.strftime("%Y-%m-%d") if not pd.isna(v) else str(x))
        except Exception:
            xs.append(str(x))
    series = []
    if category_field:
        piv = df.pivot_table(index=x_field, columns=category_field, values=y_field, aggfunc="first")
        xs = []
        for x in piv.index:
            try:
                v = pd.to_datetime(x, errors="coerce")
                xs.append(v.strftime("%Y-%m-%d") if not pd.isna(v) else str(x))
            except Exception:
                xs.append(str(x))
        for c in piv.columns:
            vals = [None if pd.isna(v) else float(v) for v in piv[c].tolist()]
            series.append({"name": str(c), "type": "line", "showSymbol": False, "smooth": True, "data": vals})
        legend = {"data": [str(c) for c in piv.columns]}
    else:
        ys = [None if pd.isna(v) else float(v) for v in df[y_field]]
        series.append({"type": "line", "showSymbol": False, "smooth": True, "lineStyle": {"width": 2}, "areaStyle": {}, "data": ys})
        legend = None
    container_id = f"echarts_{int(time.time()*1000)}"
    option = {
        "title": {"text": title or ""},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "cross", "label": {"backgroundColor": "#6b7989"}}},
        "xAxis": {"type": "category", "boundaryGap": False, "data": xs},
        "yAxis": {"type": "value", "scale": True},
        "grid": {"left": "8%", "right": "4%", "top": "10%", "bottom": "12%"},
        "series": series,
    }
    if percent:
        option["yAxis"]["max"] = 100
        option["yAxis"]["name"] = "占比(%)"
    if y_min is not None:
        option["yAxis"]["min"] = y_min
    if y_max is not None:
        option["yAxis"]["max"] = y_max
    if legend:
        option["legend"] = legend
    html = f"""
    <div id="{container_id}" style="width:100%;height:{height}px;"></div>
    <script>
    const loadScript = (src) => new Promise((resolve, reject) => {{
        const s = document.createElement('script');
        s.src = src;
        s.onload = resolve;
        s.onerror = reject;
        document.head.appendChild(s);
    }});
    (async () => {{
        if (!window.echarts) {{
            await loadScript("https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js");
        }}
        const chartDom = document.getElementById("{container_id}");
        const myChart = echarts.init(chartDom);
        const option = {json.dumps(option)};
        if (!option.tooltip) option.tooltip = {{}};
        option.tooltip.formatter = function(params) {{
            const list = Array.isArray(params) ? params : [params];
            const axisValue = (list[0] && (list[0].axisValue || list[0].name)) || '';
            let s = '日期: ' + axisValue;
            for (let i = 0; i < list.length; i++) {{
                const p = list[i];
                let v;
                if (Array.isArray(p.data)) v = Number(p.data[1]);
                else v = Number(p.data);
                if (!isNaN(v)) {{
                    const name = p.seriesName ? p.seriesName : '';
                    s += '<br/>' + (name ? name + ': ' : '') + v.toFixed(2);
                }}
            }}
            return s;
        }};
        if (option.tooltip.axisPointer && option.tooltip.axisPointer.label) {{
            option.tooltip.axisPointer.label.formatter = function(params) {{
                if (params.axisDimension === 'x') return params.value;
                const v = Number(params.value);
                return isNaN(v) ? '-' : v.toFixed(2);
            }};
        }}
        if (!option.yAxis.axisLabel) option.yAxis.axisLabel = {{}};
        option.yAxis.axisLabel.formatter = function(v) {{ return Number(v).toFixed(2); }};
        myChart.setOption(option);
        window.addEventListener('resize', () => myChart.resize());
    }})();
    </script>
    """
    components.html(html, height=height)

def echarts_bar(
    df,
    x_field: str,
    y_field: str,
    category_field: str | None = None,
    title: str | None = None,
    height: int = 420,
    show_labels: bool = True,
    stacked: bool = False,
    x_is_time: bool | None = None,
):
    df = df.copy()
    df[y_field] = pd.to_numeric(df[y_field], errors="coerce")
    x_vals = df[x_field]
    if x_is_time is None:
        name = str(x_field).lower()
        x_is_time = pd.api.types.is_datetime64_any_dtype(x_vals) or (name in ["date", "time", "month", "day"])
    if x_is_time:
        xs = []
        for x in x_vals:
            try:
                xs.append(pd.to_datetime(x, errors="coerce").strftime("%Y-%m-%d"))
            except Exception:
                xs.append(str(x))
    else:
        xs = [str(x) for x in x_vals]
    series = []
    legend = None
    if category_field:
        piv = df.pivot_table(index=x_field, columns=category_field, values=y_field, aggfunc="sum")
        idx_is_time = pd.api.types.is_datetime64_any_dtype(piv.index)
        if idx_is_time:
            xs = []
            for x in piv.index:
                try:
                    xs.append(pd.to_datetime(x, errors="coerce").strftime("%Y-%m-%d"))
                except Exception:
                    xs.append(str(x))
        else:
            xs = [str(x) for x in piv.index]
        legend = {"data": [str(c) for c in piv.columns]}
        for c in piv.columns:
            col_vals = pd.to_numeric(piv[c], errors="coerce").fillna(0.0).tolist()
            vals = [float(v) for v in col_vals]
            s = {"name": str(c), "type": "bar", "data": vals}
            if show_labels:
                s["label"] = {"show": True, "position": "top"}
            if stacked:
                s["stack"] = "stack"
            series.append(s)
    else:
        col_vals = pd.to_numeric(df[y_field], errors="coerce").fillna(0.0).tolist()
        vals = [float(v) for v in col_vals]
        s = {"type": "bar", "data": vals}
        if show_labels:
            s["label"] = {"show": True, "position": "top"}
        series.append(s)
    container_id = f"echarts_{int(time.time()*1000)}"
    axis_label = {"interval": 0}
    try:
        if any((isinstance(s, str) and len(s) == 7 and s.count("-") == 1) for s in xs):
            axis_label["rotate"] = 45
    except Exception:
        pass
    option = {
        "title": {"text": title or ""},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "xAxis": {"type": "category", "data": xs, "axisLabel": axis_label},
        "yAxis": {"type": "value", "scale": True},
        "grid": {"left": "8%", "right": "4%", "top": "10%", "bottom": "12%"},
        "series": series,
    }
    if legend:
        option["legend"] = legend
    html = f"""
    <div id="{container_id}" style="width:100%;height:{height}px;"></div>
    <script>
    const loadScript = (src) => new Promise((resolve, reject) => {{
        const s = document.createElement('script');
        s.src = src;
        s.onload = resolve;
        s.onerror = reject;
        document.head.appendChild(s);
    }});
    (async () => {{
        if (!window.echarts) {{
            await loadScript("https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js");
        }}
        const chartDom = document.getElementById("{container_id}");
        const myChart = echarts.init(chartDom);
        const option = {json.dumps(option)};
        if (!option.tooltip) option.tooltip = {{}};
        option.tooltip.formatter = function(params) {{
            const list = Array.isArray(params) ? params : [params];
            const name = (list[0] && (list[0].axisValueLabel || list[0].name)) || '';
            let s = name;
            for (let i = 0; i < list.length; i++) {{
                const p = list[i];
                const v = Number(p.value);
                if (!isNaN(v)) {{
                    s += '<br/>' + (p.seriesName ? p.seriesName + ': ' : '') + v.toFixed(2);
                }}
            }}
            return s;
        }};
        if (!option.yAxis.axisLabel) option.yAxis.axisLabel = {{}};
        option.yAxis.axisLabel.formatter = function(v) {{ return Number(v).toFixed(2); }};
        if (Array.isArray(option.series)) {{
            option.series.forEach(function(s) {{
                if (s && s.label && s.label.show) {{
                    s.label.formatter = function(p) {{
                        const v = Number(p.value);
                        return isNaN(v) ? '' : v.toFixed(2);
                    }};
                }}
            }});
        }}
        myChart.setOption(option);
        window.addEventListener('resize', () => myChart.resize());
    }})();
    </script>
    """
    components.html(html, height=height)

def echarts_scatter(
    df,
    x_field: str,
    y_field: str,
    size_field: str | None = None,
    category_field: str | None = None,
    title: str | None = None,
    height: int = 420,
):
    df = df.copy()
    xs = []
    ys = []
    sizes = []
    cats = []
    for _, r in df.iterrows():
        xv = r[x_field]
        yv = r[y_field]
        sv = r[size_field] if size_field and size_field in df.columns else None
        cv = r[category_field] if category_field and category_field in df.columns else None
        try:
            xv = float(xv)
        except Exception:
            xv = None
        try:
            yv = float(yv)
        except Exception:
            yv = None
        if xv is None or yv is None:
            continue
        xs.append(xv)
        ys.append(yv)
        sizes.append(float(sv) if sv is not None else 8.0)
        cats.append(str(cv) if cv is not None else None)
    series = []
    if category_field:
        df["__cat__"] = df[category_field].astype(str)
        cat_vals = sorted([c for c in df["__cat__"].dropna().unique().tolist() if c])
        for c in cat_vals:
            pts = []
            for _, r in df[df["__cat__"] == c].iterrows():
                try:
                    xv = float(r[x_field])
                    yv = float(r[y_field])
                except Exception:
                    continue
                sv = r[size_field] if size_field and size_field in df.columns else None
                pts.append({"value": [xv, yv], "symbolSize": max(6.0, float(sv) ** 0.5 if sv else 8.0)})
            series.append({"name": str(c), "type": "scatter", "data": pts})
        legend = {"data": cat_vals}
    else:
        pts = []
        for i in range(len(xs)):
            pts.append({"value": [xs[i], ys[i]], "symbolSize": max(6.0, sizes[i] ** 0.5)})
        series.append({"type": "scatter", "data": pts})
        legend = None
    container_id = f"echarts_{int(time.time()*1000)}"
    option = {
        "title": {"text": title or ""},
        "tooltip": {"trigger": "item"},
        "xAxis": {"type": "value", "scale": True},
        "yAxis": {"type": "value", "scale": True},
        "grid": {"left": "8%", "right": "4%", "top": "10%", "bottom": "12%"},
        "series": series,
    }
    if legend:
        option["legend"] = legend
    html = f"""
    <div id="{container_id}" style="width:100%;height:{height}px;"></div>
    <script>
    const loadScript = (src) => new Promise((resolve, reject) => {{
        const s = document.createElement('script');
        s.src = src;
        s.onload = resolve;
        s.onerror = reject;
        document.head.appendChild(s);
    }});
    (async () => {{
        if (!window.echarts) {{
            await loadScript("https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js");
        }}
        const chartDom = document.getElementById("{container_id}");
        const myChart = echarts.init(chartDom);
        const option = {json.dumps(option)};
        option.tooltip.formatter = function(p) {{
            if (!p || !p.data || !p.data.value) return '';
            const x = Number(p.data.value[0]);
            const y = Number(p.data.value[1]);
            let s = '';
            if (p.seriesName) s += p.seriesName + '<br/>';
            s += 'X: ' + (isNaN(x)?'-':x.toFixed(2)) + '<br/>';
            s += 'Y: ' + (isNaN(y)?'-':y.toFixed(2));
            return s;
        }};
        myChart.setOption(option);
        window.addEventListener('resize', () => myChart.resize());
    }})();
    </script>
    """
    components.html(html, height=height)

def map_status_by_date(dists_df: pd.DataFrame, regime_df: pd.DataFrame, period_type: str):
    if not isinstance(dists_df, pd.DataFrame) or dists_df.empty:
        return dists_df
    r = regime_df.copy()
    r = r[r["周期"] == period_type]
    r = r.dropna(subset=["区间开始", "区间结束"])
    def find_status(dt):
        if pd.isna(dt):
            return None
        for _, rr in r.iterrows():
            if dt >= rr["区间开始"] and dt <= rr["区间结束"]:
                return rr["市场状态"]
        return None
    d = dists_df.copy()
    d["市场状态"] = d["report_date"].apply(find_status)
    return d

def compute_buy_flows(d: pd.DataFrame):
    df = d.copy()
    df = df.sort_values(["stock_code", "report_date"])
    df["shares_prev"] = df.groupby("stock_code")["shares"].shift(1)
    df["delta_shares"] = pd.to_numeric(df["shares"], errors="coerce") - pd.to_numeric(df["shares_prev"], errors="coerce")
    df["delta_shares"] = df["delta_shares"].fillna(0.0)
    df["is_initial"] = df.groupby("stock_code")["report_date"].transform(lambda x: x == x.min())
    def calc_buy(r):
        if r["is_initial"]:
            tv = r.get("total_market_value", None)
            return float(tv) if tv is not None and not pd.isna(tv) else (max(0.0, float(r["shares"])) * float(r["close"]) if not pd.isna(r["shares"]) and not pd.isna(r["close"]) else 0.0)
        return max(0.0, float(r["delta_shares"])) * float(r["close"]) if not pd.isna(r["delta_shares"]) and not pd.isna(r["close"]) else 0.0
    df["buy_value"] = df.apply(calc_buy, axis=1)
    return df

def label_tertiles(s: pd.Series, low_label: str, mid_label: str, high_label: str):
    x = pd.to_numeric(s, errors="coerce")
    x = x[~pd.isna(x)]
    if x.empty:
        return None, None
    q1 = x.quantile(1.0/3.0)
    q2 = x.quantile(2.0/3.0)
    def lab(v):
        if pd.isna(v):
            return None
        vv = float(v)
        if vv <= q1:
            return low_label
        elif vv <= q2:
            return mid_label
        else:
            return high_label
    return q1, q2, lab

def make_labeler_by_edges(edges: list[float], labels: list[str]):
    def lab(v):
        if pd.isna(v):
            return None
        try:
            vv = float(v)
        except Exception:
            return None
        for i in range(len(labels)):
            lo = float(edges[i])
            hi = float(edges[i+1])
            if vv >= lo and vv <= hi:
                return labels[i]
        return labels[-1]
    return lab

def make_quarter(dt: pd.Timestamp) -> str:
    d = pd.to_datetime(dt)
    q = (int(d.month) - 1) // 3 + 1
    return f"{d.year}-Q{q}"

def make_month(dt: pd.Timestamp) -> str:
    d = pd.to_datetime(dt)
    return d.strftime("%Y-%m")

def quarter_proportions(df: pd.DataFrame, value_col: str, cat_col: str, cat_order: list[str]):
    x = df.copy()
    x["季度"] = x["report_date"].apply(make_quarter)
    grp = x.groupby(["季度", cat_col]).agg({value_col: "sum"}).reset_index()
    totals = grp.groupby("季度")[value_col].sum().rename("total")
    grp = grp.merge(totals, on="季度", how="left")
    grp["比例(%)"] = grp.apply(lambda r: (float(r[value_col]) / float(r["total"]) * 100.0) if float(r["total"]) > 0 else 0.0, axis=1)
    grp = grp[["季度", cat_col, "比例(%)"]]
    grp = grp.rename(columns={cat_col: "层级"})
    grp["层级"] = pd.Categorical(grp["层级"], categories=cat_order, ordered=True)
    return grp

def month_proportions(df: pd.DataFrame, value_col: str, cat_col: str, cat_order: list[str], months_all: list[str] | None = None):
    x = df.copy()
    x["月份"] = x["report_date"].apply(make_month)
    grp = x.groupby(["月份", cat_col]).agg({value_col: "sum"}).reset_index()
    totals = grp.groupby("月份")[value_col].sum().rename("total")
    grp = grp.merge(totals, on="月份", how="left")
    grp["比例(%)"] = grp.apply(lambda r: (float(r[value_col]) / float(r["total"]) * 100.0) if float(r["total"]) > 0 else 0.0, axis=1)
    grp = grp[["月份", cat_col, "比例(%)"]]
    grp = grp.rename(columns={cat_col: "层级"})
    grp["层级"] = pd.Categorical(grp["层级"], categories=cat_order, ordered=True)
    if months_all is None:
        months_all = sorted(pd.Series(x["月份"]).dropna().unique().tolist())
    base = pd.DataFrame({"月份": months_all})
    out = []
    for m in months_all:
        sub = grp[grp["月份"] == m]
        for lv in cat_order:
            r = sub[sub["层级"] == lv]
            if r.empty:
                out.append({"月份": m, "层级": lv, "比例(%)": 0.0})
            else:
                out.append({"月份": m, "层级": lv, "比例(%)": float(r["比例(%)"].iloc[0])})
    grp2 = pd.DataFrame(out)
    grp2["层级"] = pd.Categorical(grp2["层级"], categories=cat_order, ordered=True)
    return grp2

def month_end_map(regime_df: pd.DataFrame):
    sub = regime_df[regime_df["周期"] == "月份"].copy()
    sub = sub.dropna(subset=["区间开始", "区间结束"])
    m = {}
    for _, r in sub.iterrows():
        k = pd.to_datetime(r["区间开始"]).strftime("%Y-%m")
        m[k] = pd.to_datetime(r["区间结束"])
    return m

def fill_months_with_prev(d: pd.DataFrame, months_all: list[str], end_map: dict):
    df = d.copy()
    df = df.sort_values(["stock_code", "report_date"])
    out = []
    for m in months_all:
        cur = df[df["report_date"].dt.strftime("%Y-%m") == m]
        if not cur.empty:
            out.append(cur)
            continue
        end_dt = end_map.get(m, pd.Period(m).end_time)
        prev = df[df["report_date"] < end_dt]
        if prev.empty:
            continue
        prev_last = prev.sort_values(["stock_code", "report_date"]).groupby("stock_code").tail(1).copy()
        prev_last["report_date"] = end_dt
        out.append(prev_last)
    if out:
        filled = pd.concat(out, ignore_index=True)
        filled = filled.sort_values(["stock_code", "report_date"])
        return filled
    return df

def month_proportions_mix(df: pd.DataFrame, primary_col: str, fallback_col: str, cat_col: str, cat_order: list[str], months_all: list[str]):
    x = df.copy()
    x["月份"] = x["report_date"].apply(make_month)
    gp_p = x.groupby(["月份", cat_col]).agg({primary_col: "sum"}).reset_index()
    tot_p = gp_p.groupby("月份")[primary_col].sum().rename("total_p")
    gp_p = gp_p.merge(tot_p, on="月份", how="left")
    gp_f = x.groupby(["月份", cat_col]).agg({fallback_col: "sum"}).reset_index()
    tot_f = gp_f.groupby("月份")[fallback_col].sum().rename("total_f")
    gp_f = gp_f.merge(tot_f, on="月份", how="left")
    res = []
    for m in months_all:
        for lv in cat_order:
            sp = gp_p[(gp_p["月份"] == m) & (gp_p[cat_col] == lv)]
            sf = gp_f[(gp_f["月份"] == m) & (gp_f[cat_col] == lv)]
            tp = float(sp["total_p"].iloc[0]) if not sp.empty and not pd.isna(sp["total_p"].iloc[0]) else 0.0
            tf = float(sf["total_f"].iloc[0]) if not sf.empty and not pd.isna(sf["total_f"].iloc[0]) else 0.0
            vp = float(sp[primary_col].iloc[0]) if not sp.empty and not pd.isna(sp[primary_col].iloc[0]) else 0.0
            vf = float(sf[fallback_col].iloc[0]) if not sf.empty and not pd.isna(sf[fallback_col].iloc[0]) else 0.0
            if tp > 0:
                val = (vp / tp) * 100.0
            elif tf > 0:
                val = (vf / tf) * 100.0
            else:
                val = 0.0
            res.append({"月份": m, "层级": lv, "比例(%)": val})
    out = pd.DataFrame(res)
    out["层级"] = pd.Categorical(out["层级"], categories=cat_order, ordered=True)
    return out

def status_label_map(regime_df: pd.DataFrame, period_type: str):
    sub = regime_df[regime_df["周期"] == period_type].copy()
    sub = sub.dropna(subset=["区间开始"])
    m = {}
    for _, r in sub.iterrows():
        if period_type == "季度":
            lbl = make_quarter(r["区间开始"])
        else:
            lbl = pd.to_datetime(r["区间开始"]).strftime("%Y-%m")
        m[str(lbl)] = str(r["市场状态"])
    return m

def compute_tilt_index(prop_df: pd.DataFrame, small_label: str, large_label: str, period_col: str):
    piv = prop_df.pivot_table(index=period_col, columns="层级", values="比例(%)", aggfunc="first").fillna(0.0)
    if small_label not in piv.columns or large_label not in piv.columns:
        piv[small_label] = piv.get(small_label, 0.0)
        piv[large_label] = piv.get(large_label, 0.0)
    vals = (piv[large_label] - piv[small_label]).astype(float)
    df = pd.DataFrame({period_col: piv.index.astype(str), "天平(大-小)(%)": vals.values})
    return df

def format_value(v: float | None):
    try:
        n = float(v)
    except Exception:
        return "-"
    if abs(n) >= 1e8:
        return f"{n/1e8:.2f}亿"
    if abs(n) >= 1e4:
        return f"{n/1e4:.2f}万"
    return f"{n:.2f}"

def yearly_weighted_avg(df: pd.DataFrame, metric_col: str):
    x = df.copy()
    x["year"] = pd.to_datetime(x["report_date"]).dt.year
    levels = ["小市值", "中市值", "大市值"]
    out = []
    for y in sorted(x["year"].dropna().unique().tolist()):
        sub = x[x["year"] == y]
        for lv in levels:
            s = sub[sub["市值层级"] == lv]
            w = pd.to_numeric(s["buy_value"], errors="coerce").fillna(0.0)
            m = pd.to_numeric(s[metric_col], errors="coerce").fillna(0.0)
            denom = float(w.sum())
            avg = float((w * m).sum() / denom) if denom > 0 else 0.0
            out.append({"year": int(y), "层级": lv, "均值": avg})
    df_out = pd.DataFrame(out)
    return df_out

def make_mark_areas(xs: list[str], status_map: dict):
    if not xs:
        return []
    def color_of(s: str):
        if s == "牛市":
            return "rgba(46, 204, 113, 0.15)"
        if s == "熊市":
            return "rgba(231, 76, 60, 0.15)"
        return "rgba(241, 196, 15, 0.15)"
    areas = []
    cur_status = None
    start_idx = 0
    for i, x in enumerate(xs):
        lbl = x
        if len(x) == 7 and x.count("-") == 1:
            lbl = x
        elif "-Q" in x:
            lbl = x
        s = status_map.get(lbl, None)
        if s != cur_status:
            if cur_status is not None:
                areas.append([[{"xAxis": xs[start_idx]}, {"xAxis": xs[i-1]} , {"itemStyle": {"color": color_of(cur_status)}}]])
            cur_status = s
            start_idx = i
    if cur_status is not None:
        areas.append([[{"xAxis": xs[start_idx]}, {"xAxis": xs[-1]} , {"itemStyle": {"color": color_of(cur_status)}}]])
    return areas

def echarts_line_with_areas(df, x_field: str, y_field: str, title: str, status_map: dict, height: int = 420):
    x_vals = df[x_field]
    xs = []
    for x in x_vals:
        s = str(x)
        xs.append(s)
    ys = [None if pd.isna(v) else float(v) for v in df[y_field]]
    areas = make_mark_areas(xs, status_map)
    container_id = f"echarts_{int(time.time()*1000)}"
    option = {
        "title": {"text": title},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "cross", "label": {"backgroundColor": "#6b7989"}}},
        "xAxis": {"type": "category", "boundaryGap": False, "data": xs},
        "yAxis": {"type": "value", "scale": True},
        "grid": {"left": "8%", "right": "4%", "top": "10%", "bottom": "12%"},
        "series": [
            {"name": title, "type": "line", "showSymbol": False, "smooth": True, "data": ys, "markArea": {"data": areas}},
        ],
    }
    html = f"""
    <div id="{container_id}" style="width:100%;height:{height}px;"></div>
    <script>
    const loadScript = (src) => new Promise((resolve, reject) => {{
        const s = document.createElement('script');
        s.src = src;
        s.onload = resolve;
        s.onerror = reject;
        document.head.appendChild(s);
    }});
    (async () => {{
        if (!window.echarts) {{
            await loadScript("https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js");
        }}
        const chartDom = document.getElementById("{container_id}");
        const myChart = echarts.init(chartDom);
        const option = {json.dumps(option)};
        if (!option.tooltip) option.tooltip = {{}};
        option.tooltip.formatter = function(params) {{
            const list = Array.isArray(params) ? params : [params];
            const axisValue = (list[0] && (list[0].axisValue || list[0].name)) || '';
            let s = '日期: ' + axisValue;
            for (let i = 0; i < list.length; i++) {{
                const p = list[i];
                let v = Array.isArray(p.data) ? Number(p.data[1]) : Number(p.data);
                if (!isNaN(v)) {{
                    s += '<br/>' + v.toFixed(2);
                }}
            }}
            return s;
        }};
        if (option.tooltip.axisPointer && option.tooltip.axisPointer.label) {{
            option.tooltip.axisPointer.label.formatter = function(params) {{
                if (params.axisDimension === 'x') return params.value;
                const v = Number(params.value);
                return isNaN(v) ? '-' : v.toFixed(2);
            }};
        }}
        if (!option.yAxis.axisLabel) option.yAxis.axisLabel = {{}};
        option.yAxis.axisLabel.formatter = function(v) {{ return Number(v).toFixed(2); }};
        myChart.setOption(option);
        window.addEventListener('resize', () => myChart.resize());
    }})();
    </script>
    """
    components.html(html, height=height)

def make_bins_quantile(series: pd.Series, n: int = 5):
    s = pd.to_numeric(series, errors="coerce")
    s = s[~pd.isna(s)]
    if s.empty:
        return []
    try:
        q = pd.qcut(s, q=n, duplicates="drop")
        cats = sorted(q.cat.categories)
        labels = [f"Q{i+1}" for i in range(len(cats))]
        edges = []
        for c in cats:
            edges.append((float(c.left), float(c.right)))
        return [{"label": labels[i], "low": edges[i][0], "high": edges[i][1]} for i in range(len(edges))]
    except Exception:
        uniq = sorted(s.unique().tolist())
        edges = []
        for i in range(len(uniq)-1):
            edges.append((uniq[i], uniq[i+1]))
        if not edges:
            return [{"label": "All", "low": float(s.min()), "high": float(s.max())}]
        return [{"label": f"B{i+1}", "low": float(a), "high": float(b)} for i, (a, b) in enumerate(edges)]

def cut_by_edges(series: pd.Series, edges: list, labels: list):
    s = pd.to_numeric(series, errors="coerce")
    bins = pd.cut(s, bins=edges, labels=labels, include_lowest=True, right=True)
    return bins

def section_title():
    st.markdown("# 量化资金倾向与市场状态可视化")
    st.caption("基于近五年数据，呈现量化资金在不同价位、市值、市盈率等基本面上的操作倾向，并结合市场状态进行对比。")

def echarts_returns_threshold(df, title: str, thr_pos: float, thr_neg: float, height: int = 420):
    x_vals = df["date"]
    xs = [pd.to_datetime(x).strftime("%Y-%m-%d") for x in x_vals]
    ys = [None if pd.isna(v) else float(v) for v in df["ret_pct"]]
    tp = [float(thr_pos) for _ in xs]
    tn = [float(thr_neg) for _ in xs]
    container_id = f"echarts_{int(time.time()*1000)}"
    option = {
        "title": {"text": title},
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "cross", "label": {"backgroundColor": "#6b7989"}}},
        "xAxis": {"type": "category", "boundaryGap": False, "data": xs},
        "yAxis": {"type": "value", "scale": True, "name": "涨跌幅(%)"},
        "grid": {"left": "8%", "right": "4%", "top": "10%", "bottom": "12%"},
        "series": [
            {"name": "涨跌幅(%)", "type": "line", "showSymbol": False, "smooth": True, "data": ys},
            {"name": "牛市阈值", "type": "line", "showSymbol": False, "smooth": False, "data": tp, "lineStyle": {"type": "dashed", "width": 1}},
            {"name": "熊市阈值", "type": "line", "showSymbol": False, "smooth": False, "data": tn, "lineStyle": {"type": "dashed", "width": 1}},
        ],
        "legend": {"data": ["涨跌幅(%)", "牛市阈值", "熊市阈值"]},
    }
    html = f"""
    <div id="{container_id}" style="width:100%;height:{height}px;"></div>
    <script>
    const loadScript = (src) => new Promise((resolve, reject) => {{
        const s = document.createElement('script');
        s.src = src;
        s.onload = resolve;
        s.onerror = reject;
        document.head.appendChild(s);
    }});
    (async () => {{
        if (!window.echarts) {{
            await loadScript("https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js");
        }}
        const chartDom = document.getElementById("{container_id}");
        const myChart = echarts.init(chartDom);
        const option = {json.dumps(option)};
        if (!option.tooltip) option.tooltip = {{}};
        option.tooltip.formatter = function(params) {{
            const list = Array.isArray(params) ? params : [params];
            const axisValue = (list[0] && (list[0].axisValue || list[0].name)) || '';
            let s = '日期: ' + axisValue;
            for (let i = 0; i < list.length; i++) {{
                const p = list[i];
                let v = Array.isArray(p.data) ? Number(p.data[1]) : Number(p.data);
                if (!isNaN(v)) {{
                    s += '<br/>' + (p.seriesName ? p.seriesName + ': ' : '') + v.toFixed(2);
                }}
            }}
            return s;
        }};
        if (option.tooltip.axisPointer && option.tooltip.axisPointer.label) {{
            option.tooltip.axisPointer.label.formatter = function(params) {{
                if (params.axisDimension === 'x') return params.value;
                const v = Number(params.value);
                return isNaN(v) ? '-' : v.toFixed(2);
            }};
        }}
        if (!option.yAxis.axisLabel) option.yAxis.axisLabel = {{}};
        option.yAxis.axisLabel.formatter = function(v) {{ return Number(v).toFixed(2); }};
        myChart.setOption(option);
        window.addEventListener('resize', () => myChart.resize());
    }})();
    </script>
    """
    components.html(html, height=height)

def section_regime(regime_df: pd.DataFrame):
    st.header("市场状态总览")
    if not isinstance(regime_df, pd.DataFrame) or regime_df.empty:
        st.info("未找到市场状态数据。")
        return
    rq = regime_df[regime_df["周期"] == "季度"].copy()
    rq["ret_pct"] = pd.to_numeric(rq["区间收益率"], errors="coerce") * 100.0
    rq = rq.dropna(subset=["区间开始"])
    rq = rq[(rq["区间开始"] >= pd.Timestamp("2021-01-01")) & (rq["区间开始"] <= pd.Timestamp("2024-12-31"))]
    df_q = pd.DataFrame()
    if not rq.empty:
        df_q = rq[["区间开始", "ret_pct"]].rename(columns={"区间开始": "date"})
        df_q["date"] = df_q["date"].apply(lambda d: f"{pd.to_datetime(d).year}-Q{((pd.to_datetime(d).month - 1)//3)+1}")
    rm_25 = regime_df[(regime_df["周期"] == "月份") & (regime_df["区间开始"] >= pd.Timestamp("2025-01-01"))].copy()
    rm_25["ret"] = pd.to_numeric(rm_25["区间收益率"], errors="coerce")
    rm_25["year"] = rm_25["区间开始"].dt.year
    rm_25["q"] = ((rm_25["区间开始"].dt.month - 1) // 3) + 1
    q_agg = rm_25.groupby(["year", "q"])["ret"].apply(lambda s: float(pd.Series((1.0 + s).tolist()).prod() - 1.0) * 100.0).reset_index()
    q_agg["date"] = q_agg.apply(lambda r: f"{int(r['year'])}-Q{int(r['q'])}", axis=1)
    q_agg = q_agg.rename(columns={"ret": "ret_pct"})
    if not df_q.empty:
        df_q = pd.concat([df_q, q_agg[["date", "ret_pct"]]], ignore_index=True)
    else:
        df_q = q_agg[["date", "ret_pct"]]
    if not df_q.empty:
        echarts_returns_threshold(df_q, "季度涨跌幅折线图（2021-2025）", 3.0, -3.0)
    rm = regime_df[regime_df["周期"] == "月份"].copy()
    rm["ret_pct"] = pd.to_numeric(rm["区间收益率"], errors="coerce") * 100.0
    rm = rm.dropna(subset=["区间开始"])
    rm = rm[(rm["区间开始"] >= pd.Timestamp("2025-01-01")) & (rm["区间开始"] <= pd.Timestamp("2025-12-31"))]
    if not rm.empty:
        df_m = rm[["区间开始", "ret_pct"]].rename(columns={"区间开始": "date"})
        echarts_returns_threshold(df_m, "月度涨跌幅折线图（2025）", 2.0, -2.0)

def section_tilt(dists_df: pd.DataFrame, regime_df: pd.DataFrame):
    st.header("量化资金基本面倾向与对比")
    if not isinstance(dists_df, pd.DataFrame) or dists_df.empty:
        st.info("未找到量化持仓数据。")
        return
    d = dists_df.copy()
    flows = compute_buy_flows(d)
    flows_pre = flows[(flows["report_date"] >= pd.Timestamp("2021-01-01")) & (flows["report_date"] <= pd.Timestamp("2024-12-31"))].copy()
    flows_2025 = flows[(flows["report_date"] >= pd.Timestamp("2025-01-01")) & (flows["report_date"] <= pd.Timestamp("2025-12-31"))].copy()
    cap_lab_fixed = make_labeler_by_edges([0.0, 50.0, 200.0, float("inf")], ["小市值", "中市值", "大市值"])
    price_lab_fixed = make_labeler_by_edges([0.0, 20.0, 50.0, float("inf")], ["低价位", "中价位", "高价位"])
    pe_lab_fixed = make_labeler_by_edges([0.0, 20.0, 40.0, float("inf")], ["低市盈", "中市盈", "高市盈"])
    flows_pre["市值层级"] = flows_pre["market_cap"].apply(cap_lab_fixed)
    flows_pre["价位层级"] = flows_pre["close"].apply(price_lab_fixed)
    flows_pre["市盈层级"] = flows_pre["pe_ratio"].apply(pe_lab_fixed)
    flows_2025["市值层级"] = flows_2025["market_cap"].apply(cap_lab_fixed)
    flows_2025["价位层级"] = flows_2025["close"].apply(price_lab_fixed)
    flows_2025["市盈层级"] = flows_2025["pe_ratio"].apply(pe_lab_fixed)
    st.subheader("2021-2025年（按季度显示）")
    flows_pre = flows[(flows["report_date"] >= pd.Timestamp("2021-01-01")) & (flows["report_date"] <= pd.Timestamp("2025-12-31"))].copy()
    flows_pre["市值层级"] = flows_pre["market_cap"].apply(cap_lab_fixed)
    flows_pre["价位层级"] = flows_pre["close"].apply(price_lab_fixed)
    flows_pre["市盈层级"] = flows_pre["pe_ratio"].apply(pe_lab_fixed)
    pre_cap_prop = quarter_proportions(flows_pre, "buy_value", "市值层级", ["小市值", "中市值", "大市值"])
    pre_price_prop = quarter_proportions(flows_pre, "buy_value", "价位层级", ["低价位", "中价位", "高价位"])
    pre_pe_prop = quarter_proportions(flows_pre, "buy_value", "市盈层级", ["低市盈", "中市盈", "高市盈"])
    echarts_bar(pre_cap_prop.rename(columns={"季度": "quarter", "层级": "level", "比例(%)": "value"}), "quarter", "value", category_field="level", title="按季度的大中小市值购买比例（%）", show_labels=True)
    echarts_bar(pre_price_prop.rename(columns={"季度": "quarter", "层级": "level", "比例(%)": "value"}), "quarter", "value", category_field="level", title="按季度的大中小价位购买比例（%）", show_labels=True)
    echarts_bar(pre_pe_prop.rename(columns={"季度": "quarter", "层级": "level", "比例(%)": "value"}), "quarter", "value", category_field="level", title="按季度的大中小市盈购买比例（%）", show_labels=True)
    st.caption("市值分层阈值（季度）：小 0-50，中 50-200，大 200+")
    st.caption("价位分层阈值（季度）：低 0-20，中 20-50，高 50+")
    st.caption("市盈分层阈值（季度）：低 0-20，中 20-40，高 40+")
    pre_mapped = map_status_by_date(flows_pre, regime_df, "季度")
    pref_cap_q = compute_status_preferences = None
    try:
        g_cap = pre_mapped.groupby(["市场状态", "市值层级"]).agg({"buy_value": "sum"}).reset_index()
        tot = g_cap.groupby("市场状态")["buy_value"].sum().rename("total")
        g_cap = g_cap.merge(tot, on="市场状态")
        g_cap["比例(%)"] = g_cap.apply(lambda r: (float(r["buy_value"]) / float(r["total"]) * 100.0) if float(r["total"])>0 else 0.0, axis=1)
        g_cap["市值层级"] = pd.Categorical(g_cap["市值层级"], categories=["小市值","中市值","大市值"], ordered=True)
        echarts_bar(g_cap.rename(columns={"市场状态":"status","市值层级":"level"}), "status", "比例(%)", category_field="level", stacked=True, title="牛熊震荡下的大中小市值偏好（季度）", show_labels=True)
    except Exception:
        pass
    try:
        g_price = pre_mapped.groupby(["市场状态", "价位层级"]).agg({"buy_value": "sum"}).reset_index()
        tot = g_price.groupby("市场状态")["buy_value"].sum().rename("total")
        g_price = g_price.merge(tot, on="市场状态")
        g_price["比例(%)"] = g_price.apply(lambda r: (float(r["buy_value"]) / float(r["total"]) * 100.0) if float(r["total"])>0 else 0.0, axis=1)
        g_price["价位层级"] = pd.Categorical(g_price["价位层级"], categories=["低价位","中价位","高价位"], ordered=True)
        echarts_bar(g_price.rename(columns={"市场状态":"status","价位层级":"level"}), "status", "比例(%)", category_field="level", stacked=True, title="牛熊震荡下的大中小价位偏好（季度）", show_labels=True)
    except Exception:
        pass
    try:
        g_pe = pre_mapped.groupby(["市场状态", "市盈层级"]).agg({"buy_value": "sum"}).reset_index()
        tot = g_pe.groupby("市场状态")["buy_value"].sum().rename("total")
        g_pe = g_pe.merge(tot, on="市场状态")
        g_pe["比例(%)"] = g_pe.apply(lambda r: (float(r["buy_value"]) / float(r["total"]) * 100.0) if float(r["total"])>0 else 0.0, axis=1)
        g_pe["市盈层级"] = pd.Categorical(g_pe["市盈层级"], categories=["低市盈","中市盈","高市盈"], ordered=True)
        echarts_bar(g_pe.rename(columns={"市场状态":"status","市盈层级":"level"}), "status", "比例(%)", category_field="level", stacked=True, title="牛熊震荡下的大中小市盈偏好（季度）", show_labels=True)
    except Exception:
        pass
    st.subheader("2025年（按月份显示）")
    d_m = load_dists_monthly()
    if not d_m.empty:
        months_from_regime = sorted(regime_df[(regime_df["周期"]=="月份") & (regime_df["区间开始"].dt.year==2025)]["区间开始"].dt.strftime("%Y-%m").tolist())
        end_map = month_end_map(regime_df)
        d_m_2025 = d_m[(d_m["report_date"] >= pd.Timestamp("2025-01-01")) & (d_m["report_date"] <= pd.Timestamp("2025-12-31"))].copy()
        d_m_filled = fill_months_with_prev(d_m_2025, months_from_regime, end_map)
        flows_2025_m = compute_buy_flows(d_m_filled)
        flows_2025_m["market_cap_proxy"] = pd.to_numeric(flows_2025_m["market_cap"], errors="coerce")
        flows_2025_m["market_cap_proxy"] = flows_2025_m["market_cap_proxy"].fillna(pd.to_numeric(flows_2025_m["total_market_value"], errors="coerce"))
        flows_2025_m["price_proxy"] = pd.to_numeric(flows_2025_m["close"], errors="coerce")
        price_alt = pd.to_numeric(flows_2025_m["total_market_value"], errors="coerce") / pd.to_numeric(flows_2025_m["shares"], errors="coerce").replace(0.0, pd.NA)
        flows_2025_m["price_proxy"] = flows_2025_m["price_proxy"].fillna(price_alt)
        pe_map = d.sort_values("report_date").dropna(subset=["pe_ratio"])
        if not pe_map.empty:
            pe_map = pe_map.groupby("stock_code").tail(1).set_index("stock_code")["pe_ratio"].to_dict()
            flows_2025_m["pe_ratio"] = pd.to_numeric(flows_2025_m["pe_ratio"], errors="coerce")
            flows_2025_m["pe_ratio"] = flows_2025_m.apply(lambda r: r["pe_ratio"] if not pd.isna(r["pe_ratio"]) else pe_map.get(str(r["stock_code"]), pd.NA), axis=1)
        lab_cap_m = make_labeler_by_edges([0.0, 50.0, 200.0, float("inf")], ["小市值", "中市值", "大市值"])
        lab_price_m = make_labeler_by_edges([0.0, 20.0, 50.0, float("inf")], ["低价位", "中价位", "高价位"])
        lab_pe_m = make_labeler_by_edges([0.0, 20.0, 40.0, float("inf")], ["低市盈", "中市盈", "高市盈"])
        flows_2025_m["市值层级"] = flows_2025_m["market_cap_proxy"].apply(lab_cap_m)
        flows_2025_m["价位层级"] = flows_2025_m["price_proxy"].apply(lab_price_m)
        flows_2025_m["市盈层级"] = flows_2025_m["pe_ratio"].apply(lab_pe_m)
        post_cap_prop = month_proportions_mix(flows_2025_m, "buy_value", "total_market_value", "市值层级", ["小市值", "中市值", "大市值"], months_all=months_from_regime)
        post_price_prop = month_proportions_mix(flows_2025_m, "buy_value", "total_market_value", "价位层级", ["低价位", "中价位", "高价位"], months_all=months_from_regime)
        post_pe_prop = month_proportions_mix(flows_2025_m, "buy_value", "total_market_value", "市盈层级", ["低市盈", "中市盈", "高市盈"], months_all=months_from_regime)
        post_mapped = map_status_by_date(flows_2025_m, regime_df, "月份")
    else:
        months_from_regime = sorted(regime_df[(regime_df["周期"]=="月份") & (regime_df["区间开始"].dt.year==2025)]["区间开始"].dt.strftime("%Y-%m").tolist())
        end_map = month_end_map(regime_df)
        flows_2025_filled = fill_months_with_prev(flows_2025, months_from_regime, end_map)
        post_cap_prop = month_proportions_mix(flows_2025_filled, "buy_value", "total_market_value", "市值层级", ["小市值", "中市值", "大市值"], months_all=months_from_regime)
        post_price_prop = month_proportions_mix(flows_2025_filled, "buy_value", "total_market_value", "价位层级", ["低价位", "中价位", "高价位"], months_all=months_from_regime)
        post_pe_prop = month_proportions_mix(flows_2025_filled, "buy_value", "total_market_value", "市盈层级", ["低市盈", "中市盈", "高市盈"], months_all=months_from_regime)
        post_mapped = map_status_by_date(flows_2025_filled, regime_df, "月份")
    echarts_bar(post_cap_prop.rename(columns={"月份": "month", "层级": "level", "比例(%)": "value"}), "month", "value", category_field="level", title="按月份的大中小市值购买比例（%）（2025）", show_labels=True)
    echarts_bar(post_price_prop.rename(columns={"月份": "month", "层级": "level", "比例(%)": "value"}), "month", "value", category_field="level", title="按月份的大中小价位购买比例（%）（2025）", show_labels=True)
    echarts_bar(post_pe_prop.rename(columns={"月份": "month", "层级": "level", "比例(%)": "value"}), "month", "value", category_field="level", title="按月份的大中小市盈购买比例（%）（2025）", show_labels=True)
    st.caption("市值分层阈值（月份，2025）：小 0-50，中 50-200，大 200+")
    st.caption("价位分层阈值（月份，2025）：低 0-20，中 20-50，高 50+")
    st.caption("市盈分层阈值（月份，2025）：低 0-20，中 20-40，高 40+")
    try:
        gm_cap = post_mapped.groupby(["市场状态", "市值层级"]).agg({"buy_value": "sum"}).reset_index()
        tot = gm_cap.groupby("市场状态")["buy_value"].sum().rename("total")
        gm_cap = gm_cap.merge(tot, on="市场状态")
        gm_cap["比例(%)"] = gm_cap.apply(lambda r: (float(r["buy_value"]) / float(r["total"]) * 100.0) if float(r["total"])>0 else 0.0, axis=1)
        gm_cap["市值层级"] = pd.Categorical(gm_cap["市值层级"], categories=["小市值","中市值","大市值"], ordered=True)
        echarts_bar(gm_cap.rename(columns={"市场状态":"status","市值层级":"level"}), "status", "比例(%)", category_field="level", stacked=True, title="牛熊震荡下的大中小市值偏好（月份，2025）", show_labels=True)
    except Exception:
        pass
    try:
        gm_price = post_mapped.groupby(["市场状态", "价位层级"]).agg({"buy_value": "sum"}).reset_index()
        tot = gm_price.groupby("市场状态")["buy_value"].sum().rename("total")
        gm_price = gm_price.merge(tot, on="市场状态")
        gm_price["比例(%)"] = gm_price.apply(lambda r: (float(r["buy_value"]) / float(r["total"]) * 100.0) if float(r["total"])>0 else 0.0, axis=1)
        gm_price["价位层级"] = pd.Categorical(gm_price["价位层级"], categories=["低价位","中价位","高价位"], ordered=True)
        echarts_bar(gm_price.rename(columns={"市场状态":"status","价位层级":"level"}), "status", "比例(%)", category_field="level", stacked=True, title="牛熊震荡下的大中小价位偏好（月份，2025）", show_labels=True)
    except Exception:
        pass
    try:
        gm_pe = post_mapped.groupby(["市场状态", "市盈层级"]).agg({"buy_value": "sum"}).reset_index()
        tot = gm_pe.groupby("市场状态")["buy_value"].sum().rename("total")
        gm_pe = gm_pe.merge(tot, on="市场状态")
        gm_pe["比例(%)"] = gm_pe.apply(lambda r: (float(r["buy_value"]) / float(r["total"]) * 100.0) if float(r["total"])>0 else 0.0, axis=1)
        gm_pe["市盈层级"] = pd.Categorical(gm_pe["市盈层级"], categories=["低市盈","中市盈","高市盈"], ordered=True)
        echarts_bar(gm_pe.rename(columns={"市场状态":"status","市盈层级":"level"}), "status", "比例(%)", category_field="level", stacked=True, title="牛熊震荡下的大中小市盈偏好（月份，2025）", show_labels=True)
    except Exception:
        pass

def main():
    st.set_page_config(page_title="量化资金倾向与市场状态可视化", layout="wide")
    regime_df = load_regime()
    dists_df = load_dists()
    section_title()
    section_regime(regime_df)
    section_tilt(dists_df, regime_df)

if __name__ == "__main__":
    main()
