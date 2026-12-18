"""Role-Based Access Control (RBAC) definitions and seed helpers."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.auth.models import Permission, Role, RolePermission

ALL_ROLES: dict[str, str] = {
    "super_admin": "Platform-wide super administrator across all organizations",
    "admin": "Organization/clinic administrator",
    "doctor": "Licensed clinician / healthcare professional",
    "researcher": "Clinical researcher with de-identified analytics access",
    "patient": "Patient portal user with read-only access to own records and consent",
}

PERMISSION_DESCRIPTIONS: dict[str, str] = {
    "patients:read": "Read authorized patient records",
    "patients:write": "Create and update authorized patient records",
    "patients:deactivate": "Soft-deactivate patient records per retention policy",
    "patients:assign": "Assign patients to doctors within organization",
    "visits:read": "View longitudinal visits and revisions",
    "visits:write": "Create and revise clinical visits",
    "predictions:run": "Run AI risk assessments and what-if simulations",
    "alerts:read": "View clinical alerts",
    "alerts:manage": "Acknowledge and resolve clinical alerts",
    "audit:read": "View prediction audits and security audit events",
    "feedback:write": "Record clinician feedback on AI predictions",
    "outcomes:read": "View clinical outcomes and model performance",
    "outcomes:write": "Record observed clinical outcomes",
    "fairness:read": "View AI fairness reports and model metrics",
    "research:read": "Access de-identified research cohorts and exports",
    "reports:read": "View and download clinical reports and documents",
    "reports:write": "Upload patient medical documents and generate reports",
    "graph:read": "Query clinical knowledge graph",
    "graph:manage": "Seed and manage clinical knowledge graph",
    "models:read": "Inspect ML model versions and evaluations",
    "models:manage": "Approve, activate, and roll back ML model versions",
    "orgs:manage": "Manage organizations and clinics",
    "users:manage": "Manage users, roles, and activation status",
    "settings:manage": "Manage system configuration settings",
    "fhir:read": "Export HL7 FHIR R4 compatible resources",
    "portal:read": "View own patient health summary and released reports",
    "consent:manage": "Manage own patient consent and communication preferences",
}

ROLE_PERMISSION_MAP: dict[str, set[str]] = {
    "super_admin": set(PERMISSION_DESCRIPTIONS.keys()),
    "admin": {
        "patients:read",
        "patients:write",
        "patients:deactivate",
        "patients:assign",
        "visits:read",
        "visits:write",
        "predictions:run",
        "alerts:read",
        "alerts:manage",
        "audit:read",
        "feedback:write",
        "outcomes:read",
        "outcomes:write",
        "fairness:read",
        "reports:read",
        "reports:write",
        "graph:read",
        "graph:manage",
        "models:read",
        "models:manage",
        "orgs:manage",
        "users:manage",
        "settings:manage",
        "fhir:read",
    },
    "doctor": {
        "patients:read",
        "patients:write",
        "patients:deactivate",
        "visits:read",
        "visits:write",
        "predictions:run",
        "alerts:read",
        "alerts:manage",
        "audit:read",
        "feedback:write",
        "outcomes:read",
        "outcomes:write",
        "fairness:read",
        "reports:read",
        "reports:write",
        "graph:read",
        "models:read",
        "fhir:read",
    },
    "researcher": {
        "fairness:read",
        "research:read",
        "outcomes:read",
        "graph:read",
        "models:read",
    },
    "patient": {
        "portal:read",
        "consent:manage",
    },
}


def get_permissions_for_role(role: str) -> list[str]:
    """Return sorted permission codes assigned to a role."""
    return sorted(ROLE_PERMISSION_MAP.get(role, set()))


def ensure_rbac_seeded(db: Session) -> None:
    """Idempotently populate `roles`, `permissions`, and `role_permissions` tables."""
    existing_perms = {p.code: p for p in db.query(Permission).all()}
    for code, desc in PERMISSION_DESCRIPTIONS.items():
        if code not in existing_perms:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            db.flush()
            existing_perms[code] = perm

    existing_roles = {r.name: r for r in db.query(Role).all()}
    for rname, desc in ALL_ROLES.items():
        if rname not in existing_roles:
            role_obj = Role(name=rname, description=desc)
            db.add(role_obj)
            db.flush()
            existing_roles[rname] = role_obj

    existing_links = {
        (rp.role_id, rp.permission_id) for rp in db.query(RolePermission).all()
    }
    for rname, perm_codes in ROLE_PERMISSION_MAP.items():
        r_id = existing_roles[rname].id
        for pcode in perm_codes:
            p_id = existing_perms[pcode].id
            if (r_id, p_id) not in existing_links:
                db.add(RolePermission(role_id=r_id, permission_id=p_id))
                existing_links.add((r_id, p_id))
    db.commit()
