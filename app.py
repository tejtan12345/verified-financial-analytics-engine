import os, requests, streamlit as st
st.title("Financial Intelligence")
st.caption("Research demo — verify answers against source filings; not investment advice.")
api=os.getenv("FINANCE_API","http://127.0.0.1:8000")
try:
    docs=requests.get(api+"/documents",timeout=60).json()
except requests.RequestException:
    st.warning("API unavailable");st.stop()
doc=st.selectbox("Financial filing",docs)
q=st.text_input("Ask a financial question")
if st.button("Analyze") and q:
    try:
        r=requests.post(api+"/agent",json={"question":q,"document":doc},timeout=180);r.raise_for_status()
        j=r.json();st.write(j["answer"]);st.json(j.get("sources",{"document":j.get("doc"),"page":j.get("page"),"expression":j.get("expression")}))
        with st.expander("Execution trace"):st.json(j)
    except requests.RequestException as e:st.error(str(e))

