# Instructions — RAG Project (MongoDB Atlas + Gemini)

All commands in one place, in order. Run from inside the
`rag-mongodb-project/` folder unless noted otherwise.

---

## 1. Unzip and enter the project

```bash
unzip rag-mongodb-project-v2.zip
cd rag-mongodb-project
```

---

## 2. Create and activate a virtual environment

Creates a local, isolated Python environment so `pip install` doesn't
touch your system Python (fixes `externally-managed-environment` error).

```bash
python3 -m venv venv
```

Activate it:

```bash
# Linux / macOS
source venv/bin/activate

# Windows (PowerShell)
venv\Scripts\Activate.ps1
```

Your terminal prompt should now start with `(venv)`. Every command
below assumes the venv is active.

To leave the venv later:

```bash
deactivate
```

---

## 3. Install dependencies

```bash
pip install -r requirements.txt
```

---

## 4. Set up environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in the real values:

```env
GEMINI_API_KEY="your-gemini-api-key"
MONGO_URI="mongodb+srv://<username>:<password>@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority"
```

- `GEMINI_API_KEY` — from Google AI Studio.
- `MONGO_URI` — from Atlas: **Connect → Drivers → Python** (3.6 or
  later). Replace `<username>` and `<password>` with your actual
  **Database Access** user credentials (Database Access in the Atlas
  sidebar, not your Atlas login). Remove the `<` `>` brackets — don't
  leave them in.
- Make sure your current IP is allowlisted in **Network Access** in
  Atlas, or every connection will time out.

---

## 5. Create the Atlas Vector Search index

In the Atlas UI: **Search & Vector Search → Create Search Index →
JSON Editor**.

- Database: `rag_db`
- Collection: `knowledge_chunks`
- Index Name: `vector_index` (must match exactly)

Paste this definition:

```json
{
  "fields": [
    { "type": "vector", "path": "embedding", "numDimensions": 768, "similarity": "cosine" },
    { "type": "filter", "path": "owner_id" },
    { "type": "filter", "path": "source_file" }
  ]
}
```

Wait for the index status to show **Active** before running the app.

---

## 6. Add your documents

Put `.pdf`, `.docx`, or `.txt` files under `data/<owner_id>/`, e.g.:

```bash
mkdir -p data/alice
# copy your files into data/alice/
```

`<owner_id>` can be any name you choose — just use the same one
consistently for `--ingest` and `--query` below.

---

## 7. Ingest documents (build the embeddings)

```bash
python main.py --owner alice --ingest
```

This parses each file, chunks it, embeds each chunk via Gemini, and
stores the chunks + vectors in MongoDB. Look for `Inserted N chunk(s)
from <filename>` in the logs — that confirms it reached Atlas.

Re-running this command is safe: unchanged files are skipped,
changed files are re-embedded and replaced (no duplicates).

---

## 8. Ask a question

```bash
python main.py --owner alice --query "your question here"
```

---

## Verifying data reached Atlas

Atlas dashboard → **Browse Collections** → `rag_db` →
`knowledge_chunks`. You should see documents with `owner_id`,
`source_file`, `text`, and `embedding` (a 768-number array) fields.

---

## Troubleshooting

**`externally-managed-environment` on pip install**
→ You're not inside the venv. Activate it first (step 2), then
`pip install -r requirements.txt` again.

**`pymongo.errors.OperationFailure: bad auth`**
→ `MONGO_URI` username/password is wrong. Reset the password under
**Database Access** in Atlas, update `.env`, remove any leftover
`<` `>` brackets, and URL-encode special characters in the password
(e.g. `@` → `%40`) — or just use a plain alphanumeric password to
avoid this entirely.

**Connection times out / can't reach cluster**
→ Check **Network Access** in Atlas — your current IP must be
allowlisted.

**"No such directory: data/\<owner\>"**
→ Create `data/<owner_id>/` and add at least one supported file
before running `--ingest`.

**Missing environment variable error on startup**
→ `.env` is missing `GEMINI_API_KEY` or `MONGO_URI`, or `.env` wasn't
created from `.env.example` in the right folder.

