# SmartPlanner: production setup (database, friendly errors, cold starts)

Do the steps in this order. Each step ends with a CHECK so you know it worked before moving on.

## What was wrong, and what changed

| Problem | Fix in this update |
|---|---|
| SQLite on Render is wiped on every restart/redeploy, so accounts and obstacle reports vanish | Real PostgreSQL (Neon, free). `db.py` uses it when `DATABASE_URL` is set, and falls back to SQLite on your laptop |
| Wrong input showed nothing | Login/Register show specific messages, keep what you typed, validate in the browser AND on the server |
| Free Render sleeps after 15 min idle (about a minute to wake) | A "waking up" page with a live timer (GitHub Pages gateway + the installed app's own fallback) and an optional keep-alive ping |

---

## STEP 1 - Create the free PostgreSQL database (Neon)

1. Go to https://neon.com and sign up (GitHub login is fine). No credit card is asked for the Free plan.
2. Create a project. Name: `smartplanner`. Region: **AWS Singapore** (closest to Mumbai and to Render's Singapore region).
3. On the project dashboard click **Connect**. Turn **Connection pooling ON**.
   The address now contains `-pooler` in the host name, like
   `postgresql://user:password@ep-xxxx-pooler.ap-southeast-1.aws.neon.tech/neondb?sslmode=require`
4. Copy that whole string. This is your `DATABASE_URL`. Treat it like a password: never put it in GitHub.

Free plan limits (checked today, they can change): 1 GB storage, 100 compute-hours/month, the database sleeps after 5 idle minutes and wakes in about a second.

CHECK: the Neon dashboard shows your project with a database called `neondb`.

## STEP 2 - Give Render the database address

1. Render > your service > **Environment** > **Add Environment Variable**
   - Key `DATABASE_URL`  Value: the string from Step 1
2. Make sure these also exist: `SECRET_KEY` (long random text), `WEATHER_API_KEY` (your NEW key), `PYTHON_VERSION` = `3.12.8`.
3. Do not click save-and-deploy yet if Render offers it separately; Step 3 will redeploy.

## STEP 3 - Put the new files in your project and push

1. Unzip `smartplanner_update3.zip` into your project folder (the one with `app.py`). Choose **Replace**.
2. In a terminal inside that folder:
   ```
   git add .
   git commit -m "PostgreSQL, friendly login errors, cold-start handling"
   git push
   ```
3. Wait for Render to show **Live** (a few minutes).

CHECK 3a - Render > **Logs** shows `Opened database successfully` and `All tables created successfully`.
CHECK 3b - open `https://smart-planner-jln3.onrender.com/health/db` : you see `{"status":"ok", ...}`.
CHECK 3c - Neon > **Tables**: you see `users`, `obstacles`, `user_profiles`, `route_history`, `ml_training_data`.

## STEP 4 - Prove the data now survives restarts

1. Register a test account on the live site and log in.
2. Render > **Manual Deploy** > **Deploy latest commit** (this restarts the server).
3. After it is Live, log in again with the same account.

CHECK: login works. (With SQLite this always failed, because the file was deleted on restart.)

## STEP 5 (optional) - Copy your existing local accounts and data

Only needed if you made accounts or collected data on your laptop that you want online.
In a terminal in your project folder (PowerShell):
```
$env:DATABASE_URL="PASTE_THE_NEON_STRING_HERE"
python migrate_sqlite_to_postgres.py
```
It prints how many rows were copied per table. Running it twice is safe. Passwords stay valid because the hashes are copied as they are.
Afterwards close that terminal, so the secret does not stay in your shell.

## STEP 6 - The "waking up" entry page (GitHub Pages, free)

This is the fix for the slow first load. People open THIS link instead of the Render link. It loads instantly (it is a static page), shows a live timer and friendly messages while the server wakes, then opens the app automatically.

1. GitHub > your repo > **Settings** > **Pages**.
2. Source: **Deploy from a branch**. Branch: `main`, folder: `/docs`. Save.
3. After 1 to 2 minutes your link is: `https://mastercoder0406.github.io/smart_planner_application/`
   - Opens the map (or the login page if logged out): that link
   - Opens login directly: add `?to=login`   Opens register: `?to=register`
4. If your Render address ever changes, edit ONE line in `docs/index.html`:
   `const SERVER = "https://smart-planner-jln3.onrender.com";`

CHECK: let the Render service sleep (wait 15+ minutes without visiting), then open the GitHub Pages link. You should see the timer and messages, and after about a minute the login page opens by itself.

The installed phone app (PWA) also protects itself: if the server does not answer within 8 seconds it shows the same waking page and reloads automatically when the server is ready.

## STEP 7 (optional) - Keep the server awake, only when you need it

Render spins a free service down after 15 minutes without traffic. A monitor that opens your site every 5 minutes prevents that.

- Use a free monitor such as UptimeRobot or cron-job.org (check their current free limits).
- Monitor URL: `https://smart-planner-jln3.onrender.com/health`   interval: 5 minutes.
- **Never point it at `/health/db`.** Touching the database every 5 minutes keeps Neon awake all month and uses up its 100 free compute-hours.
- Render gives 750 free hours per month and one always-on service uses about 730, so this works only while it is your ONLY free Render service. Render may also restart a free service at any time.
- Recommendation: turn the monitor on a day before a demo or jury presentation, and pause it afterwards. The wake-up page handles normal days.

## STEP 8 - Test the warnings (what users will now see)

| You do this | You should see |
|---|---|
| Register with email `abc` | red message under Email: "That doesn't look like a valid email. Example: name@gmail.com" |
| Register with password `123` | "Password must be at least 8 characters." |
| Register with an empty name | "Please enter your full name." |
| Register an email that exists | red banner: "This email is already registered. Please log in instead." + link |
| Login with an email nobody registered | "No account found with this email. Check the spelling, or create an account." + link to register |
| Login with the wrong password | "Incorrect password. Please try again." |
| Login with empty fields | a message under each empty field, focus moves to the first one |
| Successful register | login page with green "Account created. Please log in." |
| Open /map while logged out | login page: "Please log in to continue." |
| Click Logout | login page: "You have been logged out." |

Nothing you typed is lost when a message appears (except the password). The button changes to "Signing in..." while waiting, and after 6 seconds explains that the free server can be slow.

Design note: telling people "no account found" lets anyone check whether an email is registered. That is what you asked for and it is fine for this project. If you ever go public, consider one combined message.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Render log: `DATABASE_URL is set but psycopg2 is not installed` | `requirements.txt` was not pushed. Check it contains `psycopg2-binary==2.9.13` |
| Log: `connection ... failed` / `password authentication failed` | Wrong string. Copy it again from Neon > Connect (pooling ON) with no spaces, and no quotes in Render |
| Log: `SSL` errors | The string must end with `?sslmode=require` (Neon adds it) |
| `/health/db` says `db_unavailable` | Neon is waking (retry in a few seconds) or the string is wrong; read the log line before it |
| Register works but data is gone after restart | `DATABASE_URL` is missing or misspelt, so the app fell back to SQLite. The first log line shows which one is used |
| GitHub Pages shows 404 | Pages source must be branch `main`, folder `/docs`; wait 2 minutes |
| Wake page loops forever | `SERVER` in `docs/index.html` is wrong, or the Render service failed to deploy (check Render Logs) |
| Neon says compute hours used up | Something hits the database all day (a monitor on `/health/db`?). Point it at `/health` |

## For the Android app later (Phase 4)
Use `docs/index.html` as the app's bundled start page (Capacitor `www/index.html`) and add your Render host to `server.allowNavigation`. The app then opens instantly, shows the wake-up screen while the server starts, and continues into the real app. I will give the exact steps when you reach that phase.

## Not in this update
Load balancing and handling many users at once (your item 4). Note that `train_model.py` and `validate_routes.py` still read a local `database.db`; they are offline tools and are not used by the live site.
