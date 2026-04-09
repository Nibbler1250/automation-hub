"""Système de permissions par rôle pour le RBAC."""

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"*"},
    "operator": {
        "projects:read", "projects:write",
        "machines:read", "machines:write", "machines:ssh",
        "jobs:read", "jobs:write", "jobs:execute",
        "sources:read", "sources:write", "sources:poll",
        "feed:read", "feed:write",
        "automations:read", "automations:write", "automations:execute",
        "skills:read", "skills:write", "skills:execute",
        "alerts:read", "alerts:write", "alerts:acknowledge",
        "workflows:read", "workflows:write",
        "audit:read",
        "subscriptions:read", "subscriptions:write",
    },
    "viewer": {
        "projects:read",
        "machines:read",
        "jobs:read",
        "sources:read",
        "feed:read",
        "automations:read",
        "skills:read",
        "alerts:read",
        "workflows:read",
        "audit:read",
        "subscriptions:read",
    },
}


def has_permission(role: str, permission: str) -> bool:
    """Vérifie si un rôle a une permission donnée."""
    perms = ROLE_PERMISSIONS.get(role, set())
    return "*" in perms or permission in perms


def get_role_permissions(role: str) -> set[str]:
    """Retourne l'ensemble des permissions d'un rôle."""
    return ROLE_PERMISSIONS.get(role, set())
