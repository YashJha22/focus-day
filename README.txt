FOCUS DAY — LOCAL OLLAMA VERSION

This package runs the Focus Day website locally on your Mac and connects it to your already-installed Ollama model. It does not download a model, require an API key, or use a hosted AI API.

START
1. Unzip this folder somewhere convenient, such as Downloads.
2. Make sure Ollama is running. You already verified qwen2.5-coder:7b works.
3. Open Terminal and enter the folder. Example if it is in Downloads:
   cd ~/Downloads/focus-day-local
4. Start Focus Day:
   python3 server.py
5. Open this address in your browser:
   http://127.0.0.1:8000
6. Leave the Terminal window open while using Focus Day. In the website, the Ollama URL should already be http://localhost:8000/ollama and the model should be qwen2.5-coder:7b.
7. Paste a small test brain dump and click “Ask Ollama to arrange my day”.

STOP
Return to the Terminal window and press Ctrl+C. This stops the Focus Day helper. Ollama can be quit separately when you are finished using AI.

SAFETY / LIMITATIONS
- The helper binds only to 127.0.0.1 (your own Mac), not your Wi-Fi network or the public internet.
- It uses Python's standard library; no pip installs or Docker required.
- Task data is saved by the browser on this Mac. This version does not sync across devices yet.
- Ollama still uses some RAM/CPU while generating. No additional model is downloaded by this package.
- Do not expose port 8000 or Ollama's port 11434 to the public internet.
