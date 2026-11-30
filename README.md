# Focus Day — Autonomous Cognitive Work System 🎯⚡
> **A SkillBridge Startup Venture | Founder & Chief Architect: Mr. Yash Jha**  
> *An intelligent, local-first daily productivity operating system that turns messy brain dumps into structured, time-blocked execution schedules using on-device AI.*

> ⚠️ **CLIENT DEMO & PROPRIETARY NOTICE**: This software and architecture represent proprietary technology developed by **Mr. Yash Jha** for his startup **SkillBridge**. Provided strictly for client demonstration and evaluation.

---

## 🌟 Executive Overview

**Focus Day** is built for professionals, developers, and executive leaders who struggle with task overwhelm, prioritization paralysis, and fragmented focus.

Instead of demanding rigid to-do list grooming, Focus Day embraces how humans actually think: you dump everything currently on your mind in plain text, mark your fixed commitments (gym, client meetings, appointments), and let an AI secretary organize a realistic, time-blocked day.

Once planned, Focus Day locks into execution mode: one task at a time, backed by an integrated Pomodoro timer, distraction parking lot, and end-of-day reflection review.

---

## 🚀 Key Innovations & Features

1. **Unstructured Brain Dump $\rightarrow$ Structured Daily Schedule**:
   - Write thoughts naturally (one item per line) without organizing them first.
   - Intelligent task length estimation and logical sequence generation.
2. **Fixed Commitment Protection**:
   - Define immovables (e.g. 2:00 PM – 4:00 PM Gym or Client meetings).
   - The scheduler dynamically routes deep work blocks around fixed commitments.
3. **100% Local AI Integration (Ollama)**:
   - Connects to local models (e.g. `qwen2.5-coder:7b`) via a lightweight Python proxy.
   - **Zero API costs, zero data leaving your machine, 100% offline-ready**.
4. **Execution Queue**:
   - Categorized tasks (`Backend`, `DSA`, `Freelancing`, `Study`, `Admin`) with estimated minute budgets.
   - Outcome-oriented task framing (e.g. *"Implement auth endpoint"* instead of *"Work on backend"*).
5. **Integrated Focus + Break Timer**:
   - Configurable focus intervals (25m Pomodoro, 50m deep work, 40m sprint).
   - Real-time countdown clock, daily focused minutes tally, and break reminders.
6. **Distraction Parking Lot**:
   - Quick capture field (*"Capture it, don't follow it"*) to dump sudden urges and intrusive thoughts without derailing current focus.
7. **End-of-Day Output Review**:
   - Guided retrospectives: *"What did I finish?"* (concrete deliverables) and *"What pulled me off track?"* (friction triggers).

---

## 🛠️ Architecture & Tech Stack

- **Frontend**: Clean Vanilla JavaScript (ES6+), HTML5 semantic structure, and reactive CSS design tokens (responsive dark/light adaptive surfaces, Inter typography, forest green editorial palette).
- **Backend / Helper**: Python 3 standard library (`http.server.ThreadingHTTPServer` and `urllib.request`). Zero external dependencies or `pip install` required.
- **AI Engine**: Ollama API (`/api/chat` and `/api/tags`) running locally at `127.0.0.1:11434` with structured JSON format enforcement.
- **Storage**: Browser LocalStorage for instant persistence with zero remote telemetry (100% HIPAA/GDPR private).

---

## ⚡ Quick Start (Local Demo)

### 1. Ensure Ollama is running
```bash
ollama run qwen2.5-coder:7b
```

### 2. Start the Focus Day Server
```bash
python3 server.py [PORT]
# Example:
python3 server.py 8080
```

### 3. Open in Browser
Navigate to `http://127.0.0.1:8080`.

---

## 🏢 Intellectual Property & Inquiries
- **Startup Venture**: **SkillBridge**
- **Founder & Chief Architect**: **Mr. Yash Jha**
- **Official GitHub**: [https://github.com/YashJha22/focus-day](https://github.com/YashJha22/focus-day)
- **Documentation**: [Focus_Day_Client_Documentation.pdf](Focus_Day_Client_Documentation.pdf)
