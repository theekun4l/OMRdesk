# OMRdesk

A local, single-admin tool for checking OMR sheets by eye. It crops the scans and calculates scores from the checks you make. All scans, answer keys and marks stay in `omr.sqlite3` beside the app. Close the server before copying that file for backup.

## Start on Windows

Double-click **Start OMRdesk.cmd**. Keep the window open and use [OMRdesk](http://127.0.0.1:5050). Press Ctrl+C in the server window when finished. The app listens only on this computer. Anyone with access to the running app can edit the data.

On a fresh computer with Python 3.12, run `python -m pip install -r requirements.txt` once in the app folder. You can also start the server using `python app.py`.

## Check an exam

1. Select **New exam** to keep your data separate from the included demo. Use the exam name menu to switch between exams.
2. Choose **Upload answer list** and open an Excel .xlsx, CSV or UTF-8 TXT file. Use one answer per row, or consecutive question numbers starting at 1 in the first column and answers in the second. Use the first worksheet in Excel and plain values. See [the template](static/answer-key.csv). You can also type the answers or paste a list into Q1.
3. Check the imported answers. Long lists are displayed in groups of 100. Set the number of bubbles per question and the marking scheme, then save. A penalty of 0 disables negative marking. New exams default to 1 mark per correct answer with no penalty.
4. **Upload sheets** accepts multiple upright JPG, PNG, WebP or BMP scans. Use one image per student, under 25 MB and up to 36 megapixels. For best results keep the full page flat and aligned. Auto-detection reads down each column, from left to right.
5. Check the first and last row of each column. In **Adjust crops**, clear incorrect areas, draw a rectangle per group of evenly spaced rows and set the row count. Draw groups in question order. Split groups wherever there is an extra gap. The reuse option applies these coordinates to all unmarked sheets and future uploads for this exam. Only use it for scans with the same alignment.
6. Check **Correct** or **Incorrect** next to each crop. Click a selected box again to clear it. Leave blank responses unchecked. Click a crop to enlarge it. The server saves checks and calculates the score as correct count × reward minus incorrect count × penalty.
7. **Finish review** counts every unchecked row as blank. The sheet can be reopened. Select **Results** to export a CSV including draft and completed scores. Click the sheet name in the review toolbar to rename or remove a scan.

When sheets exist, a different question count or bubble count needs a new exam. Editing a saved answer reopens the sheets and clears the checks for that question. Changing the marking scheme recalculates scores.

## Tests

Run `python -m unittest discover -s tests -v`. The tests use a temporary database.
