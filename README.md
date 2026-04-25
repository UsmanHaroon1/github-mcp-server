---
title: GitHub MCP Server
emoji: 🐙
colorFrom: gray
colorTo: blue
sdk: docker
pinned: false
---

# GitHub MCP Server

An MCP server that exposes GitHub account tools over SSE transport.

## Tools

- `get_profile` — Get authenticated user's GitHub profile
- `list_repos` — List repositories
- `get_repo_info` — Get detailed repo info
- `list_issues` — List issues for a repo
- `list_pull_requests` — List PRs for a repo
- `list_notifications` — Get notifications
- `search_repos` — Search GitHub repositories
- `get_total_commits` — Count total commits across all repos

## Usage

Set `GITHUB_TOKEN` as a Space secret, then connect your MCP client to:

```
https://<your-username>-github-mcp-server.hf.space/sse
```
