# Peer Recovery MCP Server

A production-grade, HIPAA-compliant (42 CFR Part 2) AI-assisted peer recovery case management system delivered as an MCP (Model Context Protocol) server.

## Key Features

- **42 CFR Part 2 Compliance**: Consent-gated client data access with immutable audit logs
- **Field-Level AES-256 Encryption**: Fernet with zero-downtime key rotation
- **Crisis Triage & Escalation**: Risk scoring 1-10 with supervisor notification
- **SOAP Note Generation**: AI-powered clinical documentation from session transcripts
- **Billing Code Suggestions**: H-code matching by session type and duration
- **Resource Matching**: Identifies barriers, matches needs to available services
- **Peer Roleplay Training**: Scenario-based practice with quality feedback
- **Two-Factor Authentication**: TOTP-based 2FA with role-based access control

## Stack

- **Framework**: FastMCP (mcp[cli] v1.26+) with async support
- **Database**: PostgreSQL 16 + SQLAlchemy 2.0 async + Alembic migrations
- **Caching**: Redis 7 for JWT blocklists, rate limiting, session management
- **Encryption**: cryptography (Fernet AES-256-CBC) + python-jose (JWT)
- **Scheduling**: pg_cron for automatic retention policies
- **Language**: Python 3.11+
- **Package Manager**: uv

## Quick Start

### Prerequisites

- Docker & Docker Compose
- OR: PostgreSQL 16, Redis 7, Python 3.11+

### Docker (Recommended)

```bash
# Set up environment
cp .env.example .env
# Edit .env with your JWT_SECRET_KEY and ENCRYPTION_KEY

# Start services
docker-compose up -d

# Apply migrations and start server
docker-compose logs app  # Verify all healthy
```

### Local Development

```bash
# Install dependencies
uv sync

# Set up environment
cp .env.example .env
export $(grep -v '^#' .env | xargs)

# Start PostgreSQL + Redis (or use Docker)
# docker-compose up postgres redis

# Apply migrations
uv run alembic upgrade head

# Run server
uv run python -m peer_recovery.server
```

## Project Structure

```
peer-recovery/
├── pyproject.toml           # Dependencies, build config
├── .env.example             # Environment variables
├── docker-compose.yml       # Dev services
├── Dockerfile               # App container
├── alembic/                 # Database migrations
│   ├── env.py
│   ├── alembic.ini
│   └── versions/
│       ├── 001_initial_schema.py
│       ├── 002_audit_immutability.py
│       └── 003_pg_cron_retention.py
└── src/peer_recovery/
    ├── server.py            # FastMCP entry point, lifespan, tool registration
    ├── config.py            # Pydantic Settings
    ├── auth/
    │   ├── tokens.py        # JWT encode/decode
    │   ├── totp.py          # TOTP 2FA
    │   ├── rbac.py          # Role-based access control
    │   ├── middleware.py    # ASGI JWT + rate limiting
    │   └── dependencies.py  # require_auth(), require_role()
    ├── db/
    │   ├── engine.py        # create_async_engine, session factory
    │   ├── models/          # ORM models
    │   └── repositories/    # Async CRUD repositories
    ├── encryption/
    │   ├── field_cipher.py  # Fernet AES-256
    │   ├── key_manager.py   # Key rotation
    │   └── encrypted_type.py # SQLAlchemy TypeDecorator
    ├── compliance/
    │   ├── audit_logger.py  # structlog + DB audit trail
    │   └── consent.py       # 42 CFR consent gates
    ├── ai/
    │   ├── interfaces.py    # Protocol ABCs + registry
    │   └── mock/            # Keyword/template-based mock AI
    ├── tools/               # MCP tool implementations
    └── services/            # Business logic (auth, clients, etc)
```

## MCP Tools

All tools require JWT authentication. Some require specific roles or consent.

### `voice_to_notes`
Convert audio to SOAP notes + billing code.
- **Requires**: Authentication, client consent (access)
- **Returns**: SOAP note, billing code, risk score

### `crisis_triage`
Assess crisis risk and escalate if needed.
- **Requires**: Authentication
- **Risk Scoring**: 1-10, escalate if >= 7
- **Returns**: Risk level, action, escalation needed

### `client_monitor`
Track client progress and identify risk flags.
- **Requires**: Authentication, client consent (access)
- **Returns**: Trend, risk flags, milestones, recovery days

### `resource_match`
Match client needs to available resources.
- **Requires**: Authentication, client consent (access)
- **Returns**: Matched resources, predicted barriers

### `ai_roleplay`
Practice peer recovery scenarios with AI feedback.
- **Requires**: Authentication
- **Returns**: Simulated response, quality score, feedback

### `export_notes`
Export session notes as PDF/DOCX/JSON.
- **Requires**: Supervisor role, client export consent
- **Returns**: File data, content type

## Authentication Flow

### Login (Initial)
```
POST /auth/login → {access_token, refresh_token, needs_2fa}
```

Access token valid 15 min, refresh token valid 7 days. If user has TOTP enabled:
- Access token has `2fa_verified: false`
- Only `/auth/2fa/verify` accessible with this token

### 2FA Verification
```
POST /auth/2fa/verify {user_id, totp_code} → {access_token, refresh_token}
```

New tokens have `2fa_verified: true`.

### Token Refresh
```
POST /auth/refresh {refresh_token} → {access_token}
```

### Logout
```
POST /auth/logout → {}
```

Adds `jti` to Redis blocklist with TTL = remaining token lifetime.

## 42 CFR Part 2 Compliance

### Consent Requirement
Every client data access requires a valid `ConsentRecord`:
- `consented_to` = access type (access, billing, research, export)
- `valid_from` ≤ now ≤ `valid_until` (or `valid_until` IS NULL)
- `revoked_at` IS NULL

If consent missing/invalid → `ConsentError` raised, action logged as failure.

### Audit Trail
Every action logged to immutable `audit_logs` table:
- READ, CREATE, UPDATE, DELETE, LOGIN, EXPORT, CONSENT_CHECK
- Includes actor ID, resource type/ID, client ID, IP, outcome, detail JSON
- Database trigger prevents UPDATE/DELETE

### Data Retention
pg_cron jobs delete:
- Recovery sessions > 90 days
- Unescalated crisis logs > 90 days
- Training progress > 1 year
- Revoked consents > 2 years

## RBAC

| Action | Peer | Supervisor | Admin |
|--------|------|------------|-------|
| Read own clients | ✓ | ✓ | ✓ |
| Read all clients | ✗ | ✓ | ✓ |
| Export records | ✗ | ✓ | ✓ |
| Approve escalation | ✗ | ✓ | ✓ |
| Manage users | ✗ | ✗ | ✓ |
| View audit logs | ✗ | ✗ | ✓ |

## Configuration

All settings via environment variables (.env):

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@host/db
DATABASE_ECHO=false

# Redis
REDIS_URL=redis://host:6379/0

# JWT
JWT_SECRET_KEY=<min 32 chars>
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=15
JWT_REFRESH_TOKEN_EXPIRE_DAYS=7

# Encryption
ENCRYPTION_KEY=<base64 fernet key>
ENCRYPTION_KEY_OLD=<optional previous key>

# AI Backend
AI_BACKEND=mock  # mock, anthropic, huggingface
ANTHROPIC_API_KEY=<if anthropic>
HUGGINGFACE_API_KEY=<if huggingface>

# Server
MCP_SERVER_PORT=8000
DEBUG=false
LOG_LEVEL=info

# Feature Flags
ENABLE_2FA=true
ENABLE_AUDIT_LOGGING=true
ENABLE_FIELD_ENCRYPTION=true
```

## Testing

```bash
# Run all tests
uv run pytest tests/ -v

# Coverage
uv run pytest tests/ --cov=src/peer_recovery --cov-report=html

# Integration tests (requires services running)
uv run pytest tests/integration/ -v
```

## Migrations

```bash
# Apply all migrations
uv run alembic upgrade head

# Create new migration
uv run alembic revision --autogenerate -m "description"

# Rollback one revision
uv run alembic downgrade -1
```

## Development

### Generate Encryption Key
```python
from cryptography.fernet import Fernet
key = Fernet.generate_key()
print(key.decode())  # Set as ENCRYPTION_KEY in .env
```

### Create Test User
```bash
uv run python -c "
from peer_recovery.services.auth_service import AuthService
from peer_recovery.config import get_settings

settings = get_settings()
# Use AuthService.register_user()
"
```

## Security Notes

- **Never commit .env** with real keys
- **JWT_SECRET_KEY** must be ≥32 characters
- **ENCRYPTION_KEY** must be valid base64 Fernet key
- **2FA** enabled by default for sensitive operations
- **Rate limiting** 60 requests/min per user or IP
- **Audit logs** immutable; cannot be modified or deleted
- **PII encryption** transparent at ORM layer (EncryptedText)

## Compliance

- ✓ HIPAA § 164.312(a)(1) - Access controls (authentication, 2FA, RBAC)
- ✓ HIPAA § 164.312(a)(2) - Audit controls (audit_logs, immutable)
- ✓ HIPAA § 164.312(b) - Audit logging (event-level logging)
- ✓ HIPAA § 164.312(c)(1) - Encryption (AES-256 at rest, TLS in transit)
- ✓ 42 CFR Part 2 - Consent requirement (ConsentRecord gates)
- ✓ 42 CFR Part 2 - Data retention (pg_cron deletion policies)

## Support

For issues or questions, open a GitHub issue or contact the recovery team.

## License

MIT
