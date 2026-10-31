"""Opt-in START controlled pilot. Run streamlit run pilot_app.py.

The existing app.py remains SYNTHETIC ONLY. Do not use pilot outcomes as purchases.
"""
from __future__ import annotations
import os
from pathlib import Path
from uuid import uuid4
import streamlit as st
from pilot.core import TASKS, aggregate_rows
from pilot.ledger import connect, record_outcome, rows_for_analysis
from pilot.runner import run_trial, ProviderError

ROOT = Path(__file__).resolve().parent
LIVE = os.environ.get('START_PILOT_LIVE','0') == '1'
KEY_CONFIGURED = bool(os.environ.get('OPENAI_API_KEY'))
SECRET = os.environ.get('START_PILOT_ASSIGNMENT_SECRET','offline-demo-only-do-not-use-for-study')
MODEL = os.environ.get('START_PILOT_MODEL','gpt-6-luna')
DB = os.environ.get('START_PILOT_DB', str(ROOT/'private'/'start_pilot.sqlite'))
PAYER = os.environ.get('START_PILOT_PAYER_CLASS','unknown')

st.set_page_config(page_title='START | Controlled Telemetry Pilot',page_icon='🔬',layout='centered')
st.title('START · AI Telemetry Pilot')
st.caption('Opt-in customer-help pilot · Actual API counts only when LIVE mode is enabled')
if LIVE:
    st.info('LIVE configuration: AI assignment triggers one billable provider API call. Baseline triggers no API calls.')
    if not KEY_CONFIGURED: st.error('Live mode enabled, but OPENAI_API_KEY is not configured. Live trial execution is disabled.')
    if SECRET == 'offline-demo-only-do-not-use-for-study':
        st.error('Set a stable START_PILOT_ASSIGNMENT_SECRET before collecting live study records.')
else:
    st.warning('OFFLINE FIXTURE MODE: AI counts are invented fixture values. No API calls or real expenses occur.')
st.markdown('**Study purpose:** compare scripted answers to an AI-generated answer for fictional store policies. '
            'The outcome is self-reported task resolution—not a completed purchase, retention, enterprise ROI, or verified invoice.')

if 'participant' not in st.session_state: st.session_state.participant=str(uuid4())
if 'trial_id' not in st.session_state: st.session_state.trial_id=None
if 'answer' not in st.session_state: st.session_state.answer=None
if 'arm' not in st.session_state: st.session_state.arm=None
if 'finished' not in st.session_state: st.session_state.finished=False

with st.expander('What is collected and what is not'):
    st.markdown('''**Collected locally:** random pseudonymous participant identifier, randomized arm,
    selected fictional task/stage, provider response ID, provider-reported token counters when available,
    model ID, time, configured payer category, estimated tariff and optional resolution feedback.

    **Never stored:** API key, name, email, chat transcript, prompt text, generated answer,
    cookies, IP address or payment details. Provider-side data handling follows the API provider's terms.
    The payer category is configured, **not proof of a paid invoice**. Local database access must be controlled by the operator.
    ''')

with st.form('consent_form'):
    consent = st.checkbox('I consent to a pseudonymous, fictional-store pilot using only the above metadata.')
    selected = st.selectbox('Choose the fictional task',list(TASKS),format_func=lambda x: x.replace('_',' ').title())
    accepted = st.form_submit_button('Accept and select task', disabled=bool(st.session_state.trial_id))
    if accepted:
        if not consent: st.error('Consent is required.')
        elif st.session_state.trial_id: st.warning('This browser session has already started a trial; refresh via a new participant session only if authorized.')
        else:
            st.session_state.consent=True
            st.session_state.selected=selected
if st.session_state.get('consent'):
    task_id=st.session_state.selected
    task=TASKS[task_id]
    st.subheader(f'Your task: {task_id.replace("_", " ").title()}')
    st.write(task['question'])
    st.caption(f"Stakeholder: {task['stakeholder']} · Funnel stage: {task['stage']}")
    if st.session_state.trial_id is None:
        if st.button('Get assistance (one randomized trial)',disabled=LIVE and (not KEY_CONFIGURED or SECRET == 'offline-demo-only-do-not-use-for-study')):
            try:
                conn=connect(DB)
                try:
                    trial_id, arm, answer = run_trial(conn, st.session_state.participant, SECRET, task_id,
                        live_enabled=LIVE, model=MODEL, payer_class=PAYER,
                        rates_file=ROOT/'pilot'/'rates.json')
                finally:conn.close()
                st.session_state.trial_id=trial_id
                st.session_state.answer=answer
                st.session_state.arm=arm
            except Exception as exc:
                st.error(f'Unable to complete request ({type(exc).__name__}). The model call may have incurred a charge; review provider usage records.')
    if st.session_state.trial_id:
        st.markdown('#### Response')
        st.write(st.session_state.answer)
        st.caption('The response above is displayed but not saved in the pilot ledger.')
        if not st.session_state.finished:
            with st.form('resolution'):
                resolution=st.radio('Did this answer fully resolve the fictional task?', ['yes','no'],horizontal=True)
                saved=st.form_submit_button('Submit outcome')
            if saved:
                conn=connect(DB)
                try:record_outcome(conn, st.session_state.trial_id, int(resolution=='yes'))
                except ValueError as e:st.error(str(e))
                else:st.session_state.finished=True
                finally:conn.close()
        else:
            st.success('Outcome saved. This completes this participant trial.')

st.divider()
st.caption('Research pilot · No public access to individual or aggregate trial records from this page. Export only from an operator-controlled terminal.')
