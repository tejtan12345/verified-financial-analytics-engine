import os,requests,streamlit as st
st.title("Financial Intelligence V3")
st.caption("Research demo; citations are not a guarantee of correctness.")
q=st.text_area("Financial question")
if st.button("Query") and q.strip():
    try:
        with st.spinner("Routing, retrieving and answering..."):
            r=requests.post(os.getenv("FINANCE_API","http://127.0.0.1:8000")+"/query",json={"question":q},timeout=240);r.raise_for_status();out=r.json()
        if out["status"]=="abstain":st.warning("INSUFFICIENT_EVIDENCE")
        else:st.write(out["answer"])
        st.caption("Status: "+out["status"])
        if out.get("source"):st.json(out["source"])
        with st.expander("Evidence and diagnostics"):st.json(out)
    except requests.RequestException as e:st.error(str(e))
