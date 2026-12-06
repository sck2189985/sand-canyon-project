## How to Run (Notebook Order)

### A. Core (run in this order)

| Step | Notebook | Needs | Writes |
| --- | --- | --- | --- |
| 1 | `GAZETTE_data_cleaning_code.ipynb` | Gazetteer files in `PUMS raw data files` | `Panhandle_Census_Tracts.csv`, `Panhandle_County_Locations.csv` |
| 2 | `ACS_data_cleaning_code.ipynb` | Files in `ACS Raw Data` | `Panhandle_ACS_Community_Need.csv`, `Panhandle_Community_Need_Index.csv` |
| 3a | `DHHS_data_cleaning_code.ipynb` | `DHHS_Rural_Health_Clinics.csv` | `Panhandle_Rural_Health_Clinics.xlsx` |
| 3b | `UDS_data_cleaning_code.ipynb` | HRSA health center sites CSV | `Panhandle_FQHCs.xlsx` |
| 4 | `Comb_DHHS_and_UDS.ipynb` | Outputs of 3a and 3b | `Panhandle_All_Facilities.csv` |
| 4b | (manual) | | Save `Panhandle_All_Facilities.csv` as `Panhandle_All_Facilities.xlsx` (see caveats below) |
| 5 | `Distance_calc_code.ipynb` | Outputs of steps 1, 2, 4b, the HRSA workbooks, tract and block shapefiles | `Panhandle_Tract_Facility_Distances.csv`, `Panhandle_Need_and_Access.csv`, `Panhandle_Final_Project_Data.csv` |

Steps 1, 2, 3a, and 3b do not depend on each other and can run in any order, but all of them must finish before step 4 and step 5.

### B. Service-line (run after Section A)

| Step | Notebook | Needs | Writes |
| --- | --- | --- | --- |
| 6 | `PLACES_data_cleaning_code.ipynb` | CDC PLACES file, `Panhandle_Census_Tracts.csv`, `Panhandle_Final_Project_Data.csv` | `Panhandle_PLACES_Need_Long.csv`, `Panhandle_PLACES_Tract_Summary.csv` |
| 7 | `Provider_geocoding_code.ipynb` | Provider table pasted into Cell 1 | `Panhandle_Service_Providers_Pre_Geocode.csv`, `Provider_Geocoder_Upload.csv`, then `Panhandle_Service_Providers.csv` |
| 8 | `Service_line_distance_code.ipynb` | `Panhandle_Final_Project_Data.csv`, `Panhandle_All_Facilities.csv`, `Panhandle_Service_Providers.csv`, block shapefile | `Panhandle_Service_Line_Access_Summary.csv`, `Panhandle_Service_Line_Tract_Access.csv`, `Panhandle_Study_Blocks.csv` |
| 9 | `Need_weighted_access_code.ipynb` | Outputs of steps 6 and 8 | `Panhandle_Need_Weighted_Access.csv`, `Panhandle_Need_Weighted_Access_Tracts.csv` |
| 10 | `facility_access_monte_carlo.py` (run from repository root; optional `--workers N`) | `Panhandle_Study_Blocks.csv`, `Panhandle_All_Facilities.csv`, `Panhandle_Service_Providers.csv`, `Panhandle_Final_Project_Data.csv`, `Panhandle_PLACES_Need_Long.csv`, `Panhandle_PLACES_Tract_Summary.csv`, tract shapefile | `Monte_Carlo_Facility_Need/` draw and tract summaries, poster charts, and tract access-gap maps |

`Monte_carlo_simulation_revised.ipynb` contains the previous geographic-reach sensitivity analysis. The new script is the paired with/without Sand Canyon analysis for tract-level unmet-need-proxy maps. Read the output caveats in the root README before interpreting these maps as healthcare need.

Steps 6 and 7 do not depend on each other.

Step 7 has manual parts (shouldn't need any edits, more of an FYI), but run in this order:
1. Run Cells 1-3 (writes the geocoder upload file).
2. Upload `Provider_Geocoder_Upload.csv` to the Census batch geocoder website and save the results as `Provider_Geocoder_Results.csv`.
3. Run the geocoder merge cell, then the "fixes" cell with the manual coordinates.

### C. PUMS (independent of A and B)

1. `PUMS_data_cleaning_code-Jup.ipynb`
2. `PUMS_housing_data_stats.ipynb`

### D. Documentation only or on hold

- `ADI_data_cleaning.ipynb`, `SVI_data_cleaning.ipynb`, `FARA_data_cleaning.ipynb`: notes only, nothing to run.
- `SandCanyonMC.py`: on hold, known issues right now.

### Caveats

- `Distance_calc_code.ipynb` reads the facility inventory as `.xlsx`, but `Service_line_distance_code.ipynb` reads the `.csv`. Keep the two versions identical whenever facilities change, fix this at some point.
- Re-running the geocoder merge cell in step 7 overwrites the manual fixes. Re-run the fixes cell right after. Shouldn't need to do just an FYI.
- The provider table in step 7 is pasted text in Cell 1. Edits to providers should be made there, then re-run from step 7. Again, an FYI.
- Do not delete any notebook or CSV in `Agg Data FINAL` even if it looks unused. Several are inputs to later steps!!!
