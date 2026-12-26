# streamlit-keep-awake

Keeps my Streamlit Community Cloud apps from going to sleep, and checks that
each one shows its page, using a scheduled GitHub Actions workflow.

## What it does

Every 4 hours, at minute 37, [`keep-streamlit-awake.yml`](.github/workflows/keep-streamlit-awake.yml)
runs [`keep_awake.py`](keep_awake.py), which opens each app listed in
[`apps.txt`](apps.txt) in a headless Chromium browser (Playwright):

- If the app is awake, it stays on the page long enough to count as a visit.
- It checks that the page shows the text listed for that app and no error
  message. A failed app is tried twice.
- If the app is asleep, it clicks the "get this app back up" button and waits
  for it to boot.
- It saves a screenshot of each app as a workflow artifact (kept 3 days).
- If any app is still asleep, shows an error or lacks its text, the run fails,
  so GitHub emails you.

## Why a browser visit, not curl

Streamlit sleeps an app after about 12 hours without visitors. A plain HTTP
request (curl) only fetches the static shell page. It does not open the
websocket session that Streamlit counts as a visit, and it cannot click the
wake-up button. A real browser does both.

## Add an app

Add one line per app to [`apps.txt`](apps.txt) and commit:

```text
https://my-app.streamlit.app | Text on its page | Another text
```

Pick text that appears on the first page only when the app works, such as its
title. Blank lines and lines starting with `#` are ignored. If you change an
app's title, change it here too.

## What it does not check

- Other pages and buttons, whether figures are right (except the two listed for
  each of the Stage 23, 24 and 25 apps), speed, or uptime between visits.
- Exact timing. GitHub can start a scheduled run late or skip one.

Three apps have a quiet mode for these visits (`?source=keepawake`), which does
not open their database or count a visitor. It is not used, because it shows only
"Awake." and would hide a broken page. So each visit can wake those databases.

## Tests

```sh
pip install playwright pytest
python -m playwright install chromium
python -m pytest
```

## The 60-day inactivity rule

GitHub automatically disables scheduled workflows in a public repository when
there has been no repository activity for 60 days. To prevent that,
[`keepalive-commit.yml`](.github/workflows/keepalive-commit.yml) runs on the
1st of every month and commits an updated timestamp to `last-checked.txt`.

If the workflow gets disabled anyway:

1. Open the repo's **Actions** tab.
2. Select **Keep Streamlit apps awake** in the left sidebar.
3. Click **Enable workflow** in the banner.
4. Optionally click **Run workflow** to run it right away.

Or from the command line:

```sh
gh workflow enable keep-streamlit-awake.yml
gh workflow run keep-streamlit-awake.yml
```

Do the same for **Monthly keepalive commit** if it was disabled too.
