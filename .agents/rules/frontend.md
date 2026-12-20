# Frontend Standards — React, TypeScript & Tailwind

Scope: `frontend/`. These rules apply to every component, hook, service, and type change.

---

## 1. Type Safety

- `tsconfig.json` keeps `strict: true`, `noUnusedLocals`, `noUnusedParameters`,
  `noFallthroughCasesInSwitch`. Never weaken these.
- **No `any`.** Use `unknown` + narrowing or a typed guard:

  ```ts
  } catch (err: unknown) {
    setError(err instanceof Error ? err.message : "Something went wrong");
  }
  ```

- No `@ts-ignore` / `@ts-expect-error` without an adjacent written justification.
- Prefer `interface` for object contracts; union types for closed sets (`EnergyGrade`, `PropertyType`).
- No non-null assertions (`!`) on nullable API data — handle absence explicitly.
- API types in `src/types/property.ts` must mirror backend Pydantic response schemas.

---

## 2. Component Design

- **Single responsibility**: one component = one visual/behavioral concern.
- **File size**: components ≤ 150 lines. Extract subcomponents or hooks when exceeded.
- **Presentational by default**: props in, JSX out. Data fetching belongs in hooks or `App.tsx`
  orchestration.
- **Explicit props**: declare `interface XxxProps` for every component.
- **Composition over inheritance**: pass children/slots instead of building class hierarchies.
- **No business rules**: scoring, filtering semantics, and validation live in the backend.
- **States**: every data view handles loading, error, and empty explicitly.
- **Keys**: use stable IDs (`property.id`), never array indexes for reorderable lists.
- **Accessibility**: semantic buttons/inputs, labels, keyboard-reachable controls, close actions on
  modals.

---

## 3. Hooks & State

- Extract reusable stateful/data logic into `useXxx` hooks (e.g. `useProperties`, `useScan`). Keep
  hook files ≤ 80 lines.
- Derive values during render; do not keep duplicate derived state in `useState`.
- Use `useMemo`/`useCallback` only for measured or referential-stability needs — not by default.
- `useEffect` is for external synchronization (fetching, subscriptions), not derived data.
- Clean up subscriptions/timers; abort or ignore stale fetch results when filters change.
- Prefer a single source of truth for each piece of state; lift state only when siblings share it.

---

## 4. API Client

- All HTTP calls go through `src/services/api.ts`; components never call `fetch` directly.
- One typed function per endpoint; build query strings with `URLSearchParams` and omit empty values.
- Check `res.ok`; throw an `Error` with status context. Do not return partial data on failure.
- Centralize `API_BASE`; in production use `import.meta.env.VITE_API_BASE_URL` rather than hard-coded
  `localhost`.
- Keep response types aligned with `docs/api/rest-contract.md`.
- Never log secrets or personal data.

---

## 5. Styling & Design Tokens

Use `tailwind.config.js` tokens; do not invent arbitrary hex values when a token exists.

| Token | Value | Usage |
| :--- | :--- | :--- |
| `brand-50` | `#f0f7ff` | Subtle surfaces |
| `brand-100` | `#e0effe` | Badges / highlights |
| `brand-500` | `#3b82f6` | Accent / focus |
| `brand-600` | `#2563eb` | Primary actions |
| `brand-700` | `#1d4ed8` | Hover |
| `brand-800` | `#1e40af` | Strong accents |
| `brand-900` | `#1e3a8a` | Headings / dark surfaces |

- Page background: `slate-50` (`#f8fafc`); neutrals from the slate scale.
- Use `clsx` + `tailwind-merge` (via a `cn` helper if one is introduced) for conditional classes.
- Keep cards rounded, borders subtle, shadows consistent, icon sizes consistent (`lucide-react`).
- Responsive first: verify `sm` (mobile), `md` (tablet), `lg` (desktop).

---

## 6. Module Boundaries

- `components/` = presentational UI; `services/` = API; `types/` = shared contracts.
- Do not import component internals across features. If shared, promote to `components/`.
- Keep `App.tsx` as composition/orchestration only; move growth into hooks/components.

---

## 7. Quality Gates

There is currently **no frontend test runner**. The enforced gate is:

```bash
cd frontend && npm run build   # tsc --noEmit + vite build
```

Before reporting completion:

- [ ] `npm run build` passes.
- [ ] No `any`, no `@ts-ignore`, no unused locals/parameters.
- [ ] Component files ≤ 150 lines; stateful logic extracted to hooks.
- [ ] Loading/error/empty states handled.
- [ ] API types synchronized with backend schemas.
- [ ] Design tokens used; responsive check at `sm`/`md`/`lg`.
- [ ] `docs/api/rest-contract.md` updated when the contract changes.
