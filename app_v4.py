import os,requests,streamlit as st
st.set_page_config(page_title="Verified Financial Analytics",layout="wide")
st.title("Verified Financial Analytics")
st.caption("Deterministic calculations with statement-cell provenance. Research prototype, not financial advice.")
base=os.getenv("FINANCE_API","http://127.0.0.1:8000")
try:
    data=requests.get(base+"/documents",timeout=10);data.raise_for_status();docs=data.json()
    metrics=requests.get(base+"/metrics",timeout=10).json()["metrics"]
except requests.RequestException as e:
    st.error("Start the API and prepare the statement database.");st.stop()
a,b=st.columns(2);a.metric("Filings",len(docs["documents"]));b.metric("Structured facts",docs["facts"])
doc=st.selectbox("Filing",docs["documents"])
year=st.number_input("Fiscal year",1900,2100,2021)
metric=st.selectbox("Metric",metrics)
if st.button("Calculate",type="primary"):
    try:
        r=requests.post(base+"/metric",json={"document":doc,"year":year,"metric":metric},timeout=30);r.raise_for_status();j=r.json()
        if j["status"]=="calculated":
            st.metric(j["metric"],f"{j['value']:,.4g} {j['unit']}")
            st.caption(f"Latency {j['latency_ms']:.2f} ms | Cache: {j['cache_hit']}")
            st.dataframe(j["evidence"],use_container_width=True)
        else:st.warning(j.get("reason","Insufficient evidence"))
    except requests.RequestException as e:st.error(str(e))
