# ClaimKit browser workbench

Start the local app from the repository root. It uses the same core dependencies as the CLI.

```sh
python -m pip install -r requirements.txt
python scripts/web_app.py
```

Open the printed URL, normally `http://127.0.0.1:8765`. Use `--port` to choose another port if needed. Start with a synthetic example or fill in the case fields. Use structured case JSON to include an existing activity log. Open the official sources and confirm they apply before requesting a live calculation or escalation route.

The app runs on the loopback interface, keeps case data in session memory, and writes a ZIP only when you download it. Built-in browser controls and download history can retain local traces, so use an appropriate device for private cases. Stop the server when you finish. This local server is intended for individual use on a trusted device.
