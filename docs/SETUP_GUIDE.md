# Setup Guide: Kindle Paperwhite 7th Gen (PW3 · `G090 KB` · Firmware `5.16.2.1.1`)

Your Kindle Paperwhite 7th Gen on firmware **5.16.2.1.1** is one of the cleanest devices to mod: it has a sharp **300 PPI (`1072 × 1448`)** display, standard USB drive mode on both Windows and Mac, and full jailbreak support.

> **IMPORTANT:** Keep **Airplane Mode ON** until you finish **Step 2 (OTA Blocker)** so Amazon cannot silently push an update over Wi-Fi.

---

## Step 1: Check Whether Your Kindle Is Registered
1. On your Kindle, go to **Settings → Your Account** (or **My Account**).
2. Note whether it shows an Amazon account name/email (**Registered**) or **Register Your Kindle** (**Unregistered**).

---

## Step 2: Jailbreak + Install KUAL, MRPI & OTA Blocker
Open [https://kindlemodding.org/](https://kindlemodding.org/) on your computer and follow the exact guide for **Firmware `5.16.2.1.1`**:

- **If Registered:** Follow the **WinterBreak** guide (`KindleModding/WinterBreak`).
- **If Unregistered:** Follow the **WinterBreak2** browser guide (does not require an Amazon account).

Right after the jailbreak finishes, follow the same `kindlemodding.org` post-jailbreak page to install these 4 essentials:
1. **Hotfix** (makes the jailbreak survive reboots)
2. **MRPI** (MobileRead Package Installer — `mrpackages/` + `;log mrpi`)
3. **KUAL** (Kindle Unified Application Launcher — book icon in your library)
4. **OTA Blocker (`renameotabin`)** — run it in KUAL to block Amazon firmware updates permanently.

*Optional (recommended):*
- **FBInk** (`NiLuJe/FBInk`) — usually bundled via MRPI/KOReader; our dashboard also works via built-in `eips` if FBInk isn't present.
- **KOReader** (`koreader/koreader`) — keeps your Kindle as an upgraded EPUB/PDF/comic reader whenever you exit dashboard mode.

> **Mac tip:** If copying files from macOS Finder, press `Cmd + Shift + .` to show hidden dot-files (like `.active_content_sandbox`), or unzip directly in Terminal: `unzip file.zip -d /Volumes/Kindle`.

---

## Step 3: Publish Your Serverless Dashboard on GitHub Pages (₹0/mo)
1. Create a new GitHub repository (e.g. `kindle-desk-dashboard`) — **Public** (free GitHub Pages on free accounts).
2. Push this folder (`C:\Users\Arun Kumar\.gemini\antigravity\scratch\kindle-desk-dashboard`) to `main`.
3. In GitHub: **Settings → Pages → Build and deployment → Source: `GitHub Actions`**.
4. Open the **Actions** tab and run **Render Kindle Desk Dashboard** once (or wait for the next push).
5. Your live dashboard image will be at:
   `https://<YOUR_GITHUB_USERNAME>.github.io/kindle-desk-dashboard/dashboard.png`

---

## Step 4: Copy the KUAL Extension to Your Kindle
1. Edit [`kindle/extensions/desk-dashboard/config.env`](../kindle/extensions/desk-dashboard/config.env) and replace `YOUR_GITHUB_USERNAME` with your GitHub username.
   *(Keep LF line endings — do not convert to Windows CRLF!)*
2. Plug your Kindle into Windows (or Mac) via USB.
3. Copy the entire `kindle/extensions/desk-dashboard` folder into your Kindle's `extensions\` directory so it sits at:
   `Kindle:\extensions\desk-dashboard\`
   *(Verify `Kindle:\extensions\desk-dashboard\bin\curl` and `cacert.pem` are present — these bundled ARMv7 binaries fix PW3 `5.16.2.1.1`'s outdated HTTPS/TLS stack so GitHub Pages works directly without any proxy.)*
4. Safely **Eject** the Kindle and unplug USB.

---

## Step 5: Test & Launch on Your Kindle
1. Turn **Airplane Mode OFF** and connect to your home Wi-Fi *(only after OTA Blocker is enabled!)*.
2. Open **KUAL** from your Kindle library → **Desk Dashboard** → tap **Fetch Once (Test Mode)**.
   - Wait ~10–15 seconds for Wi-Fi to connect and draw the screen.
   - Check orientation on your desk! If upside-down for how your stand/case sits, change `"rotate_deg": 90` to `270` in `config.json` and push.
3. Once **Fetch Once** looks crisp, open **KUAL → Desk Dashboard → Start Dashboard Loop**.
   - Updates every **30 minutes** during daytime (`06:00–23:00` IST).
   - Sleeps straight through quiet hours (`23:00–06:00`) via RTC deep sleep (`rtcwake`) to give **2–6 weeks** of battery life.
   - Performs a full `GC16` flash every 10 refreshes to clear e-ink ghosting.

---

## Step 6: Daily Operations & Battery Care
- **Sync your Personal OS (`schedule_blocks`, `backlog_items`, `flashcards`) anytime:**
  ```powershell
  .venv\Scripts\python.exe scripts\sync_personal_os.py --push
  ```
  This reads `D:\personal-os\data\personal_os.db` strictly **read-only** (ignoring financial tables), updates `data/tasks.json` and `data/flashcards.json`, and pushes to GitHub to trigger an immediate rebuild.
- **Edit tasks from your phone:** Edit `data/tasks.json` directly in the GitHub web/mobile UI.
- **Return to reading (KOReader / Kindle UI):** Hold the power button or run **KUAL → Desk Dashboard → Stop & Restore Kindle UI** (re-enables Kindle screensaver).
- **Battery health:** Run on battery and recharge every few weeks when the `LOW BATTERY` banner appears — avoid leaving an older Li-ion Kindle plugged into a wall charger 24/7 at 100%.
