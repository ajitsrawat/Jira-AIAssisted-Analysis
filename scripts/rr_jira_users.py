"""
Allowlisted Jira users for R&R workflow assignment.

Use this dataset to validate assignee choices before updating Jira.
"""

USERS_FETCHED_ON = "2026-04-13"

USERS = [
    {
        "display_name": "Ajit Rawat (Nokia)",
        "email": "ajit.rawat@nokia.com",
        "username": "ajirawat",
        "user_key": "ajirawat",
    },
    {
        "display_name": "Ishan Patni (Nokia)",
        "email": "ishan.patni@nokia.com",
        "username": "patni",
        "user_key": "JIRAUSER417747",
    },
    {
        "display_name": "Lakshitha K S (Nokia)",
        "email": "lakshitha.k_s@nokia.com",
        "username": "lakks",
        "user_key": "JIRAUSER471240",
    },
    {
        "display_name": "Midhun Kuppadakath Veetil (Nokia)",
        "email": "midhun.kuppadakath_veetil@nokia.com",
        "username": "kuppadak",
        "user_key": "JIRAUSER476556",
    },
    {
        "display_name": "Nisha K V (Nokia)",
        "email": "nisha.k_v@nokia.com",
        "username": "nikv",
        "user_key": "nikv",
    },
    {
        "display_name": "Penugonda Niharika (Nokia)",
        "email": "penugonda.niharika@nokia.com",
        "username": "pniharik",
        "user_key": "JIRAUSER491048",
    },
    {
        "display_name": "Ragini K (Nokia)",
        "email": "ragini.k@nokia.com",
        "username": "ragik",
        "user_key": "ragik",
    },
    {
        "display_name": "Rajnarayan Jena (Nokia)",
        "email": "rajnarayan.jena@nokia.com",
        "username": "rajnjena",
        "user_key": "JIRAUSER489139",
    },
    {
        "display_name": "Sachinkumar Imagoudanavar (Nokia)",
        "email": "sachinkumar.imagoudanavar@nokia.com",
        "username": "imagouda",
        "user_key": "JIRAUSER419245",
    },
    {
        "display_name": "Sarvesh 1. Singh (Nokia)",
        "email": "sarvesh.1.singh@nokia.com",
        "username": "sarvsing",
        "user_key": "sarvsing",
    },
    {
        "display_name": "Shankar Arkasali (Nokia)",
        "email": "shankar.arkasali@nokia.com",
        "username": "arkasali",
        "user_key": "JIRAUSER397960",
    },
    {
        "display_name": "Shashank 1. Garg (Nokia)",
        "email": "shashank.garg@nokia.com",
        "username": "shagarg",
        "user_key": "shagarg",
    },
    {
        "display_name": "T Anil Kumar (Nokia)",
        "email": "t_anil.kumar@nokia.com",
        "username": "t3kumar",
        "user_key": "t3kumar",
    },
    {
        "display_name": "Vivekananda Kalmat (Nokia)",
        "email": "vivekananda.kalmat@nokia.com",
        "username": "swamikal",
        "user_key": "JIRAUSER417661",
    },
]

_LOOKUP = {}
for user in USERS:
    for key in ("email", "username", "user_key", "display_name"):
        value = user.get(key)
        if value:
            _LOOKUP[value.lower()] = user


def resolve_user(identifier: str):
    """Resolve a user from email/username/key/display name (case-insensitive)."""
    if not identifier:
        return None
    return _LOOKUP.get(identifier.strip().lower())


def is_rr_team_member(identifier: str) -> bool:
    """True if identifier resolves to one of the allowlisted R&R users."""
    return resolve_user(identifier) is not None


def resolve_assignee_from_fields(assignee_obj):
    """
    Resolve Jira assignee object against allowlist using multiple identifiers.
    Tries: username/name, user_key/key, emailAddress, displayName.
    """
    if assignee_obj is None:
        return None

    candidates = [
        getattr(assignee_obj, "name", None),
        getattr(assignee_obj, "key", None),
        getattr(assignee_obj, "emailAddress", None),
        getattr(assignee_obj, "displayName", None),
    ]
    for value in candidates:
        if value:
            resolved = resolve_user(value)
            if resolved:
                return resolved
    return None


def all_users():
    return list(USERS)


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 1:
        print(f"Users fetched: {USERS_FETCHED_ON}, total={len(USERS)}")
        for user in USERS:
            print(f"{user['display_name']} | {user['email']} | {user['username']} | {user['user_key']}")
    else:
        found = resolve_user(sys.argv[1])
        print(found if found else "NOT_FOUND")

