---
title: Sahay API
emoji: 🤝
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

# Sahay backend on a Hugging Face Docker Space

This folder is the alternative to Render. A free CPU Space has 16 GB RAM, so you can
also turn on real multilingual embeddings (`EMBEDDING_BACKEND=sentence_transformers`).

How to use: see "Option B: Hugging Face Spaces" in the main README. In short, create a
Docker Space, copy `backend/app`, `backend/requirements.txt` (and optionally
`backend/requirements-ml.txt`) plus this folder's `Dockerfile` and `README.md` into the
Space repository, and add `GROQ_API_KEY`, `ADMIN_TOKEN` and `ALLOWED_ORIGINS` as Space secrets.
