"""GitHub Discussions client using the GraphQL API."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_GRAPHQL_URL = "https://api.github.com/graphql"


class GitHubDiscussionsClient:
    """Client for creating GitHub Discussions via the GraphQL API."""

    def __init__(self, token: str) -> None:
        self.token = token

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
        }

    async def _graphql(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        """Execute a GraphQL query."""
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables

        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(_GRAPHQL_URL, headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()

        if "errors" in data:
            error_msg = "; ".join(e.get("message", str(e)) for e in data["errors"])
            raise RuntimeError(f"GraphQL errors: {error_msg}")

        return data.get("data", {})

    async def get_repository_id(self, owner: str, name: str) -> str:
        """Get the node ID for a repository."""
        query = """
        query($owner: String!, $name: String!) {
            repository(owner: $owner, name: $name) {
                id
            }
        }
        """
        data = await self._graphql(query, {"owner": owner, "name": name})
        repo = data.get("repository")
        if not repo:
            raise ValueError(f"Repository {owner}/{name} not found")
        return repo["id"]

    async def get_discussion_category_id(
        self, owner: str, name: str, category_name: str
    ) -> str:
        """Get the node ID for a discussion category by name."""
        query = """
        query($owner: String!, $name: String!) {
            repository(owner: $owner, name: $name) {
                discussionCategories(first: 25) {
                    nodes {
                        id
                        name
                    }
                }
            }
        }
        """
        data = await self._graphql(query, {"owner": owner, "name": name})
        repo = data.get("repository")
        if not repo:
            raise ValueError(f"Repository {owner}/{name} not found")

        categories = repo.get("discussionCategories", {}).get("nodes", [])
        for cat in categories:
            if cat["name"].lower() == category_name.lower():
                return cat["id"]

        available = [c["name"] for c in categories]
        raise ValueError(
            f"Category '{category_name}' not found. Available: {', '.join(available)}"
        )

    async def create_discussion(
        self,
        owner: str,
        name: str,
        category_name: str,
        title: str,
        body: str,
    ) -> dict[str, Any]:
        """Create a new discussion in a repository.

        Args:
            owner: Repository owner.
            name: Repository name.
            category_name: Discussion category name (e.g. "General").
            title: Discussion title.
            body: Discussion body (Markdown).

        Returns:
            Dict with discussion id, url, and number.
        """
        repo_id = await self.get_repository_id(owner, name)
        category_id = await self.get_discussion_category_id(owner, name, category_name)

        mutation = """
        mutation($repositoryId: ID!, $categoryId: ID!, $title: String!, $body: String!) {
            createDiscussion(input: {
                repositoryId: $repositoryId,
                categoryId: $categoryId,
                title: $title,
                body: $body
            }) {
                discussion {
                    id
                    url
                    number
                    title
                }
            }
        }
        """
        data = await self._graphql(mutation, {
            "repositoryId": repo_id,
            "categoryId": category_id,
            "title": title,
            "body": body,
        })

        discussion = data.get("createDiscussion", {}).get("discussion", {})
        logger.info(
            "Created discussion #%s in %s/%s: %s",
            discussion.get("number"),
            owner,
            name,
            discussion.get("url"),
        )
        return discussion
