"""START: read-only browser of SIMULATED funnel, token and policy economics.

This application does not use API keys, infer upstream external-AI usage, or run inference.
Run: streamlit run app.py
"""
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
GOLD = ROOT / 'gold'

st.set_page_config(page_title='START | Token Economics Research', page_icon='📊', layout='wide')

@st.cache_data(show_spinner=False)
def read_table(name: str) -> pd.DataFrame:
    return pd.read_csv(GOLD / name)

stage = read_table('stage_profile.csv')
platform_stage = read_table('platform_stage_profile.csv')
payer = read_table('payer_ledger.csv')
comparison = read_table('policy_comparison.csv')
causal = read_table('causal_policy_itt.csv')
stakeholders = read_table('stakeholder_stage_profile.csv')
sensitivity = read_table('subscription_cost_sensitivity.csv')

st.title('START')
st.caption('Stage-wise Token Analysis and Results Tracking · Synthetic research testbed · v0.6')
st.warning('100% SYNTHETIC DATA. No actual company transactions, customer activity, AI bills, or real causal effects. Every policy effect is planted by the simulator.', icon='⚠️')

TOTAL_REQUESTS = int(stage['requests'].sum())
TOTAL_TOKENS = int(stage['all_tokens'].sum())
TOTAL_JOURNEYS = int(comparison.loc[(comparison.platform_id == 'ALL'), 'eligible_journeys'].sum())
DIRECT_COST = float(payer['enterprise_metered_usd'].sum())
FEES = float(payer['enterprise_subscription_usd_aggregate_only'].sum())

m1, m2, m3, m4 = st.columns(4)
m1.metric('Eligible journeys', f'{TOTAL_JOURNEYS:,}')
m2.metric('Internal AI requests', f'{TOTAL_REQUESTS:,}')
m3.metric('Known internal tokens', f'{TOTAL_TOKENS/1_000_000:,.1f}M')
m4.metric('Enterprise AI costs, fictional USD', f'${DIRECT_COST+FEES:,.2f}')

funnel, actors, costs, policies, validity = st.tabs([
    'Funnel stages', 'Stakeholder journeys', 'Who pays?', 'Policy effects', 'Research boundaries'
])

with funnel:
    st.subheader('Where is AI resource consumption concentrated?')
    selected_platform = st.selectbox('Platform archetype', ['ALL'] + sorted(platform_stage.platform_id.unique().tolist()))
    choices = {
        'Total tokens': ('all_tokens','tokens'),
        'Tokens per request': ('tokens_per_request','tokens / request'),
        'P95 tokens per request': ('p95_tokens','tokens / request at P95'),
        'Requests': ('requests','requests'),
    }
    measure = st.selectbox('Measure', list(choices))
    field, unit = choices[measure]
    displayed = (stage if selected_platform=='ALL' else platform_stage[platform_stage.platform_id==selected_platform]).copy()
    ordering = ['Discovery','Consideration','Booking','Fulfilment','Support','Retention']
    displayed['stage'] = pd.Categorical(displayed['stage'], categories=ordering, ordered=True)
    displayed = displayed.sort_values('stage')
    st.bar_chart(displayed.set_index('stage')[[field]], y_label=unit)
    st.dataframe(displayed[['stage','requests','all_tokens','tokens_per_request','p95_tokens','enterprise_metered_usd','vendor_burden_usd','partner_burden_usd']], hide_index=True, use_container_width=True)
    st.caption('Total token volume reflects both interaction count and request length. Cached input is a subset of total input; reasoning output is a subset of total output. No double-counting.')

with actors:
    st.subheader('Which participant initiates AI usage, and who is modeled to benefit?')
    platform = st.selectbox('Fictional platform', sorted(stakeholders.platform_id.unique().tolist()), key='actor_platform')
    filtered = stakeholders[stakeholders.platform_id==platform].copy()
    actors_present = sorted(filtered.stakeholder_actor.unique())
    selected_actor = st.selectbox('Stakeholder actor', ['ALL'] + actors_present)
    if selected_actor != 'ALL':
        filtered = filtered[filtered.stakeholder_actor==selected_actor]
    st.dataframe(filtered[['stakeholder_actor','economic_beneficiary','stage','requests','all_tokens','tokens_per_request','enterprise_metered_usd']], hide_index=True, use_container_width=True)
    st.caption('Economic beneficiary labels are simulated attribution conventions, not measured gains. Real platforms can use different stakeholder roles.')
    with st.expander('Illustrative five-axis diagnostics funnel template'):
        st.dataframe(pd.DataFrame({
            'Patient':['Discovery','Booking','Collection','Report','Retention'],
            'Doctor':['Onboarding','Activation','Referral','Review','Repeat referral'],
            'Phlebotomist':['Onboarding','Availability','Assignment','Collection','Handoff'],
            'Laboratory':['Order receipt','Acceptance','Processing','Validation','Release'],
            'Corporate client':['Enquiry','Package selection','Confirmation','Fulfilment','Renewal'],
        }), hide_index=True, use_container_width=True)
        st.caption('Generic conceptual diagnostic funnel, not observed operation of any named provider.')

with costs:
    st.subheader('Who actually bears the AI resource cost in the simulation?')
    st.dataframe(payer[['payer_class','requests','all_tokens','provider_estimated_cost_usd','enterprise_metered_usd','vendor_burden_usd','partner_burden_usd','enterprise_subscription_usd_aggregate_only']],hide_index=True,use_container_width=True)
    st.markdown(f'**Enterprise charges:** ${DIRECT_COST:,.2f} metered inference + ${FEES:,.2f} fixed subscription = **${DIRECT_COST+FEES:,.2f}** fictional USD.')
    st.info('Provider-estimated cost is not automatically an enterprise bill. Vendor/partner costs are separate. External assistant upstream tokens and cost ownership remain unknown, not zero.')

with policies:
    st.subheader('Synthetic randomized AI-policy comparison')
    plat = st.selectbox('Platform or all', ['ALL'] + sorted(comparison.loc[comparison.platform_id!='ALL','platform_id'].unique().tolist()), key='policy_platform')
    c = comparison[comparison.platform_id==plat].copy()
    order = ['baseline','efficient_ai','enhanced_ai']
    c['policy'] = pd.Categorical(c['policy'], categories=order, ordered=True)
    c = c.sort_values('policy')
    x1,x2=st.columns(2)
    with x1:
        st.caption('Booking conversion (%)')
        st.bar_chart(c.set_index('policy')[['booking_rate']]*100,y_label='% of eligible journeys')
    with x2:
        st.caption('Net contribution (fictional INR / eligible journey)')
        st.bar_chart(c.set_index('policy')[['avg_net_contribution_inr']],y_label='₹ per eligible journey')
    st.dataframe(c[['policy','eligible_journeys','booking_rate','fulfilment_rate','retention_rate','avg_net_contribution_inr','enterprise_total_ai_cost_usd']],hide_index=True,use_container_width=True)
    st.markdown('#### User-clustered adjusted effects (ALL platforms)')
    primary = causal[causal.metric.isin(['booked','net_contribution_inr'])].copy()
    primary['outcome'] = primary.metric.map({'booked':'Booking, percentage points','net_contribution_inr':'Net contribution, ₹/journey'})
    is_booking=primary.metric.eq('booked')
    for col in ('effect','ci95_low','ci95_high'):
        primary.loc[is_booking,col] *= 100
    st.dataframe(primary[['outcome','treatment','effect','ci95_low','ci95_high','p_value','holm_p_primary_family']], hide_index=True,use_container_width=True)
    st.caption('The treatment is randomized AI *policy assignment*, not token expenditure. Confidence intervals reflect simulated sampling and clustering, not the real-world validity of the assumed data-generating process.')
    st.markdown('#### Sensitivity to fictional subscription-fee allocation')
    ff=sensitivity.pivot(index='subscription_multiplier',columns='policy',values='incremental_net_vs_baseline_inr')
    st.line_chart(ff[['efficient_ai','enhanced_ai']], x_label='Fraction of simulated fixed subscription fees',y_label='Incremental ₹ per eligible journey')
    st.caption('This holds simulated usage and behaviour fixed, changing accounting assumptions only. It is not a new causal experiment.')

with validity:
    st.subheader('Interpretation: what START can and cannot establish')
    st.markdown('''**Supported within the simulation:**
- Breakdown of assigned AI requests and token intensity by stage and role.
- Internal payer-ledger reconciliation without double-counting subscriptions.
- User-clustered estimates for **assigned policy** under planted synthetic treatment effects.

**Not supported:**
- Actual AI spending by any named company.
- Real customer purchase causation, return on investment or model effectiveness.
- Per-additional-token causal returns.
- Upstream tokens and payer contracts behind external ChatGPT-like referrals.
- Clinical safety or market-interference effects.

Use real consented telemetry, verified enterprise billing and a pre-specified identification design before making empirical claims.''')
    st.markdown('Read the project `docs/CAUSAL_PROTOCOL.md` and `docs/PUBLISHING_AND_DATA_POLICY.md` for definitions and research boundaries.')

st.divider()
st.caption('START research prototype · Analysis-only application · All observed-looking values are generated by a synthetic simulator.')
