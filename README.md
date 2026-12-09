
# Scratch Final Project Repo

## By: Shelby, Taylor, Kirk, and Seun

## Project Overview

This project examines the role of Sand Canyon Health Center in geographic healthcare accessibility across rural western Nebraska. Our goal is to evaluate how healthcare facilities are distributed relative to population and community-level socioeconomic needs, and to explore how the availability of individual facilities may affect geographic access.

The analysis combines American Community Survey (ACS) data, healthcare facility information, Census geographic data, and population estimates. We are developing a spatial analysis framework to compare healthcare accessibility across communities and evaluate potential changes in access under alternative facility-availability scenarios.

## Research Question

To what extent does Sand Canyon Health Center contribute to geographic healthcare accessibility in rural western Nebraska, particularly for communities with greater socioeconomic and healthcare needs?

## For Project Checkpoint 3 Grading Purposes

Please refer to the [`Agg Data FINAL`](Agg%20Data%20FINAL/) folder, which contains [`Panhandle_Final_Project_Data.csv`](Agg%20Data%20FINAL/Panhandle_Final_Project_Data.csv).

The following notebooks and script contain the main analytical work:

- [`ACS_data_cleaning_code.ipynb`](ACS_data_cleaning_code.ipynb): ACS data preparation and Community Need Index construction.
- [`Distance_calc_code.ipynb`](Distance_calc_code.ipynb): Geographic accessibility analysis, facility distance calculations, census block analysis, and population-weighted accessibility measures.
- [`SandCanyonMC.py`](SandCanyonMC.py): Preliminary Monte Carlo simulation framework.
- [`facility_access_monte_carlo.py`](facility_access_monte_carlo.py): Paired Monte Carlo comparison of modeled access gaps with and without Sand Canyon.

Additional descriptive statistics and statistical uncertainty estimates are available in the `PUMS stats files` folder.

## Geography

The project focuses on the following 11 counties in the Nebraska Panhandle:

- Banner
- Box Butte
- Cheyenne
- Dawes
- Deuel
- Garden
- Kimball
- Morrill
- Scotts Bluff
- Sheridan
- Sioux

The current aggregate dataset covers 27 census tracts, and the combined healthcare facility inventory contains 17 facility locations, including Sand Canyon Health Center.

The PUMS cleaning notebook selects PUMA code `0100`, which includes northwest and north-central Nebraska. The code reads PUMA numerically, so `0100` appears as `100` in the filtered CSVs.

The PUMA geography extends beyond the 11 study counties. Therefore, PUMS records cannot be directly assigned to individual census tracts within the study area.

The preliminary census block analysis incorporates Census TIGER/Line tract and block geography to examine healthcare accessibility at a more detailed geographic level.

## Data Sources

The repository contains publicly available data from the following sources:

| Data Source | Description |
| --- | --- |
| American Community Survey (ACS) | Demographic, socioeconomic, disability, poverty, and health insurance indicators |
| ACS Public Use Microdata Sample (PUMS) | Person-level and housing-level records |
| Health Resources and Services Administration (HRSA) | Primary care and mental health HPSA designations and health center site information |
| Nebraska Department of Health and Human Services (DHHS) | Rural health clinic information |
| Census Gazetteer Files | County and census tract reference coordinates |
| Census TIGER/Line Files | Census tract and block geography and population attributes |
| Area Deprivation Index (ADI) | Neighborhood socioeconomic disadvantage indicators |
| CDC PLACES | Local population health indicators |
| CDC Social Vulnerability Index (SVI) | Community-level social vulnerability indicators |
| County Health Rankings | County-level health and socioeconomic indicators |
| USDA Food Access Research Atlas (FARA) | Food accessibility and related socioeconomic indicators |

The ACS aggregate data are primarily based on the 2020–2024 five-year estimates.

The ADI, CDC PLACES, SVI, County Health Rankings, and FARA datasets are supplementary resources collected during the project. Not all of these sources have been incorporated into the current integrated analytical dataset.

## Repository Folders

- `ACS Raw Data`
  - Raw ACS aggregate data, NHGIS extracts, and supporting documentation.
  - `ACS Nebraska Full` contains the Nebraska-wide 2024 ACS five-year tract tables used to build the state reference dataset.

- `ADI Raw Data`
  - Area Deprivation Index data and supporting documentation.

- `About PUMS data`
  - A collection of PDFs explaining PUMS data, PUMA names, data dictionaries, and variable documentation.

- `Agg Data FINAL`
  - Cleaned aggregate ACS and HRSA reference workbooks.
  - Community Need Index datasets.
  - Healthcare facility datasets.
  - County and census tract geographic coordinates.
  - Geographic accessibility and distance calculations.
  - Integrated project dataset.

- `CDC Places Raw Data`
  - CDC PLACES population health data and supporting documentation.

- `CDC SVI Raw Data`
  - Social Vulnerability Index data and supporting documentation.

- `County Health Rankings Raw Data`
  - County-level health rankings, socioeconomic indicators, and reference materials.

- `FARA Raw Data`
  - Food Access Research Atlas and SNAP-authorized retailer access datasets, including supporting documentation.

- `PUMS Data FINAL`
  - Final filtered housing and person CSVs used in analysis for PUMA `0100`.

- `PUMS intermediate data files`
  - CSVs written during preparation, including cleaned housing and person files and filtered versions of both.

- `PUMS raw data files`
  - Raw housing and person-level records.
  - DHHS rural health clinic data.
  - HRSA health center site data.
  - Census Gazetteer files.

- `PUMS stats files`
  - Summary statistics, weighted person-variable distributions, successive-difference replication (SDR) tables for uncertainty estimates, and missingness summaries.

- `Forecasts`
  - Baseline service-need estimates, synthetic-population calibration diagnostics, simulation draws, and tract/county/Panhandle forecast summaries.

- `Scores`
  - Tract-level weighted domain, community-need, future-risk, capacity, and service-gap scores used by the forecast model.

- `visualizations`
  - PNG charts and the tract service-gap map generated from saved score and forecast CSVs.

- `Zscores`
  - County Health Rankings z-scores and derived county scores. Panhandle files are filtered from Nebraska-standardized data, not separately standardized to the Panhandle.

- `tl_2025_31_tract (1)`
  - Nebraska census tract TIGER/Line shapefile and supporting geographic files.

- `tl_2026_31_tabblock20`
  - Nebraska census block TIGER/Line geographic files and 2020 Census population attributes used in the more detailed accessibility analysis.

## Repository Files

- `ACS_data_cleaning_code.ipynb`
  - Cleans and prepares ACS aggregate data, extracts selected socioeconomic and healthcare need indicators, and constructs the Community Need Index.

- `ADI_data_cleaning.ipynb`
  - Contains preliminary documentation and preparation notes for the Area Deprivation Index data.

- `Comb_DHHS_and_UDS.ipynb`
  - Combines DHHS rural health clinic records and HRSA health center site records and incorporates Sand Canyon Health Center into the facility inventory.

- `DHHS_data_cleaning_code.ipynb`
  - Filters rural health clinic records to the 11 Nebraska Panhandle counties and prepares relevant facility information.

- `Distance_calc_code.ipynb`
  - Calculates straight-line distances between census tract reference locations and healthcare facilities.
  - Compares nearest-facility distances with and without Sand Canyon Health Center.
  - Combines geographic accessibility measures with community need and HPSA indicators.
  - Incorporates Census TIGER/Line geographic data for spatial visualization.
  - Contains preliminary census block-level distance calculations and population-weighted accessibility analysis.

- `FARA_data_cleaning.ipynb`
  - Contains preliminary documentation and preparation notes for food accessibility data.

- `GAZETTE_data_cleaning_code.ipynb`
  - Prepares county and census tract geographic reference coordinates for the accessibility analysis.

- `PUMS_data_cleaning_code-Jup.ipynb`
  - Reads raw PUMS CSVs, writes intermediate copies, filters records, and generates final CSVs and statistics, including measures of uncertainty.

- `PUMS_housing_data_stats.ipynb`
  - Loads final housing data and examines data structure, descriptive statistics, missingness, and housing weights.

- `CommunityIndex_Synthpop_Forecast.ipynb`
  - Builds tract scores from ACS/PLACES and County Health Rankings data, calibrates a synthetic population using cleaned PUMS data, and estimates baseline and 3-to-60-month service-need proxies.

- `need_model_visualizations.py`
  - Reads saved score and forecast outputs and writes explanatory charts and a tract map to `visualizations/`.

- `weights.yaml`
  - Expert-informed weights and model settings for domain scores, community indices, and service lines.

- `SVI_data_cleaning.ipynb`
  - Contains preliminary documentation and preparation notes for the Social Vulnerability Index data.

- `SandCanyonMC.py`
  - Older prototype; it is not used by the current paired simulation workflow.

- `facility_access_monte_carlo.py`
  - Runs paired Monte Carlo scenarios with and without Sand Canyon, summarizes service-specific population and health-need-proxy access gaps, and generates tract maps and poster charts.

- `requirements-facility-access.txt`
  - Python dependencies for the paired Monte Carlo script and its map outputs.

- `UDS_data_cleaning_code.ipynb`
  - Filters HRSA health center service delivery and look-alike site records to the study area.

## Main Analysis Files

The following datasets are located in the `Agg Data FINAL` folder:

| File | Description |
| --- | --- |
| `Panhandle_ACS_Community_Need.csv` | Selected ACS community need indicators for the study tracts |
| `Panhandle_Community_Need_Index.csv` | Community need indicators, standardized scores, and composite index |
| `Panhandle_Rural_Health_Clinics.xlsx` | Filtered rural health clinic records |
| `Panhandle_FQHCs.xlsx` | Filtered HRSA health center site records |
| `Panhandle_All_Facilities.csv` | Combined healthcare facility inventory |
| `Panhandle_All_Facilities.xlsx` | Excel version of the combined facility inventory |
| `Panhandle_County_Locations.csv` | County geographic reference coordinates |
| `Panhandle_Census_Tracts.csv` | Census tract geographic reference coordinates |
| `Panhandle_Tract_Facility_Distances.csv` | Nearest-facility distances with and without Sand Canyon |
| `Panhandle_Need_and_Access.csv` | Combined community need and geographic accessibility measures |
| `Panhandle_Final_Project_Data.csv` | Integrated tract-level dataset containing community need, geographic accessibility, and HPSA indicators |

### Master data frames

The folder also contains intermediate master tables used by the separate `CommunityIndex_Synthpop_Forecast.ipynb` workflow. “Nebraska” files cover the statewide source population; “Panhandle” files are tract-level products for the 27 study tracts. Any sizes noted below describe the current files and may change when data are refreshed.

| File | Description |
| --- | --- |
| `master_acs_df_ne.csv` | Wide ACS master for 553 Nebraska census tracts, used as the statewide source for ACS preparation. |
| `acs_long_ne.csv` | Long-form version of Nebraska ACS measures, with one row per geography and measure (about 1.57 million rows currently). |
| `master_acs_df.csv` | ACS-only master for the 27 Panhandle study tracts. |
| `master_acs_df_panhandle.csv` | Alternate ACS-only export for the 27 study tracts, produced during notebook preparation. |
| `master_places_acs_df.csv` | Merged ACS/PLACES master for the 27 study tracts, read by the final score-building section. This file is not currently written by the notebook's preparation cells. |
| `master_places_acs_df_panhandle.csv` | Merged ACS/PLACES master for the 27 study tracts, written by the notebook's preparation cells; it is not the filename currently read by the final score-building section. |
| `master_chr_df_ne.csv` | Nebraska County Health Rankings master with county and statewide records; the final score-building section uses this file. |
| `master_chr_df.csv` | Unsuffixed copy of the CHR master; its current contents match `master_chr_df_ne.csv`. |

The folder also contains the cleaned DP02, DP03, DP05, primary care HPSA, and mental health HPSA reference workbooks.

The current integrated project dataset contains 27 observations and 23 variables.

The earlier `Panhandle_Community_Need_Index.csv` is a separate product from the `current_need` score in the newer synthetic-forecast workflow described below; the two use different indicators and weighting methods.

## Analytical Methodology

### Community Need Index (`current_need`)

In `CommunityIndex_Synthpop_Forecast.ipynb`, the tract-level `current_need` composite is built from four weighted domains. The indicator weights below are applied within each domain; the domain weights are then applied to form `current_need`:

| Domain | Indicators and within-domain weights | Domain weight |
| --- | --- | ---: |
| Economic hardship | Poverty (30%), SNAP participation (20%), unemployment (20%), uninsured population (15%), and population without a high school diploma (15%) | 35% |
| Behavioral-health burden | Adult depression (30%), frequent mental distress (25%), loneliness (15%), lack of social/emotional support (15%), and binge drinking (15%) | 25% |
| Physical-health burden | Adult diagnosed diabetes (30%), high blood pressure (20%), COPD (20%), frequent physical distress (15%), and fair/poor self-rated health (15%) | 25% |
| Social needs | Adult food insecurity (40%), housing insecurity (30%), and lack of reliable transportation (30%) | 15% |

The ACS and PLACES input indicators are converted to z-scores across the tracts in the input master (27 Panhandle tracts in the current file). Higher values are oriented to indicate greater hardship or burden. Higher `current_need` therefore means greater relative need compared with those tracts; it is a standardized composite, not a population count, percentage, or direct measure of observed healthcare demand. Its reference group matters, so scores may change if a different set of tracts is loaded. The scoring code does not renormalize when a weighted input is missing: the affected domain or composite remains missing, and its `*_available_weight` field indicates input coverage.

### CommunityIndex_Synthpop_Forecast Workflow

The notebook `CommunityIndex_Synthpop_Forecast.ipynb` prepares ACS/PLACES and County Health Rankings inputs, builds tract-level scores, calibrates a synthetic population, and generates baseline and forecast service-need estimates. Run its preparation, scoring, and forecast sections in order from the repository root.

#### Inputs

| Input | Use |
| --- | --- |
| `CDC Places Raw Data/PLACES__Local_Data_for_Better_Health,_Census_Tract_Data,_2025_release_20261118.csv` | Tract-level PLACES measures joined to ACS data. |
| The 2024 ACS five-year tract tables in `ACS Raw Data/ACS Nebraska Full/`: `DP02`, `DP03`, `DP04`, `DP05`, `B01001`, `B17001`, `B18101`, `B19013`, `S0101`, `S1501`, `S1701`, `S1810`, `S1901`, `S2201`, and `S2701` | Demographic, economic, housing, disability, and population estimates used to build indicators and tract calibration margins. |
| `County Health Rankings Raw Data/2025 County Health Rankings Nebraska Data - v3.xlsx` | County measures; the notebook reads the Select Measure Data, Additional Measure Data, and Health Groups sheets. |
| `weights.yaml` | Weights for domains, current need, future risk, capacity, and service lines. |
| `PUMS Data FINAL/PUMS_person_cleaned_data_FINAL.csv` and `PUMS Data FINAL/PUMS_housing_cleaned_data_FINAL.csv` | Cleaned PUMS donor records and household data used to calibrate the synthetic population. The model filters person records to Nebraska PUMA 0100 (numeric code 100), which extends beyond the 11 study counties and is not a tract-level sample. |
| `Agg Data FINAL/master_places_acs_df.csv`, `Agg Data FINAL/master_chr_df_ne.csv`, and `Zscores/chr_zscore_ne.csv` | Prepared tract, county, and Nebraska-standardized CHR data read by the final score-building section. The notebook creates the latter two; it does not currently create `master_places_acs_df.csv`. |
| `Scores/tract_scores.csv` | Tract scores passed from the scoring section into the forecast model. |
| `tl_2025_31_tract (1)/tl_2025_31_tract.shp` and matching `.dbf`, `.shx`, and `.prj` files | Tract geometries used to draw the service-gap map. |

Earlier notebook cells also create these intermediate files:

- `ACS cleaned data/DP02.csv`, `DP03.csv`, `DP04.csv`, `DP05.csv`, `B01001.csv`, `B17001.csv`, `B18101.csv`, `B19013.csv`, `S0101.csv`, `S1501.csv`, `S1701.csv`, `S1801.csv`, `S1901.csv`, `S2201.csv`, and `S2701.csv`: cleaned ACS estimate tables.
- Root-level `geoid_column_names.csv`: tract-name to GEOID lookup.
- `Agg Data FINAL/CDC_Places_NE_Dataset.csv`, `master_acs_df.csv`, `master_acs_df_ne.csv`, `acs_long_ne.csv`, `master_acs_df_panhandle.csv`, and `master_places_acs_df_panhandle.csv`: filtered or merged PLACES/ACS preparation products.
- `Agg Data FINAL/master_chr_df_ne.csv`: merged Nebraska County Health Rankings measures.
- `County Health Rankings Raw Data/2025 CHR Select Measure Data Sheet.csv`, `2025 CHR Additional Measure Data Sheet.csv`, and `2025 CHR Health Groups Data Sheet.csv`: sheets extracted from the source CHR workbook.
- `Zscores/chr_zscore_ne.csv`, `chr_domainscore_ne.csv`, `chr_weighted_scores.csv`, `chr_zscore_panhandle.csv`, `chr_domainscore_panhandle.csv`, and `chr_weighted_scores_panhandle.csv`: county z-scores and derived CHR domain/weighted summaries. Panhandle files are filtered subsets of Nebraska-standardized scores, not new Panhandle standardizations.

**Pipeline dependency to resolve:** the score-building section reads `Agg Data FINAL/master_places_acs_df.csv`, but the preparation cells in this notebook write `master_places_acs_df_panhandle.csv` rather than `master_places_acs_df.csv`. The current run therefore depends on `master_places_acs_df.csv` already existing from another preparation step or workflow. Make that dependency explicit (or update the score input path) before claiming that a clean run of this notebook alone recreates every input. Some cells also spell folder names as `Agg Data Final` and `ACS Cleaned Data`, while the repository uses `Agg Data FINAL` and `ACS cleaned data`; this works on Windows but can create missing-path or duplicate-folder problems on case-sensitive systems.

The notebook also has an earlier ACS import cell that reads timestamp-named copies of those ACS table exports directly from `ACS Raw Data/`; later corrected cells read the `*-Data.csv` versions under `ACS Raw Data/ACS Nebraska Full/`. Both sets are inputs if all notebook cells are run from the beginning.

#### Scores and interpretation

`capacity` is the weighted composite of four County Health Rankings (CHR) measures. The provider ratios are expressed as providers per 1,000 residents, and the CHR z-score directions are adjusted so higher values indicate more capacity:

| Capacity input | Weight |
| --- | ---: |
| Primary-care physicians per 1,000 residents | 40% |
| Mental-health providers per 1,000 residents | 30% |
| Food Environment Index | 20% |
| Social Association Rate | 10% |

`future_risk` is a separate weighted composite, not part of `service_gap`. Its inputs are oriented so higher values indicate greater future risk:

| Future-risk input | Direction | Weight |
| --- | --- | ---: |
| Population aged 65 and older | Higher share means higher risk | 25% |
| Median household income | Lower income means higher risk | 20% |
| Population without a high school diploma | Higher share means higher risk | 15% |
| School Funding Adequacy | Lower adequacy means higher risk | 15% |
| Social Association Rate | Lower rate means higher risk | 15% |
| Primary-care physicians per 1,000 residents | Lower provider density means higher risk | 10% |

`service_gap = current_need - capacity`. A positive value means the need composite exceeds the capacity composite; a negative value means capacity is higher on these score scales. It is not a count of people without services or a measured volume of unmet demand.

The score-building code standardizes ACS/PLACES indicators over the 27 tracts loaded in its input master, while the CHR z-scores used for capacity and some future-risk inputs are standardized across Nebraska. County-level CHR values are shared by tracts in the same county. Because `current_need` and `capacity` use different reference populations, interpret their difference as an exploratory index contrast, not a calibrated unit-for-unit measure of unmet need or a validated ranking. The scores are not percentages or service counts. Check each score's `*_available_weight` diagnostic: if any positively weighted input is missing, the score is left missing rather than reweighted. Full definitions and weights are in `weights.yaml`.

#### Outputs

| Output | Contents |
| --- | --- |
| `Scores/tract_scores.csv` | Tract identifiers, source indicators, domain and community scores, available-weight diagnostics, and service gap. |
| `Forecasts/synthetic_population_diagnostics.csv` | Tract calibration targets, achieved margins, absolute errors, and optimizer status; the model stops if calibration fails its configured tolerance. |
| `Forecasts/baseline_service_estimates.csv` | Baseline expected-person estimates by tract, service, and age group, including parent-population and derived-service rows. |
| `Forecasts/tract_forecast_draws.csv` | Simulation draws by tract, service, age group, and forecast horizon. This file can be very large and is deleted/rebuilt when the forecast cell runs. |
| `Forecasts/tract_forecast_summary.csv` | Tract-level means, medians, 5th percentiles, and 95th percentiles by service, age group, and horizon. |
| `Forecasts/county_and_region_forecast_summary.csv` | Corresponding county and Panhandle (`identifier = panhandle`) forecast summaries. Percentiles are age-group-specific and should not be summed across age groups. |
| `historical_service_counts.csv` | Blank county/service template for entering observed counts before optional validation. The validation code is currently commented out because historical counts are not yet supplied. |
| `visualizations/01_*.png` through `visualizations/10_*.png` | Need/capacity plot and map, tract gap ranking, score heatmap, baseline service and child-age charts, county heatmap, and forecast/uncertainty charts. Generated by `need_model_visualizations.py` from the saved CSVs. |

The forecast uses 1,000 simulations at 3-month intervals from 3 to 60 months. These are model-based service-need proxies, not observed utilization, diagnoses, available provider capacity, or validated future demand. Review calibration diagnostics and any `No donor exposure` or low-child-exposure messages, especially when interpreting child estimates. `Forecasts/synthetic_person_weights.csv` may exist from another or earlier workflow, but the current notebook source does not read or write it; verify its provenance before treating it as a current output.

### Geographic Accessibility Analysis

The geographic accessibility analysis uses the Haversine formula to calculate straight-line distances between geographic reference locations and healthcare facilities.

The tract-level analysis compares two scenarios:

1. Nearest healthcare facility with Sand Canyon Health Center included.
2. Nearest healthcare facility with Sand Canyon Health Center excluded.

The difference between these scenarios is used to examine whether the availability of Sand Canyon changes the distance to the nearest healthcare facility.

### Preliminary Census Block and Population-Weighted Analysis

To improve geographic detail beyond the tract-level analysis, the distance notebook also incorporates Census TIGER/Line tract and block data.

The census block analysis uses block reference coordinates and the `POP20` population attribute to examine geographic accessibility at a more detailed level.

Population-weighted accessibility measures account for differences in the number of residents across census blocks rather than treating every geographic location equally.

The `POP20` variable represents population counts from the 2020 Census, rather than a current-year population estimate.

The block-level calculations are currently contained within the distance notebook. Their integration into the final project dataset is ongoing.

### Health Professional Shortage Areas (HPSA)

Primary care and mental health HPSA data are used to provide additional information about healthcare shortages within the study area.

County-level HPSA indicators are merged into the tract-level dataset to supplement the Community Need Index and geographic accessibility measures.

These indicators represent designations identified under the current filtering rules and should not be interpreted as independently verified tract-level shortage designations.

### PUMS Statistical Analysis

The PUMS analysis includes data cleaning, filtering, descriptive statistics, weighted distributions, and missingness assessments.

Person and housing survey weights are used where appropriate to account for the survey sampling structure.

Successive-difference replication (SDR) is also used to estimate statistical uncertainty for selected person-level variables.

### Monte Carlo Simulation

Install the script dependencies with `python -m pip install -r requirements-facility-access.txt`, then run `python facility_access_monte_carlo.py` from the repository root after the service provider, block, PLACES, and integrated tract datasets have been prepared. The script uses settings under `simulation.facility_access` in `weights.yaml` and writes paired draw-level and tract-level outputs and poster figures to `Monte_Carlo_Facility_Need`. Independent service/provider-roster simulations run in parallel by default, using available CPUs up to the number of tasks (currently 12). Use `--workers 1` for sequential execution or `--workers N` to choose a process count.

The primary provider roster uses records with exact geocodes that are not flagged for review; this verifies coordinates, not clinical services or provider operating status. A second roster includes all eligible `Yes` and `Confirm` records to show sensitivity to geocode and review status. Alternative-provider availability, hand-therapy spillover, and childhood speech prevalence follow the assumptions in `weights.yaml`. The before/after scenarios use the same provider and health-need draw, isolating the modeled contribution of adding Sand Canyon.

`facility_access_summary.csv` reports the number of residents and estimated condition-proxy cases newly brought within 15, 30, or 50 straight-line miles, plus distance reduction among residents for whom Sand Canyon is nearer than an available alternative. `facility_access_tract_summary.csv` and the poster maps show estimated health-condition proxy cases remaining beyond 30 straight-line miles before and after adding Sand Canyon, by census tract. Tract-level need is allocated to blocks in proportion to 2020 total population; this does not represent individual diagnoses or age-specific block distributions. Need estimates are based on 2023 CDC PLACES, while the block-level population allocation uses 2020 Census counts. Speech estimates use a national prevalence assumption. Results do not model capacity, insurance, actual driving time, patient choice, or utilization. Simulation percentiles describe uncertainty under these assumptions and are not confidence intervals for patient outcomes.

The older `SandCanyonMC.py` prototype is not used by this workflow. The revised notebook remains a separate exploratory analysis with additional sensitivity figures; use the script above for the paired tract-level poster outputs.

## Data Workflow

### Aggregate and Geographic Data

1. Use `ACS_data_cleaning_code.ipynb` to prepare ACS community need indicators and construct the Community Need Index.

2. Use `DHHS_data_cleaning_code.ipynb` and `UDS_data_cleaning_code.ipynb` to prepare the healthcare facility datasets.

3. Use `Comb_DHHS_and_UDS.ipynb` to combine facility records and incorporate Sand Canyon Health Center.

4. Use `GAZETTE_data_cleaning_code.ipynb` to prepare county and census tract geographic reference coordinates.

5. Use `Distance_calc_code.ipynb` to calculate geographic accessibility measures and combine distance calculations with community need and HPSA indicators.

6. Use the Census TIGER/Line files within the distance notebook to examine census block-level accessibility and population-weighted measures.

7. Refer to `SandCanyonMC.py` for the developing Monte Carlo simulation framework.

The cleaned datasets and intermediate analytical outputs are available in the `Agg Data FINAL` folder.

The Monte Carlo script and the newer block-level analysis are still being refined and integrated with the existing analytical datasets.

### PUMS Data

1. Start with the person and housing CSVs in `PUMS raw data files`.

2. Run `PUMS_data_cleaning_code-Jup.ipynb` from the repository root. It writes intermediate files, filters housing and person records, and saves the final data and statistics in their respective folders.

3. Use the CSVs in `PUMS Data FINAL` for further analysis.

4. Use `PUMS_housing_data_stats.ipynb` to examine the final housing dataset.

5. Consult `About PUMS data` when interpreting variable codes, special values, survey weights, or geographic definitions.

The notebooks should generally be run with the repository root as the working directory so that input and output paths resolve correctly.

Some file paths may require adjustment depending on the operating system and local directory structure. The CSV and Excel versions of the facility inventory should also remain consistent when facility information is updated.

## Dependencies

The project uses Python and a Jupyter-compatible environment.

Python packages used by the notebooks and scripts include:

- `pandas`
- `numpy`
- `scipy` (used by the synthetic-population calibration and forecast model)
- `PyYAML` (imported as `yaml` to read `weights.yaml`)
- `python-dateutil`
- `matplotlib`
- `pyshp` (imported as `shapefile`)
- `IPython`

Notebook execution also requires Jupyter/IPython. Excel input operations require an appropriate Excel engine, such as `openpyxl`.

No separate dependency or environment file is currently included in the repository. Required packages should be installed in the Python environment used to run the notebooks.

The paired facility-access simulation has a dedicated dependency list in `requirements-facility-access.txt`; the repository still has no project-wide environment specification.

The components of each TIGER/Line shapefile should remain together in their original folders.

## Current Project Status

The repository currently contains:

- Cleaned aggregate and PUMS datasets.
- Weighted descriptive statistics and uncertainty estimates.
- Community Need Index calculations.
- A combined healthcare facility inventory.
- Tract-level geographic accessibility calculations.
- Integrated community need, accessibility, and HPSA data.
- Preliminary census block-level and population-weighted accessibility analysis.
- A paired Monte Carlo accessibility comparison and tract-level poster visualizations.

External validation against observed utilization, service capacity, travel times, and unmet demand remains future work; the Monte Carlo estimates are modeled geographic access proxies.
