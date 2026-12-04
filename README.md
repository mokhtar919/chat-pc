# Chat PC

A full-stack messaging application built with **Django**, **Django REST Framework**, **Django Channels**, and **React**. The project provides account registration, direct conversations, real-time messaging, user profiles, presence status, and media-message support.

> **Project status:** Work in progress. The repository contains the main backend and frontend flows, but the current code also has integration and security issues documented in [Known Issues](#known-issues-and-security-notes). Do not deploy it for real users or sensitive conversations until those issues have been fixed and tested.

## Features

The current codebase includes or targets the following functionality:

- **Account registration and login** using a generated six-digit user number.
- **User discovery** by searching for a user's number.
- **Direct conversations** between two users, with an endpoint to create or retrieve a conversation.
- **Messaging** through a Django Channels WebSocket connection.
- **Message history** and unread/seen-message fields.
- **Media messages** for images, audio, and video.
- **User profiles** with a name, bio, avatar, and profile-visibility settings.
- **Presence status** such as online, away, busy, and offline.
- **Real-time notifications** through a separate WebSocket endpoint.
- **Database-backed media storage** using a `BinaryField` model and a media-serving endpoint that supports HTTP byte ranges.

Some of these flows are not currently reliable because parts of the WebSocket and signal code still use an older message schema. See [Known Issues](#known-issues-and-security-notes) before attempting to use the application.

## Technology Stack

### Backend

- Python
- Django
- Django REST Framework
- Django Channels
- Daphne (ASGI server)
- SQLite by default
- `dj-database-url` for `DATABASE_URL` configuration
- `django-cors-headers`
- WhiteNoise
- FFmpeg utility integration for video processing

The repository does not currently pin the Python or Django versions and does not include a backend `requirements.txt` file.

### Frontend

- React `19.2.x`
- Vite `8.x`
- React Router `7.x`
- Axios `1.x`
- Lucide React `1.x`
- CSS

Frontend dependencies and scripts are declared in `chat-frontend/package.json`.

## Project Structure

```text
chat-pc/
├── chat/                       # Django project configuration
│   ├── settings.py             # Installed apps, database, CORS, Channels, static/media
│   ├── urls.py                 # Root HTTP URL configuration
│   ├── asgi.py                 # HTTP and WebSocket application routing
│   └── wsgi.py
│
├── ch/                         # Main Django application
│   ├── models.py               # User, Chat, Message, MediaStorage
│   ├── views.py                # REST API endpoints
│   ├── serializers.py          # API response serialization
│   ├── authentication.py       # Custom token authentication
│   ├── consumers.py            # WebSocket chat and notification consumers
│   ├── routing.py              # WebSocket URL patterns
│   ├── signals.py               # Message and presence-related signals
│   └── utils/
│       └── ffmpeg_utils.py      # FFmpeg discovery and command helpers
│
├── chat-frontend/
│   ├── src/
│   │   ├── contexts/            # Authentication context
│   │   ├── pages/               # Home, Login, Register, Chats, Chat, Profile
│   │   ├── services/            # Axios API service
│   │   └── styles/              # Global and page styles
│   ├── package.json
│   └── vite.config.js
│
├── manage.py
└── .gitignore
```

## Getting Started

### Prerequisites

- Python and `pip`
- Node.js and npm
- Git
- FFmpeg is optional for the video-processing code paths that use it

### 1. Clone the repository

```bash
git clone https://github.com/mokhtar919/chat-pc.git
cd chat-pc
```

### 2. Set up the Django backend

Create and activate a virtual environment.

**Windows PowerShell:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

The repository currently has no backend dependency file. Install the packages referenced by the Django settings and backend imports:

```bash
python -m pip install --upgrade pip
pip install Django djangorestframework channels daphne django-cors-headers whitenoise dj-database-url
```

Set environment variables in your terminal or deployment platform. The Django settings module does not load a `.env` file automatically.

**Windows PowerShell:**

```powershell
$env:SECRET_KEY = "replace-with-a-long-random-secret"
$env:DEBUG = "True"
$env:API_BASE_URL = "http://localhost:8000"
```

**macOS / Linux:**

```bash
export SECRET_KEY="replace-with-a-long-random-secret"
export DEBUG="True"
export API_BASE_URL="http://localhost:8000"
```

The project uses SQLite when `DATABASE_URL` is not set. To use another database, set `DATABASE_URL` and install the matching database driver.

Apply migrations:

```bash
python manage.py migrate
```

Start the ASGI application with Daphne:

```bash
daphne -b 127.0.0.1 -p 8000 chat.asgi:application
```

The backend should then be available at `http://localhost:8000`.

### 3. Set up the React frontend

Open a second terminal:

```bash
cd chat-frontend
npm install
```

Create or update `chat-frontend/.env` with the backend origin:

```env
VITE_API_URL=http://localhost:8000
```

> **Important:** The committed `.env.example` currently contains a development-tunnel URL using port `5173`. `VITE_API_URL` is used as the API base URL by Axios, so it should point to the Django backend (normally port `8000`), not the Vite frontend server.

Start Vite:

```bash
npm run dev
```

Open `http://localhost:5173` in your browser.

Available frontend scripts:

```bash
npm run dev      # Start the development server
npm run build    # Build the production frontend bundle
npm run preview  # Preview the production bundle locally
npm run lint     # Run ESLint
```

## API Overview

The REST API is mounted under `/api/`.

| Method | Endpoint | Purpose | Authentication |
|---|---|---|---|
| `POST` | `/api/register/` | Register a user | Public |
| `POST` | `/api/login/` | Log in with a user number and password | Public |
| `GET` | `/api/chats/` | List the current user's conversations | Token |
| `GET` | `/api/chats/{chat_id}/messages/` | Retrieve conversation messages | Token |
| `POST` | `/api/chats/{chat_id}/messages/send/` | Send a text/media message through the REST endpoint | Token |
| `POST` | `/api/chats/create/{user_number}/` | Create or retrieve a direct conversation | Token |
| `GET` | `/api/users/search/?q={query}` | Search users by number | Token |
| `GET` | `/api/profile/` | Retrieve the current user's profile | Token |
| `PUT` | `/api/profile/` | Update profile information and avatar | Token |
| `POST` | `/api/profile/status/` | Update presence status | Token |
| `GET` | `/api/profile/{user_number}/` | Retrieve another user's profile | Token |
| `GET` | `/api/media/{media_id}/` | Retrieve stored media | See access-control note below |

Authenticated REST requests currently use the following header format:

```http
Authorization: Token <user_token>
```

### WebSocket Endpoints

The backend defines two WebSocket routes:

```text
/ws/chat/<chat_id>/?number=<user_number>&token=<user_token>
/ws/notifications/?number=<user_number>&token=<user_token>
```

The chat socket handles chat messages and chat history. The notifications socket handles user notifications. The current frontend hardcodes `ws://localhost:8000` in its WebSocket connection code; this must be made configurable before deploying the frontend and backend on separate hosts or using HTTPS.

## Data Model

The main application models are:

- **User** — generated six-digit user number, display name, password, session token, profile data, and presence fields.
- **Chat** — a conversation associated with participating users.
- **Message** — message text, sender, conversation, timestamp, and seen status.
- **MediaStorage** — uploaded media content stored as binary data with a UUID, filename, and content type.

The current `Message` model references media through `image_media`, `audio_media`, and `video_media` foreign keys.

## Configuration

The backend reads the following environment variables in its current settings or utility code:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | Django debug mode (`True` by default in the current settings) |
| `ALLOWED_HOSTS` | Not currently read from an environment variable; hosts are hardcoded in settings |
| `DATABASE_URL` | Optional database URL parsed by `dj-database-url` |
| `REDIS_URL` / `REDIS_PUBLIC_URL` | Read by settings, but the current channel layer still uses in-memory storage |
| `API_BASE_URL` | API/media base URL setting |
| `FFMPEG_PATH` | Optional path to the FFmpeg executable |
| `FFMPEG_BINARY` | Alternative FFmpeg executable path |
| `FFMPEG_HOME` | Alternative FFmpeg directory |

The frontend reads `VITE_API_URL` and falls back to `http://localhost:8000`.

## Known Issues and Security Notes

The following issues were identified by reviewing the current repository source. They should be resolved before using the application with real users or deploying it publicly.

1. **Passwords are stored as plain text.** The registration view writes the submitted password directly to the custom `User.password` field, and login compares the stored value directly. Use Django's password hashing (`set_password()` / `check_password()`) or Django's built-in user model.
2. **User tokens are exposed by the serializer.** `UserSerializer` includes the `token` field, and that serializer is used in profile and user-search responses. Do not return authentication tokens in general user/profile responses. Use a separate, restricted authentication response for login and registration.
3. **Frontend storage does not match.** `AuthContext` saves the authenticated user in `sessionStorage`, while the Axios helper reads `chat_user` from `localStorage`. As written, protected API requests may be sent without the token after login. Use one storage mechanism consistently and consider a safer token-storage strategy.
4. **Message signal/model mismatch.** The video signal accesses `instance.video`, but the current model defines `video_media`. The signal checks that field before entering its exception handler, so creating a message may raise an exception.
5. **WebSocket consumers use an older media schema.** Several consumer methods access `message.image`, `message.audio`, or `message.video` and attempt to create messages using those old fields. The current model uses `image_media`, `audio_media`, and `video_media` instead. Align the consumers, serializers, views, and signals with one schema.
6. **WebSocket URLs are hardcoded.** The frontend uses `ws://localhost:8000`, which is unsuitable for a deployed frontend and will not work as-is over an HTTPS site. Derive the WebSocket host and protocol from configuration.
7. **The channel layer is in-memory.** Although Redis environment variables are read, `CHANNEL_LAYERS` is configured with `InMemoryChannelLayer`. Use a Redis channel layer for multi-process or multi-instance deployments.
8. **Development security settings are unsafe for production.** The current settings default to `DEBUG=True`, use a fallback development secret, allow all hosts, and set `CORS_ALLOW_ALL_ORIGINS=True`. Configure a strong secret, explicit host/origin allowlists, HTTPS, secure cookies, and production logging.
9. **WebSocket credentials are placed in the query string.** Prefer a secure WebSocket authentication mechanism that avoids putting session tokens in URLs, where they may be captured in logs or diagnostics. The current token authentication also needs to enforce the stored session expiry.
10. **Backend dependencies are not reproducible.** Add and maintain a `requirements.txt` (or another dependency lock/manifest) with supported versions. The repository currently only has the frontend `package.json` and lockfile.

The `/api/media/{media_id}/` endpoint should also be reviewed for authorization and privacy requirements before the application is used for private media.
\
