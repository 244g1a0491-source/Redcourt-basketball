# Red Court 6.0 — Standalone Basketball Analytics

Red Court is now a separate FastAPI application with its own responsive HTML, CSS and JavaScript interface. It does not import or run Streamlit. No Streamlit badges, ribbons or management controls are part of this interface.

The project includes the original trained prediction models, historical game and player records, and strategy sample data. All eight pages are provided: Match Center, Lineup Lab, Player Profiles, Current Player Data, NBA Directory & Games, Strategy Lab, Model Performance, and About.

## 1. Create a separate repository on GitHub

Keep your old repository and Streamlit app intact until the new website has been verified.

1. Extract the downloaded ZIP on your computer.
2. Visit https://github.com/new and create a **private** repository named `red-court-6`.
3. Enable Add README when creating the repository.
4. Open the new repository, choose **Add file → Upload files**.
5. Open the extracted `Red_Court_6.0` folder. Drag its **contents** into GitHub's upload area, including the whole `static` folder. Do not upload only the ZIP or move the files into an extra parent folder. Commit the files to the main branch.

The root of the repository should contain:
```
main.py
core.py
requirements.txt
.python-version
.gitignore
README_START_HERE.md
Run_Red_Court.cmd
test_app.py
static/
    index.html
    app.js
    style.css
    arena.webp
    icon.svg
```

Do not add `.env`, secret API keys, an old virtual environment, or the old Streamlit source.

## 2. Host the new standalone website on Render

Render is one possible independent host. Check its plan availability and terms on the day you deploy. A free instance may sleep when idle, have limited resources, and take time to wake up. Hosting and free-tier policies can change. Do not choose a paid instance or add billing unless you intend to pay.

1. Visit https://render.com/ and sign in using GitHub.
2. Select **New → Web Service**.
3. Connect the new `red-court-6` repository. Grant access to that repository if prompted.
4. Use these settings:

| Field | Value |
| --- | --- |
| Name | red-court-6 (or another available name) |
| Language/runtime | Python |
| Branch | main |
| Root Directory | Leave empty if main.py is in the repository root |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Instance Type | Free, if available |
| Health Check Path | `/health`, if offered |

Python 3.12 is specified in .python-version; if you must set PYTHON_VERSION manually, use a supported Python 3.12 patch release. If you've uploaded an extra folder containing all the files, the Root Directory must be that folder's exact relative path. The application expects to find static/ alongside main.py.

5. Deploy and wait for the build and service startup.
6. Open the public URL Render provides. Send that URL for verification and test it in an incognito tab before replacing the old link on your resume or changing an Android wrapper. This package has not itself been deployed to Render.

Render docs:
- https://render.com/docs/deploy-fastapi
- https://render.com/docs/free
- https://render.com/docs/python-version

## 3. Configure live data (optional)

The saved historical data and prediction features work without API keys. Current player data defaults to the saved snapshot; directory and upcoming games require a supported provider configuration.

In the new web service's **Environment** settings add:

- BALLDONTLIE_ENABLED = true
- BALLDONTLIE_API_KEY = your actual private BALLDONTLIE API key

Only activate Sportradar public display if you have explicit permission for public data display under your provider agreement. The trial alone is not proof of public-display rights. Where authorized, set:

- SPORTRADAR_PUBLIC_DISPLAY_AUTHORIZED = true
- SPORTRADAR_API_KEY = your private key
- SPORTRADAR_SEASON_YEAR = 2026

No keys are bundled. Never paste a real key into GitHub, the frontend, screenshots or chats. Rotate a key if you have exposed it. Using the same key on two hosts could share provider quotas. The app caches requests and imposes its own rate limits; provider limits and endpoint eligibility still apply. The current-data API does not automatically retrain the historical winner-prediction models.

Use only datasets and external player images or logos that you are authorized to use publicly. Headshots and team logos are external references, not included image licenses or evidence of NBA affiliation. They can be disabled in the app if unavailable.

## 4. Optional local Windows preview

Install Python 3.12 (with its Python launcher) first. Double-click Run_Red_Court.cmd to set up an isolated environment, install dependencies, and launch the local server. Open http://127.0.0.1:8000 in your browser. Leave the console open while testing. You do not need to install Streamlit or run Jupyter. This local launcher is optional and not needed on Render.

## Testing and limitations

- Preserved the trained models and their existing validation/test metrics; no retraining or accuracy improvement is claimed.
- Backend integration tests verify the original Lakers–Clippers prediction, selected models, roster and lineup checks, model performance, strategy endpoints, saved-data fallback, and mocked provider responses.
- Run tests with `python -m pip install httpx` and `python test_app.py` in the project folder after installing requirements.
- Hosted deployment and live provider credentials are not tested. The local interface has DOM-based tests; pixel-level browser rendering and mobile device behavior still need to be checked.
- The model's historical data cutoff is 21 December 2026. Later scores, lineups and injuries are not automatically included in winner predictions.
- Strategy Lab is an exploratory analysis of 1,000 sample rows, with unverified tracking provenance/units, not validated coaching advice. Its action classifier accuracy (15.3%) is below its majority baseline (18.0%).
- No Android APK/AAB is included in this release. Build or update a mobile wrapper only after verifying the new public URL.

Red Court is an independent education and analytics project, not an official NBA product.
