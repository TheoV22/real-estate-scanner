# Frontend Agent Manual — React + TypeScript + Tailwind

Scope: `frontend/`. Read the root [`AGENTS.md`](../AGENTS.md) first. This file adds frontend-specific
rules; it does not replace the root contract.

---

## 1. Stack & Commands

- **React 18** + **TypeScript 5.5** (`strict: true`, `noUnusedLocals`, `noUnusedParameters`).
- **Vite 5** dev server on port `3000`, proxy `/api` → `http://localhost:8000`.
- **Tailwind CSS 3** with a custom `brand` palette.
- **Icons**: `lucide-react`; **class helpers**: `clsx`, `tailwind-merge`.

| Task | Command | Notes |
| :--- | :--- | :--- |
| Install deps | `cd frontend && npm install` | Uses `package-lock.json` |
| Dev server | `cd frontend && npm run dev` | `:3000`; backend must run on `:8000` |
| Typecheck + build | `cd frontend && npm run build` | Runs `tsc && vite build` |
| Preview build | `cd frontend && npm run preview` | Serves `dist/` |
| Backend health | `curl -s http://localhost:8000/api/health` | Required for live data |

There is **no frontend test runner configured** (`frontend/tests/` is empty). `npm run build` is the
enforced frontend gate. If you add Vitest, add an `npm test` script, a config, and update the root
command catalog in the same change.

---

## 2. Structure

```text
frontend/src/
├── App.tsx                 # Root dashboard composition and data loading
├── main.tsx                # React entrypoint
├── index.css               # Tailwind layers + base styles
├── components/             # Navbar, FilterBar, MetricsOverview, PropertyCard,
│                           # PropertyDetailModal, ScanModal
├── services/api.ts         # Typed fetch client (single API boundary)
└── types/property.ts       # Types mirrored from backend response schemas
```

- `App.tsx` currently holds dashboard state and data fetching. For new work, extract stateful/data
  logic into hooks (e.g. `useProperties`, `useScan`) rather than growing `App.tsx`.
- Components are presentational by default. Keep them single-purpose and prop-driven.
- All HTTP calls go through `services/api.ts`. Components never call `fetch` directly.
- Shared types live in `types/property.ts`. Do not redeclare API shapes locally.

---

## 3. TypeScript Rules

1. **`strict` stays on.** Never disable it or add `// @ts-ignore`/`@ts-expect-error` without a
   written reason.
2. **No `any`.** Use `unknown` and narrow explicitly:

   ```ts
   } catch (err: unknown) {
     setError(err instanceof Error ? err.message : "Failed to load properties");
   }
   ```

3. **Explicit props**: define an `interface XxxProps` for every component; no implicit `{}`/`object`.
4. **API types stay in sync** with backend Pydantic schemas. When a response field changes, update
   `types/property.ts` and the components that consume it in the same change.
5. **Prefer `interface` for object contracts**, union types for closed variants
   (e.g. `EnergyGrade`, `PropertyType`).
6. **No non-null assertions (`!`)** on data that can be absent; handle `null`/`undefined` explicitly.

---

## 4. Component & State Rules

1. **SRP**: one component = one visual/behavioral responsibility. Files ≤ 150 lines; extract
   subcomponents or hooks when exceeded.
2. **Presentational first**: props in, JSX out. Side effects and data fetching belong in hooks or
   `App.tsx` orchestration, not deep leaf components.
3. **State**: keep state minimal. Derive values instead of duplicating them in `useState`; use
   `useMemo`/`useCallback` only when profiling or referential stability requires it.
4. **Effects**: `useEffect` is for synchronization with external systems. Do not use it to compute
   derived render data.
5. **Loading/error/empty states**: every data view handles all three explicitly. Never render a
   blank screen on failure.
6. **Keys**: stable IDs (`property.id`), never array indexes for reorderable lists.
7. **Accessibility**: buttons are `<button>`, inputs have labels, modals have a close action, and
   interactive elements are keyboard-reachable.
8. **No business rules**: scoring, filtering semantics, and validation belong to the backend. The
   frontend may format and present them.

---

## 5. Styling & Design Tokens

Use the `brand` palette from `tailwind.config.js`:

| Token | Value | Usage |
| :--- | :--- | :--- |
| `brand-50` | `#f0f7ff` | Subtle surfaces |
| `brand-100` | `#e0effe` | Badges / highlights |
| `brand-500` | `#3b82f6` | Accent / focus |
| `brand-600` | `#2563eb` | Primary actions |
| `brand-700` | `#1d4ed8` | Hover |
| `brand-800` | `#1e40af` | Strong accents |
| `brand-900` | `#1e3a8a` | Headings / dark surfaces |

- Page background is `slate-50` (`#f8fafc`); use slate neutrals for text and borders.
- Prefer token classes (`bg-brand-600`) over arbitrary hex values (`bg-[#2563eb]`).
- Keep the visual language consistent: rounded cards, subtle borders, `shadow-sm`/`shadow-md`,
  and `lucide-react` icons at consistent sizes.
- Responsive first: verify mobile (`sm`), tablet (`md`), and desktop (`lg`) layouts.

---

## 6. API Client Rules

- One function per endpoint in `services/api.ts`, fully typed input and output.
- Build query strings with `URLSearchParams`; omit `undefined`/empty values.
- Check `res.ok`; throw an `Error` with status context on failure. Do not return partial data on
  error.
- Keep `API_BASE` centralized. In production, read it from an environment variable
  (`import.meta.env.VITE_API_BASE_URL`) instead of hard-coding `localhost`.
- Never log secrets or full payloads containing personal data.

---

## 7. Frontend Definition of Done

- [ ] `cd frontend && npm run build` passes (`tsc` + Vite).
- [ ] No `any`, no `@ts-ignore`, no unused locals/parameters.
- [ ] Component files ≤ 150 lines; new stateful logic extracted to hooks.
- [ ] Loading, error, and empty states handled.
- [ ] API types synchronized with backend response schemas.
- [ ] Design tokens used (no stray hex values).
- [ ] Responsive check at `sm`/`md`/`lg`.
- [ ] Backend contract change reflected in `docs/api/rest-contract.md`.
