# Writing analyzer

This is the web app that Claude Code built in the Week 08 lecture. It helps you improve a request that you write for an AI agent. It marks wording that needs a question, strikes through words it suggests cutting, and lists missing details. You write every revision yourself.

The app is plain HTML, CSS and JavaScript in `static/`, served by one Python program, `server.py`. There is nothing to install.

## Setup

Extract `writing-analyzer-demo.zip` anywhere outside `business-agent-lab/`. The folder is a project of its own.

```text
writing-analyzer-demo/
├── README.md
├── REQUIREMENTS.md     The product requirements Claude Code read from Notion
├── server.py
├── settings.py
├── static/
├── .env.example
└── .gitignore          Excludes .env
```

The server reads your OpenRouter key from a file named `.env` in this folder. Copy the `.env` file from your `business-agent-lab/` folder into `writing-analyzer-demo/`. Do not paste the key into a script or a terminal command.

If you have no `.env` file, copy `.env.example`, name the copy `.env`, and replace `your-key-here` with your key in an editor.

## Run the app

You need Python 3.9 or newer. Open a terminal in `writing-analyzer-demo/`.

```bash
python3 server.py
```

On Windows, use `python server.py`. The terminal prints the address of the app. Open http://127.0.0.1:8000 in a browser. The address works only on your own computer and only while the server runs. Stop the server with Ctrl+C.

If port 8000 is already in use, choose another port. The address then ends with that number.

```bash
python3 server.py --port 8001
```

## What to know

- Your draft and your notes are sent to OpenRouter and to the model provider. Do not paste anything you do not want them to see. Free model providers may keep the text you send.
- The model is set in `settings.py` (`MODEL`). A free model can be slow or busy. If an analysis fails, the page keeps your text, and you can try again.
- In the lecture the app also saved each round to a Supabase database. Your copy has no database, so nothing is saved, and each round says so. Saving needs your own Supabase project with the table that `server.py` writes to, and this copy does not set one up.
- `api/index.py` and `vercel.json` are used only when the app is published on Vercel. You do not need them to run the app on your computer.
- Reloading the page clears the rounds from the page.

## If you put this folder under Git

The `.gitignore` in this folder excludes `.env`. Before your first commit, run this in `writing-analyzer-demo/`.

```bash
git check-ignore .env
```

The command must print `.env`. If it prints nothing, do not commit. If you already committed a key, contact the instructor.
