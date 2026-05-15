# 🎬 CinemaBot — Production Telegram Movie Bot

A production-grade Telegram movie bot with **channel-based file storage**, forced subscriptions, admin FSM flows, Redis caching, and full async architecture.

---

## 🏗 Architecture Overview

```
movie_bot/
├── main.py                    # Entry point, wires bot + dispatcher
├── config/
│   └── settings.py            # Pydantic settings from .env
├── database/
│   ├── models.py              # SQLAlchemy ORM models
│   ├── session.py             # Async engine + session factory
│   └── repositories.py        # Data access layer (repos per model)
├── services/
│   ├── movie_service.py       # Movie CRUD + channel upload logic
│   └── subscription.py        # Subscription checking + caching
├── handlers/
│   ├── states.py              # FSM state groups
│   ├── start.py               # /start, menu, subscription check
│   ├── movies.py              # Search, top10, most-viewed, delivery
│   └── admin.py               # All admin FSM flows
├── middlewares/
│   ├── database.py            # Injects AsyncSession into handlers
│   ├── user.py                # Auto-registers users + logs DAU
│   ├── subscription.py        # Blocks non-subscribed users
│   └── rate_limit.py          # Redis-backed flood control
├── keyboards/
│   └── inline.py              # All inline keyboard builders
├── utils/
│   ├── redis_client.py        # Redis helpers + cache functions
│   ├── helpers.py             # Code gen, formatting, sanitization
│   └── logging_config.py      # Structured logging setup
├── migrations/                # Alembic async migrations
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## 🚀 Quick Start

### 1. Clone & Configure

```bash
git clone <repo>
cd movie_bot
cp .env.example .env
```

Edit `.env` with your values:

```env
BOT_TOKEN=your_bot_token_from_BotFather
ADMIN_IDS=your_telegram_user_id
STORAGE_CHANNEL_ID=-1001234567890
```

### 2. Prerequisites

**Before running the bot:**

1. **Create a private Telegram channel** (this is your storage)
2. **Add your bot as admin** in that channel (needs "Post Messages" permission)
3. **Get the channel ID**: Forward any message from that channel to [@userinfobot](https://t.me/userinfobot)
4. Set `STORAGE_CHANNEL_ID` in `.env`

### 3. Run with Docker Compose

```bash
docker-compose up -d --build
```

View logs:
```bash
docker-compose logs -f bot
```

### 4. Run Locally (Development)

```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables
cp .env.example .env
# Edit .env with your values, change DB/Redis hosts to localhost

# Start PostgreSQL and Redis
docker-compose up -d postgres redis

# Run the bot
python main.py
```

---

## 🎬 How Movie Storage Works

```
Admin sends video to bot
        │
        ▼
Bot copies video → Private Storage Channel
        │
        ▼
Telegram returns file_id + message_id
        │
        ▼
Bot saves to PostgreSQL:
  title, unique_code, file_id, storage_message_id
        │
        ▼
User requests movie
        │
        ▼
Bot sends via file_id (instant, no re-upload)
```

**Key**: The video lives permanently in the storage channel. The bot never downloads/re-uploads files. All delivery is via Telegram's internal `file_id` system.

---

## 🤖 Bot Commands

### User Commands
| Command / Action | Description |
|---|---|
| `/start` | Welcome message + main menu |
| Type movie name | Search by title |
| Type movie code | Get exact movie |
| 🔍 Search button | Prompted search flow |
| 📊 Top 10 | Most viewed movies |
| ⭐ Most Viewed | Same as Top 10 |

### Admin Commands
| Command | Description |
|---|---|
| `/admin` | Open admin panel |
| `/add_movie` | Upload movie (FSM: video → title → code → description → year → genre → confirm) |
| `/delete_movie` | Soft-delete a movie by code |
| `/add_channel` | Add a forced-subscription channel |
| `/remove_channel` | Remove a required channel |
| `/stats` | View bot statistics |

---

## 🔐 Forced Subscription Flow

```
User sends any message
        │
        ▼
SubscriptionMiddleware checks required channels
        │
   ┌────┴────┐
Not joined    Joined all
   │              │
   ▼              ▼
Show channel    Continue
join buttons    normally
   │
   ▼
User joins channels
   │
   ▼
Taps "✅ I've Joined"
   │
   ▼
Bot verifies live + clears cache
   │
   ▼
Access granted
```

---

## 📊 Database Schema

### `users`
- `id` (BigInteger, PK) — Telegram user ID
- `username`, `full_name`
- `is_banned`, `created_at`, `last_active`

### `movies`
- `id`, `title`, `unique_code` (unique)
- `file_id` — Telegram file_id for instant delivery
- `storage_message_id` — Message ID in storage channel
- `description`, `year`, `genre`, `duration`
- `views`, `is_active`, `added_by`

### `required_channels`
- `channel_id` (unique), `channel_name`, `invite_link`
- `is_active`, `added_by`

### `search_logs`
- Tracks every search: `user_id`, `query`, `movie_id`, `found`

### `daily_activity`
- Unique `(user_id, activity_date)` for DAU tracking

---

## ⚡ Redis Caching Strategy

| Cache Key | TTL | Purpose |
|---|---|---|
| `sub:{user_id}:{channel_id}` | 5 min | Subscription status per channel |
| `movie:{code}` | 1 hour | Movie data by unique code |
| `channels:all` | 5 min | List of required channels |
| `rate:{user_id}` | 60 sec | Rate limiting counter |

---

## 🔧 Configuration Reference

| Variable | Description | Default |
|---|---|---|
| `BOT_TOKEN` | BotFather token | **required** |
| `ADMIN_IDS` | Comma-separated admin user IDs | **required** |
| `STORAGE_CHANNEL_ID` | Private storage channel ID | **required** |
| `DATABASE_URL` | PostgreSQL async URL | **required** |
| `REDIS_URL` | Redis URL | `redis://redis:6379/0` |
| `RATE_LIMIT_MESSAGES` | Max messages per window | `10` |
| `RATE_LIMIT_WINDOW` | Rate limit window (seconds) | `60` |
| `SUBSCRIPTION_CACHE_TTL` | Sub check cache TTL | `300` |
| `MOVIE_CACHE_TTL` | Movie data cache TTL | `3600` |
| `LOG_LEVEL` | Logging level | `INFO` |

---

## 🔒 Security Features

- Admin commands protected by Telegram user ID whitelist
- All user input sanitized (strip special chars, length limits)
- Rate limiting: 10 messages per minute per user (configurable)
- Banned user support in DB
- Soft deletes for movies (data preserved)
- Non-root Docker user

---

## 🗄 Database Migrations

```bash
# Generate migration after model changes
docker-compose exec bot alembic revision --autogenerate -m "description"

# Apply migrations
docker-compose exec bot alembic upgrade head

# Rollback one step
docker-compose exec bot alembic downgrade -1
```

---

## 📈 Scaling

For high-traffic deployments:

1. **Multiple bot instances** — Use webhook mode instead of polling
2. **PgBouncer** — Add connection pooler in front of PostgreSQL
3. **Redis Cluster** — For very high cache throughput
4. **Read replicas** — Add read replica for stats queries

```yaml
# Webhook mode addition to docker-compose.yml
  nginx:
    image: nginx:alpine
    ports:
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
      - ./ssl:/etc/nginx/ssl
```

---

## 🐛 Troubleshooting

**Bot can't access storage channel:**
```
❌ Cannot access storage channel
```
→ Make sure bot is **admin** in the private channel with "Post Messages" permission.

**Database connection refused:**
```
asyncpg.exceptions.ConnectionRefusedError
```
→ Wait for PostgreSQL healthcheck: `docker-compose ps` and check the `postgres` service is `healthy`.

**Redis connection error:**
→ Check `REDIS_URL` in `.env`. In Docker, use `redis://redis:6379/0`.

---

## 📄 License

MIT — Use freely in your projects.
