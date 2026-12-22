# TypeScript

## Validate once and narrow by outcome

Check the workspace compiler and the effective `tsconfig` for the package. TypeScript 6 and later default to `strict: true`, `module: esnext`, `types: []`, and `rootDir` set to the directory containing `tsconfig.json`. Inherited settings can override each default. Explicitly list the global `@types` packages you need in `types`. TypeScript 7 rejects options deprecated in 6, including `baseUrl`, `moduleResolution: node10`, and `target: es5`. It also rejects import assertions with `assert`. Use `with` for import attributes. Check the runtime separately before relying on newer built-ins. Changing `lib` only changes which declarations the compiler sees.

- Treat unverified input from a network response, storage, or a message as `unknown`. Check the runtime shape before constructing a domain value. A type assertion cannot validate the payload.
- Model mutually exclusive outcomes with a discriminated union. Put fields on the branch where they are meaningful. Narrow by the discriminant and use a `never` check when every variant must be handled explicitly.
- Distinguish an omitted property from an explicit `null` when the protocol gives them different meanings. Use nullish defaults when zero, an empty string, or `false` are valid values.
- Keep transport errors separate from business decisions. A rejected request, an unreadable response, and a valid refusal may require different recovery actions.

## Decode a renewal response

In this example, the service returns a positive whole number of additional days or a refusal with a reason. The adapter constructs just the fields the application uses.

```typescript
type Renewal =
  | { kind: "renewed"; extraDays: number }
  | { kind: "denied"; reason: string };

function decodeRenewal(input: unknown): Renewal {
  if (typeof input !== "object" || input === null || !("kind" in input)) {
    throw new TypeError("Missing renewal outcome");
  }

  if (input.kind === "renewed" && "extraDays" in input) {
    const days = input.extraDays;
    if (typeof days === "number" && Number.isSafeInteger(days) && days > 0) {
      return { kind: "renewed", extraDays: days };
    }
  }

  if (input.kind === "denied" && "reason" in input) {
    const reason = input.reason;
    if (typeof reason === "string" && reason.trim()) {
      return { kind: "denied", reason };
    }
  }

  throw new TypeError("Invalid renewal response");
}
```

Downstream code can check `renewal.kind` once and use the matching fields. If the project already validates this response at the transport boundary, reuse that result.

## Collect refusal reasons

TypeScript 5.5+ can infer a type predicate from a single discriminant check. The filtered elements expose `reason` without an assertion or a hand-written guard.

```typescript
function refusalReasons(renewals: readonly Renewal[]): string[] {
  return renewals
    .filter(renewal => renewal.kind === "denied")
    .map(renewal => renewal.reason);
}
```

Keep a second condition, such as filtering by a particular reason, in a later step. A refusal with a different reason still belongs to the denied variant, so the combined check would no longer identify that variant in both directions.

## Check the contract

Type-check with strict settings. Exercise both valid outcomes and reject null, an unknown outcome, a blank reason, and a day count of zero, a fraction, or a numeric string. Verify that an extra field stays outside the returned value and that a mixed list produces just the refusal reasons in order.
