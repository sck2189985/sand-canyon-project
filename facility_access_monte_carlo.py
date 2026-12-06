from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import multiprocessing
import os
import re
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapefile
import yaml
from matplotlib.colors import Normalize
from matplotlib.patches import PathPatch
from matplotlib.path import Path as PlotPath


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "Agg Data FINAL"
OUTPUT_DIR = ROOT / "Monte_Carlo_Facility_Need"
TRACT_SHAPEFILE = ROOT / "tl_2025_31_tract (1)" / "tl_2025_31_tract.shp"

SERVICE_MEASURES: dict[str, str | None] = {
    "Counseling": "MHLTH",
    "PT": "MOBILITY",
    "OT": "ARTHRITIS",
    "Hand therapy": "ARTHRITIS",
    "Prosthetics & orthotics": "MOBILITY",
    "Speech": None,
}
SERVICE_LABELS = {
    "Counseling": "Counseling / mental health",
    "PT": "Physical therapy",
    "OT": "Occupational therapy",
    "Hand therapy": "Hand therapy",
    "Prosthetics & orthotics": "Prosthetics & orthotics",
    "Speech": "Speech therapy",
}
PROVIDER_SERVICE_MAP = {
    "Counseling": "Counseling",
    "PT": "PT",
    "OT": "OT",
    "Hand therapy": "Hand therapy",
    "Speech": "Speech",
    "Prosthetics": "Prosthetics & orthotics",
    "Orthotics": "Prosthetics & orthotics",
    "Prosthetics & orthotics": "Prosthetics & orthotics",
}
SCENARIOS = ("Without Sand Canyon", "With Sand Canyon")
ROSTERS = ("Verified geocodes", "All eligible geocodes")
EARTH_RADIUS_MILES = 3958.7613


@dataclass(frozen=True)
class _SimulationTask:
    roster: str
    service: str
    roster_index: int
    service_index: int
    provider_distance: np.ndarray
    probabilities: np.ndarray
    is_candidate: np.ndarray
    block_tract: np.ndarray
    block_population: np.ndarray
    block_share: np.ndarray
    facility_distance: np.ndarray
    need: np.ndarray
    thresholds: tuple[float, ...]
    spillover: tuple[float, float, float]
    seed: int
    n_tracts: int


def haversine_miles(
    lat1: np.ndarray | float,
    lon1: np.ndarray | float,
    lat2: np.ndarray | float,
    lon2: np.ndarray | float,
) -> np.ndarray:
    """Return great-circle distances in miles, with NumPy broadcasting."""
    lat1_r, lon1_r, lat2_r, lon2_r = np.broadcast_arrays(
        np.radians(lat1),
        np.radians(lon1),
        np.radians(lat2),
        np.radians(lon2),
    )
    dlat = lat2_r - lat1_r
    dlon = lon2_r - lon1_r
    a = (
        np.sin(dlat / 2) ** 2
        + np.cos(lat1_r) * np.cos(lat2_r) * np.sin(dlon / 2) ** 2
    )
    a = np.clip(a, 0.0, 1.0)
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.sqrt(a))


def _read_inputs() -> dict[str, pd.DataFrame]:
    required = {
        "blocks": DATA_DIR / "Panhandle_Study_Blocks.csv",
        "providers": DATA_DIR / "Panhandle_Service_Providers.csv",
        "facilities": DATA_DIR / "Panhandle_All_Facilities.csv",
        "project": DATA_DIR / "Panhandle_Final_Project_Data.csv",
        "places": DATA_DIR / "Panhandle_PLACES_Need_Long.csv",
        "places_tract": DATA_DIR / "Panhandle_PLACES_Tract_Summary.csv",
    }
    missing = [str(path) for path in required.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Required input file(s) missing:\n" + "\n".join(missing))

    frames = {
        "blocks": pd.read_csv(
            required["blocks"], dtype={"GEOID20": str, "Tract_GEOID": str}
        ),
        "providers": pd.read_csv(required["providers"]),
        "facilities": pd.read_csv(required["facilities"]),
        "project": pd.read_csv(
            required["project"], dtype={"Tract_GEOID": str}
        ),
        "places": pd.read_csv(
            required["places"], dtype={"Tract_GEOID": str}
        ),
        "places_tract": pd.read_csv(
            required["places_tract"], dtype={"Tract_GEOID": str}
        ),
    }
    for frame_name in ("blocks", "project", "places", "places_tract"):
        frames[frame_name]["Tract_GEOID"] = (
            frames[frame_name]["Tract_GEOID"].astype(str).str.zfill(11)
        )
    return frames


def _validate_inputs(frames: dict[str, pd.DataFrame]) -> None:
    blocks = frames["blocks"]
    providers = frames["providers"]
    project = frames["project"]
    places_tract = frames["places_tract"]
    required_block_columns = {"GEOID20", "Tract_GEOID", "POP20", "lat", "lon"}
    if not required_block_columns.issubset(blocks.columns):
        raise ValueError(f"Block data are missing {required_block_columns - set(blocks.columns)}")
    if blocks["GEOID20"].duplicated().any():
        raise ValueError("Block GEOIDs must be unique.")
    if blocks[["POP20", "lat", "lon"]].isna().any().any():
        raise ValueError("Block population and coordinates must be complete.")
    if (pd.to_numeric(blocks["POP20"], errors="coerce") < 0).any():
        raise ValueError("Block population must be nonnegative.")
    if not project["Tract_GEOID"].is_unique or not places_tract["Tract_GEOID"].is_unique:
        raise ValueError("Tract-level input data must have one row per tract.")

    study_tracts = set(blocks["Tract_GEOID"])
    if study_tracts != set(project["Tract_GEOID"]):
        raise ValueError("Block and project tract coverage do not match.")
    if study_tracts != set(places_tract["Tract_GEOID"]):
        raise ValueError("Block and PLACES summary tract coverage do not match.")
    if providers[["Latitude", "Longitude"]].isna().any().any():
        raise ValueError("Provider coordinates must be resolved before simulation.")


def _load_settings() -> dict[str, Any]:
    config_path = ROOT / "weights.yaml"
    with config_path.open(encoding="utf-8") as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict):
        raise ValueError("weights.yaml must contain a YAML mapping.")
    settings = config.get("simulation", {}).get("facility_access", {})
    if not isinstance(settings, dict):
        raise ValueError("simulation.facility_access must be a YAML mapping.")
    return settings


def _prepare_need(
    frames: dict[str, pd.DataFrame],
    draws: int,
    seed: int,
    speech_prevalence: tuple[float, float, float],
    child_share: float,
    tracts: list[str],
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], np.ndarray]:
    places = frames["places"]
    places_tract = frames["places_tract"].set_index("Tract_GEOID").reindex(tracts)
    if places_tract[["Pop_Under18", "Pop_18plus"]].isna().any().any():
        raise ValueError("PLACES age-population values are missing for a study tract.")

    rng = np.random.default_rng(seed)
    case_draws: dict[str, np.ndarray] = {}
    mean_cases: dict[str, np.ndarray] = {}
    child_population = places_tract["Pop_Under18"].to_numpy(dtype=float)

    for service, measure in SERVICE_MEASURES.items():
        if measure is None:
            eligible_children = child_population * child_share
            prevalence = rng.triangular(
                *speech_prevalence, size=(draws, 1)
            )
            samples = eligible_children[None, :] * prevalence
            mean_cases[service] = eligible_children * speech_prevalence[1]
        else:
            selected = places.loc[places["MeasureId"] == measure].copy()
            columns = ["Expected_Cases", "Cases_Low", "Cases_High"]
            duplicate_values = selected.groupby("Tract_GEOID")[columns].nunique()
            if (duplicate_values > 1).any().any():
                raise ValueError(f"Conflicting duplicate PLACES records for {measure}.")
            selected = selected.drop_duplicates("Tract_GEOID")
            selected = selected.set_index("Tract_GEOID").reindex(tracts)
            if selected[columns].isna().any().any():
                raise ValueError(f"Missing PLACES condition estimates for {measure}.")
            mean = selected["Expected_Cases"].to_numpy(dtype=float)
            low = selected["Cases_Low"].to_numpy(dtype=float)
            high = selected["Cases_High"].to_numpy(dtype=float)
            if np.any(low > mean) or np.any(mean > high):
                raise ValueError(f"Invalid PLACES uncertainty bounds for {measure}.")
            standard_error = (high - low) / (2 * 1.96)
            adult_population = places_tract["Pop_18plus"].to_numpy(dtype=float)
            samples = rng.normal(mean, standard_error, size=(draws, len(tracts)))
            samples = np.clip(samples, 0, adult_population[None, :])
            mean_cases[service] = mean
        case_draws[service] = samples

    return case_draws, mean_cases, child_population


def _provider_rows(
    providers: pd.DataFrame, service: str, roster: str
) -> pd.DataFrame:
    expanded = providers.copy()
    expanded["Service_Line"] = expanded["Service_Lines"].fillna("").str.split(";")
    expanded = expanded.explode("Service_Line")
    expanded["Service_Line"] = expanded["Service_Line"].str.strip().map(
        PROVIDER_SERVICE_MAP
    )
    expanded = expanded.dropna(subset=["Service_Line"])
    expanded = expanded.loc[
        expanded["Distance_Calc_Use"].isin(["Yes", "Confirm"])
    ].copy()

    review_flag = expanded["Needs_Review"].astype(str).str.lower().isin(
        ["true", "1", "yes"]
    )
    if roster == "Verified geocodes":
        expanded = expanded.loc[
            expanded["Match_Type"].eq("Exact") & ~review_flag
        ].copy()
    elif roster != "All eligible geocodes":
        raise ValueError(f"Unknown provider roster: {roster}")

    expanded["Candidate"] = False
    service_rows = expanded.loc[expanded["Service_Line"] == service].copy()
    if service == "Hand therapy":
        candidates = expanded.loc[expanded["Service_Line"] == "OT"].copy()
        candidates["Candidate"] = True
        service_rows = pd.concat([service_rows, candidates], ignore_index=True)

    if service_rows.empty:
        return service_rows
    service_rows["Availability_Rank"] = (
        service_rows["Distance_Calc_Use"].ne("Yes").astype(int)
    )
    service_rows = service_rows.sort_values(
        ["Candidate", "Availability_Rank", "Latitude", "Longitude"]
    ).drop_duplicates(["Latitude", "Longitude"], keep="first")
    return service_rows.reset_index(drop=True)


def _nearest_distance(
    distances: np.ndarray, active: np.ndarray
) -> np.ndarray:
    if not active.any():
        return np.full(distances.shape[0], np.inf)
    return distances[:, active].min(axis=1)


def _access_gap_masks(
    nearest_without: np.ndarray, facility_distance: np.ndarray, radius: float
) -> tuple[np.ndarray, np.ndarray]:
    without = nearest_without > radius
    with_facility = np.minimum(nearest_without, facility_distance) > radius
    if np.any(with_facility & ~without):
        raise AssertionError("Adding Sand Canyon increased the access gap.")
    return without, with_facility


def _summarize(values: np.ndarray, prefix: str) -> dict[str, float]:
    return {
        f"{prefix}_Median": float(np.median(values)),
        f"{prefix}_P05": float(np.quantile(values, 0.05)),
        f"{prefix}_P95": float(np.quantile(values, 0.95)),
    }


def _build_summary(draw_results: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    group_columns = ["Provider_Roster", "Service_Line", "Radius_Miles"]
    for (roster, service, radius), group in draw_results.groupby(group_columns):
        without = group.loc[group["Scenario"] == SCENARIOS[0]].sort_values("Draw")
        with_site = group.loc[group["Scenario"] == SCENARIOS[1]].sort_values("Draw")
        if not np.array_equal(without["Draw"].to_numpy(), with_site["Draw"].to_numpy()):
            raise ValueError("Before/after Monte Carlo draws are not paired.")
        population_delta = (
            without["Uncovered_Population"].to_numpy()
            - with_site["Uncovered_Population"].to_numpy()
        )
        need_delta = (
            without["Uncovered_Need_Cases"].to_numpy()
            - with_site["Uncovered_Need_Cases"].to_numpy()
        )
        closer_population = with_site["Residents_With_Closer_Sand_Canyon"].to_numpy(
            dtype=float
        )
        miles_saved = with_site["Mean_Miles_Saved_For_Closer_Population"].to_numpy(
            dtype=float
        )
        row: dict[str, Any] = {
            "Provider_Roster": roster,
            "Service_Line": service,
            "Radius_Miles": radius,
            "Draws": len(without),
            "Alternative_Provider_Locations": int(
                with_site["Eligible_Alternative_Provider_Locations"].iloc[0]
            ),
        }
        for scenario_name, scenario_data in (
            ("Without_Sand_Canyon", without),
            ("With_Sand_Canyon", with_site),
        ):
            for source, prefix in (
                ("Uncovered_Population", "Uncovered_Population"),
                ("Uncovered_Need_Cases", "Uncovered_Need_Cases"),
                ("Pct_Need_Uncovered", "Pct_Need_Uncovered"),
            ):
                row.update(
                    {
                        f"{scenario_name}_{key}": value
                        for key, value in _summarize(
                            scenario_data[source].to_numpy(dtype=float), prefix
                        ).items()
                    }
                )
        row.update(_summarize(population_delta, "Newly_Accessible_Population"))
        row.update(_summarize(need_delta, "Newly_Accessible_Need_Cases"))
        row.update(_summarize(closer_population, "Residents_With_Closer_Sand_Canyon"))
        row.update(_summarize(miles_saved, "Mean_Miles_Saved_For_Closer_Population"))
        rows.append(row)
    return pd.DataFrame(rows).sort_values(group_columns).reset_index(drop=True)


def _build_tract_summary(
    tract_draws: dict[tuple[str, str, str], dict[str, np.ndarray]],
    tract_population: np.ndarray,
    mean_cases: dict[str, np.ndarray],
    cni: np.ndarray,
    tracts: list[str],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for (roster, service, scenario), values in tract_draws.items():
        no_site = tract_draws[(roster, service, SCENARIOS[0])]
        with_site = tract_draws[(roster, service, SCENARIOS[1])]
        for index, geoid in enumerate(tracts):
            uncovered = values["need"][:, index]
            pop_uncovered = values["population"][:, index]
            no_cases = no_site["need"][:, index]
            with_cases = with_site["need"][:, index]
            total_need = float(mean_cases[service][index])
            denominator = max(total_need, 1e-12)
            rows.append(
                {
                    "Provider_Roster": roster,
                    "Service_Line": service,
                    "Tract_GEOID": geoid,
                    "Community_Need_Index": float(cni[index]),
                    "Population_2020": float(tract_population[index]),
                    "Estimated_Need_Cases": total_need,
                    "Scenario": scenario,
                    "Mean_Uncovered_Population": float(pop_uncovered.mean()),
                    "Mean_Uncovered_Need_Cases": float(uncovered.mean()),
                    "Uncovered_Need_Cases_P05": float(np.quantile(uncovered, 0.05)),
                    "Uncovered_Need_Cases_P95": float(np.quantile(uncovered, 0.95)),
                    "Mean_Uncovered_Need_Pct": float(uncovered.mean() / denominator * 100),
                    "Mean_Newly_Accessible_Need_Cases": float(
                        (no_cases - with_cases).mean()
                    ),
                    "Newly_Accessible_Need_Cases_P05": float(
                        np.quantile(no_cases - with_cases, 0.05)
                    ),
                    "Newly_Accessible_Need_Cases_P95": float(
                        np.quantile(no_cases - with_cases, 0.95)
                    ),
                    "Mean_Newly_Accessible_Need_Pct": float(
                        (no_cases - with_cases).mean() / denominator * 100
                    ),
                }
            )
    return pd.DataFrame(rows)


def _draw_summary_figure(summary: pd.DataFrame, output_path: Path) -> None:
    selected = summary.loc[
        (summary["Provider_Roster"] == "Verified geocodes")
        & (summary["Radius_Miles"] == 30)
    ].copy()
    selected = selected.set_index("Service_Line").reindex(SERVICE_MEASURES).reset_index()
    y = np.arange(len(selected))
    panels = [
        (
            "Newly_Accessible_Population",
            "Residents moved within 30 miles",
            "Residents",
            "#1f77b4",
        ),
        (
            "Newly_Accessible_Need_Cases",
            "Need-proxy cases moved within 30 miles",
            "Estimated condition cases",
            "#d97925",
        ),
        (
            "Mean_Miles_Saved_For_Closer_Population",
            "Distance reduction among residents for whom Sand Canyon is nearer",
            "Straight-line miles saved",
            "#4b8b5a",
        ),
    ]
    fig, axes = plt.subplots(
        1, len(panels), figsize=(20, 6), constrained_layout=True
    )
    for ax, (prefix, title, xlabel, color) in zip(axes, panels):
        median = selected[f"{prefix}_Median"].to_numpy(dtype=float)
        lower = median - selected[f"{prefix}_P05"].to_numpy(dtype=float)
        upper = selected[f"{prefix}_P95"].to_numpy(dtype=float) - median
        ax.barh(y, median, color=color, alpha=0.88)
        ax.errorbar(
            median,
            y,
            xerr=np.vstack([np.maximum(lower, 0), np.maximum(upper, 0)]),
            fmt="none",
            ecolor="#222222",
            capsize=3,
            linewidth=1.2,
        )
        ax.set_yticks(y, [SERVICE_LABELS[line] for line in selected["Service_Line"]])
        ax.invert_yaxis()
        ax.set_title(title, fontsize=11, weight="bold")
        ax.set_xlabel(xlabel)
        ax.grid(axis="x", alpha=0.22)
    fig.suptitle("Modeled access improvement with Sand Canyon", fontsize=16, weight="bold")
    fig.text(
        0.5,
        -0.02,
        "Paired Monte Carlo draws; 30 straight-line miles; bars are medians, "
        "whiskers are 5th–95th simulation percentiles. Need cases are proxies, "
        "not patients or diagnoses. Main results use exact geocodes not flagged "
        "for review; provider availability remains probabilistic.",
        ha="center",
        fontsize=9,
    )
    fig.savefig(output_path, dpi=220, bbox_inches="tight")
    plt.close(fig)


def _shape_path(points: list[tuple[float, float]], parts: list[int]) -> PlotPath:
    vertices: list[tuple[float, float]] = []
    codes: list[int] = []
    starts = list(parts) + [len(points)]
    for start, end in zip(starts[:-1], starts[1:]):
        ring = points[start:end]
        if len(ring) < 3:
            continue
        vertices.extend(ring)
        vertices.append(ring[0])
        codes.extend(
            [PlotPath.MOVETO]
            + [PlotPath.LINETO] * (len(ring) - 1)
            + [PlotPath.CLOSEPOLY]
        )
    return PlotPath(vertices, codes)


def _draw_need_maps(
    tract_summary: pd.DataFrame,
    providers: pd.DataFrame,
    facility: pd.Series,
    output_dir: Path,
) -> None:
    if not TRACT_SHAPEFILE.is_file():
        raise FileNotFoundError(f"Tract boundary shapefile not found: {TRACT_SHAPEFILE}")
    reader = shapefile.Reader(str(TRACT_SHAPEFILE))
    field_names = [field[0] for field in reader.fields[1:]]
    if "GEOID" not in field_names:
        raise ValueError(f"Expected GEOID in tract shapefile; found {field_names}")
    geoid_index = field_names.index("GEOID")
    shapes = []
    for shape_record in reader.shapeRecords():
        geoid = str(shape_record.record[geoid_index]).zfill(11)
        if geoid in set(tract_summary["Tract_GEOID"]):
            shapes.append((geoid, _shape_path(shape_record.shape.points, shape_record.shape.parts)))
    if not shapes:
        raise ValueError("No study-area tracts matched the TIGER/Line shapefile.")

    verified = providers.copy()
    review_flag = verified["Needs_Review"].astype(str).str.lower().isin(
        ["true", "1", "yes"]
    )
    verified = verified.loc[
        verified["Match_Type"].eq("Exact")
        & ~review_flag
        & verified["Distance_Calc_Use"].isin(["Yes", "Confirm"])
    ]

    for service in SERVICE_MEASURES:
        service_rows = tract_summary.loc[
            (tract_summary["Provider_Roster"] == "Verified geocodes")
            & (tract_summary["Service_Line"] == service)
        ]
        if service_rows.empty:
            continue
        with_site = tract_summary.loc[
            (tract_summary["Provider_Roster"] == "Verified geocodes")
            & (tract_summary["Service_Line"] == service)
            & (tract_summary["Scenario"] == SCENARIOS[1])
        ].set_index("Tract_GEOID")
        without_site = tract_summary.loc[
            (tract_summary["Provider_Roster"] == "Verified geocodes")
            & (tract_summary["Service_Line"] == service)
            & (tract_summary["Scenario"] == SCENARIOS[0])
        ].set_index("Tract_GEOID")
        geoids = [geoid for geoid, _ in shapes]
        values = [
            without_site.loc[geoids, "Mean_Uncovered_Need_Pct"].to_numpy(dtype=float),
            with_site.loc[geoids, "Mean_Uncovered_Need_Pct"].to_numpy(dtype=float),
            without_site.loc[geoids, "Mean_Newly_Accessible_Need_Pct"].to_numpy(dtype=float),
        ]
        titles = [
            "Without Sand Canyon: uncovered",
            "With Sand Canyon: still uncovered",
            "Reduction in uncovered need (percentage points)",
        ]
        cmap = plt.get_cmap("YlOrRd")
        norm = Normalize(vmin=0, vmax=100)
        fig, axes = plt.subplots(1, 3, figsize=(15, 6), constrained_layout=True)
        for ax, panel_values, title in zip(axes, values, titles):
            value_by_geoid = dict(zip(geoids, panel_values))
            for geoid, path in shapes:
                value = value_by_geoid[geoid]
                facecolor = "#d9d9d9" if not np.isfinite(value) else cmap(norm(value))
                ax.add_patch(
                    PathPatch(path, facecolor=facecolor, edgecolor="white", linewidth=0.75)
                )
            ax.scatter(
                verified["Longitude"],
                verified["Latitude"],
                marker=".",
                color="#3c3c3c",
                s=17,
                alpha=0.8,
                label="Other eligible providers",
                zorder=3,
            )
            ax.scatter(
                [facility["Longitude"]],
                [facility["Latitude"]],
                marker="*",
                color="#2166ac",
                edgecolor="white",
                linewidth=0.5,
                s=170,
                label="Sand Canyon",
                zorder=4,
            )
            ax.set_title(title, fontsize=11, weight="bold")
            ax.set_axis_off()
            ax.set_aspect(1 / np.cos(np.radians(42)), adjustable="datalim")
        sm = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
        sm.set_array([])
        colorbar = fig.colorbar(sm, ax=axes, shrink=0.72, pad=0.02)
        colorbar.set_label("Share of estimated tract condition cases (%)")
        axes[0].legend(loc="lower left", fontsize=8, frameon=True)
        fig.suptitle(
            f"{SERVICE_LABELS[service]}: estimated geographic access gap by tract",
            fontsize=15,
            weight="bold",
        )
        fig.text(
            0.5,
            -0.015,
            "Need proxy remaining beyond 30 straight-line miles of an available provider; "
            "condition cases are estimated from 2023 PLACES (speech uses a national "
            "prevalence assumption). Maps show modeled accessibility, not observed unmet need.",
            ha="center",
            fontsize=8,
        )
        slug = re.sub(r"[^a-z0-9]+", "_", service.lower()).strip("_")
        fig.savefig(output_dir / f"Poster_Unmet_Need_{slug}.png", dpi=220, bbox_inches="tight")
        plt.close(fig)


def _simulate_roster_service(
    task: _SimulationTask,
) -> tuple[pd.DataFrame, dict[tuple[str, str, str], dict[str, np.ndarray]]]:
    service_rng = np.random.default_rng(
        np.random.SeedSequence([task.seed, task.roster_index, task.service_index])
    )
    total_need_by_draw = task.need.sum(axis=1)
    total_population = float(task.block_population.sum())
    draw_rows: list[dict[str, Any]] = []
    tract_draws: dict[tuple[str, str, str], dict[str, np.ndarray]] = {}
    for scenario in SCENARIOS:
        tract_draws[(task.roster, task.service, scenario)] = {
            "need": np.zeros((len(task.need), task.n_tracts)),
            "population": np.zeros((len(task.need), task.n_tracts)),
        }

    for draw in range(len(task.need)):
        draw_probabilities = task.probabilities.copy()
        if task.service == "Hand therapy" and task.is_candidate.any():
            spillover_draw = service_rng.triangular(*task.spillover)
            draw_probabilities[task.is_candidate] *= spillover_draw
        active = service_rng.random(len(task.probabilities)) < draw_probabilities
        nearest_without = _nearest_distance(task.provider_distance, active)
        cases_by_block = task.need[draw, task.block_tract] * task.block_share
        closer_mask = np.isfinite(nearest_without) & (
            task.facility_distance < nearest_without
        )
        closer_population = float(task.block_population[closer_mask].sum())
        mean_miles_saved = (
            float(
                np.average(
                    nearest_without[closer_mask] - task.facility_distance[closer_mask],
                    weights=task.block_population[closer_mask],
                )
            )
            if closer_mask.any()
            else 0.0
        )

        for radius in task.thresholds:
            gap_without, gap_with = _access_gap_masks(
                nearest_without, task.facility_distance, radius
            )
            for scenario, gap in (
                (SCENARIOS[0], gap_without),
                (SCENARIOS[1], gap_with),
            ):
                uncovered_population = float(task.block_population[gap].sum())
                uncovered_cases = float(cases_by_block[gap].sum())
                total_cases = float(total_need_by_draw[draw])
                draw_rows.append(
                    {
                        "Provider_Roster": task.roster,
                        "Service_Line": task.service,
                        "Draw": draw + 1,
                        "Radius_Miles": radius,
                        "Scenario": scenario,
                        "Active_Alternative_Providers": int(active.sum()),
                        "Eligible_Alternative_Provider_Locations": len(
                            task.probabilities
                        ),
                        "No_Alternative_Provider": not bool(active.any()),
                        "Population_2020": total_population,
                        "Uncovered_Population": uncovered_population,
                        "Population_Accessible": (
                            total_population - uncovered_population
                        ),
                        "Estimated_Need_Cases": total_cases,
                        "Uncovered_Need_Cases": uncovered_cases,
                        "Pct_Need_Uncovered": (
                            uncovered_cases / total_cases * 100
                            if total_cases > 0 else 0.0
                        ),
                        "Residents_With_Closer_Sand_Canyon": (
                            closer_population if scenario == SCENARIOS[1] else 0.0
                        ),
                        "Mean_Miles_Saved_For_Closer_Population": (
                            mean_miles_saved if scenario == SCENARIOS[1] else 0.0
                        ),
                    }
                )
            if radius == 30:
                without_data = tract_draws[(task.roster, task.service, SCENARIOS[0])]
                with_data = tract_draws[(task.roster, task.service, SCENARIOS[1])]
                without_data["population"][draw] = np.bincount(
                    task.block_tract[gap_without],
                    weights=task.block_population[gap_without],
                    minlength=task.n_tracts,
                )
                with_data["population"][draw] = np.bincount(
                    task.block_tract[gap_with],
                    weights=task.block_population[gap_with],
                    minlength=task.n_tracts,
                )
                without_data["need"][draw] = np.bincount(
                    task.block_tract[gap_without],
                    weights=cases_by_block[gap_without],
                    minlength=task.n_tracts,
                )
                with_data["need"][draw] = np.bincount(
                    task.block_tract[gap_with],
                    weights=cases_by_block[gap_with],
                    minlength=task.n_tracts,
                )

    return pd.DataFrame(draw_rows), tract_draws


def _collect_simulation_results(
    tasks: list[_SimulationTask], workers: int
) -> tuple[pd.DataFrame, dict[tuple[str, str, str], dict[str, np.ndarray]]]:
    draw_frames: list[pd.DataFrame] = []
    tract_draws: dict[tuple[str, str, str], dict[str, np.ndarray]] = {}

    def collect(results: Any) -> None:
        for draw_frame, task_tract_draws in results:
            draw_frames.append(draw_frame)
            tract_draws.update(task_tract_draws)

    if workers == 1:
        collect(map(_simulate_roster_service, tasks))
    else:
        with ProcessPoolExecutor(
            max_workers=workers,
            mp_context=multiprocessing.get_context("spawn"),
        ) as executor:
            collect(executor.map(_simulate_roster_service, tasks, chunksize=1))
    return pd.concat(draw_frames, ignore_index=True), tract_draws


def run_simulation(
    draws: int | None = None,
    seed: int | None = None,
    output_dir: Path = OUTPUT_DIR,
    workers: int | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    settings = _load_settings()
    draws = int(settings.get("draws", 2000)) if draws is None else draws
    seed = seed if seed is not None else int(settings.get("random_seed", 42))
    thresholds = tuple(
        float(value) for value in settings.get("thresholds_miles", [15, 30, 50])
    )
    p_yes = float(settings.get("provider_availability", {}).get("yes", 0.90))
    p_confirm = float(settings.get("provider_availability", {}).get("confirm", 0.50))
    spillover = tuple(
        float(value) for value in settings.get("hand_therapy_spillover", [0.0, 0.25, 0.60])
    )
    speech_prevalence = tuple(
        float(value) for value in settings.get(
            "childhood_speech_prevalence", [0.05, 0.072, 0.077]
        )
    )
    child_share = float(settings.get("child_share_3_17", 15 / 18))
    if draws <= 0 or not thresholds or any(radius <= 0 for radius in thresholds):
        raise ValueError("Draw count and distance thresholds must be positive.")
    if workers is not None and workers <= 0:
        raise ValueError("Worker count must be positive.")
    if 30 not in thresholds:
        raise ValueError("The tract poster maps require a 30-mile threshold.")
    if not (0 <= p_yes <= 1 and 0 <= p_confirm <= 1):
        raise ValueError("Provider availability probabilities must be between 0 and 1.")
    if not (0 <= spillover[0] <= spillover[1] <= spillover[2] <= 1):
        raise ValueError("Hand-therapy spillover must be an ordered triangular distribution.")
    if not (
        0 <= speech_prevalence[0] <= speech_prevalence[1]
        <= speech_prevalence[2] <= 1
    ):
        raise ValueError("Speech prevalence must be an ordered triangular distribution.")

    frames = _read_inputs()
    _validate_inputs(frames)
    blocks = frames["blocks"].copy()
    providers = frames["providers"].copy()
    facilities = frames["facilities"]
    project = frames["project"]
    blocks["POP20"] = pd.to_numeric(blocks["POP20"], errors="raise")
    blocks["lat"] = pd.to_numeric(blocks["lat"], errors="raise")
    blocks["lon"] = pd.to_numeric(blocks["lon"], errors="raise")
    providers["Latitude"] = pd.to_numeric(providers["Latitude"], errors="raise")
    providers["Longitude"] = pd.to_numeric(providers["Longitude"], errors="raise")

    facility_rows = facilities.loc[
        facilities["Facility_Name"].str.contains("Sand Canyon", case=False, na=False)
    ]
    if len(facility_rows) != 1:
        raise ValueError(f"Expected one Sand Canyon facility row; found {len(facility_rows)}.")
    facility = facility_rows.iloc[0]
    tracts = sorted(blocks["Tract_GEOID"].unique())
    tract_index = {geoid: index for index, geoid in enumerate(tracts)}
    block_tract = blocks["Tract_GEOID"].map(tract_index).to_numpy(dtype=int)
    block_population = blocks["POP20"].to_numpy(dtype=float)
    tract_population = np.bincount(
        block_tract, weights=block_population, minlength=len(tracts)
    )
    block_share = block_population / tract_population[block_tract]
    cni = (
        project.set_index("Tract_GEOID")["Community_Need_Index"]
        .reindex(tracts)
        .to_numpy(dtype=float)
    )
    if not np.isfinite(cni).all():
        raise ValueError("Community Need Index is missing for at least one tract.")

    case_draws, mean_cases, _ = _prepare_need(
        frames,
        draws,
        seed + 100_000,
        speech_prevalence,
        child_share,
        tracts,
    )
    facility_distance = haversine_miles(
        blocks["lat"].to_numpy(dtype=float),
        blocks["lon"].to_numpy(dtype=float),
        float(facility["Latitude"]),
        float(facility["Longitude"]),
    )
    excluded = providers.loc[
        providers["Distance_Calc_Use"].isin(["Yes", "Confirm"])
        & (
            providers["Match_Type"].ne("Exact")
            | providers["Needs_Review"].astype(str).str.lower().isin(
                ["true", "1", "yes"]
            )
        )
    ].copy()

    tasks: list[_SimulationTask] = []
    for roster_index, roster in enumerate(ROSTERS):
        for service_index, service in enumerate(SERVICE_MEASURES):
            service_providers = _provider_rows(providers, service, roster)
            provider_distance = haversine_miles(
                blocks["lat"].to_numpy(dtype=float)[:, None],
                blocks["lon"].to_numpy(dtype=float)[:, None],
                service_providers["Latitude"].to_numpy(dtype=float)[None, :],
                service_providers["Longitude"].to_numpy(dtype=float)[None, :],
            ) if len(service_providers) else np.empty((len(blocks), 0))
            probabilities = np.where(
                service_providers.get("Distance_Calc_Use", pd.Series(dtype=str)).eq("Yes"),
                p_yes,
                p_confirm,
            ).astype(float)
            is_candidate = service_providers.get(
                "Candidate", pd.Series(dtype=bool)
            ).to_numpy(dtype=bool)
            tasks.append(
                _SimulationTask(
                    roster=roster,
                    service=service,
                    roster_index=roster_index,
                    service_index=service_index,
                    provider_distance=provider_distance,
                    probabilities=probabilities,
                    is_candidate=is_candidate,
                    block_tract=block_tract,
                    block_population=block_population,
                    block_share=block_share,
                    facility_distance=facility_distance,
                    need=case_draws[service],
                    thresholds=thresholds,
                    spillover=spillover,
                    seed=seed,
                    n_tracts=len(tracts),
                )
            )

    requested_workers = workers if workers is not None else (os.cpu_count() or 1)
    worker_count = min(requested_workers, len(tasks))
    draw_results, tract_draws = _collect_simulation_results(tasks, worker_count)
    summary = _build_summary(draw_results)
    tract_summary = _build_tract_summary(
        tract_draws, tract_population, mean_cases, cni, tracts
    )
    for frame in (draw_results, summary, tract_summary):
        frame["Random_Seed"] = seed
    output_dir.mkdir(parents=True, exist_ok=True)
    draw_results.to_csv(output_dir / "facility_access_draws.csv", index=False)
    summary.to_csv(output_dir / "facility_access_summary.csv", index=False)
    tract_summary.to_csv(output_dir / "facility_access_tract_summary.csv", index=False)
    excluded.to_csv(output_dir / "provider_records_excluded_from_verified.csv", index=False)
    pd.DataFrame(
        [
            {"Parameter": "Monte Carlo draws per service and provider roster", "Value": draws},
            {"Parameter": "Worker processes", "Value": worker_count},
            {"Parameter": "Random seed", "Value": seed},
            {"Parameter": "Distance thresholds (straight-line miles)", "Value": ", ".join(map(str, thresholds))},
            {"Parameter": "Yes provider availability probability", "Value": p_yes},
            {"Parameter": "Confirm provider availability probability", "Value": p_confirm},
            {"Parameter": "Hand-therapy OT spillover triangular distribution", "Value": str(spillover)},
            {"Parameter": "Child speech prevalence triangular distribution", "Value": str(speech_prevalence)},
            {"Parameter": "Children 3-17 approximation from under-18 population", "Value": child_share},
            {"Parameter": "Population source", "Value": "2020 Census blocks"},
            {"Parameter": "Condition prevalence source", "Value": "2023 CDC PLACES; national assumption for speech"},
            {"Parameter": "Block allocation of tract need", "Value": "Proportional to 2020 block total population"},
            {"Parameter": "Health-need uncertainty", "Value": "Independent tract normal draws; standard errors approximated from PLACES 95% case limits"},
            {"Parameter": "Primary provider roster", "Value": "Exact geocodes with Needs_Review false"},
            {"Parameter": "Provider roster sensitivity", "Value": "All eligible Yes/Confirm records, including reviewed geocodes"},
        ]
    ).to_csv(output_dir / "facility_access_assumptions.csv", index=False)
    _draw_summary_figure(summary, output_dir / "Poster_Facility_Access_Impact.png")
    _draw_need_maps(tract_summary, providers, facility, output_dir)
    return summary, tract_summary


def main() -> None:
    settings = _load_settings()
    parser = argparse.ArgumentParser(
        description="Paired Monte Carlo estimate of tract-level access gaps with and without Sand Canyon."
    )
    parser.add_argument("--draws", type=int, default=int(settings.get("draws", 2000)))
    parser.add_argument("--seed", type=int, default=int(settings.get("random_seed", 42)))
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Worker processes (default: available CPUs, capped at service/roster tasks)",
    )
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    summary, _ = run_simulation(args.draws, args.seed, args.output_dir, args.workers)
    poster_summary = summary.loc[
        (summary["Provider_Roster"] == "Verified geocodes")
        & (summary["Radius_Miles"] == 30),
        [
            "Service_Line",
            "Newly_Accessible_Population_Median",
            "Newly_Accessible_Need_Cases_Median",
            "Newly_Accessible_Need_Cases_P05",
            "Newly_Accessible_Need_Cases_P95",
        ],
    ]
    print(f"Simulation complete: {args.draws:,} paired draws per service and provider roster.")
    print(f"Outputs: {args.output_dir.resolve()}")
    print(poster_summary.to_string(index=False))


if __name__ == "__main__":
    main()
