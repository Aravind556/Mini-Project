
# --------------------------------------------------------------------------------
# FINAL SELECTED STATIONS (REFINED SELECTION)
# --------------------------------------------------------------------------------
# Based on REFINED statistical analysis:
# - Hourly counts normalized by total days -> Lambda_h
# - PAR filtered for stations with > 50 sessions (to remove noise)
# - Low-load stations filtered for > 10 sessions (to avoid ghost stations)
# - Output includes Mean Duration AND Std Duration for Normal Distribution sampling
#
# High-load (Congestion hotspots):
# 1. 1-1-178-824 (JPL) - PAR: 11.3 | Peak Rate: 0.56 cars/hr
# 2. 1-1-193-816 (JPL) - PAR: 11.1 | Peak Rate: 0.54 cars/hr
# 3. 1-1-193-820 (JPL) - PAR: 10.8 | Peak Rate: 0.57 cars/hr
#
# Medium-load (Nominal infrastructure):
# 4. 1-1-179-813 (JPL) - Median Util | Peak Rate: 0.44 cars/hr
# 5. 1-1-191-808 (JPL) - Median Util | Peak Rate: 0.40 cars/hr
# 6. 1-1-191-786 (JPL) - Median Util | Peak Rate: 0.53 cars/hr
#
# Low-load (Underutilized capacity):
# 7. 2-39-130-564 (Caltech) - Total Sessions: 10 | Mean Dur: 2.25h
# 8. 2-39-128-562 (Caltech) - Total Sessions: 10 | Mean Dur: 3.27h
# --------------------------------------------------------------------------------

SELECTED_STATIONS = [
    '1-1-178-824',
    '1-1-193-816',
    '1-1-193-820',
    '1-1-179-813',
    '1-1-191-808',
    '1-1-191-786',
    '2-39-130-564',
    '2-39-128-562'
]

# --------------------------------------------------------------------------------
# ANALYSIS SCRIPT (Used to generate the above selection)
# --------------------------------------------------------------------------------

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

def extract_cluster(station_id):
    # Heuristic: use the prefix of the station ID as a cluster proxy
    # Example: '2-39-79-379' -> '2-39-79'
    parts = str(station_id).split('-')
    if len(parts) > 1:
        return "-".join(parts[:-1])
    return station_id

def pick_diverse_stations(candidates_df, n_needed):
    """
    Selects n_needed stations from candidates_df prioritizing:
    1. Site diversity (Caltech vs JPL)
    2. Cluster diversity (distinct prefixes)
    3. Order in the candidates dataframe (assumed sorted by priority)
    """
    selected_indices = []
    selected_clusters = set()
    site_counts = {}
    
    # Iterate through candidates
    for idx, row in candidates_df.iterrows():
        if len(selected_indices) >= n_needed:
            break
            
        cluster = row['cluster_proxy']
        site = row['site']
        
        # Soft constraints
        # 1. Try to avoid same cluster if possible
        if cluster in selected_clusters and len(selected_indices) < n_needed - 1:
            # Skip if we can find another one, unless we are desperate (handled by fallback)
            continue
            
        selected_indices.append(idx)
        selected_clusters.add(cluster)
        site_counts[site] = site_counts.get(site, 0) + 1
        
    # Fallback: if we didn't get enough due to strict filtering, fill from the top of remaining
    if len(selected_indices) < n_needed:
        remaining_candidates = candidates_df.loc[~candidates_df.index.isin(selected_indices)]
        needed = n_needed - len(selected_indices)
        selected_indices.extend(remaining_candidates.head(needed).index.tolist())
        
    return candidates_df.loc[selected_indices]

def main():
    print("Loading data...")
    try:
        df = pd.read_csv("cleaned_acn_data.csv")
    except FileNotFoundError:
        print("Error: cleaned_acn_data.csv not found.")
        return

    # Preprocessing
    df['start_time'] = pd.to_datetime(df['start_time'])
    # Ensure active_duration is numeric
    df['active_duration_hours'] = pd.to_numeric(df['active_duration_sec'], errors='coerce') / 3600.0
    
    # Extract Cluster Proxy for diversity check later
    df['cluster_proxy'] = df['station_id'].apply(extract_cluster)

    # 1. Compute Metrics
    # Total days
    total_days = (df['start_time'].max() - df['start_time'].min()).days
    if total_days < 1: total_days = 1
    
    # Group by station
    # We aggregate cluster_proxy and site using 'first' assuming they are constant for a station
    station_metrics = df.groupby('station_id').agg(
        total_sessions=('start_time', 'count'),
        mean_duration=('active_duration_hours', 'mean'),
        std_duration=('active_duration_hours', 'std'),
        site=('site', 'first'),
        cluster_proxy=('cluster_proxy', 'first')
    )
    
    station_metrics['avg_daily_sessions'] = station_metrics['total_sessions'] / total_days
    
    # Compute Hourly Arrival Rates (Lambda_h)
    df['hour'] = df['start_time'].dt.hour
    # Count sessions per station per hour
    hourly_counts = df.groupby(['station_id', 'hour']).size().unstack(fill_value=0)
    
    # Ensure all 24 hours
    for h in range(24):
        if h not in hourly_counts.columns:
            hourly_counts[h] = 0
            
    # Normalize hourly counts by total_days to get Avg Arrivals per Hour (Lambda_h)
    hourly_rates = hourly_counts / total_days
    
    # Calculate PAR
    # row.max() is peak hourly rate
    # row.mean() is average hourly rate
    # Filter: PAR is only valid for stations with sufficient data (e.g. > 50 sessions)
    # scaling factor to avoid noise for low session counts
    valid_par_stations = station_metrics[station_metrics['total_sessions'] >= 50].index
    
    station_metrics['par'] = 0.0 # Default
    
    par_values = hourly_rates.loc[valid_par_stations].apply(
        lambda row: row.max() / row.mean() if row.mean() > 0 else 0, axis=1
    )
    station_metrics.loc[valid_par_stations, 'par'] = par_values

    # 2. Rank by Utilization
    station_metrics = station_metrics.sort_values('avg_daily_sessions', ascending=False)
    
    # 3. Split into Quantiles
    n = len(station_metrics)
    high_cutoff = int(n * 0.2)
    low_cutoff = int(n * 0.8)
    
    high_load_group = station_metrics.iloc[:high_cutoff].copy()
    medium_load_group = station_metrics.iloc[high_cutoff:low_cutoff].copy()
    low_load_group = station_metrics.iloc[low_cutoff:].copy()

    # 4. Selection
    
    # High Load Selection (3 stations)
    # Sort by PAR descending using valid PAR stations matches
    high_candidates = high_load_group[high_load_group.index.isin(valid_par_stations)].sort_values('par', ascending=False)
    selected_high = pick_diverse_stations(high_candidates, 3)
    selected_high['category'] = 'High-load'
    selected_high['reason'] = 'Congestion hotspot (High PAR)'

    # Medium Load Selection (3 stations)
    # Around median utilization
    med_idx = len(medium_load_group) // 2
    window_size = 10
    start = max(0, med_idx - window_size)
    end = min(len(medium_load_group), med_idx + window_size)
    medium_candidates = medium_load_group.iloc[start:end] 
    medium_candidates = medium_candidates.sample(frac=1, random_state=42)
    selected_medium = pick_diverse_stations(medium_candidates, 3)
    selected_medium['category'] = 'Medium-load'
    selected_medium['reason'] = 'Nominal infrastructure (Median Util)'

    # Low Load Selection (2 stations)
    # Replace extreme outliers: Filter out stations with < 10 total sessions to avoid "ghost" stations
    metric_threshold = 10
    viable_low_candidates = low_load_group[low_load_group['total_sessions'] >= metric_threshold]
    
    # If we filtered too many, relax threshold
    if len(viable_low_candidates) < 5:
         viable_low_candidates = low_load_group
         
    low_candidates = viable_low_candidates.sort_values('total_sessions', ascending=True).head(15)
    selected_low = pick_diverse_stations(low_candidates, 2)
    selected_low['category'] = 'Low-load'
    selected_low['reason'] = 'Underutilized capacity'

    # Combine
    final_selection = pd.concat([selected_high, selected_medium, selected_low])
    
    # Add simulation parameters to selection
    # We want to output the peak hourly rate as a proxy for max Lambda
    # And mean + std for duration
    final_selection['peak_lambda_h'] = hourly_rates.loc[final_selection.index].max(axis=1)

    
    # 5. Statistical Validation Plots
    plt.figure(figsize=(15, 10))
    
    # Daily Sessions Dist
    plt.subplot(2, 2, 1)
    plt.hist(station_metrics['avg_daily_sessions'], color='gray', label='All Stations', alpha=0.5, bins=20)
    plt.hist(final_selection['avg_daily_sessions'], color='red', label='Selected', alpha=0.7, bins=20)
    plt.title('Distribution of Average Daily Sessions')
    plt.legend()
    
    # PAR Dist
    plt.subplot(2, 2, 2)
    plt.hist(station_metrics['par'], color='gray', label='All Stations', alpha=0.5, bins=20)
    plt.hist(final_selection['par'], color='blue', label='Selected', alpha=0.7, bins=20)
    plt.title('Distribution of Peak-to-Average Ratio (PAR)')
    plt.legend()
    
    # Duration Dist
    plt.subplot(2, 2, 3)
    plt.hist(station_metrics['mean_duration'], color='gray', label='All Stations', alpha=0.5, bins=20)
    plt.hist(final_selection['mean_duration'], color='green', label='Selected', alpha=0.7, bins=20)
    plt.title('Distribution of Mean Charging Duration (Hours)')
    plt.legend()
    
    plt.tight_layout()
    plt.savefig('station_selection_validation_plot.png')
    
    # Output Table
    output_cols = ['category', 'site', 'avg_daily_sessions', 'par', 'mean_duration', 'std_duration', 'peak_lambda_h', 'reason']
    print("\nTARGET STATION SELECTION (Simulation Parameters):")
    print("CONFIRMED: Peak Lambda_h calculated as (Peak Hourly Count / Total Days).")
    print("Assumption: Arrivals follow a Non-Homogeneous Poisson Process with rate Lambda_h(t).")
    print("RECOMMENDATION: Charging Duration should be sampled from a TRUNCATED Normal Distribution [0, inf)")
    print("                using (Mean, Std) to prevent negative durations.")
    print("-" * 130)
    print(final_selection[output_cols].to_string(index=False))
    print("-" * 130)
    
    # Save to file
    final_selection.to_csv("selected_stations.csv")
    
    # 6. Export Hourly Profiles for Simulation
    # We need the full 24-hour vector for each selected station
    # hourly_rates dataframe has columns 0..23
    
    profiles = {}
    for station_id in final_selection.index:
        if station_id in hourly_rates.index:
            # Convert series to list
            profiles[station_id] = hourly_rates.loc[station_id].tolist()
    
    # Identify Global Peak Hour (h*)
    # Sum of hourly rates across all High-Load stations
    high_load_ids = final_selection[final_selection['category'] == 'High-load'].index
    if len(high_load_ids) > 0:
        agg_load_high = hourly_rates.loc[high_load_ids].sum()
        global_peak_hour = int(agg_load_high.idxmax())
        peak_load_val = agg_load_high.max()
    else:
        global_peak_hour = 12 # Default
        peak_load_val = 0
        
    print(f"\nGlobal Peak Hour (h*) for High-Load Stations: {global_peak_hour}:00")
    
    import json
    export_data = {
        "global_peak_hour": global_peak_hour,
        "profiles": profiles
    }
    
    with open("station_profiles.json", "w") as f:
        json.dump(export_data, f, indent=4)
    print("Full hourly profiles saved to 'station_profiles.json'")

if __name__ == "__main__":
    main()