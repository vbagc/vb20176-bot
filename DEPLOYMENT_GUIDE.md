# VB20176 Bot — Live Karne Ke Steps
## Complete Deployment Guide (Hinglish)

---

## PHASE 1 — Database Setup (Supabase)

### Step 1.1 — Supabase Account aur Project Banao

1. **https://supabase.com** pe jaao → "Start your project" → GitHub se sign up karo (free hai)

2. "New Project" click karo:
   - Organization: apna naam
   - Project name: `vb20176-maintenance`
   - Database Password: ek strong password rakho (yaad rakhna ya note karna)
   - Region: **Southeast Asia (Singapore)** — India k sabse paas hai
   - Click "Create new project" — 2 minute lagenge

3. Project ready hone ke baad, left sidebar mein **Settings → API** pe jaao aur yeh teen cheezein note karo:
   ```
   Project URL:      https://xxxxxxxxxxxxx.supabase.co  ← SUPABASE_URL
   anon public key:  eyJhbGciOiJIUzI1NiIs...           ← SUPABASE_ANON_KEY
   service_role key: eyJhbGciOiJIUzI1NiIs...           ← SUPABASE_SERVICE_KEY
   ```
   ⚠️ service_role key kisi ko mat dikhana — yeh full access deta hai

---

### Step 1.2 — Schema Create Karo

1. Supabase dashboard mein **SQL Editor** pe click karo (left sidebar)
2. "New Query" click karo
3. `database/01_schema.sql` ka poora content copy-paste karo
4. **Run** button dabao (ya Ctrl+Enter)
5. Neeche "Success" message aaye toh sahi hai

---

### Step 1.3 — Coach Master Seed Karo

1. SQL Editor mein phir "New Query"
2. `database/02_seed_coach_master.sql` ka content paste karo
3. Run karo
4. Result mein 16 rows dikhengi — C1 se C14 + E1, E2

---

### Step 1.4 — Sections Seed Karo

1. "New Query"
2. `database/03_seed_sections.sql` paste karo
3. Run karo
4. Result mein: `electrical: 44, mechanical: 9` dikhega

---

### Step 1.5 — Storage Bucket Banao

1. Left sidebar mein **Storage** pe click karo
2. "New bucket" click karo:
   - Name: `maintenance-photos`
   - Public bucket: **OFF** (private rakhna)
3. Create karo

---

### Step 1.6 — Activities Seed Script Chalao (Python)

Apne computer pe:

```bash
# Project folder mein jaao
cd "D:\9m telegram bot\vb20176_bot"

# Virtual environment banao
python -m venv venv
venv\Scripts\activate        # Windows pe
# source venv/bin/activate   # Mac/Linux pe

# Dependencies install karo
pip install supabase openpyxl python-dotenv

# .env file banao
copy .env.example .env
# .env file mein SUPABASE_URL aur SUPABASE_SERVICE_KEY fill karo

# Seed script chalao
python database/seed_activities.py
```

Output kuch aisa dikhega:
```
✅ Electrical: 674 inserted
✅ Mechanical: 367 inserted
✅ All 1,041 activities seeded correctly!
```

---

## PHASE 2 — Telegram Bot Banao

### Step 2.1 — BotFather se Bot Create Karo

1. Telegram pe **@BotFather** search karo aur open karo
2. `/newbot` type karo
3. Bot ka naam do: `VB20176 Maintenance Bot`
4. Username do: `vb20176_agc_bot` (ya jo available ho, `_bot` end pe zaroori)
5. BotFather dega:
   ```
   HTTP API Token: 7xxxxxxxxxx:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
   Yahi hai `TELEGRAM_BOT_TOKEN` — note karo

6. Phir `/setdescription` karke description set karo:
   ```
   VB20176 (Rake 42) — 9M Maintenance Tracker
   AGC Depot, North Central Railway
   ```

---

### Step 2.2 — Supervisor Group Banao

1. Telegram pe new group banao: `VB20176 — 9M Updates`
2. Apne bot ko group mein add karo (`@vb20176_agc_bot` search karke)
3. Bot ko **Admin** banao (taaki post kar sake):
   - Group settings → Administrators → Add Administrator → bot select karo
   - "Post Messages" permission ON rakho
4. Group mein koi bhi message bhejo, phir is URL pe jaao (browser mein):
   ```
   https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getUpdates
   ```
5. Response mein `"chat":{"id":-100xxxxxxxxxx}` dikhega — yahi `SUPERVISOR_GROUP_ID` hai

---

## PHASE 3 — Groq API Key Lo

1. **https://console.groq.com** pe jaao → Sign up (free hai)
2. Left menu mein **API Keys** → "Create API Key"
3. Name: `vb20176-bot`
4. Key copy karo — yahi `GROQ_API_KEY` hai
5. Free tier mein per minute 30 requests aur per day 14,400 requests milte hain — humara use ke liye plenty hai

---

## PHASE 4 — Bot Code Deploy Karo (Railway.app)

### Step 4.1 — GitHub pe Code Upload Karo

1. **https://github.com** pe account banao agar nahi hai
2. New repository banao: `vb20176-bot` (Private rakhna)
3. `vb20176_bot/` folder ka code GitHub pe push karo:
   ```bash
   cd "D:\9m telegram bot\vb20176_bot"
   git init
   git add .
   git commit -m "Initial bot code"
   git remote add origin https://github.com/tumhara_username/vb20176-bot.git
   git push -u origin main
   ```
   ⚠️ `.env` file `.gitignore` mein daalna — real keys GitHub pe mat jaane dena

---

### Step 4.2 — Railway.app pe Deploy Karo

1. **https://railway.app** pe jaao → GitHub se login karo
2. "New Project" → "Deploy from GitHub repo" → `vb20176-bot` select karo
3. Railway automatically deploy karega

4. **Environment Variables** set karo (Railway dashboard → Variables tab):
   ```
   TELEGRAM_BOT_TOKEN    = (BotFather wala token)
   GROQ_API_KEY          = (Groq wala key)
   SUPABASE_URL          = (Supabase wala URL)
   SUPABASE_ANON_KEY     = (Supabase anon key)
   SUPABASE_SERVICE_KEY  = (Supabase service key)
   SUPERVISOR_GROUP_ID   = (group ka ID)
   MINIAPP_URL           = (baad mein fill karenge)
   ```

5. Railway tumhe ek URL dega jaise:
   ```
   https://vb20176-bot-production.up.railway.app
   ```
   Yahi hai `WEBHOOK_URL` ka base

---

### Step 4.3 — Webhook Set Karo

Railway pe deploy hone ke baad, browser mein yeh URL kholo:
```
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/setWebhook?url=https://vb20176-bot-production.up.railway.app/webhook
```

Response aana chahiye:
```json
{"ok": true, "result": true, "description": "Webhook was set"}
```

Verify karo:
```
https://api.telegram.org/bot<TELEGRAM_BOT_TOKEN>/getWebhookInfo
```

---

## PHASE 5 — Mini App Host Karo

Mini App ek simple HTML page hai jo Telegram ke andar khulti hai measurements lene ke liye.

### Option A — Railway pe hi host karo (recommended)
Bot ke saath hi `miniapp/` folder serve hoga. Railway ka same URL use karo:
```
MINIAPP_URL = https://vb20176-bot-production.up.railway.app/miniapp
```

### Option B — Vercel pe host karo (free, fast)
1. **https://vercel.com** → GitHub se login
2. New Project → `vb20176-bot` repo → Root Directory: `miniapp/`
3. Deploy karo — milega:
   ```
   https://vb20176-miniapp.vercel.app
   ```
4. Yahi `MINIAPP_URL` hai — Railway Variables mein update karo

---

## PHASE 6 — Final Testing

### Testing checklist:

**Basic bot:**
```
Telegram pe apne bot se baat karo:
  /start         → Welcome message aana chahiye
  /register      → Naam aur designation poochna chahiye
  /status        → Aaj ka progress dikhna chahiye (0%)
  /next          → Pehli pending activity suggest honi chahiye
```

**Work log karna:**
```
"C3 ki pantograph activities 1 se 5 done, Ramesh ne ki"
→ Bot confirm kare aur Supabase mein 5 entries ho
→ Supervisor group mein update aaye
```

**Measurement form:**
```
"C3 ka carbon strip wear check karna hai"
→ Bot "Open Measurement Form" button bheje
→ Form khule Telegram ke andar
→ Values fill karo → Submit karo
→ Supabase mein measurement_data save ho
→ Agar value < 21mm ho → is_flagged = TRUE + supervisor alert
```

**Out of range:**
```
C3 mein carbon strip 15mm enter karo
→ Bot "⚠️ Value out of range" dikhaye
→ Supervisor group mein alert jaaye
```

---

## QUICK REFERENCE — Saari Keys Kahan Milti Hain

| Key | Kahan se milegi |
|-----|-----------------|
| `TELEGRAM_BOT_TOKEN` | @BotFather → /newbot |
| `GROQ_API_KEY` | console.groq.com → API Keys |
| `SUPABASE_URL` | Supabase → Settings → API → Project URL |
| `SUPABASE_ANON_KEY` | Supabase → Settings → API → anon public |
| `SUPABASE_SERVICE_KEY` | Supabase → Settings → API → service_role |
| `SUPERVISOR_GROUP_ID` | getUpdates API call ke baad |
| `MINIAPP_URL` | Railway/Vercel deploy ke baad |
| `WEBHOOK_URL` | Railway deploy ke baad |

---

## APPROXIMATE TIME ESTIMATE

| Step | Time |
|------|------|
| Supabase setup + schema | 20 min |
| Seed data run karna | 10 min |
| BotFather + group setup | 15 min |
| Groq API key | 5 min |
| GitHub + Railway deploy | 30 min |
| Webhook + testing | 20 min |
| **Total** | **~1.5 hours** |

---

## SUPPORT CONTACTS

- Supabase docs: https://supabase.com/docs
- python-telegram-bot docs: https://python-telegram-bot.org
- Railway docs: https://docs.railway.app
- Groq docs: https://console.groq.com/docs

---

*Prepared for Upen — C&W Department, AGC Depot, NCR | VB20176 (Rake 42) 9M Maintenance Bot*
