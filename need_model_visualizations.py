

# pyright: reportMissingImports=false, reportMissingModuleSource=false

from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.cm import ScalarMappable
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import PathPatch
from matplotlib.path import Path as PlotPath
from IPython.display import Markdown, display
import shapefile


project = Path(__file__).resolve().parent
output_dir = project / "visualizations"
output_dir.mkdir(exist_ok=True)

tracts = pd.read_csv(
    project / "Scores" / "tract_scores.csv",
    dtype={"GEOID": "string", "County FIPS": "string"},
)
baseline = pd.read_csv(
    project / "Forecasts" / "baseline_service_estimates.csv",
    dtype={"GEOID": "string", "County FIPS": "string"},
)
forecast = pd.read_csv(
    project / "Forecasts" / "county_and_region_forecast_summary.csv",
    dtype={"identifier": "string"},
)


def require_columns(frame, columns, name):
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"{name} is missing columns: {sorted(missing)}")


require_columns(tracts, ["GEOID", "current_need", "capacity", "service_gap"], "Tract scores")
require_columns(
    baseline,
    ["GEOID", "County FIPS", "service_proxy", "service_label", "service_type", "age_group", "expected_people"],
    "Baseline",
)
require_columns(
    forecast,
    ["geography", "identifier", "months", "service_proxy", "service_label", "service_type", "age_group", "median", "p05", "p95"],
    "Forecast",
)
if tracts["GEOID"].isna().any() or tracts["GEOID"].duplicated().any():
    raise ValueError("Tract scores must have a unique, nonmissing GEOID for each tract.")
for col in ["current_need", "capacity", "service_gap"]:
    tracts[col] = pd.to_numeric(tracts[col], errors="raise")
baseline["expected_people"] = pd.to_numeric(baseline["expected_people"], errors="raise")
for col in ["months", "median", "p05", "p95"]:
    forecast[col] = pd.to_numeric(forecast[col], errors="raise")


def show_plot(fig, filename, interpretation):
    fig.tight_layout()
    fig.savefig(output_dir / filename, dpi=180, bbox_inches="tight")
    plt.show()
    plt.close(fig)
    display(Markdown("**Interpretation:** " + interpretation))


display(Markdown(
    "## Model visualizations\n"
    "These plots read saved CSV outputs; they do not rerun the model. "
    "**Caution:** the notebook flags unresolved standardization and score-direction concerns. "
    "Results are model-based, not validated observations; resolve those concerns and validate "
    "the model before using these figures for funding or service decisions."
))

scored = tracts.dropna(subset=["current_need", "capacity", "service_gap"]).copy()
if scored.empty:
    raise ValueError("No tracts have complete need, capacity, and service-gap scores.")
need_median = scored["current_need"].median()
capacity_median = scored["capacity"].median()
priority = scored[
    (scored["current_need"] > need_median) & (scored["capacity"] < capacity_median)
]
missing_scores = len(tracts) - len(scored)

# 1. Negative gaps are valid, so color rather than marker size represents the gap.
fig, ax = plt.subplots(figsize=(9, 7))
points = ax.scatter(
    scored["capacity"], scored["current_need"], c=scored["service_gap"],
    cmap="RdYlGn_r", s=75, edgecolors="white",
)
ax.axhline(need_median, color="black", linestyle="--", linewidth=1)
ax.axvline(capacity_median, color="black", linestyle="--", linewidth=1)
ax.set(
    title="Tract need versus capacity",
    xlabel="Capacity score (higher = more capacity)",
    ylabel="Current need score (higher = more need)",
)
fig.colorbar(points, ax=ax, label="Service gap (need minus capacity)")
show_plot(
    fig, "01_need_vs_capacity.png",
    f"Dashed lines are medians among {len(scored)} complete tracts. "
    f"{len(priority)} tracts are strictly above the need median and below the capacity median "
    f"(upper left); they are relative candidates for further investigation. "
    f"{missing_scores} incomplete tracts are excluded. The gap is a relative score, "
    "not a count of unmet patients.",
)

# 2. Map all matched tracts, including those without a gap score.
shape_path = project / "tl_2025_31_tract (1)" / "tl_2025_31_tract.shp"
if not shape_path.exists():
    raise FileNotFoundError(f"Tract shapefile not found: {shape_path}")
gap_by_tract = tracts.set_index("GEOID")["service_gap"]
limit = max(float(np.max(np.abs(scored["service_gap"]))), 1e-12)
norm = TwoSlopeNorm(vmin=-limit, vcenter=0, vmax=limit)
cmap = plt.get_cmap("RdBu_r")
fig, ax = plt.subplots(figsize=(12, 6))
matched = set()
tract_labels = {}
county_names = {
    "007": "Banner", "013": "Box Butte", "033": "Cheyenne", "045": "Dawes",
    "049": "Deuel", "069": "Garden", "105": "Kimball", "123": "Morrill",
    "157": "Scotts Bluff", "161": "Sheridan", "165": "Sioux",
}
with shapefile.Reader(str(shape_path)) as reader:
    for record in reader.iterShapeRecords():
        record_data = record.record.as_dict()
        geoid = str(record_data["GEOID"]).strip().zfill(11)
        if geoid not in gap_by_tract.index:
            continue
        matched.add(geoid)
        county_fips = str(record_data["COUNTYFP"]).zfill(3)
        county_name = county_names.get(county_fips, f"County FIPS {county_fips}")
        tract_name = record_data.get("NAMELSAD")
        if not tract_name:
            tract_name = f"Census Tract {record_data.get('NAME', geoid[-6:])}"
        tract_labels[geoid] = f"{county_name} County — {tract_name}"
        shape = record.shape
        vertices, codes = [], []
        starts = list(shape.parts) + [len(shape.points)]
        for start, end in zip(starts[:-1], starts[1:]):
            ring = shape.points[start:end]
            if len(ring) < 3:
                continue
            vertices.extend(ring + [ring[0]])
            codes.extend(
                [PlotPath.MOVETO] + [PlotPath.LINETO] * (len(ring) - 1) + [PlotPath.CLOSEPOLY]
            )
        value = gap_by_tract.loc[geoid]
        if vertices:
            ax.add_patch(PathPatch(
                PlotPath(vertices, codes),
                facecolor="lightgrey" if pd.isna(value) else cmap(norm(value)),
                edgecolor="black", linewidth=0.4,
            ))
input_geoids = set(
    tracts["GEOID"].astype("string").str.strip().str.zfill(11).dropna()
)
unmatched = input_geoids - matched
if unmatched:
    print(f"Warning: {len(unmatched)} tract GEOIDs not found in the shapefile: {sorted(unmatched)}")
if not matched:
    raise ValueError("No tract GEOIDs matched the shapefile.")
ax.autoscale_view()
ax.set_aspect(1 / np.cos(np.deg2rad(41.8)))
ax.set(title="Panhandle tract service-gap scores", xlabel="Longitude", ylabel="Latitude")
fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=ax, label="Service gap")
show_plot(
    fig, "02_priority_map.png",
    f"Red indicates a larger need-minus-capacity score, blue a smaller score, "
    f"and gray a missing gap (not zero). {len(matched)} of {len(tracts)} input tracts "
    "matched the shapefile. The map does not show service locations or travel times.",
)

# 3. Top 20 available gaps.
top = scored.nlargest(20, "service_gap").sort_values("service_gap")
top_labels = top["GEOID"].map(
    lambda geoid: tract_labels.get(geoid, f"County unavailable — Tract {geoid[-6:]}")
)
fig, ax = plt.subplots(figsize=(10, max(5, len(top) * 0.32)))
ax.barh(top_labels, top["service_gap"], color="indianred")
ax.axvline(0, color="black", linewidth=0.8)
ax.set(title="Highest tract service-gap scores", xlabel="Service gap (need minus capacity)", ylabel="Tract GEOID")
show_plot(
    fig, "03_top_tract_gaps.png",
    f"Tract {top.iloc[-1]['GEOID']} has the highest available gap ({top.iloc[-1]['service_gap']:.2f}). "
    f"The ranking includes up to 20 complete tracts, even if some gaps are negative; "
    f"{missing_scores} incomplete tracts are omitted.",
)

# 4. Higher capacity has a different interpretation from higher need or gap.
heat = scored.set_index("GEOID")[["current_need", "capacity", "service_gap"]].sort_values(
    "service_gap", ascending=False
)
heat_labels = [
    tract_labels.get(geoid, f"County unavailable — Tract {geoid[-6:]}")
    for geoid in heat.index
]
heat_limit = max(float(np.abs(heat.to_numpy()).max()), 1e-12)
fig, ax = plt.subplots(figsize=(8, max(6, len(heat) * 0.3)))
image = ax.imshow(heat.to_numpy(), aspect="auto", cmap="RdBu_r", vmin=-heat_limit, vmax=heat_limit)
ax.set_xticks(range(len(heat.columns)), ["Current need", "Capacity", "Service gap"], rotation=30, ha="right")
ax.set_yticks(range(len(heat)), heat_labels)
ax.set_title("Tract score patterns (sorted by gap)")
fig.colorbar(image, ax=ax, label="Score")
show_plot(
    fig, "04_score_heatmap.png",
    "Red means a higher numeric score and blue a lower one. Higher need and gap indicate "
    "greater relative need, but higher capacity is favorable. These composite scores are not percentages.",
)

# 5. Show derived service estimates separately from their parent need populations.
services = baseline[baseline["service_type"] == "derived_service"]
if services.empty:
    raise ValueError("The baseline contains no derived service estimates.")
service_totals = services.groupby("service_label")["expected_people"].sum().sort_values()
fig, ax = plt.subplots(figsize=(10, max(5, len(service_totals) * 0.4)))
ax.barh(service_totals.index, service_totals.values, color="steelblue")
ax.set(title="Estimated baseline service users by service", xlabel="Estimated people", ylabel="")
show_plot(
    fig, "05_baseline_services.png",
    f"{service_totals.index[-1]} has the largest modeled baseline estimate "
    f"({service_totals.iloc[-1]:,.0f} people). Estimates use model assumptions and "
    "are not observed patient counts. People may appear in multiple services, so do not sum bars as unique people.",
)

# 6. These data have age groups but no sex breakdown, so this is not a population pyramid.
child = baseline[baseline["service_proxy"] == "developmental_support_child"]
age_order = ["0-4", "5-9", "10-14", "15-17"]
child_age = child.groupby("age_group")["expected_people"].sum(min_count=1).reindex(age_order)
if child_age.isna().any():
    raise ValueError(f"Child developmental support estimates are missing for: {child_age[child_age.isna()].index.tolist()}")
fig, ax = plt.subplots(figsize=(8, 5))
ax.barh(child_age.index, child_age.values, color="darkorange")
ax.invert_yaxis()
ax.set(title="Estimated child developmental support need by age", xlabel="Estimated people", ylabel="Age group")
show_plot(
    fig, "06_child_developmental_age.png",
    f"The largest estimated count is age {child_age.idxmax()} ({child_age.max():,.0f}). "
    "Counts reflect group population size as well as modeled need; they are not prevalence rates, "
    "diagnoses, or observed service use.",
)

# 7. Missing county/service combinations remain missing instead of being treated as zero.
county_heat = services.groupby(["County FIPS", "service_label"])["expected_people"].sum(min_count=1).unstack()
fig, ax = plt.subplots(figsize=(max(11, len(county_heat.columns) * 0.9), max(5, len(county_heat) * 0.4)))
image = ax.imshow(county_heat.to_numpy(), aspect="auto", cmap="YlOrRd")
ax.set_xticks(range(len(county_heat.columns)), county_heat.columns, rotation=45, ha="right")
ax.set_yticks(range(len(county_heat.index)), county_heat.index)
ax.set(title="Estimated baseline service users by county", ylabel="County FIPS")
fig.colorbar(image, ax=ax, label="Estimated people")
largest_county, largest_service = county_heat.stack().idxmax()
show_plot(
    fig, "07_county_service_heatmap.png",
    f"The largest displayed county-service estimate is {largest_service} in FIPS {largest_county} "
    f"({county_heat.loc[largest_county, largest_service]:,.0f}). Larger counties may have larger counts "
    "because of population size. Compare rates separately before inferring relative need; blank cells are missing.",
)

# Forecast percentiles are reported per age group. Marginal percentiles cannot be summed.
forecast_age_group = "45-64"
forecast_region = forecast[
    (forecast["geography"] == "region")
    & (forecast["identifier"] == "panhandle")
    & (forecast["age_group"] == forecast_age_group)
].copy()
if forecast_region.empty:
    raise ValueError(f"No panhandle forecast rows for age {forecast_age_group}.")
if forecast_region.duplicated(["months", "service_proxy"]).any():
    raise ValueError("Duplicate regional forecast rows for the selected age group.")

fan = forecast_region[forecast_region["service_proxy"] == "physical_therapy"].sort_values("months")
if fan.empty or fan[["months", "median", "p05", "p95"]].isna().any().any():
    raise ValueError("Physical therapy forecast is missing or incomplete for the selected age group.")
fig, ax = plt.subplots(figsize=(10, 6))
ax.fill_between(
    fan["months"].to_numpy(dtype=float), fan["p05"].to_numpy(dtype=float),
    fan["p95"].to_numpy(dtype=float), alpha=0.3, color="cornflowerblue", label="5th–95th simulation percentiles",
)
ax.plot(fan["months"], fan["median"], color="navy", linewidth=2.5, label="Median")
ax.set(title=f"Regional physical therapy forecast: ages {forecast_age_group}", xlabel="Months ahead", ylabel="Estimated people")
ax.legend()
last = fan.iloc[-1]
show_plot(
    fig, "08_forecast_fan.png",
    f"At {last['months']:g} months, the simulated median is {last['median']:,.0f} people "
    f"and the 5th–95th percentile range is {last['p05']:,.0f}–{last['p95']:,.0f}. "
    "This interval reflects modeled simulation assumptions, not a validated guarantee of future demand.",
)

# 9. Compare the same age group and geography for each service.
comparison_services = ["physical_therapy", "occupational_therapy", "counseling"]
fig, ax = plt.subplots(figsize=(10, 6))
for service in comparison_services:
    subset = forecast_region[forecast_region["service_proxy"] == service].sort_values("months")
    if subset.empty or subset["median"].isna().any():
        raise ValueError(f"Missing median forecast for {service}, age {forecast_age_group}.")
    ax.plot(subset["months"], subset["median"], label=subset["service_label"].iloc[0])
ax.set(title=f"Regional service forecasts: ages {forecast_age_group}", xlabel="Months ahead", ylabel="Median estimated people")
ax.legend()
show_plot(
    fig, "09_service_forecast_comparison.png",
    "Lines compare modeled median counts in the same age group, not growth rates. "
    "Different service assumptions and overlapping users mean the lines should not be added as unique people.",
)

# 10. Compare interval widths at the same geography, age, and horizon.
uncertainty = forecast_region[
    (forecast_region["months"] == 60) & (forecast_region["service_type"] == "derived_service")
].copy()
if uncertainty.empty or uncertainty[["p05", "p95"]].isna().any().any():
    raise ValueError(f"No complete 60-month service intervals for age {forecast_age_group}.")
uncertainty["width"] = uncertainty["p95"] - uncertainty["p05"]
if (uncertainty["width"] < 0).any():
    raise ValueError("A forecast has p95 below p05.")
uncertainty = uncertainty.sort_values("width")
fig, ax = plt.subplots(figsize=(10, max(5, len(uncertainty) * 0.4)))
ax.barh(uncertainty["service_label"], uncertainty["width"], color="darkred")
ax.set(
    title=f"Regional 60-month forecast interval widths: ages {forecast_age_group}",
    xlabel="Estimated people (p95 minus p05)", ylabel="",
)
show_plot(
    fig, "10_forecast_uncertainty.png",
    f"{uncertainty.iloc[-1]['service_label']} has the widest absolute interval "
    f"({uncertainty.iloc[-1]['width']:,.0f} people). Absolute width depends on the scale "
    "of each service and does not by itself establish which forecast is most uncertain proportionally.",
)
print(f"Saved figures to {output_dir.resolve()}")
