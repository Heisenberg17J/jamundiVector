# JamundiEco-Vector · Frontend

Prototipo académico (Next.js + Leaflet + SWR). Consume la API del contrato (guía, sección 4).

## Instalar y correr
```bash
# 1. Servidor simulado (otra carpeta)
npm init -y && npm i express && node mock-server.mjs   # http://localhost:8000
# 2. Frontend
npm install
cp .env.example .env.local
npm run dev                                           # http://localhost:3000
```
La API real es `http://localhost:8000/api/v1` (ver `.env.example`); el servidor simulado es opcional.

## Estructura
`src/app` (páginas), `src/components` (UI), `src/lib` (tipos, cliente API, constantes).

## Limitaciones conocidas
- Notificaciones: solo modo simulado (botón de prueba). El modo real de FCM no está implementado.
- Sin inicio de sesión, modo oscuro ni internacionalización.
