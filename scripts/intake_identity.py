"""Verify maintainer identity through a trusted authenticated GitHub transport."""
import re


def authenticate_owner(request, repository, expected_owner):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Invalid repository")
    if not isinstance(expected_owner, str) or not expected_owner:
        raise ValueError("Missing configured owner")
    user = request("/user")
    repo = request("/repos/" + repository)
    login = user.get("login")
    owner = repo.get("owner", {}).get("login")
    full_name = repo.get("full_name")
    return (isinstance(login, str) and isinstance(owner, str)
            and isinstance(full_name, str)
            and full_name.casefold() == repository.casefold()
            and login.casefold() == owner.casefold() == expected_owner.casefold()
            and repo.get("permissions", {}).get("admin") is True)
