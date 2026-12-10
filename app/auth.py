"""Demo login: the caller says who they are with an X-User-Email header, and the SERVER
looks up their role. The role is never taken from the request itself."""
from fastapi import Header, HTTPException

USERS = {
    "asha@example.com": "employee",
    "priya@example.com": "hr",
    "karthik@example.com": "it",
    "farah@example.com": "finance",
    "admin@example.com": "admin",
}


def get_role(x_user_email: str = Header(...)) -> str:
    role = USERS.get(x_user_email)
    if role is None:
        raise HTTPException(status_code=401, detail="Unknown user")
    return role
