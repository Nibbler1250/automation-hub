# Automation & Intelligence Hub

Plateforme self-hosted de monitoring, d'automatisation et d'agregation d'information. Monorepo standalone avec backend FastAPI + frontend SvelteKit, deployable via Docker Compose.

> **Stack**: FastAPI + SvelteKit 5 + SQLite/Postgres + Docker
> **License**: MIT

---

## Quick Start (dev)

```bash
git clone https://github.com/<your-user>/automation-hub.git
cd automation-hub
cp backend/.env.example backend/.env  # configure JWT_SECRET_KEY, ANTHROPIC_API_KEY, etc.
./start-dev.sh
# Backend: http://localhost:8001/api/docs
# Frontend: http://localhost:5174/auto
```

> Le premier demarrage cree la base SQLite et applique les migrations Alembic. Pour creer un compte admin initial, suivez les instructions affichees au demarrage du backend (CLI ou endpoint d'amorcage).

## Quick Start (production via Docker Compose)

```bash
cp backend/.env.example .env.production
# Editer .env.production : JWT_SECRET_KEY, ANTHROPIC_API_KEY, etc.
docker compose up -d
# Acces : http://localhost:8010
```

## Stack

| Couche | Technologie |
|--------|------------|
| Backend | FastAPI + Python 3.11 + SQLAlchemy Core async + aiosqlite |
| Frontend | SvelteKit 5 + TypeScript + Tailwind CSS 4 |
| Auth | JWT httpOnly cookies + bcrypt |
| DB | SQLite (dev) / PostgreSQL-ready (production) |
| AI | Anthropic Claude API (Sonnet/Haiku) |
| Migrations | Alembic (batch mode SQLite) |

## Structure

```
automation-hub/
├── backend/                    # FastAPI :8001
│   ├── alembic/               # Migrations
│   ├── src/app/
│   │   ├── models/            # SQLAlchemy Core models
│   │   ├── schemas/           # Pydantic v2 schemas
│   │   ├── services/          # Services metier
│   │   │   ├── ssh_collector  # SSH polling
│   │   │   ├── automation_engine
│   │   │   ├── claude_ai      # Anthropic SDK + Vision
│   │   │   ├── user_service   # Auth + bcrypt
│   │   │   ├── org_service    # Multi-tenant
│   │   │   ├── audit_service  # Audit trail
│   │   │   ├── template_service
│   │   │   └── integrations/  # ntfy, healthchecks, miniflux, github
│   │   ├── api/v1/            # Routers
│   │   ├── core/              # config, auth, permissions, response
│   │   ├── middleware/        # audit auto-logging
│   │   ├── db/                # SQLite async + TenantConnection
│   │   └── main.py
│   ├── pyproject.toml
│   └── .env.example
├── frontend/                   # SvelteKit 5 :5174
│   ├── src/
│   │   ├── routes/
│   │   │   ├── login/
│   │   │   └── auto/          # Pages + layout IDE Console
│   │   └── lib/
│   │       ├── api/           # client + auth
│   │       ├── stores/
│   │       ├── components/    # PermissionGate + auto/*
│   │       └── themes.ts      # Midnight, Nord, Light
│   ├── package.json
│   └── vite.config.ts         # proxy /api -> :8001
├── docker-compose.yml
├── deploy.sh                  # Optional remote deploy script
├── start-dev.sh
└── README.md
```

## Features

### Multi-Tenant
- Organisations avec isolation complete des donnees
- `TenantConnection` wrapper qui injecte `organization_id` de facon transparente
- Header `X-Organization-Id` pour changer d'organisation

### RBAC
- 3 roles : **admin** (acces complet), **operator** (lecture + execution), **viewer** (lecture seule)
- Endpoints mutants proteges par `require_permission()`
- Composant frontend `<PermissionGate>` pour affichage conditionnel
- Page de gestion des membres par organisation

### Audit Trail
- Middleware automatique qui log POST/PATCH/DELETE
- Sanitization (exclut password, token)
- Page frontend filtrable par action, ressource, date

### PDF to Workflow
- Import PDF via Claude Vision
- Extraction automatique des etapes, inputs, outputs
- Preview + sauvegarde comme automation executable

### Dashboard IDE Console
- Layout 3 colonnes : tree panel + main content + bottom panel
- Sidebar navigation collapsible
- Monitoring des background services
- 3 themes : Midnight (dark), Nord, Light

### Templates d'Automations (built-in)
- **Monitoring** : health check, watchdog, disk, uptime pinger
- **Communication** : email digest, GitHub, Telegram, daily briefing
- **Data** : RSS, Miniflux sync, web scraper, database backup
- **AI** : email parser, feed summarizer, log anomaly detector
- **DevOps** : git monitor, cron auditor
- **Securite** : SSH login monitor, firewall status, failed login detector

## API

```
POST   /api/v1/auth/login              # JWT login (cookie httpOnly)
POST   /api/v1/auth/logout
GET    /api/v1/auth/me                  # Profil + organisations
POST   /api/v1/auth/register            # Admin seulement

GET    /api/v1/auto/dashboard/summary
GET    /api/v1/auto/dashboard/tree
GET    /api/v1/auto/dashboard/sessions

CRUD   /api/v1/auto/projects
CRUD   /api/v1/auto/machines            # + test-ssh, scan
CRUD   /api/v1/auto/jobs                # + run, restart, enable/disable
CRUD   /api/v1/auto/sources             # + poll, enable/disable
CRUD   /api/v1/auto/automations         # + run, enable/disable
CRUD   /api/v1/auto/skills              # + test
CRUD   /api/v1/auto/alerts              # rules + history + acknowledge

GET    /api/v1/auto/automations/templates
POST   /api/v1/auto/automations/from-template/{id}

POST   /api/v1/auto/workflows/import-pdf
POST   /api/v1/auto/workflows/save
GET    /api/v1/auto/workflows

GET    /api/v1/auto/audit
POST   /api/v1/auto/webhooks/{source_id}
```

## Securite

- JWT cookies httpOnly + flag `secure` en production
- Validation JWT secret au startup (rejet du default en non-dev)
- RBAC : endpoints proteges par permissions granulaires
- Registration restreinte aux admins
- `password_hash` jamais expose dans les reponses
- `create_subprocess_exec` + `shlex.split()` (pas de shell injection)
- SSH `known_hosts` verification activee
- Webhook signature verification (`X-Webhook-Secret`)
- Validation Pydantic (username regex, password min 8, EmailStr)
- PDF magic bytes validation
- Audit trail avec sanitization des champs sensibles
- CORS restreint, Swagger desactive en production

### Configuration production
```bash
# .env.production
ENVIRONMENT=production
JWT_SECRET_KEY=<openssl rand -hex 32>
ANTHROPIC_API_KEY=<your-anthropic-key>
```

## Base de donnees

| Table | Description |
|-------|------------|
| `users` | Comptes utilisateurs (bcrypt) |
| `organizations` | Organisations multi-tenant |
| `organization_members` | Liens user-org avec role |
| `projects` | Groupement logique |
| `machines` | Serveurs SSH monitores |
| `jobs` | Cron/systemd/services |
| `sources` | Sources de donnees (RSS, API, webhook) |
| `feed_items` | Feed unifie avec dedup SHA256 |
| `auto_automations` | Automations planifiees |
| `automation_results` | Historique d'execution |
| `execution_history` | Historique jobs |
| `alert_rules` | Regles d'alerte |
| `alert_history` | Historique alertes |
| `ai_skills` | Prompts IA reutilisables |
| `audit_logs` | Journal d'audit |
| `automation_templates` | Templates pre-configures |

## Deploiement Docker (production)

```bash
# Sur le serveur cible
git clone https://github.com/<your-user>/automation-hub.git
cd automation-hub
cp backend/.env.example .env.production
# Editer .env.production avec les vraies valeurs
docker compose up -d
docker compose ps
```

Pour deployer depuis une machine de dev vers un hote distant :

```bash
DEPLOY_HOST=user@host DEPLOY_DIR=/path/to/automation-hub ./deploy.sh
```

## License

MIT — see [LICENSE](LICENSE) for details.
