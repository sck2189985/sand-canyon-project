# %% [markdown]
# IMPORTANT NOTE THAT NEEDS TO BE FIXED BEFORE USING THESE SCORES:
# 
# -z scores for place and acs need to be normalized with the entire nebraska panhandle data first and then filter for county tract level after,
# 
# with this in mmind the code below is a good start for final scores BUT fixes need to be implemented before this is completly valid results
# 
# ALSO VERY IMPORTANT that needs to be fixed before final simultion:
# 
# -data in acs and places dataframes needs to be standardized correctly (for example need to make sure that things like income were reversed so that lower=worse off)

# %%
from pathlib import Path
import re

import numpy as np
import pandas as pd
import yaml

project = Path.cwd()

master_path = project / "Agg Data FINAL" / "master_places_acs_df.csv"
chr_raw_path = project / "Agg Data FINAL" / "master_chr_df_ne.csv"
weights_path = project / "weights.yaml"

# Both supplied CHR files currently contain Nebraska-standardized scores.
# The panhandle file is a filtered subset, not a panhandle re-standardization.
chr_file = project / "Zscores" / "chr_zscore_ne.csv"
# To use the filtered rows instead:
# chr_file = project / "Zscores" / "chr_zscore_panhandle.csv"

with weights_path.open(encoding="utf-8") as file:
    config = yaml.safe_load(file) or {}

sections = ("domains", "community_indices", "service_lines")
for section in sections:
    if not isinstance(config.get(section), dict) or not config[section]:
        raise ValueError(
            f"weights.yaml needs a nonempty '{section}' mapping. "
            "Provide the scoring weights before running this notebook."
        )

print("Weights metadata:", config.get("metadata", {}))

# Keep identifiers as strings and preserve source values.
master = pd.read_csv(master_path, dtype="string")
chr_raw = pd.read_csv(chr_raw_path, dtype="string")
chr_z = pd.read_csv(chr_file, dtype="string")


def numeric(series):
    """Convert numeric strings without modifying their source column."""
    text = (
        series.astype("string")
        .str.strip()
        .str.replace(",", "", regex=False)
    )
    return pd.to_numeric(text, errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    )


def standardize(series):
    """Population z-score over nonmissing observations."""
    values = numeric(series)
    sd = values.std(ddof=0)
    if pd.isna(sd) or sd == 0:
        return pd.Series(np.nan, index=series.index, dtype=float)
    return (values - values.mean()) / sd


def clean_fips(series):
    return (
        series.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
        .str.zfill(5)
    )


def tract_geoid(row):
    """Rebuild the tract identifier from the tract name and county prefix."""
    old_id = str(row["GEOID"]).strip()
    name = str(row["CensusTractName"])
    match = re.search(
        r"Census Tract\s+(\d{1,4})(?:\.(\d{1,2}))?",
        name,
        flags=re.IGNORECASE,
    )
    if not re.fullmatch(r"\d{11}", old_id) or not match:
        raise ValueError(f"Cannot reconstruct GEOID: {old_id!r}, {name!r}")

    tract = match.group(1).zfill(4) + (match.group(2) or "").ljust(2, "0")
    return old_id[:5] + tract


# Phase 1: one row per tract.
master["GEOID_acs_original"] = master["GEOID"]
reconstructed = master.apply(tract_geoid, axis=1)

# PLACES was merged upstream using GEOID_altform. Stop if that merge key
# differs from the reconstructed tract, rather than relabeling its data.
if "GEOID_altform" not in master.columns:
    raise ValueError("Missing GEOID_altform; verify the upstream PLACES merge.")

merged_key = master["GEOID_altform"].str.strip()
bad_key = merged_key.isna() | merged_key.ne(reconstructed)
if bad_key.any():
    raise ValueError(
        "PLACES merge keys do not match reconstructed GEOIDs. "
        "Fix the ACS/PLACES merge upstream before scoring.\n"
        + master.loc[
            bad_key, ["CensusTractName", "GEOID", "GEOID_altform"]
        ].head().to_string(index=False)
    )

master["GEOID"] = reconstructed
if master["GEOID"].duplicated().any():
    raise ValueError("Duplicate tract GEOIDs in the merged data.")

master["County FIPS"] = master["GEOID"].str[:5]

# Only the tracts in the input CSV form the current reference group.
# For Nebraska-wide scores, load all Nebraska tracts before this step.
tract_columns = [
    col for col in master.columns
    if not col.endswith("_z")
    and (
        col.startswith("p.")
        or col.endswith("_pct")
        or col.endswith("_est")
    )
]

tract_z = pd.DataFrame(
    {f"{col}_z": standardize(master[col]) for col in tract_columns},
    index=master.index,
)

if set(tract_z.columns) & set(master.columns):
    raise ValueError("Tract z-score columns already exist in the source CSV.")

master = pd.concat([master, tract_z], axis=1)
print(
    f"ACS/PLACES reference: {len(master)} input tracts in "
    f"{master['County FIPS'].nunique()} counties; not Nebraska-wide."
)

# CHR data are county-level; join them to every tract in that county.
for name, table in (("CHR raw", chr_raw), ("CHR z-scores", chr_z)):
    if "FIPS" not in table:
        raise KeyError(f"{name} is missing FIPS.")
    table["FIPS"] = clean_fips(table["FIPS"])
    if not table["FIPS"].str.fullmatch(r"\d{5}", na=False).all():
        raise ValueError(f"{name} contains invalid FIPS codes.")
    if table["FIPS"].duplicated().any():
        raise ValueError(f"{name} contains duplicate FIPS codes.")

# The supplied CHR notebook flips all five of these z-scores so that
# higher values indicate greater risk. Restore capacity-oriented scores
# for the PDF's capacity formula; keep separate risk-oriented aliases below.
chr_measures = {
    "Primary_Care_Physicians_per_1000": (
        "Primary Care Physicians Ratio",
        "Primary Care Physicians per 1000_z",
        True,
    ),
    "Mental_Health_Provider_per_1000": (
        "Mental Health Provider Ratio",
        "Mental Health Provider per 1000_z",
        True,
    ),
    "Food_Environment_Index": (
        "Food Environment Index",
        "Food Environment Index_z",
        False,
    ),
    "Social_Association_Rate": (
        "Social Association Rate",
        "Social Association Rate_z",
        False,
    ),
    "School_Funding_Adequacy": (
        "School Funding Adequacy",
        "School Funding Adequacy_z",
        False,
    ),
}

chr_features = chr_raw[["FIPS"]].copy()

for output, (raw_col, z_col, is_ratio) in chr_measures.items():
    if raw_col not in chr_raw or z_col not in chr_z:
        raise KeyError(f"Missing CHR columns: {raw_col!r} or {z_col!r}")

    raw_text = chr_raw[raw_col].astype("string")
    if is_ratio:
        raw_text = raw_text.str.replace(
            r"\s*:\s*1\s*$", "", regex=True
        )

    raw_values = numeric(raw_text)
    if is_ratio:
        # Source ratio is people per provider.
        raw_values = 1000 / raw_values.where(raw_values > 0)

    raw_map = pd.Series(raw_values.to_numpy(), index=chr_raw["FIPS"])
    z_map = pd.Series(numeric(chr_z[z_col]).to_numpy(), index=chr_z["FIPS"])

    chr_features[output] = chr_features["FIPS"].map(raw_map)
    chr_features[f"{output}_z"] = -chr_features["FIPS"].map(z_map)

overlap = (set(chr_features.columns) - {"FIPS"}) & set(master.columns)
if overlap:
    raise ValueError(f"CHR output columns already exist: {sorted(overlap)}")

master = master.merge(
    chr_features,
    left_on="County FIPS",
    right_on="FIPS",
    how="left",
    validate="many_to_one",
    indicator="_chr_match",
)

print("Tract-to-CHR matches:")
print(master["_chr_match"].value_counts())
master = master.drop(columns=["FIPS", "_chr_match"])

# Aliases for risk-oriented inputs used by the scoring configuration.
derived_inputs = {
    "aging_pressure": ("POP_65PLUS_pct_z", 1),
    "income_risk_z": ("HH_MEDIAN_INCOME_est_z", -1),
    "education_risk_z": ("POP_EDUC_NOHS_pct_z", 1),
    "school_funding_risk_z": ("School_Funding_Adequacy_z", -1),
    "social_association_risk_z": ("Social_Association_Rate_z", -1),
    "provider_shortage_z": ("Primary_Care_Physicians_per_1000_z", -1),
    "primary_care_provider_shortage": (
        "Primary_Care_Physicians_per_1000_z", -1
    ),
    "mental_health_provider_shortage": (
        "Mental_Health_Provider_per_1000_z", -1
    ),
    "food_environment_risk_z": ("Food_Environment_Index_z", -1),
    "internet_access_risk_z": ("HH_INET_ACCS_pct_z", -1),
    "computer_access_risk_z": ("HH_COMP_ACCS_pct_z", -1),
}

for target, (source, direction) in derived_inputs.items():
    if source not in master:
        raise KeyError(f"Missing derived-input source: {source}")
    master[target] = direction * master[source]


def add_weighted_score(df, name, weight_mapping):
    """Require all positive-weight inputs; report available weight."""
    if not isinstance(weight_mapping, dict) or not weight_mapping:
        raise ValueError(f"{name}: expected an input-to-weight mapping.")

    weights = pd.Series(weight_mapping, dtype=float)
    if not np.isfinite(weights.to_numpy()).all() or (weights < 0).any():
        raise ValueError(f"{name}: weights must be finite and nonnegative.")
    if not np.isclose(weights.sum(), 1.0):
        raise ValueError(f"{name}: weights must sum to 1.")

    weights = weights[weights > 0]
    values = df.loc[:, weights.index].apply(numeric)
    df[f"{name}_available_weight"] = values.notna().dot(weights)
    df[name] = values.mul(weights, axis="columns").sum(
        axis=1, min_count=len(weights)
    )


# Phases 2–4: calculate configured scores in dependency order.
definitions = {}
for section in sections:
    for name, weights in config[section].items():
        if name in definitions or name in master.columns or name == "service_gap":
            raise ValueError(f"Duplicate or reserved score name: {name}")
        definitions[name] = weights

pending = dict(definitions)
while pending:
    progressed = False

    # Service gap is defined by the PDF rather than a weighted average.
    if (
        "service_gap" not in master
        and {"current_need", "capacity"}.issubset(master.columns)
    ):
        master["service_gap"] = master["current_need"] - master["capacity"]
        progressed = True

    for name, weights in list(pending.items()):
        if not isinstance(weights, dict):
            raise ValueError(f"{name}: expected an input-to-weight mapping.")
        if set(weights).issubset(master.columns):
            add_weighted_score(master, name, weights)
            del pending[name]
            progressed = True

    if not progressed:
        missing = {
            name: sorted(set(weights) - set(master.columns))
            for name, weights in pending.items()
        }
        raise ValueError(
            f"Unresolved score inputs or circular dependencies: {missing}"
        )

if "service_gap" not in master:
    if not {"current_need", "capacity"}.issubset(master.columns):
        raise ValueError("weights.yaml must define current_need and capacity.")
    master["service_gap"] = master["current_need"] - master["capacity"]

output_folder = project / "Scores"
output_folder.mkdir(parents=True, exist_ok=True)
output_path = output_folder / "tract_scores.csv"
master.to_csv(output_path, index=False)

score_names = list(definitions) + ["service_gap"]
print("Saved:", output_path.resolve())
print("Nonmissing scores:")
print(master[score_names].notna().sum())
display(master[["GEOID", "County FIPS"] + score_names].head())


# %% [markdown]
# #creating the synthetic population

# %%


# %% [markdown]
# create synthetic population and 
# Create the monte  carlo forecast
# 
# 

# %%

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq, least_squares
from scipy.special import expit

# Run the scoring cell first to create Scores/tract_scores.csv.
PROJECT = Path.cwd()
PERSON_PATH = PROJECT / "PUMS Data FINAL" / "PUMS_person_cleaned_data_FINAL.csv"
HOUSING_PATH = PROJECT / "PUMS Data FINAL" / "PUMS_housing_cleaned_data_FINAL.csv"
TRACT_PATH = PROJECT / "Scores" / "tract_scores.csv"
OUT = PROJECT / "Forecasts"

SEED = 20261118
N_SIMS = 200
HORIZONS = tuple(range(3, 61, 3))  # 3, 6, 9, ..., 60 months
MAX_MARGIN_ERROR = 0.02  # 2 percentage points; a modeling choice.

COUNTIES = {
    "31007", "31013", "31033", "31045", "31049", "31069",
    "31105", "31123", "31157", "31161", "31165",
}
AGES = ("0-17", "18-24", "25-44", "45-64", "65-74", "75-84", "85+")

# Placeholder coefficients: these are NOT estimated from utilization data. #these are just assumption since we do not have actual utilization data.

#IMPORTNAT TO NOTE :The coefficients are assumptions, not estimates learned from our data.
#These should eventually be replaced with coefficients estimated from:
      #  behavioral-health encounters;
        # claims;
        #referrals;
        #screening results;
        #program enrollment;
        #waitlists;
        #a survey containing both demographics and service need.
#Until then, label the results: scenario-based estimated need NOT predicted service utilization


MODELS = {
    "counseling": (
        "p.Depression among adults",
        {"poverty": 0.45, "disabled": 0.40, "uninsured": 0.20,
         "age_18_24": 0.30, "age_65plus": -0.10},
    ),
    "diabetes_management": (
        "p.Diagnosed diabetes among adults",
        {"poverty": 0.25, "disabled": 0.30,
         "age_65plus": 0.70, "age_45_64": 0.35},
    ),
    "pt_ot": (
        "p.Frequent physical distress among adults",
        {"disabled": 1.00, "age_65plus": 0.55, "age_45_64": 0.25},
    ),
    "dme": (
        "p.Mobility disability among adults",
        {"disabled": 1.10, "age_65plus": 0.50, "poverty": 0.15},
    ),
    "transportation": (
        "p.Lack of reliable transportation in the past 12 months among adults",
        {"disabled": 0.65, "age_65plus": 0.35,
         "poverty": 0.45, "uninsured": 0.15},
    ),
}

# Annual log-growth/log-odds scenario assumptions, not estimated trends.
POP_GROWTH_MEAN, POP_GROWTH_SD = -0.002, 0.006
PREVALENCE_ODDS_MEAN, PREVALENCE_ODDS_SD = 0.0, 0.015

MARGINS = {
    "age_under18": "POP_18BELOW_pct",
    "age_18_64": "POP_18_64_pct",
    "age_65plus": "POP_65PLUS_pct",
    "disabled": "TOTPOP_DISABLED_pct",
    "uninsured": "POP_UNINSUR_pct",
    "poverty": "POP_INCOMPOV_pct",
    "no_hs_25plus": "POP_EDUC_NOHS_pct",
}


def require_columns(df, columns, label):
    missing = sorted(set(columns) - set(df.columns))
    if missing:
        raise KeyError(f"{label} is missing columns: {missing}")


def number(series):
    text = series.astype("string").str.strip().str.replace(",", "", regex=False)
    return pd.to_numeric(text, errors="coerce").replace([np.inf, -np.inf], np.nan)


def identifier(series, width):
    value = series.astype("string").str.strip().str.replace(r"\.0$", "", regex=True)
    value = value.str.zfill(width)
    if not value.str.fullmatch(rf"\d{{{width}}}", na=False).all():
        raise ValueError(f"Invalid {width}-digit identifier.")
    return value


def load_data():
    for path in (PERSON_PATH, HOUSING_PATH, TRACT_PATH):
        if not path.exists():
            raise FileNotFoundError(f"Missing input: {path}")

    persons = pd.read_csv(PERSON_PATH, dtype="string")
    housing = pd.read_csv(HOUSING_PATH, dtype="string")
    tracts = pd.read_csv(TRACT_PATH, dtype="string")

    require_columns(
        persons, ["SERIALNO", "SPORDER", "STATE", "PUMA", "PWGTP",
                  "AGEP", "DIS", "HICOV", "POVPIP", "SCHL"],
        "PUMS persons",
    )
    require_columns(housing, ["SERIALNO"], "PUMS housing")
    require_columns(
        tracts,
        ["GEOID", "County FIPS", "TOTPOP_est"]
        + list(MARGINS.values())
        + [model[0] for model in MODELS.values()],
        "Tract scores",
    )

    tracts["GEOID"] = identifier(tracts["GEOID"], 11)
    tracts["County FIPS"] = identifier(tracts["County FIPS"], 5)
    tracts = tracts[tracts["County FIPS"].isin(COUNTIES)].copy()

    if tracts.empty:
        raise ValueError("No Panhandle tracts found in the score file.")
    if tracts["GEOID"].duplicated().any():
        raise ValueError("Duplicate tract GEOIDs in the score file.")
    if not tracts["GEOID"].str[:5].eq(tracts["County FIPS"]).all():
        raise ValueError("A tract GEOID does not match its county FIPS.")

    numeric_cols = (
        ["TOTPOP_est"] + list(MARGINS.values())
        + [model[0] for model in MODELS.values()]
    )
    for col in numeric_cols:
        tracts[col] = number(tracts[col])

    if tracts[numeric_cols].isna().any().any():
        missing = tracts.loc[
            tracts[numeric_cols].isna().any(axis=1), ["GEOID"] + numeric_cols
        ]
        raise ValueError(
            "Missing or nonnumeric tract inputs. First affected rows:\n"
            + missing.head().to_string(index=False)
        )

    if (tracts["TOTPOP_est"] <= 0).any():
        raise ValueError("Every tract must have a positive population.")

    percent_cols = list(MARGINS.values()) + [model[0] for model in MODELS.values()]
    if ((tracts[percent_cols] < 0) | (tracts[percent_cols] > 100)).any().any():
        raise ValueError("Tract percentages must be between 0 and 100.")

    return persons, housing, tracts.sort_values("GEOID").reset_index(drop=True)


def prepare_donors(persons, housing):
    p = persons.copy()
    p["SERIALNO"] = p["SERIALNO"].str.strip()
    housing = housing.copy()
    housing["SERIALNO"] = housing["SERIALNO"].str.strip()

    if housing["SERIALNO"].isna().any() or housing["SERIALNO"].duplicated().any():
        raise ValueError("Housing SERIALNO values must be present and unique.")

    # Attach available housing fields as context. They are not calibrated or
    # used in these person-level need models.
    hcols = [
        c for c in ["SERIALNO", "WGTP", "NP", "HINCP", "VEH", "ACCESSINET"]
        if c in housing.columns
    ]
    p = p.merge(
        housing[hcols], on="SERIALNO", how="left",
        validate="many_to_one", indicator="_housing_match",
        suffixes=("", "_housing"),
    )

    for col in ["STATE", "PUMA", "PWGTP", "AGEP", "DIS", "HICOV", "POVPIP", "SCHL"]:
        p[col] = number(p[col])

    p = p[(p["STATE"] == 31) & (p["PUMA"] == 100) & (p["PWGTP"] > 0)].copy()
    if p.empty:
        raise ValueError("No positive-weight Nebraska PUMA 100 donors found.")
    if p["AGEP"].isna().any() or (p["AGEP"] < 0).any():
        raise ValueError("Selected donors contain missing or invalid ages.")

    print(f"Donors: {len(p):,}")
    print("Housing matches:", p["_housing_match"].value_counts().to_dict())
    print("Unmatched records may include group-quarters persons.")
    return p.reset_index(drop=True)


def donor_margins(p):
    """Return numerator and universe indicators for each ACS percentage."""
    age = p["AGEP"].to_numpy(float)
    disability = p["DIS"].to_numpy(float)
    insurance = p["HICOV"].to_numpy(float)
    poverty = p["POVPIP"].to_numpy(float)
    education = p["SCHL"].to_numpy(float)

    # Verify these universes and PUMS codes against your ACS/PUMS vintage.
    definitions = {
        "age_under18": (age < 18, np.ones(len(p), dtype=bool)),
        "age_18_64": ((age >= 18) & (age < 65), np.ones(len(p), dtype=bool)),
        "age_65plus": (age >= 65, np.ones(len(p), dtype=bool)),
        "disabled": (disability == 1, np.isin(disability, [1, 2])),
        "uninsured": (insurance == 2, np.isin(insurance, [1, 2])),
        "poverty": (poverty < 100, np.isfinite(poverty)),
        "no_hs_25plus": (
            (age >= 25) & (education <= 15),
            (age >= 25) & np.isfinite(education) & (education >= 1),
        ),
    }

    numerator = np.column_stack([
        (condition & universe).astype(float)
        for condition, universe in definitions.values()
    ])
    universe = np.column_stack([
        eligible.astype(float) for _, eligible in definitions.values()
    ])
    if (universe.sum(axis=0) == 0).any():
        raise ValueError("A calibration margin has no eligible PUMS donors.")
    return numerator, universe


def calibrate(p, tract, numerator, universe):
    """Fit weighted conditional proportions and scale weights to tract population."""
    base = p["PWGTP"].to_numpy(float)
    targets = np.array([tract[column] / 100 for column in MARGINS.values()])

    # The first three ACS age percentages should partition the population.
    if abs(targets[:3].sum() - 1) > 0.02:
        raise ValueError(
            f"{tract['GEOID']}: age percentages do not sum approximately to 100. "
            "Check the age universes and source definitions."
        )

    def adjusted_weights(params):
        # Bounds apply before the final normalization to tract population.
        ratio = np.exp(np.clip(numerator @ params, -np.log(25), np.log(25)))
        return base * ratio

    def proportions(weights):
        denominator = weights @ universe
        if np.any(denominator <= 0):
            raise ValueError(f"{tract['GEOID']}: empty calibration universe.")
        return (weights @ numerator) / denominator

    fit = least_squares(
        lambda params: proportions(adjusted_weights(params)) - targets,
        x0=np.zeros(len(MARGINS)),
        max_nfev=1000,
    )
    weights = adjusted_weights(fit.x)
    weights *= float(tract["TOTPOP_est"]) / weights.sum()
    achieved = proportions(weights)

    diagnostics = pd.DataFrame({
        "GEOID": tract["GEOID"],
        "margin": list(MARGINS),
        "target": targets,
        "achieved": achieved,
        "absolute_error": np.abs(targets - achieved),
        "optimizer_success": bool(fit.success),
    })
    return weights, diagnostics


def model_features(p, age):
    """Model predictors; missing poverty, disability and insurance use donor means."""
    result = {
        "age_18_24": ((age >= 18) & (age < 25)).astype(float),
        "age_45_64": ((age >= 45) & (age < 65)).astype(float),
        "age_65plus": (age >= 65).astype(float),
    }
    base = p["PWGTP"].to_numpy(float)

    for name, column, valid, positive in [
        ("poverty", "POVPIP", lambda x: np.isfinite(x), lambda x: x < 100),
        ("disabled", "DIS", lambda x: np.isin(x, [1, 2]), lambda x: x == 1),
        ("uninsured", "HICOV", lambda x: np.isin(x, [1, 2]), lambda x: x == 2),
    ]:
        raw = p[column].to_numpy(float)
        known = valid(raw)
        if not known.any():
            raise ValueError(f"No valid PUMS values for {column}.")
        values = positive(raw).astype(float)
        values[~known] = np.average(values[known], weights=base[known])
        result[name] = values
    return result


def linear_predictor(features, coefficients):
    result = np.zeros(len(next(iter(features.values()))))
    for feature, coefficient in coefficients.items():
        result += coefficient * features[feature]
    return result


def fit_intercept(linear, weights, adult, target):
    """Anchor baseline weighted adult prevalence to the PLACES estimate."""
    if not adult.any() or weights[adult].sum() <= 0:
        raise ValueError("No weighted adult donors for prevalence calibration.")
    if target == 0:
        return -np.inf
    if target == 1:
        return np.inf

    def error(intercept):
        return np.average(expit(intercept + linear[adult]), weights=weights[adult]) - target

    return brentq(error, -50, 50)


def make_scenarios():
    """Shared shocks produce consistent simulation IDs across tracts and horizons."""
    rng = np.random.default_rng(SEED)
    population = np.zeros((len(HORIZONS), N_SIMS))
    prevalence = np.zeros((len(HORIZONS), N_SIMS, len(MODELS)))
    previous = 0.0

    for i, months in enumerate(HORIZONS):
        years = months / 12
        dt = years - previous
        if dt <= 0:
            raise ValueError("HORIZONS must be positive and increasing.")

        population[i] = (
            (population[i - 1] if i else 0)
            + rng.normal(POP_GROWTH_MEAN * dt, POP_GROWTH_SD * np.sqrt(dt), N_SIMS)
        )
        prevalence[i] = (
            (prevalence[i - 1] if i else 0)
            + rng.normal(
                PREVALENCE_ODDS_MEAN * dt,
                PREVALENCE_ODDS_SD * np.sqrt(dt),
                (N_SIMS, len(MODELS)),
            )
        )
        previous = years
    return population, prevalence


def age_groups(age):
    # Half-open intervals also classify fractional ages correctly.
    return np.searchsorted([18, 25, 45, 65, 75, 85], age, side="right")


def summary_rows(draws, geography, identifier_value):
    rows = []
    for h, months in enumerate(HORIZONS):
        for s, service in enumerate(MODELS):
            for a, age_group in enumerate(AGES):
                values = draws[h, s, a]
                rows.append({
                    "geography": geography,
                    "identifier": identifier_value,
                    "months": months,
                    "service_proxy": service,
                    "age_group": age_group,
                    "mean": values.mean(),
                    "p05": np.quantile(values, 0.05),
                    "median": np.median(values),
                    "p95": np.quantile(values, 0.95),
                })
    return rows


def main():
    if N_SIMS < 1:
        raise ValueError("N_SIMS must be positive.")

    persons, housing, tracts = load_data()
    donors = prepare_donors(persons, housing)
    numerator, universe = donor_margins(donors)
    OUT.mkdir(parents=True, exist_ok=True)

    # Calibrate all tracts before forecasting. Do not silently forecast badly
    # fitting tracts.
    weights_by_tract = {}
    diagnostics = []

    for _, tract in tracts.iterrows():
        weights, diagnostic = calibrate(donors, tract, numerator, universe)
        weights_by_tract[tract["GEOID"]] = weights
        diagnostics.append(diagnostic)

    diagnostics = pd.concat(diagnostics, ignore_index=True)
    diagnostics.to_csv(OUT / "synthetic_population_diagnostics.csv", index=False)

    bad = diagnostics[
        (diagnostics["absolute_error"] > MAX_MARGIN_ERROR)
        | ~diagnostics["optimizer_success"]
    ]
    if not bad.empty:
        raise ValueError(
            "Calibration failed or exceeded MAX_MARGIN_ERROR. "
            "Inspect Forecasts/synthetic_population_diagnostics.csv.\n"
            + bad.head(10).to_string(index=False)
        )

    pop_shocks, prevalence_shocks = make_scenarios()
    shape = (len(HORIZONS), len(MODELS), len(AGES), N_SIMS)
    county_draws = {county: np.zeros(shape) for county in tracts["County FIPS"].unique()}
    region_draws = np.zeros(shape)

    age0 = donors["AGEP"].to_numpy(float)
    base_features = model_features(donors, age0)
    baseline_rows = []
    tract_summary = []

    weights_path = OUT / "synthetic_person_weights.csv"
    draws_path = OUT / "tract_forecast_draws.csv"

    # Overwrite previous runs rather than accidentally append to them.
    for path in (weights_path, draws_path):
        if path.exists():
            path.unlink()

    for index, tract in tracts.iterrows():
        geoid = tract["GEOID"]
        county = tract["County FIPS"]
        weights = weights_by_tract[geoid]
        adult0 = age0 >= 18
        group0 = age_groups(age0)

        # These are weighted donor records, not individually identified residents.
        pd.DataFrame({
            "GEOID": geoid,
            "County FIPS": county,
            "SERIALNO": donors["SERIALNO"],
            "SPORDER": donors["SPORDER"],
            "synthetic_weight": weights,
        }).to_csv(weights_path, mode="a", header=index == 0, index=False)

        intercepts = {}
        for service, (column, coefficients) in MODELS.items():
            linear = linear_predictor(base_features, coefficients)
            intercept = fit_intercept(linear, weights, adult0, tract[column] / 100)
            intercepts[service] = intercept
            probability = expit(intercept + linear)
            probability[~adult0] = 0

            for a, label in enumerate(AGES):
                baseline_rows.append({
                    "GEOID": geoid,
                    "County FIPS": county,
                    "service_proxy": service,
                    "age_group": label,
                    "expected_people": np.sum(weights[group0 == a] * probability[group0 == a]),
                })

        tract_draws = np.zeros(shape)
        for h, months in enumerate(HORIZONS):
            age = age0 + months / 12
            adult = age >= 18
            groups = age_groups(age)
            features = model_features(donors, age)
            growth = np.exp(pop_shocks[h])

            for s, (service, (_, coefficients)) in enumerate(MODELS.items()):
                linear = linear_predictor(features, coefficients)
                # The intercept is anchored only at baseline. Future age and
                # scenario odds shifts can therefore change total prevalence.
                probabilities = expit(
                    intercepts[service]
                    + linear[None, :]
                    + prevalence_shocks[h, :, s, None]
                )
                probabilities[:, ~adult] = 0

                for a in range(len(AGES)):
                    group_weights = weights * (groups == a)
                    tract_draws[h, s, a] = (probabilities @ group_weights) * growth

        county_draws[county] += tract_draws
        region_draws += tract_draws
        tract_summary.extend(summary_rows(tract_draws, "tract", geoid))

        rows = []
        for h, months in enumerate(HORIZONS):
            for s, service in enumerate(MODELS):
                for a, age_group in enumerate(AGES):
                    rows.append(pd.DataFrame({
                        "GEOID": geoid,
                        "County FIPS": county,
                        "months": months,
                        "simulation": np.arange(N_SIMS),
                        "service_proxy": service,
                        "age_group": age_group,
                        "expected_people": tract_draws[h, s, a],
                    }))
        pd.concat(rows, ignore_index=True).to_csv(
            draws_path, mode="a", header=index == 0, index=False
        )
        print(f"Completed {index + 1}/{len(tracts)}: {geoid}")

    pd.DataFrame(baseline_rows).to_csv(
        OUT / "baseline_service_estimates.csv", index=False
    )
    pd.DataFrame(tract_summary).to_csv(
        OUT / "tract_forecast_summary.csv", index=False
    )

    aggregate_summary = []
    for county, draws in county_draws.items():
        aggregate_summary.extend(summary_rows(draws, "county", county))
    aggregate_summary.extend(summary_rows(region_draws, "region", "panhandle"))
    pd.DataFrame(aggregate_summary).to_csv(
        OUT / "county_and_region_forecast_summary.csv", index=False
    )

    print("Outputs saved to:", OUT.resolve())
    print("Maximum calibration error:", diagnostics["absolute_error"].max())


main()
tract_forecasts = pd.read_csv(OUT / "tract_forecast_summary.csv")

tract_forecasts["interpretation"] = tract_forecasts.apply(
    lambda row: (
        f"At {int(row['months'])} months, the model projects an average of "
        f"{row['mean']:,.1f} expected people for {row['service_proxy']} "
        f"aged {row['age_group']}; the 5th–95th percentile simulation range "
        f"is {row['p05']:,.1f}–{row['p95']:,.1f}."
    ),
    axis=1,
)

display(
    tract_forecasts[
        [
            "identifier", "months", "service_proxy", "age_group",
            "mean", "p05", "median", "p95", "interpretation",
        ]
    ].sort_values(["identifier", "months", "service_proxy", "age_group"])
)

# %%
#create visualizations for the score data
import matplotlib.pyplot as plt

tracts = pd.read_csv(TRACT_PATH, dtype="string")
tracts["TOTPOP_est"] = pd.to_numeric(tracts["TOTPOP_est"], errors="coerce")

for model_name, (label, _) in MODELS.items():
    tracts[label] = pd.to_numeric(tracts[label], errors="coerce")
    plt.figure(figsize=(10, 6))
    plt.hist(tracts[label].dropna(), bins=20, edgecolor="k")
    plt.title(f"Distribution of {label}")
    plt.xlabel(label)
    plt.ylabel("Frequency")
    plt.show()

# %% [markdown]
# I think it might be helpful to break the ages down further, i know sand canyon has a lot of interest inn children with congnitive disabilty so it might be elpful to do a more indepth look at these populations,
# 
# 
# also once more confident can do time predictions based on quarterly changes (3 month, 6 moth, 9 month, 12 month etc... to help determine community needs)


