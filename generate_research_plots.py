"""
Springer-Quality Research Plot Generator for EV Charging Infrastructure Study.
Generates publication-ready figures from simulation log data.

Usage: python generate_research_plots.py [log_csv_path] [run_name]
Example: python generate_research_plots.py logs/simulation_log_20260221_203135.csv Expansion_High_Load
"""

import os
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from datetime import datetime

# --- Springer Formatting ---
plt.rcParams.update({
    'font.family': 'serif',
    'font.size': 11,
    'axes.titlesize': 13,
    'axes.labelsize': 12,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.dpi': 300,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'axes.grid': True,
    'grid.alpha': 0.3,
    'grid.linestyle': '--',
})

# Station metadata
STATION_TIERS = {
    'cs_0': ('High',   '#D32F2F'),  # Red
    'cs_1': ('High',   '#F44336'),
    'cs_2': ('Medium', '#FF9800'),  # Orange
    'cs_3': ('Medium', '#FFA726'),
    'cs_4': ('Medium', '#FFB74D'),
    'cs_5': ('Low',    '#4CAF50'),  # Green
    'cs_6': ('Low',    '#66BB6A'),
    'cs_7': ('New',    '#2196F3'),  # Blue (expansion)
    'cs_8': ('New',    '#42A5F5'),
    'cs_9': ('New',    '#64B5F6'),
}

def load_data(csv_path):
    df = pd.read_csv(csv_path)
    # Fill empty target strings
    df['target'] = df['target'].fillna('None').astype(str).replace('', 'None')
    return df

def get_active_stations(df):
    """Return only stations that had at least 1 car in queue."""
    stations = [c.replace('_queue', '') for c in df.columns if '_queue' in c]
    step_df = df.drop_duplicates(subset=['timestep']).sort_values('timestep')
    active = [s for s in stations if step_df[f'{s}_queue'].max() > 0]
    # Also keep new stations that were "active" but got 0 traffic (for comparison)
    inactive_new = [s for s in stations if s not in active and s in ('cs_7', 'cs_8', 'cs_9')]
    return active, inactive_new, step_df

def compute_true_wait_times(df):
    """
    Correct wait time calculation:
    Wait = time from FIRST commit to a station until FIRST charging step.
    If never charged, wait = time from commit until simulation end.
    If never committed, wait = 0.
    """
    ev_stats = {}
    for ev_id in df['ev_id'].unique():
        ev_data = df[df['ev_id'] == ev_id].sort_values('timestep')
        
        # Find first commit timestep
        committed = ev_data[ev_data['target'].astype(str) != 'None']
        if committed.empty:
            ev_stats[ev_id] = {
                'commit_time': None, 'charge_start': None,
                'true_wait_s': 0, 'charge_time_s': 0,
                'did_charge': False, 'final_battery': ev_data.iloc[-1]['battery'],
                'target_station': 'None', 'ev_type': 'HOTSPOT' if '_HOTSPOT_' in ev_id else 'BACKGROUND'
            }
            continue
        
        commit_time = committed.iloc[0]['timestep']
        target_station = committed.iloc[0]['target']
        
        # Find first charging step
        charging = ev_data[ev_data['status'] == 'charging']
        if not charging.empty:
            charge_start = charging.iloc[0]['timestep']
            charge_end = charging.iloc[-1]['timestep']
            true_wait = max(0, charge_start - commit_time)
            charge_duration = charge_end - charge_start
        else:
            charge_start = None
            true_wait = ev_data.iloc[-1]['timestep'] - commit_time
            charge_duration = 0
        
        ev_stats[ev_id] = {
            'commit_time': commit_time,
            'charge_start': charge_start,
            'true_wait_s': true_wait,
            'charge_time_s': charge_duration,
            'did_charge': not charging.empty,
            'final_battery': ev_data.iloc[-1]['battery'],
            'target_station': target_station,
            'ev_type': 'HOTSPOT' if '_HOTSPOT_' in ev_id else 'BACKGROUND'
        }
    
    return pd.DataFrame.from_dict(ev_stats, orient='index')


# ============================================================
# FIGURE 1: Queue Dynamics by Load Tier (Subplots)
# ============================================================
def fig1_queue_by_tier(step_df, active_stations, run_name, output_dir):
    """Three-panel subplot: High / Medium / Low+New queues over time."""
    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    time_hours = step_df['timestep'] / 3600.0

    tier_groups = {'High Load': [], 'Medium Load': [], 'Low Load / Expansion': []}
    for s in active_stations:
        tier, color = STATION_TIERS.get(s, ('Unknown', 'gray'))
        if tier == 'High':
            tier_groups['High Load'].append((s, color))
        elif tier == 'Medium':
            tier_groups['Medium Load'].append((s, color))
        else:
            tier_groups['Low Load / Expansion'].append((s, color))

    for ax, (tier_name, stations) in zip(axes, tier_groups.items()):
        for sid, color in stations:
            ax.plot(time_hours, step_df[f'{sid}_queue'], label=sid, color=color, linewidth=1.2, alpha=0.85)
        ax.set_ylabel('Queue Length')
        ax.set_title(tier_name, fontweight='bold', fontsize=11)
        ax.legend(loc='upper right', framealpha=0.9, fontsize=9)
        ax.set_ylim(bottom=0)
    
    axes[-1].set_xlabel('Simulation Time (hours)')
    fig.suptitle(f'Fig. 1: Station Queue Dynamics by Load Tier — {run_name}', fontsize=14, fontweight='bold')
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    path = os.path.join(output_dir, f'{run_name}_Fig1_queue_tiers.png')
    plt.savefig(path)
    plt.close()
    print(f"  [Fig 1] Saved: {path}")
    return path


# ============================================================
# FIGURE 2: Station Utilization Bar Chart (Color-coded by tier)
# ============================================================
def fig2_utilization_bar(step_df, active_stations, run_name, output_dir):
    """Horizontal bar chart with tier-colored utilization rates."""
    util = {}
    for s in active_stations:
        busy = (step_df[f'{s}_queue'] > 0).sum()
        util[s] = (busy / len(step_df)) * 100.0

    stations_sorted = sorted(util.keys(), key=lambda s: util[s], reverse=True)
    colors = [STATION_TIERS.get(s, ('?', '#999'))[1] for s in stations_sorted]
    values = [util[s] for s in stations_sorted]

    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.barh(stations_sorted, values, color=colors, edgecolor='white', linewidth=0.5)
    ax.set_xlabel('Utilization (%)')
    ax.set_title(f'Fig. 2: Station Utilization by Tier — {run_name}', fontweight='bold')
    ax.invert_yaxis()
    ax.set_xlim(0, 100)

    # Add tier labels
    for bar, s in zip(bars, stations_sorted):
        tier = STATION_TIERS.get(s, ('?',))[0]
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height()/2,
                f'{util[s]:.1f}% ({tier})', va='center', fontsize=9)

    plt.tight_layout()
    path = os.path.join(output_dir, f'{run_name}_Fig2_utilization.png')
    plt.savefig(path)
    plt.close()
    print(f"  [Fig 2] Saved: {path}")
    return path, util


# ============================================================
# FIGURE 3: Corrected Wait Time Distribution
# ============================================================
def fig3_wait_distribution(stats_df, run_name, output_dir):
    """Histogram + CDF of TRUE wait times (commit → charge start)."""
    # Filter to only vehicles that actually committed
    committed = stats_df[stats_df['true_wait_s'] > 0].copy()
    if committed.empty:
        print("  [Fig 3] No committed vehicles found, skipping.")
        return None

    wait_min = committed['true_wait_s'] / 60.0

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    # Left: Histogram
    ax1.hist(wait_min, bins=15, color='#7B1FA2', alpha=0.75, edgecolor='white')
    ax1.axvline(wait_min.mean(), color='red', linestyle='--', linewidth=1.5, label=f'Mean: {wait_min.mean():.1f} min')
    ax1.axvline(wait_min.quantile(0.95), color='orange', linestyle='-.', linewidth=1.5, label=f'P95: {wait_min.quantile(0.95):.1f} min')
    ax1.set_xlabel('Wait Time (minutes)')
    ax1.set_ylabel('Number of Vehicles')
    ax1.set_title('(a) Wait Time Distribution')
    ax1.legend(fontsize=9)

    # Right: CDF
    sorted_waits = np.sort(wait_min)
    cdf = np.arange(1, len(sorted_waits) + 1) / len(sorted_waits)
    ax2.plot(sorted_waits, cdf, color='#1565C0', linewidth=2)
    ax2.axhline(0.95, color='orange', linestyle='-.', alpha=0.7, label='95th Percentile')
    ax2.axhline(0.50, color='gray', linestyle=':', alpha=0.5, label='Median')
    ax2.set_xlabel('Wait Time (minutes)')
    ax2.set_ylabel('Cumulative Probability')
    ax2.set_title('(b) Empirical CDF')
    ax2.legend(fontsize=9)

    fig.suptitle(f'Fig. 3: Vehicle Wait Time Analysis — {run_name}', fontsize=14, fontweight='bold')
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    path = os.path.join(output_dir, f'{run_name}_Fig3_wait_analysis.png')
    plt.savefig(path)
    plt.close()
    print(f"  [Fig 3] Saved: {path}")
    return path


# ============================================================
# FIGURE 4: Battery SoC Trajectory (Fleet-wide)
# ============================================================
def fig4_battery_soc(df, run_name, output_dir):
    """Average + Min + Max fleet battery with envelope."""
    bat_stats = df.groupby('timestep')['battery'].agg(['mean', 'min', 'max', 'std'])
    time_hours = bat_stats.index / 3600.0

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.fill_between(time_hours, bat_stats['min'], bat_stats['max'], alpha=0.15, color='green', label='Min–Max Range')
    ax.plot(time_hours, bat_stats['mean'], color='#2E7D32', linewidth=2, label='Fleet Mean SoC')
    ax.axhline(20, color='red', linestyle='--', linewidth=1.5, label='Critical Threshold (20%)')
    
    ax.set_xlabel('Simulation Time (hours)')
    ax.set_ylabel('Battery State of Charge (%)')
    ax.set_title(f'Fig. 4: Fleet Battery Health — {run_name}', fontweight='bold')
    ax.set_ylim(0, 105)
    ax.legend(loc='lower right')
    
    plt.tight_layout()
    path = os.path.join(output_dir, f'{run_name}_Fig4_battery.png')
    plt.savefig(path)
    plt.close()
    print(f"  [Fig 4] Saved: {path}")
    return path


# ============================================================
# FIGURE 5: Hotspot Formation (Worst Station Deep-Dive)
# ============================================================
def fig5_hotspot_detail(step_df, active_stations, run_name, output_dir):
    """Time-series of the worst-performing station with annotations."""
    worst = max(active_stations, key=lambda s: step_df[f'{s}_queue'].max())
    q = step_df[f'{worst}_queue']
    time_hours = step_df['timestep'] / 3600.0

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.fill_between(time_hours, q, alpha=0.2, color='#D32F2F')
    ax.plot(time_hours, q, color='#D32F2F', linewidth=1.5)

    peak_idx = q.idxmax()
    peak_time = step_df.loc[peak_idx, 'timestep'] / 3600.0
    peak_val = q.max()
    ax.annotate(f'Peak: {int(peak_val)} vehicles\n@ {peak_time:.2f}h',
                xy=(peak_time, peak_val), xytext=(peak_time + 0.3, peak_val + 0.5),
                arrowprops=dict(arrowstyle='->', color='black'),
                fontsize=10, fontweight='bold', color='#B71C1C')

    avg_q = q.mean()
    ax.axhline(avg_q, color='#FF8F00', linestyle='--', linewidth=1, label=f'Avg Queue: {avg_q:.2f}')
    
    ax.set_xlabel('Simulation Time (hours)')
    ax.set_ylabel('Queue Length')
    ax.set_title(f'Fig. 5: Hotspot Formation Detail — {worst}', fontweight='bold')
    ax.legend()
    ax.set_ylim(bottom=0)
    
    plt.tight_layout()
    path = os.path.join(output_dir, f'{run_name}_Fig5_hotspot.png')
    plt.savefig(path)
    plt.close()
    print(f"  [Fig 5] Saved: {path}")
    return path, worst, peak_val, avg_q


# ============================================================
# FIGURE 6: Per-Station Service Breakdown (Stacked Bar)
# ============================================================
def fig6_service_breakdown(stats_df, active_stations, run_name, output_dir):
    """How many vehicles each station served, split by vehicle type."""
    committed_evs = stats_df[stats_df['target_station'] != 'None']
    
    data = {'Station': [], 'Hotspot': [], 'Background': []}
    for s in active_stations:
        station_evs = committed_evs[committed_evs['target_station'] == s]
        data['Station'].append(s)
        data['Hotspot'].append((station_evs['ev_type'] == 'HOTSPOT').sum())
        data['Background'].append((station_evs['ev_type'] == 'BACKGROUND').sum())
    
    svc_df = pd.DataFrame(data).set_index('Station')
    
    fig, ax = plt.subplots(figsize=(8, 5))
    svc_df.plot(kind='bar', stacked=True, ax=ax, color=['#EF6C00', '#1565C0'], edgecolor='white')
    ax.set_xlabel('Charging Station')
    ax.set_ylabel('Vehicles Served')
    ax.set_title(f'Fig. 6: Service Breakdown by Vehicle Type — {run_name}', fontweight='bold')
    ax.legend(title='Vehicle Type')
    plt.xticks(rotation=0)
    
    plt.tight_layout()
    path = os.path.join(output_dir, f'{run_name}_Fig6_service.png')
    plt.savefig(path)
    plt.close()
    print(f"  [Fig 6] Saved: {path}")
    return path


# ============================================================
# REPORT GENERATOR
# ============================================================
def generate_report(run_name, output_dir, stats_df, util_data, active_stations, 
                    worst_station, peak_queue, avg_queue, fig_paths, step_df):
    """Generate a Springer-style Markdown report with corrected metrics."""
    
    committed = stats_df[stats_df['true_wait_s'] > 0]
    total_evs = len(stats_df)
    charged = stats_df['did_charge'].sum()
    
    avg_wait = committed['true_wait_s'].mean() if not committed.empty else 0
    p95_wait = committed['true_wait_s'].quantile(0.95) if not committed.empty else 0
    max_wait = committed['true_wait_s'].max() if not committed.empty else 0
    median_wait = committed['true_wait_s'].median() if not committed.empty else 0
    crit_battery = (stats_df['final_battery'] < 10).sum()
    
    # Gini coefficient
    waits = committed['true_wait_s'].values
    if len(waits) > 1:
        sorted_w = np.sort(waits)
        n = len(sorted_w)
        gini = (2 * np.sum((np.arange(1, n+1)) * sorted_w) - (n + 1) * np.sum(sorted_w)) / (n * np.sum(sorted_w))
    else:
        gini = 0

    report = f"""# Research Study Report: {run_name}
*Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")} | Methodology: NHPP + MARL (Q-Learning)*

---

## 1. Experimental Setup
- **Simulation Duration**: 15,000 steps (4.17 hours)
- **Demand Model**: Non-Homogeneous Poisson Process (NHPP), λ derived from 2019 ACN dataset
- **Fleet Size**: {total_evs} electric vehicles (10 background + targeted hotspot arrivals)
- **Battery Config**: 15 kWh capacity, 25 kW constant drain (~36 min autonomy)
- **Agent Policy**: ε-greedy Q-Learning (ε = 0.0, exploitation-only)

## 2. Key Performance Indicators

| Metric | Value | Interpretation |
|:---|:---|:---|
| Charging Success Rate | **{charged}/{total_evs} ({charged/total_evs*100:.1f}%)** | Fraction of fleet that completed a charge |
| Mean Wait Time | **{avg_wait:.0f}s ({avg_wait/60:.1f} min)** | Avg time from station commit to charge start |
| Median Wait Time | **{median_wait:.0f}s ({median_wait/60:.1f} min)** | More robust central tendency measure |
| P95 Wait Time | **{p95_wait:.0f}s ({p95_wait/60:.1f} min)** | Worst-case experience for 95% of drivers |
| Max Wait Time | **{max_wait:.0f}s ({max_wait/60:.1f} min)** | Absolute worst case |
| Gini Coefficient | **{gini:.3f}** | Wait time inequality (0=equal, 1=max inequality) |
| Critical Battery (< 10%) | **{crit_battery} vehicles** | Fleet energy safety margin |

## 3. Station-Level Analysis

| Station | Tier | Cars Served | Avg Queue | Peak Queue | Utilization |
|:---|:---|:---|:---|:---|:---|
"""
    for s in active_stations:
        tier = STATION_TIERS.get(s, ('?',))[0]
        served = len(stats_df[stats_df['target_station'] == s])
        s_avg_q = step_df[f'{s}_queue'].mean()
        s_max_q = int(step_df[f'{s}_queue'].max())
        s_util = util_data.get(s, 0)
        report += f"| {s} | {tier} | {served} | {s_avg_q:.2f} | {s_max_q} | {s_util:.1f}% |\n"

    report += f"""
**Worst Bottleneck**: `{worst_station}` with peak queue of **{int(peak_queue)}** vehicles (avg: {avg_queue:.2f})

## 4. Figures

### Fig. 1: Queue Dynamics by Load Tier
Stations separated into High/Medium/Low panels for readability.
![Fig 1]({os.path.basename(fig_paths.get('fig1', ''))})

### Fig. 2: Station Utilization
Horizontal bar chart, color-coded by ACN-derived load tier.
![Fig 2]({os.path.basename(fig_paths.get('fig2', ''))})

### Fig. 3: Wait Time Analysis
(a) Histogram with mean and P95 markers. (b) Empirical CDF.
![Fig 3]({os.path.basename(fig_paths.get('fig3', ''))})

### Fig. 4: Fleet Battery Health
Mean SoC trajectory with min-max envelope.
![Fig 4]({os.path.basename(fig_paths.get('fig4', ''))})

### Fig. 5: Hotspot Formation Detail
Deep-dive into the worst station's queue evolution.
![Fig 5]({os.path.basename(fig_paths.get('fig5', ''))})

### Fig. 6: Service Breakdown
Vehicles served per station, split by Hotspot vs. Background type.
![Fig 6]({os.path.basename(fig_paths.get('fig6', ''))})

## 5. Statistical Summary
- **Wait Time Distribution**: Mean={avg_wait/60:.1f}min, Median={median_wait/60:.1f}min, P95={p95_wait/60:.1f}min
- **Gini Coefficient**: {gini:.3f} — {"High inequality: some vehicles wait significantly longer" if gini > 0.3 else "Moderate fairness across the fleet"}
- **Utilization Spread**: {max(util_data.values()):.1f}% (highest) vs {min(v for v in util_data.values() if v > 0):.1f}% (lowest active)

---
*Source: SUMO + TraCI simulation | Dataset: ACN-Data 2019 (Caltech + JPL) | Agent: Q-Learning MARL*
"""

    report_path = os.path.join(output_dir, f'{run_name}_Research_Report.md')
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"  [Report] Saved: {report_path}")
    return report_path


# ============================================================
# MAIN
# ============================================================
def main():
    csv_path = sys.argv[1] if len(sys.argv) > 1 else ""
    
    if not csv_path or not os.path.exists(csv_path):
        # Auto-detect latest log
        log_dir = 'logs'
        if not os.path.exists(log_dir):
            print(f"Error: logs directory '{log_dir}' not found.")
            sys.exit(1)
            
        csvs = sorted([f for f in os.listdir(log_dir) if f.startswith('simulation_log') and f.endswith('.csv')])
        if not csvs:
            if csv_path:
                print(f"Provided path '{csv_path}' does not exist and no fallback logs found.")
            else:
                print("No simulation logs found in logs/")
            sys.exit(1)
            
        csv_path = os.path.join(log_dir, csvs[-1])
        print(f"[Auto] Using latest log: {csv_path}")
    
    run_name = sys.argv[2] if len(sys.argv) > 2 else 'Study'
    output_dir = 'results'
    os.makedirs(output_dir, exist_ok=True)

    print(f"\n{'='*60}")
    print(f"  SPRINGER-QUALITY RESEARCH PLOT GENERATOR")
    print(f"  Run: {run_name} | Log: {csv_path}")
    print(f"{'='*60}\n")

    # Load
    df = load_data(csv_path)
    active_stations, inactive_new, step_df = get_active_stations(df)
    stats_df = compute_true_wait_times(df)
    
    print(f"  Fleet: {len(stats_df)} vehicles | Active Stations: {active_stations}")
    print(f"  Charged: {stats_df['did_charge'].sum()} | Mean True Wait: {stats_df['true_wait_s'].mean():.0f}s\n")

    # Generate all figures
    fig_paths = {}
    fig_paths['fig1'] = fig1_queue_by_tier(step_df, active_stations, run_name, output_dir)
    _, util_data = fig2_utilization_bar(step_df, active_stations, run_name, output_dir)
    fig_paths['fig2'] = _
    fig_paths['fig3'] = fig3_wait_distribution(stats_df, run_name, output_dir)
    fig_paths['fig4'] = fig4_battery_soc(df, run_name, output_dir)
    fig5_result = fig5_hotspot_detail(step_df, active_stations, run_name, output_dir)
    fig_paths['fig5'] = fig5_result[0]
    worst_station, peak_q, avg_q = fig5_result[1], fig5_result[2], fig5_result[3]
    fig_paths['fig6'] = fig6_service_breakdown(stats_df, active_stations, run_name, output_dir)

    # Report
    generate_report(run_name, output_dir, stats_df, util_data, active_stations, 
                    worst_station, peak_q, avg_q, fig_paths, step_df)

    print(f"\n{'='*60}")
    print(f"  [OK] ALL FIGURES AND REPORT GENERATED SUCCESSFULLY")
    print(f"  Output: {output_dir}/")
    print(f"{'='*60}")

if __name__ == '__main__':
    main()
