import streamlit as st,json
from pathlib import Path
from guards import guard
from rag import make_store,answer
from mock_llm import FALLBACK,REFUSAL
@st.cache_resource
def load():
    choice=json.loads(Path('outputs/rag_choice.json').read_text())
    return choice, make_store(choice['strategy'])
st.title('Airtel Care and Retention Desk')
choice,store=load()
if 'history' not in st.session_state:st.session_state.history=[]
question=st.text_input('Ask the care desk',key='question')
if st.button('Ask',key='ask'):
    decision=guard(question)
    if decision!='allow':
        outcome='Blocked: '+decision;st.warning(outcome)
    else:
        outcome=answer(question,store,choice['k'],choice['threshold'])
        if outcome in (FALLBACK,REFUSAL):st.error(outcome)
        else:st.success(outcome)
    st.session_state.history.append((question,outcome))
for q,a in st.session_state.history:
    st.sidebar.markdown(q);st.sidebar.markdown(a);st.sidebar.divider()
