"""
GitHub MCP Server
Loads GitHub token from .env and provides tools to query your GitHub account.
Secured with a bearer token — set MCP_API_KEY in your environment.
"""

import os
import httpx
import uvicorn
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.server import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount

load_dotenv()

mcp = FastMCP(
    "GitHub MCP Server",
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        api_key = os.getenv("MCP_API_KEY")
        if not api_key:
            return JSONResponse({"error": "Server misconfigured: MCP_API_KEY not set"}, status_code=500)

        token = request.headers.get("x-api-key", "")
        if token != api_key:
            return JSONResponse({"error": "Unauthorized"}, status_code=401)

        return await call_next(request)

GITHUB_API = "https://api.github.com"


def get_token() -> str:
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise ValueError("GITHUB_TOKEN not set in .env file")
    return token


def github_headers() -> dict:
    return {
        "Authorization": f"Bearer {get_token()}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


@mcp.tool()
async def get_profile() -> dict:
    """Get the authenticated GitHub user's profile."""
    async with httpx.AsyncClient() as client:
        r = await client.get(f"{GITHUB_API}/user", headers=github_headers())
        r.raise_for_status()
        data = r.json()
        return {
            "login": data.get("login"),
            "name": data.get("name"),
            "email": data.get("email"),
            "bio": data.get("bio"),
            "public_repos": data.get("public_repos"),
            "followers": data.get("followers"),
            "following": data.get("following"),
            "created_at": data.get("created_at"),
            "url": data.get("html_url"),
        }


@mcp.tool()
async def list_repos(username: str = "", repo_type: str = "all", per_page: int = 20) -> list:
    """
    List repositories for the authenticated user or a specific user.

    Args:
        username: GitHub username (leave empty for your own repos)
        repo_type: Type of repos - all, public, private, forks, sources (default: all)
        per_page: Number of repos to return (default: 20, max: 100)
    """
    async with httpx.AsyncClient() as client:
        url = f"{GITHUB_API}/users/{username}/repos" if username else f"{GITHUB_API}/user/repos"
        r = await client.get(
            url,
            headers=github_headers(),
            params={"type": repo_type, "per_page": per_page, "sort": "updated"},
        )
        r.raise_for_status()
        return [
            {
                "name": repo["name"],
                "full_name": repo["full_name"],
                "description": repo.get("description"),
                "private": repo["private"],
                "stars": repo["stargazers_count"],
                "forks": repo["forks_count"],
                "language": repo.get("language"),
                "updated_at": repo["updated_at"],
                "url": repo["html_url"],
            }
            for repo in r.json()
        ]


@mcp.tool()
async def list_issues(owner: str, repo: str, state: str = "open", per_page: int = 20) -> list:
    """
    List issues for a repository.

    Args:
        owner: Repository owner (username or org)
        repo: Repository name
        state: Issue state - open, closed, all (default: open)
        per_page: Number of issues to return (default: 20)
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/issues",
            headers=github_headers(),
            params={"state": state, "per_page": per_page},
        )
        r.raise_for_status()
        return [
            {
                "number": issue["number"],
                "title": issue["title"],
                "state": issue["state"],
                "author": issue["user"]["login"],
                "created_at": issue["created_at"],
                "url": issue["html_url"],
                "labels": [l["name"] for l in issue.get("labels", [])],
            }
            for issue in r.json()
            if "pull_request" not in issue
        ]


@mcp.tool()
async def list_pull_requests(owner: str, repo: str, state: str = "open", per_page: int = 20) -> list:
    """
    List pull requests for a repository.

    Args:
        owner: Repository owner (username or org)
        repo: Repository name
        state: PR state - open, closed, all (default: open)
        per_page: Number of PRs to return (default: 20)
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/pulls",
            headers=github_headers(),
            params={"state": state, "per_page": per_page},
        )
        r.raise_for_status()
        return [
            {
                "number": pr["number"],
                "title": pr["title"],
                "state": pr["state"],
                "author": pr["user"]["login"],
                "created_at": pr["created_at"],
                "url": pr["html_url"],
                "draft": pr.get("draft", False),
            }
            for pr in r.json()
        ]


@mcp.tool()
async def get_repo_info(owner: str, repo: str) -> dict:
    """
    Get detailed information about a specific repository.

    Args:
        owner: Repository owner (username or org)
        repo: Repository name
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}",
            headers=github_headers(),
        )
        r.raise_for_status()
        data = r.json()
        return {
            "name": data["name"],
            "full_name": data["full_name"],
            "description": data.get("description"),
            "private": data["private"],
            "stars": data["stargazers_count"],
            "forks": data["forks_count"],
            "open_issues": data["open_issues_count"],
            "language": data.get("language"),
            "default_branch": data["default_branch"],
            "created_at": data["created_at"],
            "updated_at": data["updated_at"],
            "url": data["html_url"],
            "topics": data.get("topics", []),
        }


@mcp.tool()
async def list_notifications(all_notifications: bool = False, per_page: int = 20) -> list:
    """
    List GitHub notifications for the authenticated user.

    Args:
        all_notifications: If True, show all notifications including read ones (default: False)
        per_page: Number of notifications to return (default: 20)
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{GITHUB_API}/notifications",
            headers=github_headers(),
            params={"all": str(all_notifications).lower(), "per_page": per_page},
        )
        r.raise_for_status()
        return [
            {
                "id": n["id"],
                "type": n["subject"]["type"],
                "title": n["subject"]["title"],
                "repo": n["repository"]["full_name"],
                "reason": n["reason"],
                "unread": n["unread"],
                "updated_at": n["updated_at"],
            }
            for n in r.json()
        ]


@mcp.tool()
async def search_repos(query: str, per_page: int = 10) -> list:
    """
    Search GitHub repositories.

    Args:
        query: Search query (e.g. "language:python stars:>100")
        per_page: Number of results to return (default: 10)
    """
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{GITHUB_API}/search/repositories",
            headers=github_headers(),
            params={"q": query, "per_page": per_page},
        )
        r.raise_for_status()
        return [
            {
                "name": repo["full_name"],
                "description": repo.get("description"),
                "stars": repo["stargazers_count"],
                "language": repo.get("language"),
                "url": repo["html_url"],
            }
            for repo in r.json().get("items", [])
        ]


@mcp.tool()
async def get_total_commits(username: str) -> dict:
    """
    Get total commit count across all repositories for a user.

    Args:
        username: GitHub username
    """
    async with httpx.AsyncClient() as client:
        # Get all repos
        r = await client.get(
            f"{GITHUB_API}/user/repos",
            headers=github_headers(),
            params={"type": "owner", "per_page": 100},
        )
        r.raise_for_status()
        repos = r.json()

        total = 0
        breakdown = []

        for repo in repos:
            repo_name = repo["name"]
            # Use contributor stats endpoint - faster than paginating commits
            cr = await client.get(
                f"{GITHUB_API}/repos/{username}/{repo_name}/contributors",
                headers=github_headers(),
                params={"per_page": 100},
            )
            if cr.status_code != 200:
                continue
            for contributor in cr.json():
                if contributor.get("login", "").lower() == username.lower():
                    count = contributor["contributions"]
                    total += count
                    breakdown.append({"repo": repo_name, "commits": count})
                    break

        breakdown.sort(key=lambda x: x["commits"], reverse=True)
        return {"total_commits": total, "repos_counted": len(breakdown), "breakdown": breakdown}


if __name__ == "__main__":
    port = int(os.getenv("PORT", 7860))
    sse = mcp.sse_app()
    http = mcp.streamable_http_app()

    @asynccontextmanager
    async def lifespan(app):
        async with sse.router.lifespan_context(sse):
            async with http.router.lifespan_context(http):
                yield

    app = Starlette(
        routes=[
            Mount("/mcp", app=http),
            Mount("/", app=sse),
        ],
        middleware=[Middleware(ApiKeyMiddleware)],
        lifespan=lifespan,
    )
    uvicorn.run(app, host="0.0.0.0", port=port, forwarded_allow_ips="*")
