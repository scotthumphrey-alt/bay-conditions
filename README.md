# bay-conditions
Fun tool for analyzing extremes.


A phone-friendly web page that searches NOAA wind, wave, tide and current records for San Francisco Bay and the Delta, from January 2010 through December 23, 2026. It finds the worst conditions at each place, shows what past tsunamis did to the water level, and maps where a ship could go aground.

**For planning and teaching. Not for navigation or for clearing a ship.**

- `index.html` is the whole app.
- `data` holds the saved records. The page does not update by itself.
- No database or server program is needed.

Data: NOAA Tides and Currents, NOAA National Data Buoy Center, NOAA National Centers for Environmental Information (tsunami database), NOAA S-102 bathymetry, U.S. Census Bureau shorelines. Currents are NOAA predictions. Some 1964 tsunami figures are estimates, and the page marks them.
