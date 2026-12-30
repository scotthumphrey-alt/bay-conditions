# Minutes and reports, as searchable text

| Folder | What it holds | Source |
|---|---|---|
| `hsc` | 348 sets of Harbor Safety Committee of the San Francisco Bay Region minutes and attachments, 1991-06 to 2026-07 | Marine Exchange, sfmx.org |
| `bopc` | 1336 Board of Pilot Commissioners minutes and reports, 2002 to 2026 | bopc.ca.gov |

Each folder has an `index.csv` that lists every document and links to the original PDF. The original PDF is the record. These copies are for searching.

- Text from scanned pages came from character recognition and has errors.
- We removed phone numbers, private email addresses, some street addresses, and sentences about a named pilot's health. Each removal is marked in the text. A computer filter did this, so it can remove too much or miss something.
- In `bopc/index.csv`, "Withheld" means the Board has taken the file offline for an accessibility review.

## Events

`hsc/events.csv` lists 77 events from the Harbor Safety Committee minutes, 1992 to 2026: dragged anchors, breakaways, groundings, floods, tsunamis, fog and storm damage. Each has a quote, its PDF page, and what NOAA sensors showed that day.

"Sensors agree" means:

- **Yes, strongly**: the minutes give the date, and a cause they name reached the top 5% of days since 2010.
- **Yes**: the cause reached the top 25% of days, or a sensor recorded the fog or tsunami.
- **Partly**: one named cause stands out and another does not, or the match is weak.
- **Likely** or **Possible**: the minutes give only a rough date.
- **No**: nothing stands out at the sensors we have. That does not prove the minutes wrong.

Currents are NOAA predictions. The list covers what the search found, so it can miss events.

### The files behind the comparison

| File | What it is |
|---|---|
| `hsc/events-list.csv` | The events, with the causes the minutes name. Add new events here. |
| `hsc/events.csv` | The result, which the site shows. Do not edit it by hand. |
| `hsc/worst-wind-days.csv` | The 30 windiest days since 2012, and whether the minutes mention them. |

When `events-list.csv` changes, GitHub runs `tools/compare.py`, which looks up the sensors and writes `events.csv`. It stops if a quote is not on the page it names. New minutes arrive every week by themselves, but someone has to read them and add their events to the list.
