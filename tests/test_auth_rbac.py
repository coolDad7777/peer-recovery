"""Tests for role-based access control."""
import pytest

from peer_recovery.auth.rbac import Role, has_permission, require_roles, PERMISSIONS


def test_role_enum_values():
    assert Role.PEER.value == "peer"
    assert Role.SUPERVISOR.value == "supervisor"
    assert Role.ADMINISTRATOR.value == "administrator"


def test_has_permission_peer_own_clients():
    assert has_permission(Role.PEER, "read_own_clients") is True


def test_has_permission_peer_all_clients_denied():
    assert has_permission(Role.PEER, "read_all_clients") is False


def test_has_permission_supervisor_all_clients():
    assert has_permission(Role.SUPERVISOR, "read_all_clients") is True


def test_has_permission_administrator_manage_users():
    assert has_permission(Role.ADMINISTRATOR, "manage_users") is True


def test_has_permission_peer_manage_users_denied():
    assert has_permission(Role.PEER, "manage_users") is False


def test_has_permission_supervisor_manage_users_denied():
    assert has_permission(Role.SUPERVISOR, "manage_users") is False


def test_has_permission_string_role():
    assert has_permission("administrator", "view_audit_logs") is True
    assert has_permission("peer", "view_audit_logs") is False


def test_has_permission_invalid_role():
    assert has_permission("invalid_role", "read_own_clients") is False


def test_has_permission_unknown_permission():
    assert has_permission(Role.ADMINISTRATOR, "nonexistent_perm") is False


def test_has_permission_export_records():
    assert has_permission(Role.SUPERVISOR, "export_records") is True
    assert has_permission(Role.ADMINISTRATOR, "export_records") is True
    assert has_permission(Role.PEER, "export_records") is False


def test_has_permission_manage_consent():
    assert has_permission(Role.SUPERVISOR, "manage_consent") is True
    assert has_permission(Role.ADMINISTRATOR, "manage_consent") is True
    assert has_permission(Role.PEER, "manage_consent") is False


def test_require_roles_allows_matching_role():
    checker = require_roles(Role.SUPERVISOR, Role.ADMINISTRATOR)
    assert checker(Role.SUPERVISOR) is True
    assert checker(Role.ADMINISTRATOR) is True


def test_require_roles_denies_non_matching():
    checker = require_roles(Role.ADMINISTRATOR)
    assert checker(Role.PEER) is False
    assert checker(Role.SUPERVISOR) is False


def test_require_roles_with_string_input():
    checker = require_roles("supervisor")
    assert checker(Role.SUPERVISOR) is True
    assert checker(Role.PEER) is False


def test_require_roles_string_user_role():
    checker = require_roles(Role.PEER)
    assert checker("peer") is True
    assert checker("supervisor") is False


def test_all_permissions_defined():
    """All expected permissions are defined."""
    expected = {
        "read_own_clients",
        "read_all_clients",
        "export_records",
        "approve_escalation",
        "manage_users",
        "view_audit_logs",
        "manage_consent",
    }
    assert expected.issubset(set(PERMISSIONS.keys()))
