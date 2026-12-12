#!/usr/bin/env python3
import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

DATE_SUFFIX = "07-11-2026"
RAW_CSV = f"results/benchmark_raw_{DATE_SUFFIX}.csv"
AGG_CSV = f"results/benchmark_aggregated_{DATE_SUFFIX}.csv"
OUTPUT_DIR = "paper/figures"

os.makedirs(OUTPUT_DIR, exist_ok=True)

df_raw = pd.read_csv(RAW_CSV)
df_agg = pd.read_csv(AGG_CSV)

df_raw['Protocol'] = df_raw['protocol'].str.upper().replace({'REST': 'REST', 'GRAPHQL': 'GraphQL', 'GRPC': 'gRPC'})
df_raw['Network'] = df_raw['network'].str.capitalize()

summary_df = df_agg.copy()
summary_df['Protocol'] = summary_df['protocol'].str.upper().replace({'REST': 'REST', 'GRAPHQL': 'GraphQL', 'GRPC': 'gRPC'})
summary_df['Network'] = summary_df['network'].str.capitalize()
summary_df['mean_success_rate'] = 100.0 - summary_df['mean_error_rate']

ORDER_NET = ["Baseline", "Medium", "Poor"]
ORDER_PROTO = ["REST", "GraphQL", "gRPC"]
PALETTE = {"REST": "#0284c7", "GraphQL": "#c026d3", "gRPC": "#16a34a"}

sns.set_theme(style="whitegrid", font_scale=1.0)
plt.rcParams['font.sans-serif'] = 'Helvetica, Arial, DejaVu Sans'
plt.rcParams['pdf.fonttype'] = 42
plt.rcParams['ps.fonttype'] = 42

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sns.barplot(
        data=df_raw[df_raw['scenario'] == scen],
        x='Network', y='latency_avg_ms', hue='Protocol',
        order=ORDER_NET, hue_order=ORDER_PROTO, palette=PALETTE,
        errorbar=None, ax=axes[idx]
    )
    axes[idx].set_title(f"Mean Latency: {scen.capitalize()} Scenario", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Mean Response Time (ms)", fontsize=10)
    axes[idx].set_xlabel("Network Condition", fontsize=10)
    for p in axes[idx].patches:
        h = p.get_height()
        if not np.isnan(h) and h > 0:
            axes[idx].annotate(f"{h:.0f} ms", (p.get_x() + p.get_width() / 2., h + 60),
                                ha='center', va='bottom', fontsize=7.5, fontweight='bold')
    if idx == 0:
        axes[idx].get_legend().remove()
    else:
        axes[idx].legend(title='Protocol', fontsize=8.5, loc='upper left')
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_latency.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_latency.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sns.lineplot(
        data=summary_df[summary_df['scenario'] == scen],
        x='concurrent_requests', y='mean_rps', hue='Protocol', style='Network',
        hue_order=ORDER_PROTO, palette=PALETTE, markers=True, dashes=False, linewidth=2.0, markersize=7, ax=axes[idx]
    )
    axes[idx].set_title(f"Throughput Scalability: {scen.capitalize()} Scenario", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Throughput (RPS)", fontsize=10)
    axes[idx].set_xlabel("Concurrent Requests", fontsize=10)
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_throughput.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_throughput.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

payload_data = {
    'flat': [
        {"Protocol": "REST", "Payload_KB": 23.80},
        {"Protocol": "GraphQL", "Payload_KB": 23.80},
        {"Protocol": "gRPC", "Payload_KB": 10.40},
    ],
    'nested': [
        {"Protocol": "REST", "Payload_KB": 85.20},
        {"Protocol": "GraphQL", "Payload_KB": 85.20},
        {"Protocol": "gRPC", "Payload_KB": 36.80},
    ]
}

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    p_df = pd.DataFrame(payload_data[scen])
    sns.barplot(
        data=p_df, x="Protocol", y="Payload_KB", hue="Protocol",
        order=ORDER_PROTO, hue_order=ORDER_PROTO, palette=PALETTE, legend=False, ax=axes[idx]
    )
    axes[idx].set_title(f"Payload Size: {scen.capitalize()} Scenario", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Wire Payload Size (KB)", fontsize=10)
    axes[idx].set_xlabel("Protocol", fontsize=10)
    max_val = p_df["Payload_KB"].max()
    axes[idx].set_ylim(0, max_val * 1.25)
    for p in axes[idx].patches:
        h = p.get_height()
        if h > 0:
            proto = ORDER_PROTO[int(round(p.get_x() + p.get_width() / 2.0))]
            if proto == "gRPC":
                reduc = "-56.3%" if scen == 'flat' else "-56.8%"
                label = f"{h:.1f} KB\n({reduc})"
            else:
                label = f"{h:.1f} KB"
            axes[idx].annotate(label, (p.get_x() + p.get_width() / 2., h + max_val * 0.03),
                                ha='center', va='bottom', fontweight='bold', fontsize=8.5)
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_payload.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_payload.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sub_data = summary_df[(summary_df['network'] == 'poor') & (summary_df['scenario'] == scen)]
    sns.barplot(
        data=sub_data,
        x='concurrent_requests', y='mean_success_rate', hue='Protocol',
        hue_order=ORDER_PROTO, palette=PALETTE, errorbar=None, ax=axes[idx]
    )
    axes[idx].set_title(f"Success Rate: {scen.capitalize()} Scenario (Poor Net)", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Transaction Success Rate (%)", fontsize=10)
    axes[idx].set_xlabel("Concurrent Requests (Surge Load)", fontsize=10)
    axes[idx].set_ylim(0, 132)
    for p in axes[idx].patches:
        h = p.get_height()
        if not np.isnan(h) and h > 0:
            axes[idx].annotate(f"{h:.1f}%", (p.get_x() + p.get_width() / 2., h + 2.0),
                                ha='center', va='bottom', fontsize=7.5, fontweight='bold')
    if idx == 0:
        axes[idx].get_legend().remove()
    else:
        axes[idx].legend(title='Protocol', fontsize=8.5, loc='upper right', ncol=3)
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_success_rate.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_success_rate.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sub_raw = df_raw[df_raw['scenario'] == scen]
    sns.barplot(
        data=sub_raw, x="Network", y="cpu_mean_pct", hue="Protocol",
        order=ORDER_NET, hue_order=ORDER_PROTO, palette=PALETTE, errorbar=None, ax=axes[idx]
    )
    axes[idx].set_title(f"Server CPU: {scen.capitalize()} Scenario", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Mean CPU Usage (%) [1.0 Core Quota]", fontsize=10)
    axes[idx].set_xlabel("Network Condition", fontsize=10)
    if scen == 'flat':
        axes[idx].set_ylim(0, 44)
    else:
        axes[idx].set_ylim(0, 88)
    for p in axes[idx].patches:
        h = p.get_height()
        if not np.isnan(h) and h > 0:
            axes[idx].annotate(f"{h:.1f}%", (p.get_x() + p.get_width() / 2., h + (1.0 if scen == 'flat' else 2.0)),
                                ha='center', va='bottom', fontsize=7.5, fontweight='bold')
    if idx == 0:
        axes[idx].get_legend().remove()
    else:
        axes[idx].legend(title='Protocol', fontsize=8.5, loc='upper right', ncol=3)
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_cpu_usage.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_cpu_usage.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sub_agg = summary_df[summary_df['scenario'] == scen]
    sns.barplot(
        data=sub_agg, x="Network", y="cv_latency_pct", hue="Protocol",
        order=ORDER_NET, hue_order=ORDER_PROTO, palette=PALETTE, errorbar=None, ax=axes[idx]
    )
    axes[idx].axhline(20, color='#dc2626', linestyle='--', linewidth=1.2, label='Tolerance Limit (20%)')
    axes[idx].axhline(10, color='#16a34a', linestyle=':', linewidth=1.2, label='High Consistency (10%)')
    axes[idx].set_title(f"Consistency (CV%): {scen.capitalize()} Scenario", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Mean Latency CV (%)", fontsize=10)
    axes[idx].set_xlabel("Network Condition", fontsize=10)
    if scen == 'flat':
        axes[idx].set_ylim(0, 160)
        axes[idx].get_legend().remove()
    else:
        axes[idx].set_ylim(0, 88)
        axes[idx].legend(fontsize=7.5, loc='upper left')
    for p in axes[idx].patches:
        h = p.get_height()
        if not np.isnan(h) and h > 0:
            axes[idx].annotate(f"{h:.1f}%", (p.get_x() + p.get_width() / 2., h + (3.0 if scen == 'flat' else 1.5)),
                                ha='center', va='bottom', fontsize=7.5, fontweight='bold')
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_consistency.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_consistency.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sub_raw = df_raw[df_raw['scenario'] == scen]
    sns.barplot(
        data=sub_raw, x="Network", y="mem_mean_mib", hue="Protocol",
        order=ORDER_NET, hue_order=ORDER_PROTO, palette=PALETTE, errorbar=None, ax=axes[idx]
    )
    axes[idx].set_title(f"Server Memory: {scen.capitalize()} Scenario", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Mean Memory Usage (MiB) [512 MiB Quota]", fontsize=10)
    axes[idx].set_xlabel("Network Condition", fontsize=10)
    for p in axes[idx].patches:
        h = p.get_height()
        if not np.isnan(h) and h > 0:
            axes[idx].annotate(f"{h:.1f}", (p.get_x() + p.get_width() / 2., h + 1.5),
                                ha='center', va='bottom', fontsize=7.5, fontweight='bold')
    if idx == 0:
        axes[idx].get_legend().remove()
    else:
        axes[idx].legend(title='Protocol', fontsize=8.5, loc='upper left')
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_memory.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_memory.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
for idx, scen in enumerate(['flat', 'nested']):
    sub_data = summary_df[(summary_df['network'] == 'poor') & (summary_df['scenario'] == scen)]
    sns.barplot(
        data=sub_data,
        x='concurrent_requests', y='mean_error_rate', hue='Protocol',
        hue_order=ORDER_PROTO, palette=PALETTE, errorbar=None, ax=axes[idx]
    )
    axes[idx].set_title(f"Error Rate: {scen.capitalize()} Scenario (Poor Net)", fontsize=11, fontweight='bold')
    axes[idx].set_ylabel("Mean Error Rate (%)", fontsize=10)
    axes[idx].set_xlabel("Concurrent Requests (Surge Load)", fontsize=10)
    axes[idx].set_ylim(0, 105)
    for p in axes[idx].patches:
        h = p.get_height()
        if not np.isnan(h) and h > 0:
            axes[idx].annotate(f"{h:.1f}%", (p.get_x() + p.get_width() / 2., h + 1.5),
                                ha='center', va='bottom', fontsize=7.5, fontweight='bold')
    if idx == 0:
        axes[idx].get_legend().remove()
    else:
        axes[idx].legend(title='Protocol', fontsize=8.5, loc='upper right')
plt.tight_layout()
fig.savefig(os.path.join(OUTPUT_DIR, "fig_error_rate.pdf"), format='pdf', bbox_inches='tight')
fig.savefig(os.path.join(OUTPUT_DIR, "fig_error_rate.png"), format='png', dpi=300, bbox_inches='tight')
plt.close()

print("All 8 vector PDF figures successfully regenerated with 2-subplot layout (Flat vs Nested)!")
