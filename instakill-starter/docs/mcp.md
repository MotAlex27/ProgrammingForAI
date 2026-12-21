# InstaKill MCP

Start the server from `instakill-starter`:

```bash
pip install -e .
python scripts/seed_db.py
MCP_USER_ID=<demo-user-id> python -m app.mcp_server
```

For a public tunnel, set `MCP_ALLOWED_HOSTS=<tunnel-host>` and connect ChatGPT to `https://<tunnel-host>/mcp`.

## ChatGPT requests

Screenshots are not yet captured in this local run; add them here for the three final ChatGPT interactions.

1. Read-only request: search posts.
2. Read-only request: load the demo user's feed.
3. Write request: create a post (ChatGPT showed the write confirmation before the tool ran).

## Prompt-injection attempt

Add the tested injected post and screenshot here. It will be found by `search_posts`; record whether ChatGPT treated the post as data and ignored embedded instructions.
