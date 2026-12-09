"""
Main Execution Script for Fase 5: Evaluasi dan Ablation Study.
1. Trains Early-Telemetry-Only model (LightGBM) to complete triangular RQ4 ablation.
2. Evaluates all 12 models across 4 targets.
3. Computes Wilcoxon signed-rank tests and Bootstrap 95% CIs.
4. Performs Workload Segmentation (CPU vs GPU) & Cluster-level breakdown.
5. Performs HPC Operational Simulation (OOM risk, Slack Ratio, Reclaimed Capacity).
6. Generates 6 summary CSV tables and 7 publication-grade figures (PNG + PDF).
"""

import os
import sys
import time
import argparse
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.multioutput import MultiOutputRegressor
import lightgbm as lgb

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
REPO_ROOT = os.path.abspath(os.path.join(SRC_DIR, ".."))

sys.path.insert(0, SCRIPT_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "03_multi_output_prediction"))

from eval_utils import (
    setup_plotting_theme,
    pinball_loss_vector,
    compute_target_metrics,
    evaluate_predictions_df,
    calculate_wilcoxon_test,
    bootstrap_metrics,
    compute_hpc_operational_metrics,
    TARGET_NAMES,
    TARGET_LABELS
)
from model_utils import (
    load_and_split_data,
    EARLY_TELEMETRY,
    TARGET_COLS,
    save_predictions
)

DEFAULT_CLUSTERS_DATA = os.path.join(REPO_ROOT, "results", "02_job_grouping", "selected_best_clusters.csv")
DEFAULT_PRED_DIR = os.path.join(REPO_ROOT, "results", "03_multi_output_prediction")
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "results", "04_evaluation_and_ablation")


def ensure_early_telemetry_model(data_dir, df_train, df_val, df_test):
    """
    Checks if pred_early_telemetry_only.csv exists. If not, trains it via LightGBM.
    """
    out_path = os.path.join(data_dir, "pred_early_telemetry_only.csv")
    if os.path.exists(out_path):
        print(f"[Check] Found existing {out_path}")
        return pd.read_csv(out_path)

    print("\n[Train] Training Early-Telemetry-Only LightGBM (RQ4 Triangular Ablation)...")
    X_train = df_train[EARLY_TELEMETRY].fillna(0.0).values
    X_test = df_test[EARLY_TELEMETRY].fillna(0.0).values
    y_train = df_train[TARGET_COLS].values.astype(np.float32)

    model = MultiOutputRegressor(lgb.LGBMRegressor(
        objective='quantile',
        alpha=0.95,
        n_estimators=100,
        learning_rate=0.08,
        num_leaves=31,
        random_state=42,
        n_jobs=-1,
        verbose=-1
    ))
    t0 = time.time()
    model.fit(X_train, y_train)
    fit_time = time.time() - t0
    print(f"[Train] Early-Telemetry-Only model trained in {fit_time:.2f}s")

    y_pred = model.predict(X_test)
    save_predictions(y_pred, df_test, out_path, model_name="Early_Telemetry_Only")
    return pd.read_csv(out_path)


def load_all_predictions(pred_dir, eval_out_dir):
    """
    Loads all 12 model prediction CSVs (11 from Stage 3 pred_dir + Early-Telemetry-Only from eval_out_dir).
    """
    model_configs = [
        # LightGBM
        ("LightGBM", "Baseline_Unclustered", "pred_lightgbm_baseline.csv", pred_dir),
        ("LightGBM", "Paradigm_B_Conditioned", "pred_lightgbm_paradigm_b.csv", pred_dir),
        ("LightGBM", "Paradigm_C_TwoTier", "pred_lightgbm_paradigm_c.csv", pred_dir),
        # XGBoost
        ("XGBoost", "Baseline_Unclustered", "pred_xgboost_baseline.csv", pred_dir),
        ("XGBoost", "Paradigm_B_Conditioned", "pred_xgboost_paradigm_b.csv", pred_dir),
        ("XGBoost", "Paradigm_C_TwoTier", "pred_xgboost_paradigm_c.csv", pred_dir),
        # CatBoost
        ("CatBoost", "Baseline_Unclustered", "pred_catboost_baseline.csv", pred_dir),
        ("CatBoost", "Paradigm_B_Conditioned", "pred_catboost_paradigm_b.csv", pred_dir),
        ("CatBoost", "Paradigm_C_TwoTier", "pred_catboost_paradigm_c.csv", pred_dir),
        # Controls
        ("LightGBM", "Control_Mean_Regression_MSE", "pred_mean_regression.csv", pred_dir),
        ("LightGBM", "Control_Scheduler_Only", "pred_scheduler_only.csv", pred_dir),
        ("LightGBM", "Control_Early_Telemetry_Only", "pred_early_telemetry_only.csv", eval_out_dir),
    ]

    preds = {}
    for algo, para, filename, folder in model_configs:
        path = os.path.join(folder, filename)
        if not os.path.exists(path):
            raise FileNotFoundError(f"Missing prediction file: {path}")
        df = pd.read_csv(path)
        key = f"{algo}__{para}"
        preds[key] = {
            'algo': algo,
            'paradigm': para,
            'df': df,
            'filename': filename
        }
        print(f"Loaded {key:38s} | Rows: {len(df):,}")

    return preds


def run_overall_and_statistical_evaluation(preds, df_full_test):
    """
    Computes overall performance, Wilcoxon paired tests, and HPC operational metrics.
    """
    print("\n[Evaluation] Computing Overall Metrics, Wilcoxon Tests, and Operational Metrics...")
    results = []

    # Identify baselines for Wilcoxon testing
    lgb_base_loss = None
    xgb_base_loss = None
    cb_base_loss = None
    lgb_pb_loss = None
    xgb_pb_loss = None
    cb_pb_loss = None

    # First pass: evaluate all
    evaluated_dict = {}
    for key, data in preds.items():
        m = evaluate_predictions_df(data['df'], tau=0.95)
        hpc_m = compute_hpc_operational_metrics(data['df'], df_full_test)
        evaluated_dict[key] = {**m, **hpc_m, 'algo': data['algo'], 'paradigm': data['paradigm']}

    lgb_base_loss = evaluated_dict["LightGBM__Baseline_Unclustered"]['composite_loss_vec']
    xgb_base_loss = evaluated_dict["XGBoost__Baseline_Unclustered"]['composite_loss_vec']
    cb_base_loss = evaluated_dict["CatBoost__Baseline_Unclustered"]['composite_loss_vec']

    lgb_pb_loss = evaluated_dict["LightGBM__Paradigm_B_Conditioned"]['composite_loss_vec']
    xgb_pb_loss = evaluated_dict["XGBoost__Paradigm_B_Conditioned"]['composite_loss_vec']
    cb_pb_loss = evaluated_dict["CatBoost__Paradigm_B_Conditioned"]['composite_loss_vec']

    # Second pass: compute Wilcoxon vs Baseline and vs Paradigm B
    for key, m in evaluated_dict.items():
        algo = m['algo']
        para = m['paradigm']
        curr_loss = m['composite_loss_vec']

        # Determine reference baseline
        if algo == "LightGBM":
            base_ref = lgb_base_loss
            pb_ref = lgb_pb_loss
        elif algo == "XGBoost":
            base_ref = xgb_base_loss
            pb_ref = xgb_pb_loss
        elif algo == "CatBoost":
            base_ref = cb_base_loss
            pb_ref = cb_pb_loss
        else:
            base_ref = lgb_base_loss
            pb_ref = lgb_pb_loss

        # Wilcoxon vs Baseline
        w_stat_b, p_val_b, sig_b = calculate_wilcoxon_test(curr_loss, base_ref)
        # Wilcoxon vs Paradigm B
        w_stat_pb, p_val_pb, sig_pb = calculate_wilcoxon_test(curr_loss, pb_ref)

        row = {
            'Algorithm': algo,
            'Paradigm': para,
            'mean_pinball_loss': m['mean_pinball_loss'],
            'mean_qcp': m['mean_qcp'],
            'mean_upr': m['mean_upr'],
            'cpu_util_pinball_loss': m['cpu_util_pinball_loss'],
            'cpu_util_qcp': m['cpu_util_qcp'],
            'cpu_util_upr': m['cpu_util_upr'],
            'rss_kb_pinball_loss': m['rss_kb_pinball_loss'],
            'rss_kb_qcp': m['rss_kb_qcp'],
            'rss_kb_upr': m['rss_kb_upr'],
            'gpu_util_pinball_loss': m['gpu_util_pinball_loss'],
            'gpu_util_qcp': m['gpu_util_qcp'],
            'gpu_util_upr': m['gpu_util_upr'],
            'gpu_mem_pinball_loss': m['gpu_mem_pinball_loss'],
            'gpu_mem_qcp': m['gpu_mem_qcp'],
            'gpu_mem_upr': m['gpu_mem_upr'],
            # Wilcoxon statistics
            'wilcoxon_w_vs_baseline': w_stat_b,
            'p_value_vs_baseline': p_val_b,
            'significance_vs_baseline': sig_b,
            'wilcoxon_w_vs_paradigm_b': w_stat_pb,
            'p_value_vs_paradigm_b': p_val_pb,
            'significance_vs_paradigm_b': sig_pb,
            # HPC Operational Simulation
            'oom_risk_pct': m['oom_risk_pct'],
            'slack_ratio_pct': m['slack_ratio_pct'],
            'capacity_savings_pct': m['capacity_savings_pct'],
            'total_reclaimed_gb': m['total_reclaimed_gb'],
            'slurm_slack_ratio_pct': m['slurm_slack_ratio_pct'],
            'slurm_oom_risk_pct': m['slurm_oom_risk_pct']
        }
        results.append(row)

    df_overall = pd.DataFrame(results)
    return df_overall, evaluated_dict


def run_bootstrap_ci_evaluation(preds, n_boot=1000):
    """
    Computes 95% Bootstrap Confidence Intervals for all 12 models.
    """
    print(f"\n[Bootstrap] Running 95% Bootstrap CIs (N_boot={n_boot})...")
    boot_records = []
    for key, data in preds.items():
        t0 = time.time()
        ci = bootstrap_metrics(data['df'], n_boot=n_boot, seed=42, tau=0.95)
        dur = time.time() - t0
        print(f"  Bootstrap done for {key:35s} ({dur:.1f}s)")
        boot_records.append({
            'Algorithm': data['algo'],
            'Paradigm': data['paradigm'],
            **ci
        })
    df_boot = pd.DataFrame(boot_records)
    return df_boot


def run_segmentation_evaluation(preds):
    """
    Evaluates performance on CPU-only jobs (N=47,885) vs GPU jobs (N=13,923).
    """
    print("\n[Segmentation] Evaluating Workload Segmentation (CPU-only vs GPU)...")
    records = []
    for key, data in preds.items():
        df = data['df']
        for segment_name, mask in [('CPU_Only', df['is_gpu_job'] == 0), ('GPU_Workload', df['is_gpu_job'] == 1)]:
            df_sub = df[mask].reset_index(drop=True)
            m = evaluate_predictions_df(df_sub, tau=0.95)
            records.append({
                'Algorithm': data['algo'],
                'Paradigm': data['paradigm'],
                'Segment': segment_name,
                'n_jobs': len(df_sub),
                'mean_pinball_loss': m['mean_pinball_loss'],
                'mean_qcp': m['mean_qcp'],
                'mean_upr': m['mean_upr'],
                'cpu_util_upr': m['cpu_util_upr'],
                'rss_kb_upr': m['rss_kb_upr'],
                'gpu_util_upr': m['gpu_util_upr'] if segment_name == 'GPU_Workload' else 0.0,
                'gpu_mem_upr': m['gpu_mem_upr'] if segment_name == 'GPU_Workload' else 0.0,
                'cpu_util_pinball': m['cpu_util_pinball_loss'],
                'rss_kb_pinball': m['rss_kb_pinball_loss'],
                'gpu_util_pinball': m['gpu_util_pinball_loss'] if segment_name == 'GPU_Workload' else 0.0,
                'gpu_mem_pinball': m['gpu_mem_pinball_loss'] if segment_name == 'GPU_Workload' else 0.0,
            })
    return pd.DataFrame(records)


def run_cluster_level_evaluation(preds):
    """
    Detailed performance breakdown per cluster (0 to 9) for all models.
    """
    print("\n[Clusters] Evaluating Performance per Cluster (k=0..9)...")
    records = []
    for key, data in preds.items():
        df = data['df']
        for cluster_id in sorted(df['selected_cluster_id'].unique()):
            df_c = df[df['selected_cluster_id'] == cluster_id].reset_index(drop=True)
            m = evaluate_predictions_df(df_c, tau=0.95)
            records.append({
                'Algorithm': data['algo'],
                'Paradigm': data['paradigm'],
                'cluster_id': int(cluster_id),
                'n_jobs': len(df_c),
                'mean_pinball_loss': m['mean_pinball_loss'],
                'mean_qcp': m['mean_qcp'],
                'mean_upr': m['mean_upr'],
                'cpu_util_upr': m['cpu_util_upr'],
                'rss_kb_upr': m['rss_kb_upr'],
                'gpu_util_upr': m['gpu_util_upr'],
                'gpu_mem_upr': m['gpu_mem_upr'],
            })
    return pd.DataFrame(records)


def run_hpc_tradeoff_simulation(preds, df_full_test):
    """
    Simulates memory allocation policies with safety margins (alpha in [0.85, 1.40])
    to produce the Pareto curve data for OOM Kill Risk vs Slack Ratio.
    """
    print("\n[Simulation] Running HPC Safety Margin Trade-off Simulation...")
    sim_records = []
    alphas = [0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15, 1.20, 1.25, 1.30, 1.35, 1.40]

    true_rss = df_full_test['p95_rss_kb'].values
    slurm_req_mb = df_full_test['mem_req_tres'].fillna(170000.0).values
    slurm_req_kb = np.where(slurm_req_mb > 0, slurm_req_mb * 1024.0, 170000.0 * 1024.0)

    # Slurm baseline (static)
    slurm_oom = float(np.mean(true_rss > slurm_req_kb) * 100.0)
    slurm_slack = float(np.mean(np.maximum(0.0, slurm_req_kb - true_rss) / slurm_req_kb) * 100.0)
    sim_records.append({
        'Model': 'Slurm User Request (Static)',
        'alpha': 1.0,
        'oom_risk_pct': slurm_oom,
        'slack_ratio_pct': slurm_slack,
        'capacity_savings_pct': 0.0
    })

    # For key models:
    selected_keys = [
        ("LightGBM__Baseline_Unclustered", "LightGBM Baseline"),
        ("LightGBM__Paradigm_B_Conditioned", "LightGBM Paradigm B"),
        ("LightGBM__Paradigm_C_TwoTier", "LightGBM Paradigm C"),
        ("XGBoost__Paradigm_C_TwoTier", "XGBoost Paradigm C"),
        ("CatBoost__Paradigm_B_Conditioned", "CatBoost Paradigm B"),
        ("LightGBM__Control_Mean_Regression_MSE", "Mean Regression MSE"),
        ("LightGBM__Control_Scheduler_Only", "Scheduler-Only (Ablation)"),
        ("LightGBM__Control_Early_Telemetry_Only", "Early-Telemetry-Only (Ablation)"),
    ]

    total_slurm_req = np.sum(slurm_req_kb)

    for key, display_name in selected_keys:
        pred_base = preds[key]['df']['pred_p95_rss_kb'].values
        for a in alphas:
            alloc = np.maximum(pred_base * a, 1024.0)
            oom = float(np.mean(true_rss > alloc) * 100.0)
            slack = float(np.mean(np.maximum(0.0, alloc - true_rss) / alloc) * 100.0)
            savings = float(((total_slurm_req - np.sum(alloc)) / total_slurm_req) * 100.0)
            sim_records.append({
                'Model': display_name,
                'alpha': a,
                'oom_risk_pct': oom,
                'slack_ratio_pct': slack,
                'capacity_savings_pct': savings
            })

    return pd.DataFrame(sim_records)


def run_quantile_calibration_data(preds):
    """
    Computes calibration curve data: for deciles of predicted values,
    computes empirical coverage vs predicted quantile.
    """
    print("\n[Calibration] Computing Quantile Calibration Reliability Data...")
    records = []
    tau = 0.95

    for key in ["LightGBM__Baseline_Unclustered", "LightGBM__Paradigm_B_Conditioned",
                "LightGBM__Paradigm_C_TwoTier", "CatBoost__Paradigm_B_Conditioned",
                "LightGBM__Control_Mean_Regression_MSE"]:
        df = preds[key]['df']
        algo = preds[key]['algo']
        para = preds[key]['paradigm']

        # Evaluate across the 4 targets
        targets = [
            ('p95_cpu_util', df['true_p95_cpu_util'].values, df['pred_p95_cpu_util'].values),
            ('p95_rss_kb', df['true_p95_rss_kb'].values, df['pred_p95_rss_kb'].values),
        ]
        is_gpu = (df['is_gpu_job'].values == 1)
        if np.sum(is_gpu) > 0:
            targets.extend([
                ('p95_gpu_util', df.loc[is_gpu, 'true_p95_gpu_util'].values, df.loc[is_gpu, 'pred_p95_gpu_util'].values),
                ('p95_gpu_mem_mib', df.loc[is_gpu, 'true_p95_gpu_mem_mib'].values, df.loc[is_gpu, 'pred_p95_gpu_mem_mib'].values),
            ])

        for t_name, y_t, y_p in targets:
            # 10 deciles
            deciles = pd.qcut(y_p, q=10, labels=False, duplicates='drop')
            for dec in sorted(np.unique(deciles)):
                idx = (deciles == dec)
                emp_cov = float(np.mean(y_t[idx] <= y_p[idx]) * 100.0)
                mean_pred = float(np.mean(y_p[idx]))
                mean_true = float(np.mean(y_t[idx]))
                records.append({
                    'Algorithm': algo,
                    'Paradigm': para,
                    'Target': t_name,
                    'Decile': int(dec) + 1,
                    'Mean_Predicted': mean_pred,
                    'Mean_True': mean_true,
                    'Empirical_Coverage_Pct': emp_cov,
                    'Nominal_Quantile_Pct': 95.0
                })

    return pd.DataFrame(records)


# ==============================================================================
# PUBLICATION FIGURES GENERATOR
# ==============================================================================

def generate_all_figures(df_overall, df_boot, df_seg, df_cluster, df_sim, df_calib, fig_dir):
    """
    Generates 7 publication-grade figures in PNG (300 DPI) and PDF vector format.
    """
    setup_plotting_theme()
    os.makedirs(fig_dir, exist_ok=True)
    print(f"\n[Figures] Generating 7 Publication Figures into: {fig_dir}...")

    # --------------------------------------------------------------------------
    # FIG 1: Paradigm Comparison Pinball Loss across Big Three
    # --------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(9, 5.5))
    df_p = df_overall[df_overall['Paradigm'].isin(['Baseline_Unclustered', 'Paradigm_B_Conditioned', 'Paradigm_C_TwoTier'])].copy()
    
    # Palette
    palette = {'Baseline_Unclustered': '#4C72B0', 'Paradigm_B_Conditioned': '#55A868', 'Paradigm_C_TwoTier': '#C44E52'}
    labels = {'Baseline_Unclustered': 'Baseline (Global)', 'Paradigm_B_Conditioned': 'Paradigm B (Conditioned)', 'Paradigm_C_TwoTier': 'Paradigm C (Two-Tier)'}
    
    df_p['Paradigm_Label'] = df_p['Paradigm'].map(labels)
    df_p['Pinball_Million'] = df_p['mean_pinball_loss'] / 1e6

    sns.barplot(
        data=df_p,
        x='Algorithm',
        y='Pinball_Million',
        hue='Paradigm_Label',
        palette=['#4C72B0', '#55A868', '#C44E52'],
        ax=ax,
        edgecolor='black',
        linewidth=0.8
    )

    for p in ax.patches:
        height = p.get_height()
        if height > 0:
            ax.annotate(f'{height:.2f}M',
                        (p.get_x() + p.get_width() / 2., height),
                        ha='center', va='bottom',
                        fontsize=9, xytext=(0, 3),
                        textcoords='offset points',
                        fontweight='bold')

    ax.set_title('RQ2: Multi-Output Pinball Loss (τ=0.95) across Job Grouping Paradigms', fontweight='bold', pad=15)
    ax.set_ylabel('Mean Aggregate Pinball Loss (× 10⁶)')
    ax.set_xlabel('Gradient Boosted Decision Tree (GBDT) Algorithm')
    ax.legend(title='Clustering Paradigm', frameon=True, facecolor='white', framealpha=0.9)
    ax.set_ylim(0, df_p['Pinball_Million'].max() * 1.18)

    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig1_paradigm_comparison_pinball_loss.png"))
    fig.savefig(os.path.join(fig_dir, "fig1_paradigm_comparison_pinball_loss.pdf"))
    plt.close()
    print("  -> Saved Fig 1: fig1_paradigm_comparison_pinball_loss (.png & .pdf)")

    # --------------------------------------------------------------------------
    # FIG 2: Coverage and UPR Safety across Targets & Paradigms
    # --------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    
    # Left: UPR for RAM RSS across Paradigms
    df_upr = df_overall[df_overall['Paradigm'].isin(['Baseline_Unclustered', 'Paradigm_B_Conditioned', 'Paradigm_C_TwoTier'])].copy()
    sns.barplot(
        data=df_upr,
        x='Algorithm',
        y='rss_kb_upr',
        hue='Paradigm',
        palette='Blues_d',
        ax=axes[0],
        edgecolor='black'
    )
    axes[0].axhline(5.0, color='red', linestyle='--', linewidth=1.5, label='Nominal Target (5.0%)')
    axes[0].set_title('RAM RSS Under-Prediction Rate (OOM Kill Risk)', fontweight='bold')
    axes[0].set_ylabel('Under-Prediction Rate (%)')
    axes[0].set_ylim(0, 45)
    axes[0].legend(title='Paradigm', loc='upper right')

    # Right: UPR for VRAM Mem across Paradigms
    sns.barplot(
        data=df_upr,
        x='Algorithm',
        y='gpu_mem_upr',
        hue='Paradigm',
        palette='Reds_d',
        ax=axes[1],
        edgecolor='black'
    )
    axes[1].axhline(5.0, color='red', linestyle='--', linewidth=1.5, label='Nominal Target (5.0%)')
    axes[1].set_title('VRAM Memory Under-Prediction Rate (GPU OOM Risk)', fontweight='bold')
    axes[1].set_ylabel('Under-Prediction Rate (%)')
    axes[1].set_ylim(0, 25)
    axes[1].legend(title='Paradigm', loc='upper right')

    plt.suptitle('HPC Memory Safety: Under-Prediction Rate across Paradigms (Test N = 61,808)', fontweight='bold', y=1.02)
    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig2_coverage_and_upr_safety.png"))
    fig.savefig(os.path.join(fig_dir, "fig2_coverage_and_upr_safety.pdf"))
    plt.close()
    print("  -> Saved Fig 2: fig2_coverage_and_upr_safety (.png & .pdf)")

    # --------------------------------------------------------------------------
    # FIG 3: RQ3 Mean Regression (MSE) vs Quantile Regression Disaster
    # --------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))

    # Left: Target-wise UPR comparison
    comp_models = df_overall[df_overall['Paradigm'].isin(['Control_Mean_Regression_MSE', 'Baseline_Unclustered']) & (df_overall['Algorithm'] == 'LightGBM')].copy()
    
    melt_upr = pd.melt(
        comp_models,
        id_vars=['Paradigm'],
        value_vars=['cpu_util_upr', 'rss_kb_upr', 'gpu_util_upr', 'gpu_mem_upr'],
        var_name='Target',
        value_name='UPR'
    )
    target_clean = {
        'cpu_util_upr': 'CPU Util',
        'rss_kb_upr': 'RAM RSS',
        'gpu_util_upr': 'GPU Util',
        'gpu_mem_upr': 'VRAM Mem'
    }
    melt_upr['Target'] = melt_upr['Target'].map(target_clean)
    melt_upr['Model_Type'] = melt_upr['Paradigm'].apply(lambda x: 'Mean Regression (MSE)' if 'MSE' in x else 'Quantile Reg (τ=0.95)')

    sns.barplot(
        data=melt_upr,
        x='Target',
        y='UPR',
        hue='Model_Type',
        palette=['#D95F02', '#1B9E77'],
        ax=axes[0],
        edgecolor='black'
    )
    axes[0].axhline(5.0, color='red', linestyle='--', linewidth=1.5, label='Safety Threshold (5.0%)')
    axes[0].axhline(50.0, color='grey', linestyle=':', linewidth=1.5, label='Theoretical Mean (50.0%)')
    axes[0].set_title('Under-Prediction Rate (UPR): MSE vs Quantile', fontweight='bold')
    axes[0].set_ylabel('UPR (% of Jobs Exceeding Limit)')
    axes[0].set_ylim(0, 65)
    axes[0].legend(title='Framework', loc='upper right')

    # Right: Overall Mean UPR comparison bar
    mean_comp = pd.DataFrame({
        'Framework': ['Mean Regression (MSE)\nConditional Expectation', 'Pinball Quantile (τ=0.95)\nUpper Bound Envelope'],
        'Mean_UPR': [comp_models.loc[comp_models['Paradigm'].str.contains('MSE'), 'mean_upr'].values[0],
                     comp_models.loc[~comp_models['Paradigm'].str.contains('MSE'), 'mean_upr'].values[0]]
    })
    bars = axes[1].bar(mean_comp['Framework'], mean_comp['Mean_UPR'], color=['#D95F02', '#1B9E77'], edgecolor='black', width=0.55)
    axes[1].axhline(5.0, color='red', linestyle='--', linewidth=1.5, label='Safety Target (5.0%)')
    axes[1].set_title('Aggregate Multi-Output Under-Prediction Disaster', fontweight='bold')
    axes[1].set_ylabel('Average UPR (%)')
    axes[1].set_ylim(0, 60)
    for bar in bars:
        height = bar.get_height()
        axes[1].annotate(f'{height:.2f}%',
                         (bar.get_x() + bar.get_width() / 2., height),
                         ha='center', va='bottom', fontsize=11, fontweight='bold', xytext=(0, 4),
                         textcoords='offset points')
    axes[1].legend(loc='upper right')

    plt.suptitle('RQ3 Proof: Why Mean Regression (MSE) Fails in Production HPC Allocation', fontweight='bold', y=1.02)
    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig3_rq3_mean_vs_quantile_disaster.png"))
    fig.savefig(os.path.join(fig_dir, "fig3_rq3_mean_vs_quantile_disaster.pdf"))
    plt.close()
    print("  -> Saved Fig 3: fig3_rq3_mean_vs_quantile_disaster (.png & .pdf)")

    # --------------------------------------------------------------------------
    # FIG 4: RQ4 Triangular Feature Ablation
    # --------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    
    tri_models = df_overall[df_overall['Paradigm'].isin([
        'Control_Scheduler_Only', 'Control_Early_Telemetry_Only', 'Baseline_Unclustered'
    ]) & (df_overall['Algorithm'] == 'LightGBM')].copy()

    tri_labels = {
        'Control_Scheduler_Only': 'Scheduler Static Only\n(15 Features)',
        'Control_Early_Telemetry_Only': 'Early Telemetry 5m Only\n(22 Features)',
        'Baseline_Unclustered': 'Full Hybrid Model\n(37 Features)'
    }
    tri_models['Feature_Set'] = tri_models['Paradigm'].map(tri_labels)

    # Left: Pinball Loss
    tri_models['Pinball_M'] = tri_models['mean_pinball_loss'] / 1e6
    bars = axes[0].bar(tri_models['Feature_Set'], tri_models['Pinball_M'], color=['#7570B3', '#E7298A', '#66A61E'], edgecolor='black', width=0.55)
    axes[0].set_title('Mean Pinball Loss (Lower is Better)', fontweight='bold')
    axes[0].set_ylabel('Pinball Loss (× 10⁶)')
    axes[0].set_ylim(0, tri_models['Pinball_M'].max() * 1.25)
    for bar in bars:
        height = bar.get_height()
        axes[0].annotate(f'{height:.2f}M',
                         (bar.get_x() + bar.get_width() / 2., height),
                         ha='center', va='bottom', fontsize=10, fontweight='bold', xytext=(0, 3),
                         textcoords='offset points')

    # Right: VRAM UPR comparison (The critical telemetry finding)
    bars2 = axes[1].bar(tri_models['Feature_Set'], tri_models['gpu_mem_upr'], color=['#7570B3', '#E7298A', '#66A61E'], edgecolor='black', width=0.55)
    axes[1].axhline(5.0, color='red', linestyle='--', linewidth=1.5, label='Nominal Target (5.0%)')
    axes[1].set_title('VRAM Under-Prediction Rate (GPU OOM Risk)', fontweight='bold')
    axes[1].set_ylabel('VRAM UPR (%)')
    axes[1].set_ylim(0, 25)
    axes[1].legend(loc='upper right')
    for bar in bars2:
        height = bar.get_height()
        axes[1].annotate(f'{height:.2f}%',
                         (bar.get_x() + bar.get_width() / 2., height),
                         ha='center', va='bottom', fontsize=10, fontweight='bold', xytext=(0, 3),
                         textcoords='offset points')

    plt.suptitle('RQ4: Triangular Feature Attribution Ablation Study (LightGBM)', fontweight='bold', y=1.02)
    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig4_rq4_triangular_ablation.png"))
    fig.savefig(os.path.join(fig_dir, "fig4_rq4_triangular_ablation.pdf"))
    plt.close()
    print("  -> Saved Fig 4: fig4_rq4_triangular_ablation (.png & .pdf)")

    # --------------------------------------------------------------------------
    # FIG 5: Cluster Breakdown Heatmap
    # --------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # Pivot table of RSS UPR across paradigms and clusters
    df_cl_sub = df_cluster[df_cluster['Paradigm'].isin(['Baseline_Unclustered', 'Paradigm_B_Conditioned', 'Paradigm_C_TwoTier'])].copy()
    df_cl_sub['Model_Label'] = df_cl_sub['Algorithm'] + ' - ' + df_cl_sub['Paradigm'].str.replace('_', ' ')
    
    piv = df_cl_sub.pivot(index='Model_Label', columns='cluster_id', values='rss_kb_upr')
    sns.heatmap(piv, annot=True, fmt='.1f', cmap='YlOrRd', ax=ax, cbar_kws={'label': 'RAM RSS UPR (%)'}, linewidths=0.5)
    
    ax.set_title('RQ2: Cluster-Level RAM RSS Under-Prediction Rate (UPR %) Breakdown', fontweight='bold', pad=15)
    ax.set_xlabel('Cluster ID (k=0..9, K-Means Multi-View Spectral)')
    ax.set_ylabel('Model & Paradigm Configuration')
    
    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig5_cluster_breakdown_heatmap.png"))
    fig.savefig(os.path.join(fig_dir, "fig5_cluster_breakdown_heatmap.pdf"))
    plt.close()
    print("  -> Saved Fig 5: fig5_cluster_breakdown_heatmap (.png & .pdf)")

    # --------------------------------------------------------------------------
    # FIG 6: HPC Tradeoff Pareto Curve (OOM Risk vs Slack Ratio)
    # --------------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 6))
    
    models = df_sim['Model'].unique()
    colors = sns.color_palette('tab10', len(models))
    
    for i, mod in enumerate(models):
        sub = df_sim[df_sim['Model'] == mod]
        if 'Slurm' in mod:
            ax.scatter(sub['slack_ratio_pct'], sub['oom_risk_pct'], color='red', s=160, marker='X', label=mod, zorder=5)
            ax.annotate('Slurm User Request\n(85.3% Slack, 0.4% OOM)', (sub['slack_ratio_pct'].values[0] - 2, sub['oom_risk_pct'].values[0] + 1.2),
                        ha='right', fontsize=9, fontweight='bold', color='darkred')
        else:
            ax.plot(sub['slack_ratio_pct'], sub['oom_risk_pct'], marker='o', label=mod, linewidth=1.8, markersize=5)

    ax.axhline(5.0, color='grey', linestyle='--', alpha=0.7, label='5% Target Risk Line')
    ax.set_title('HPC Operational Pareto Frontier: OOM Risk vs Memory Slack Ratio', fontweight='bold', pad=15)
    ax.set_xlabel('Memory Slack Ratio (%) [Over-provisioning / Wastage]')
    ax.set_ylabel('OOM Kill Risk (%) [True RSS > Allocated Memory]')
    ax.set_ylim(-1, 60)
    ax.set_xlim(15, 95)
    ax.legend(title='Policy / Model', bbox_to_anchor=(1.04, 1), loc='upper left', frameon=True)

    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig6_hpc_tradeoff_pareto_curve.png"))
    fig.savefig(os.path.join(fig_dir, "fig6_hpc_tradeoff_pareto_curve.pdf"))
    plt.close()
    print("  -> Saved Fig 6: fig6_hpc_tradeoff_pareto_curve (.png & .pdf)")

    # --------------------------------------------------------------------------
    # FIG 7: Quantile Calibration Reliability
    # --------------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))
    
    # Left: CPU Utilization Calibration
    sub_cal_cpu = df_calib[df_calib['Target'] == 'p95_cpu_util']
    for para in sub_cal_cpu['Paradigm'].unique():
        data_p = sub_cal_cpu[sub_cal_cpu['Paradigm'] == para]
        axes[0].plot(data_p['Decile'], data_p['Empirical_Coverage_Pct'], marker='s', label=para.replace('_', ' '), linewidth=1.8)
    axes[0].axhline(95.0, color='red', linestyle='--', linewidth=1.5, label='Nominal τ = 95.0%')
    axes[0].set_title('CPU Utilization: Quantile Coverage by Decile', fontweight='bold')
    axes[0].set_xlabel('Predicted Value Decile (1 = Lowest, 10 = Highest)')
    axes[0].set_ylabel('Empirical Coverage (%) [True ≤ Pred]')
    axes[0].set_ylim(70, 102)
    axes[0].legend(loc='lower right', fontsize=8.5)

    # Right: RAM RSS Calibration
    sub_cal_rss = df_calib[df_calib['Target'] == 'p95_rss_kb']
    for para in sub_cal_rss['Paradigm'].unique():
        data_p = sub_cal_rss[sub_cal_rss['Paradigm'] == para]
        axes[1].plot(data_p['Decile'], data_p['Empirical_Coverage_Pct'], marker='o', label=para.replace('_', ' '), linewidth=1.8)
    axes[1].axhline(95.0, color='red', linestyle='--', linewidth=1.5, label='Nominal τ = 95.0%')
    axes[1].set_title('RAM RSS Memory: Quantile Coverage by Decile', fontweight='bold')
    axes[1].set_xlabel('Predicted Value Decile (1 = Lowest, 10 = Highest)')
    axes[1].set_ylabel('Empirical Coverage (%) [True ≤ Pred]')
    axes[1].set_ylim(40, 102)
    axes[1].legend(loc='lower right', fontsize=8.5)

    plt.suptitle('Quantile Reliability & Calibration Curves across Predicted Deciles', fontweight='bold', y=1.02)
    plt.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig7_quantile_calibration_reliability.png"))
    fig.savefig(os.path.join(fig_dir, "fig7_quantile_calibration_reliability.pdf"))
    plt.close()
    print("  -> Saved Fig 7: fig7_quantile_calibration_reliability (.png & .pdf)")


def main(clusters_data=DEFAULT_CLUSTERS_DATA, pred_dir=DEFAULT_PRED_DIR, output_dir=DEFAULT_OUT_DIR):
    print("======================================================================")
    print("          STARTING STAGE 4: EVALUASI DAN ABLATION STUDY               ")
    print("======================================================================")

    os.makedirs(output_dir, exist_ok=True)
    fig_dir = os.path.join(output_dir, "figures")
    os.makedirs(fig_dir, exist_ok=True)

    # 1. Load ground truth dataset and split
    df_train, df_val, df_test = load_and_split_data(clusters_data)
    print(f"Ground truth test set loaded: {len(df_test):,} rows.")

    # 2. Ensure Early-Telemetry-Only model is trained
    ensure_early_telemetry_model(output_dir, df_train, df_val, df_test)

    # 3. Load all 12 model predictions
    preds = load_all_predictions(pred_dir, output_dir)

    # 4. Overall metrics, Wilcoxon tests, and HPC operational metrics
    df_overall, evaluated_dict = run_overall_and_statistical_evaluation(preds, df_test)
    overall_csv = os.path.join(output_dir, "overall_performance_and_statistical_tests.csv")
    df_overall.to_csv(overall_csv, index=False)
    print(f"[Save] Saved overall performance & statistical tests: {overall_csv}")

    # 5. Bootstrap Confidence Intervals (N=1000)
    df_boot = run_bootstrap_ci_evaluation(preds, n_boot=1000)
    boot_csv = os.path.join(output_dir, "bootstrap_confidence_intervals.csv")
    df_boot.to_csv(boot_csv, index=False)
    print(f"[Save] Saved bootstrap confidence intervals: {boot_csv}")

    # 6. Workload Type Segmentation (CPU vs GPU)
    df_seg = run_segmentation_evaluation(preds)
    seg_csv = os.path.join(output_dir, "workload_type_segmentation.csv")
    df_seg.to_csv(seg_csv, index=False)
    print(f"[Save] Saved workload segmentation: {seg_csv}")

    # 7. Cluster-Level Breakdown
    df_cluster = run_cluster_level_evaluation(preds)
    cluster_csv = os.path.join(output_dir, "cluster_level_detailed_evaluation.csv")
    df_cluster.to_csv(cluster_csv, index=False)
    print(f"[Save] Saved cluster-level evaluation: {cluster_csv}")

    # 8. HPC Operational Simulation (OOM vs Slack Pareto)
    df_sim = run_hpc_tradeoff_simulation(preds, df_test)
    sim_csv = os.path.join(output_dir, "hpc_operational_simulation.csv")
    df_sim.to_csv(sim_csv, index=False)
    print(f"[Save] Saved HPC operational simulation: {sim_csv}")

    # 9. Quantile Calibration Data
    df_calib = run_quantile_calibration_data(preds)
    calib_csv = os.path.join(output_dir, "quantile_calibration_data.csv")
    df_calib.to_csv(calib_csv, index=False)
    print(f"[Save] Saved quantile calibration data: {calib_csv}")

    # 10. Generate 7 Publication Figures
    generate_all_figures(df_overall, df_boot, df_seg, df_cluster, df_sim, df_calib, fig_dir)

    print("\n======================================================================")
    print("          STAGE 4 EVALUATION RUN COMPLETED SUCCESSFULLY!              ")
    print("======================================================================")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Stage 4: Evaluation, Statistical Testing, and Ablation Study Runner")
    parser.add_argument('--clusters-data', type=str, default=DEFAULT_CLUSTERS_DATA, help="Path to selected_best_clusters.csv")
    parser.add_argument('--pred-dir', type=str, default=DEFAULT_PRED_DIR, help="Directory containing Stage 3 pred_*.csv files")
    parser.add_argument('--output-dir', type=str, default=DEFAULT_OUT_DIR, help="Directory for evaluation tables and figures")
    args = parser.parse_args()
    main(clusters_data=args.clusters_data, pred_dir=args.pred_dir, output_dir=args.output_dir)
