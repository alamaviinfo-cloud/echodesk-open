"""Shared pieces of the staff spreadsheet imports (volunteers, household assessments, orphan files…).

- ``reader``: an uploaded .xlsx / .xls / .csv file → header + rows of text cells;
- ``values``: Turkish-aware normalisers (header keys, dates, TR phone numbers, yes/no, lists, names);
- ``mapping``: header → field auto-mapping with synonyms, and checking a mapping the UI sends back;
- ``preview``: the preview's column list (field, guessed or not, sample cells unless hidden);
- ``template``: a downloadable .xlsx template (headers, an example row, a notes sheet).
"""
