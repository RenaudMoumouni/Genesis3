# Genesis 3

Artificial life simulator and natural ecosystem with realistic 3D rendering.

## Prerequisites

- Python 3.12+
- Node.js 22+

## Quick Start (Windows)

```bash
# Backend
python -m venv .venv
.venv\Scripts\activate
pip install -e "backend/.[dev]"
cd backend && uvicorn genesis.main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

## Architecture

- **Backend** (Python/FastAPI): simulation engine, sole source of truth for world state
- **Frontend** (Vue 3/Three.js): 3D rendering and UI, receives state via WebSocket
- **Protocol**: versioned WebSocket messages (JSON)
