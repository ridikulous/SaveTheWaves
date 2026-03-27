# Save The Waves - Marine Conservation Platform

## Overview

Save The Waves is a web-based volunteer coordination platform connecting marine conservation organizations (aquariums, environmental groups) with volunteers. The platform enables organizations to create and manage conservation events (beach cleanups, tank cleaning, feeding programs) while allowing volunteers to discover, join, and track their participation in these events.

Key features include:
- User authentication (traditional email/password, Google OAuth, passkeys)
- Event creation and management for organizations
- Event discovery and registration for volunteers
- QR code-based event check-in system
- Email notifications and reminders
- AI-powered chatbot assistant
- Interactive map of conservation centers
- Digital event ticket wallet

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Backend Framework
- **Flask** serves as the web framework, handling routing, sessions, and template rendering
- Server-side rendering using Jinja2 templates for all pages
- Session-based authentication stored in Flask's session management

### Database Layer
- **PostgreSQL** database accessed via psycopg2 with connection pooling
- Database abstraction through a custom `Database` class in `db.py`
- Migration scripts handle schema evolution (adding columns like `login_method`, `time_length`, `skill_level`)
- Key tables: `accounts`, `events`, `event_participants`

### Authentication System
- Three authentication methods tracked via `login_method` column:
  - Traditional email/password with bcrypt hashing
  - Google OAuth 2.0 flow using `google-auth-oauthlib`
  - Passkey authentication
- Email verification using SMTP (via privateemail.com)
- Verification codes stored temporarily in memory

### Frontend Architecture
- Modular CSS organization: separate files for buttons, cards, forms, modals, notifications, grid system
- Shared navbar component injected via JavaScript (`obar.js`)
- Client-side interactivity for maps (Leaflet.js), QR codes (html5-qrcode, qrcodejs)
- Responsive design with CSS custom properties for theming

### Design System
- **Typography**: Montserrat for headings, Lato for body text (professional coastal theme)
- **Color Palette**: 
  - Primary: #1e3a5f (deep navy)
  - Secondary: #0d4f8b (ocean blue)
  - Accent: #64b5f6 (sky blue)
  - Gradient buttons: linear-gradient(135deg, #0d4f8b, #1976d2)
- **Border Radius**:
  - Cards: 24px
  - Buttons: 50px (pill-shaped)
  - Inputs/Forms: 16px
  - Sections: 32px
- **Footer**: Professional wave-topped footer with social icons, navigation links, and branding

### User Types
- **Volunteers (joiners)**: Can browse and join events, view tickets, check in
- **Organizations (aquariums)**: Can create events, manage participants, scan check-ins

### Geocoding
- Location search uses Nominatim OpenStreetMap API for address resolution and coordinates

## External Dependencies

### Database
- PostgreSQL hosted on Neon (serverless Postgres) - connection string via environment variable

### Authentication Services
- Google OAuth 2.0 for social login (client credentials in `client_secret.json`)
- Client ID: `712312857113-9a2i4p60hjl6e00lb67tvvtiiuc0lhim.apps.googleusercontent.com`

### AI Integration (Wave Assistant Chatbot)
- OpenAI API for chatbot functionality (Wave Assistant)
- API key via `AI_INTEGRATIONS_OPENAI_API_KEY` environment variable
- Custom base URL via `AI_INTEGRATIONS_OPENAI_BASE_URL`
- **Chatbot Features**:
  - Present on all pages via `{% include 'chatbot.html' %}` in templates
  - Typing animation effect for assistant messages (character-by-character reveal)
  - Context-aware: knows if user is organization or volunteer
  - Organizations can create events via natural language prompts
  - Event creation uses structured JSON response from AI, validated and inserted via `Database.create_event()`
  - Variable typing delays: 80ms for periods, 40ms for commas, 15ms for other characters
  - Blinking cursor animation during typing

### Email Service
- SMTP via privateemail.com (port 465, SSL)
- Used for verification codes, password resets, event reminders

### External APIs
- Nominatim (OpenStreetMap) for geocoding locations
- Google Ads integration (adsense script present)

### Frontend Libraries (CDN)
- Leaflet.js for interactive maps
- html5-qrcode and qrcodejs for QR code scanning/generation
- Google Platform Library for OAuth