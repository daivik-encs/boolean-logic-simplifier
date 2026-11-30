import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import itertools

st.set_page_config(page_title="Digital Logic & K-Map Simplifier", layout="wide")

# --- QUINE-MCCLUSKEY ALGORITHM (CORE ENGINE) ---
def count_ones(binary_str):
    return binary_str.count('1')

def combine_terms(t1, t2):
    diff = 0
    res = []
    for c1, c2 in zip(t1, t2):
        if c1 != c2:
            diff += 1
            res.append('-')
        else:
            res.append(c1)
    return "".join(res) if diff == 1 else None

def covers(implicant, minterm_bin):
    for i_bit, m_bit in zip(implicant, minterm_bin):
        if i_bit != '-' and i_bit != m_bit:
            return False
    return True

def term_to_expression(term, var_names):
    parts = []
    for bit, var in zip(term, var_names):
        if bit == '1':
            parts.append(var)
        elif bit == '0':
            parts.append(f"{var}'")
    return "".join(parts) if parts else "1"

def quine_mccluskey(num_vars, minterms, dont_cares):
    if not minterms:
        return "0", []
    if len(minterms) + len(dont_cares) == (1 << num_vars):
        return "1", ["-" * num_vars]

    all_terms = sorted(list(set(minterms + dont_cares)))
    groups = {}
    for m in all_terms:
        b = format(m, f'0{num_vars}b')
        groups.setdefault(count_ones(b), []).append(b)

    prime_implicants = set()
    while groups:
        next_groups = {}
        used = set()
        keys = sorted(groups.keys())
        for i in range(len(keys) - 1):
            g1, g2 = groups[keys[i]], groups[keys[i + 1]]
            for t1 in g1:
                for t2 in g2:
                    combined = combine_terms(t1, t2)
                    if combined:
                        used.add(t1)
                        used.add(t2)
                        ones = count_ones(combined)
                        if combined not in next_groups.setdefault(ones, []):
                            next_groups[ones].append(combined)
        for g in groups.values():
            for t in g:
                if t not in used:
                    prime_implicants.add(t)
        groups = next_groups

    prime_implicants = sorted(list(prime_implicants))
    minterm_bins = {m: format(m, f'0{num_vars}b') for m in minterms}

    # Prime Implicant Chart & Essential PI Selection
    chart = {m: [pi for pi in prime_implicants if covers(pi, minterm_bins[m])] for m in minterms}
    selected_pis = set()
    uncovered = set(minterms)

    for m, pis in chart.items():
        if len(pis) == 1:
            selected_pis.add(pis[0])

    for pi in selected_pis:
        uncovered = {m for m in uncovered if not covers(pi, minterm_bins[m])}

    # Petrick / Greedy cover for remaining minterms
    remaining_pis = [pi for pi in prime_implicants if pi not in selected_pis]
    while uncovered:
        best_pi = max(
            remaining_pis,
            key=lambda pi: sum(1 for m in uncovered if covers(pi, minterm_bins[m]))
        )
        selected_pis.add(best_pi)
        remaining_pis.remove(best_pi)
        uncovered = {m for m in uncovered if not covers(best_pi, minterm_bins[m])}

    var_names = ["A", "B", "C", "D"][:num_vars]
    final_pis = sorted(list(selected_pis))
    expr = " + ".join(term_to_expression(pi, var_names) for pi in final_pis)
    return expr, final_pis

# --- USER INTERFACE ---
st.title("Digital Logic Circuit & Boolean Simplifier")
st.caption("Co-Curricular Engineering Prototype | B.Tech Electronics & Computer Science")

col_cfg, col_main = st.columns([1, 2])

with col_cfg:
    st.subheader("1. Circuit Configuration")
    num_vars = st.selectbox("Number of Input Variables", [2, 3, 4], index=2)
    var_names = ["A", "B", "C", "D"][:num_vars]
    max_val = (1 << num_vars) - 1

    input_mode = st.radio("Input Method", ["Minterm Numbers", "Interactive Truth Table"])

    minterms = []
    dont_cares = []

    if input_mode == "Minterm Numbers":
        m_input = st.text_input(
            f"Enter Minterms (0 to {max_val}, comma-separated)",
            value="0, 1, 2, 5, 6, 7, 8, 9, 10, 14" if num_vars == 4 else "1, 3, 5, 7"
        )
        dc_input = st.text_input("Enter Don't-Cares (optional)", value="")

        try:
            minterms = sorted(list({int(x.strip()) for x in m_input.split(",") if x.strip() != "" and 0 <= int(x.strip()) <= max_val}))
            dont_cares = sorted(list({int(x.strip()) for x in dc_input.split(",") if x.strip() != "" and 0 <= int(x.strip()) <= max_val and int(x.strip()) not in minterms}))
        except ValueError:
            st.error("Please enter valid integers separated by commas.")
    else:
        st.write("Toggle output states (0, 1, or X):")
        rows = []
        for idx in range(1 << num_vars):
            bits = list(format(idx, f'0{num_vars}b'))
            rows.append({"Minterm": f"m{idx}", **{var_names[i]: int(bits[i]) for i in range(num_vars)}, "Output": "0"})
        df_edit = st.data_editor(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        for idx, row in df_edit.iterrows():
            if str(row["Output"]).strip() == "1":
                minterms.append(idx)
            elif str(row["Output"]).strip().upper() == "X":
                dont_cares.append(idx)

with col_main:
    st.subheader("2. Minimized Boolean Expression (SOP)")
    sop_expr, prime_imps = quine_mccluskey(num_vars, minterms, dont_cares)

    st.success(f"**F({', '.join(var_names)}) = {sop_expr}**")

    m_col1, m_col2, m_col3 = st.columns(3)
    m_col1.metric("Active Minterms", len(minterms))
    m_col2.metric("Prime Implicants Used", len(prime_imps))
    gate_count = len(prime_imps) + (1 if len(prime_imps) > 1 else 0)
    m_col3.metric("Estimated 2-Level Gates", gate_count)

    # Truth Table Display
    st.subheader("3. Complete Truth Table & Simulated Timing Waveform")
    tab1, tab2 = st.tabs(["Timing Diagram", "Truth Table"])

    with tab1:
        fig, axes = plt.subplots(num_vars + 1, 1, figsize=(10, 1.4 * (num_vars + 1)), sharex=True)
        cycles = list(range((1 << num_vars) + 1))

        for v_idx in range(num_vars):
            sig = [int(format(m, f'0{num_vars}b')[v_idx]) for m in range(1 << num_vars)]
            sig.append(sig[-1])
            axes[v_idx].step(cycles, sig, where='post', linewidth=2, color='#1f77b4')
            axes[v_idx].set_ylabel(var_names[v_idx], rotation=0, labelpad=15, fontweight='bold')
            axes[v_idx].set_ylim(-0.2, 1.3)
            axes[v_idx].set_yticks([0, 1])
            axes[v_idx].grid(True, linestyle='--', alpha=0.4)

        out_sig = [1 if m in minterms else (0.5 if m in dont_cares else 0) for m in range(1 << num_vars)]
        out_sig.append(out_sig[-1])
        axes[num_vars].step(cycles, out_sig, where='post', linewidth=2.5, color='#2ca02c')
        axes[num_vars].set_ylabel("F (Out)", rotation=0, labelpad=20, fontweight='bold')
        axes[num_vars].set_ylim(-0.2, 1.3)
        axes[num_vars].set_yticks([0, 1])
        axes[num_vars].set_xlabel("Clock Cycle / Minterm Index")
        axes[num_vars].set_xticks(range(1 << num_vars))
        axes[num_vars].grid(True, linestyle='--', alpha=0.4)

        plt.tight_layout()
        st.pyplot(fig)

    with tab2:
        tt_data = []
        for idx in range(1 << num_vars):
            bits = [int(b) for b in format(idx, f'0{num_vars}b')]
            out_val = "1" if idx in minterms else ("X (Don't Care)" if idx in dont_cares else "0")
            tt_data.append({
                "Decimal": idx,
                **{var_names[i]: bits[i] for i in range(num_vars)},
                "Output F": out_val
            })
        st.dataframe(pd.DataFrame(tt_data), hide_index=True, use_container_width=True)
