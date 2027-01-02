# bay-conditions
Fun tool for analyzing extremes.


A phone-friendly web page that searches NOAA wind, wave, tide and current records for San Francisco Bay and the Delta, from January 2010 to last week. It finds the worst conditions at each place, shows what past tsunamis did to the water level, and maps where a ship could go aground.

**For planning and teaching. Not for navigation or for clearing a ship.**

- `index.html` is the whole app.
- `data` holds the saved records. `data/recent.json` and `data/summary.json` change every Monday; the rest is fixed history.
- `.github/workflows/weekly.yml` runs the Monday update. It gets new NOAA readings, checks them for false readings, and changes nothing if a download fails or a result looks wrong. GitHub emails the account owner when a run fails.
- `radar` saves NOAA's high-frequency radar surface currents for the Bay, which NOAA keeps for only about 91 days. The page does not use them yet.
- `minutes` holds the text of Harbor Safety Committee minutes and Board of Pilot Commissioners reports, for searching. `.github/workflows/minutes.yml` adds new ones every Monday, after removing personal details (`tools/clean_text.py`).
- `minutes.html` searches that text and lists incidents. `minutes/index` is its search index, made by `tools/index.py`. The weekly job indexes only new files.
- `dates.html` looks up a month or a date. It uses `data/days.json` (the extremes of each day, from `tools/days.py`) and `minutes/hsc/cases.json` (dated Coast Guard cases, from `tools/cases.py`). The weekly jobs update both.
- `tools/compare.py` compares events from the minutes with the sensors. `.github/workflows/compare.yml` runs it when the event list changes.
- `minutes/hsc/events-read.csv` lists the months of minutes already read for events. A weekly Claude task reads any new month, adds its events to `events-list.csv`, and adds the month here. It runs outside GitHub.
- `tools/traffic.py` saves bridge and weather-related road events from 511 SF Bay in `data/traffic`. `.github/workflows/traffic.yml` runs it every Monday, with the key in the `TOKEN_511` secret.
- `tools/notices.py` saves the Coast Guard's live notices for the Bay, the Delta and the nearby coast every day (`.github/workflows/notices.yml`). `data/notices/history.json` holds what `tools/aids.py` read from the weekly Local Notices to Mariners, 2011 to 2026. `tools/aids.py` joins the two for `dates.html`, `index.html` and `aids.html`.
- **Ferries.** `tools/ferry_times.py` gets SF Bay Ferry's actual and scheduled times, and Golden Gate Ferry's schedules, from 511 SF Bay (`ferry-times.yml`, monthly). `tools/ferry_tracks.py` works out Golden Gate and Alcatraz ferry trips from ship positions; it runs inside `tools/ships.py`. `tools/alerts.py` saves Golden Gate Ferry rider alerts and the National Park Service's Alcatraz timetable (`ferry-alerts.yml`, six times a day). All of it is in `data/ferries`. `tools/ferry_days.py` boils it down to one short record a day (`data/ferries/days.json`), and `ferries.js` turns that into the Ferries line on both pages.
- `ships.js` is the ship viewer. `tools/ships.py` gets the positions from Marine Cadastre AIS for the hours in `data/ships/wanted.json`, from 2015 on, and saves one file a date, without names or identifiers. Status, type and cargo are stored as AIS codes, and `ships.js` turns them into words (`.github/workflows/ships.yml`, monthly).
- `shipsload.js` gets the ships for a date that is not saved. It runs in the visitor's browser, downloads that date from Marine Cadastre (110 to 270 MB), keeps only the Bay and shows progress. Nothing is saved to this repository. `fzstd.js` unpacks the file (MIT license).
- No database or server program is needed.

Data: NOAA Tides and Currents, NOAA National Data Buoy Center, NOAA National Centers for Environmental Information (tsunami database), NOAA S-102 bathymetry, U.S. Census Bureau shorelines. Currents are NOAA predictions. Some 1964 tsunami figures are estimates, and the page marks them.
