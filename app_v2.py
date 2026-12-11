import os,requests,streamlit as st
st.set_page_config(page_title="Financial Intelligence v2",layout="wide")
st.title("Financial Intelligence v2")
st.caption("Research prototype. Answers may be incomplete; verify source filings. Not investment advice.")
q=st.text_area("Financial question",placeholder="What is Amazon's FY2019 net income attributable to shareholders (in USD millions)?")
if st.button("Query",type="primary") and q.strip():
    try:
        with st.spinner("Routing, retrieving and verifying evidence..."):
            r=requests.post(os.getenv("FINANCE_API","http://127.0.0.1:8000")+"/query",json={"question":q},timeout=300);r.raise_for_status();data=r.json()
        if data["status"]=="abstain":st.warning("INSUFFICIENT_EVIDENCE")
        else:st.write(data["answer"])
        st.caption("Status: "+data["status"])
        if "quantity" in data:st.json(data["quantity"])
        a,b,c=st.columns(3)
        a.metric("Query time (ms)",f"{data['timing_ms']['total_ms']:.0f}")
        b.metric("Retrieval attempts",data["attempts"])
        c.metric("Cached extraction","Yes" if data["cache_hit"] else "No")
        with st.expander("Filing and evidence"):st.json({"document":data.get("document"),"retrieved_pages_zero_indexed":data["retrieved"],"extraction":data.get("extraction"),"decision":data.get("decision")})
        with st.expander("Stage timings"):st.json(data["timing_ms"])
    except requests.RequestException as e:st.error(str(e))
