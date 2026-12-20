# SVAES — Web Frontend

> **TFG terminado** (30/06/2026) · **TFM en curso** (Máster en Ingeniería Web, Universidad de Oviedo) — Frontend application for the **Automatic Software Delivery Verification System (SVAES)**
> built with **Angular 21** (standalone components, zoneless).

---

## Docker access

With the base stack (`docker compose up`), the frontend is served by `nginx:alpine` at `http://localhost:8880`. With the dev overrides (`docker compose -f docker-compose.yml -f docker-compose.dev.yml up`), it's remapped to `http://localhost:4200` to match the Angular dev server default used by `pnpm start`.

---

## Project structure

```
web/
├── src/
│   ├── app/
│   │   ├── core/
│   │   │   ├── api/              # Generated typed REST client (OpenAPI → TypeScript)
│   │   │   ├── guards/           # auth.guard.ts, role.guard.ts
│   │   │   ├── interceptors/     # jwt.interceptor.ts, error.interceptor.ts, timeout.interceptor.ts
│   │   │   ├── services/         # auth.service.ts, toast.service.ts
│   │   │   ├── i18n/             # TranslationService, TranslatePipe, locale JSON files
│   │   │   └── components/       # Shared components (toast, lang-toggle)
│   │   ├── features/
│   │   │   ├── auth/login/       # Login page (public)
│   │   │   ├── auth/activate/    # Account activation
│   │   │   ├── layout/shell/     # AppShell with sidebar + router-outlet
│   │   │   ├── dashboard/        # Full dashboard with charts, KPIs, recent releases
│   │   │   ├── releases/         # Full release management (list, detail, create)
│   │   │   ├── connectors/       # Full connector management (CRUD + test)
│   │   │   ├── profiles/         # Full profile management (CRUD + rules)
│   │   │   ├── admin/            # Global admin panel (orgs, users, access requests)
│   │   │   ├── profile/          # User profile with 2FA, password change
│   │   │   ├── projects/         # Project management
│   │   │   ├── logs/             # Audit log viewer
│   │   │   ├── landing/          # Public landing page
│   │   │   ├── legal/            # Legal pages (aviso-legal, privacidad)
│   │   │   ├── access-request/   # Access request form
│   │   │   ├── errors/           # Error pages (not-found, forbidden)
│   │   │   └── system/           # System status page
│   │   ├── app.config.ts         # Providers: HttpClient, interceptors, router, animations
│   │   ├── app.routes.ts         # Lazy-loaded route tree
│   │   └── app.ts                # Root component (<router-outlet>)
│   ├── index.html
│   ├── main.ts
│   └── styles.scss               # Material indigo-pink theme + global styles
├── public/                        # Static assets (favicon, etc.)
├── openapi.json                   # Cached OpenAPI 3.1 spec (reference)
├── package.json
├── pnpm-lock.yaml
├── tsconfig.json
└── angular.json
```

---

## Technologies

| Component      | Technology              | Version      |
| -------------- | ----------------------- | ------------ |
| Framework      | Angular (standalone)    | 22.x         |
| Language       | TypeScript              | 6.0          |
| UI library     | Angular Material        | 22.x         |
| Package manager| pnpm                    | 10.x         |
| Styling        | SCSS                    | —            |
| Testing        | Vitest                  | 4.x          |

---

## Implemented features

| Feature                    | Status  | Details |
| -------------------------- | ------- | ------- |
| **Authentication**         | Done    | Login page at `/auth/login` with reactive form (email, password, organisation selector). JWT stored in localStorage. |
| **JWT interceptor**        | Done    | Attaches `Authorization: Bearer <token>` to all outgoing requests. |
| **401 error interceptor**  | Done    | Clears token and redirects to `/auth/login` on 401 responses. |
| **AuthGuard**              | Done    | `CanActivateFn` — blocks unauthenticated access, redirects to login. |
| **RoleGuard**              | Done    | `CanActivateFn` — checks route `data.role` against the user's role. |
| **AppShell layout**        | Done    | Sidebar nav (Dashboard, Entregas, Conectores, Perfiles) + top bar with logout. |
| **REST client**            | Done    | Typed API client generated from the backend OpenAPI 3.1 spec (100+ endpoints). |
| **Dashboard**              | Done    | Full dashboard with KPI cards, success rate chart, top failed rules, recent releases table. |
| **Releases / Entregas**    | Done    | Full release management: list with filters, create, detail view, artifact management. |
| **Connectors / Conectores**| Done    | Full connector management: list, create, test connection, edit, delete with form validation. |
| **Profiles / Perfiles**    | Done    | Full profile management: list, create, duplicate, update, delete, rule configuration. |
| **Admin panel**            | Done    | Global administration: organisations, users, access requests management. |
| **Projects**               | Done    | Project management with create/archive functionality. |
| **Audit logs**             | Done    | Audit log viewer with filtering. |
| **Profile settings**       | Done    | User profile with 2FA setup, password change, data export. |
| **i18n (ES/EN/FR)**           | Done    | Full internationalization across all modules. |
| **Responsive design**      | Done    | Hamburger sidebar ≤1024px, horizontal table scroll, grid collapse at ≤768px across all components. |
| **Accessibility (WCAG 2.1 AA)** | Done | Skip links, ARIA roles/labels, `scope=col` on tables, `role=alert` on live regions, focus-visible, sr-only helpers, colour+text status indicators. |

---

## Getting started

### Prerequisites

- Node.js 18+
- pnpm 10+

### Install dependencies

```bash
cd web
pnpm install
```

### Development server

```bash
pnpm start
```

Navigate to `http://localhost:4200/`. The app proxies API calls to `http://localhost:8000` (the backend).

### Build for production

```bash
pnpm run build
```

Output goes to `dist/web/browser/`. Docker Compose serves this directory via nginx.

## Conventions

Where new code goes:

| What | Where |
| --- | --- |
| A page (has a route) | `features/<domain>/<page>.component.*` |
| A card or dialog of that page, with its own data and state | `features/<domain>/components/<name>/` (or next to the page) |
| HTTP calls | `features/<domain>/services/`; components never inject `HttpClient` |
| Rules and calculations without Angular | `features/<domain>/domain/*.ts`, with a `.spec.ts` |
| Services, guards, interceptors used everywhere | `core/` |
| UI and styles used by several domains | `shared/ui/`, `shared/styles/` |

- Templates use `@if` / `@for`.
- Dialogs use `<app-modal>` and tables `<app-data-table>` (`shared/ui/`); do not redeclare their styles. Cell styles from a page: `app-data-table td { … }`.
- Styles shared by the pages of one feature go in a `_name.scss` partial with a `styles` mixin.
- A child component that must not add a box to the layout sets `:host { display: contents; }`.
- API types are written by hand next to the service that returns them.

Examples to copy: `features/profile/` (page made of cards), `features/releases/release-detail/import-artifacts-dialog/` (dialog), `features/profiles/domain/` (pure logic).

---

## Auth flow

```
User → /auth/login → POST /api/v1/auth/login → JWT (access + refresh tokens)
                                                    ↓
                                          Stored in localStorage
                                                    ↓
                          JWT interceptor attaches Bearer token to every request
                                                    ↓
                          On 401 → 401 interceptor clears token → redirect to login
```

- **Public routes**: `/auth/login`, `/auth/register`, `/access-request`.
- **Protected routes**: Everything else — guarded by `AuthGuard`.
- **RBAC**: Role-based guards check route data for `role` (OPERATOR, MANAGER, ADMIN).

---

## Environment

| Variable          | Purpose                     | Default                  |
| ----------------- | --------------------------- | ------------------------ |
| `ALLOWED_ORIGINS` | CORS allowed origins (backend) | `http://localhost:4200` |
| —                 | Frontend proxies API calls via Angular dev server or nginx reverse proxy. |        |
