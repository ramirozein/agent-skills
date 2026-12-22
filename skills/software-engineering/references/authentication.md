# Authentication and access

Identify the requested outcome first. Give advice for a recommendation, trace implemented controls for a review, and edit the target project when the user requests a working sign-in flow. Keep product recommendations separate from the organization's actual policy.

## Establish the requirements

- Identify the relying application, identity provider, supported clients, shared or managed devices, enrollment and recovery paths, protected operations, and existing session and authorization boundaries. Read versioned local documentation and application code. Avoid secret stores and raw logs.
- Link every requirement to its source. For each action capture the principal, tenant or resource scope, role, required authentication strength and freshness, decision, and observable effects. Map an authenticated subject to trusted server-side entitlements. Authentication alone cannot authorize a payment or confer a business role.
- Ask a focused question when a missing answer changes who gains access or how accounts can be recovered. For example, “Which roles may approve a payment, and does approval require fresh authentication?” Preserve unknown and conflicting decisions. Never treat a missing rule as permission or assume that all users own compatible devices.

## Recommend an approach

Compare options on the same criteria. Include phishing resistance, device coverage, assurance requirements, shared-device use, lost-device recovery, accessibility and support burden. Prefer passkeys through the project's existing identity provider or WebAuthn integration where compatible. State the conditions behind the recommendation. Avoid a universal security score.

| Option | Appropriate use | Constraint to check |
| --- | --- | --- |
| Synced passkey with user verification | Passwordless sign-in across a user's supported devices | Credential synchronization, recovery trust and any prohibition on exportable credentials |
| Device-bound platform credential | Managed devices where a credential should stay on that device | Enrollment, device replacement and backup access |
| FIDO2 security key with user verification | Roaming access or a hardware-bound option for privileged users | Compatible hardware, spare keys, issuance and loss procedures |
| Authenticator app phone sign-in or push approval | Provider-supported alternative during migration | Mode matters. Push approval alone does not establish phishing resistance. Number matching can reduce accidental approvals. |
| App or hardware TOTP | Compatibility where one-time codes are accepted | A manually entered code can be relayed. A hardware OTP token differs from a FIDO2 key. |
| SMS or voice | Constrained legacy recovery or fallback if explicitly permitted | Account takeover risks and assurance downgrade. Do not let fallback silently bypass a stronger requirement. |

A provider can support multiple methods in the same app. Distinguish passkey use, passwordless phone sign-in, push MFA and TOTP. Verify the actual method and configured strength. Never infer capabilities from a product logo, screenshot or successful sign-in. Recommend a migration with tested recovery before retiring existing access. A recommendation creates no permissions or tenant changes.

## Verify established policies

Map each policy to its real enforcement point and evidence. Use the [verification procedure](verification.md) with synthetic accounts, an isolated local store and the existing test harness. Where an external provider cannot be exercised, report which provider decisions remain unverified.

- Test allowed, denied, additional-verification-required and unresolved outcomes separately. Check each relevant role, resource, tenant and exception. A challenge is an intermediate state. Confirm no protected session or action was granted while it was pending or after cancellation.
- Check server-side access to protected operations directly. Verify the permitted action succeeds and an authenticated user with insufficient rights cannot cause a state change. Include expired, revoked and stale sessions, role removal and recovery where the policy requires them.
- Use provider-supported local test tools or synthetic method and assurance claims. Exercise missing evidence, incorrect application binding, an expired or reused challenge and weaker fallback through controlled negative tests. Never request real passwords, codes, session values, private credentials or biometric data.
- Report policy ID, tested context, expected outcome, observed response and persisted effect. A configured setting, UI restriction or mock provider alone cannot establish end-to-end enforcement.

## Implement a login

1. Inspect the existing routing, identity client, session store, protected resources and tests. Reuse the project's established identity libraries and provider integration. Keep protocol and cryptographic verification inside maintained implementations. If an integration is absent, identify the missing dependency and implement the independent policy mapping, interfaces and tests that can safely run locally. Never ship a mock login as a fallback.
2. Implement enrollment, sign-in, cancellation, retry and recovery as required. With WebAuthn, use the library's server-side ceremony to bind a fresh expiring challenge to the intended operation and account context, check the expected origin and relying party, enforce required user verification and consume the challenge once. With federation, validate the provider response through the existing client and use trusted identity and assurance claims.
3. Establish a session only after the relevant policy succeeds. Rotate the session identifier, preserve secure cookie and request protections, validate return destinations and enforce authorization at server boundaries. Never accept a client-selected role as authority. Preserve logout and revocation. Avoid exposing account existence or credentials in messages or diagnostics.
4. Provide an accessible sign-in action, clear waiting, cancellation, failure and recovery states, and only the fallback choices authorized by policy. Test keyboard use and a returning user on a different device.
5. Run the policy checks and application tests. Identify anything that still needs real hardware, a provider configuration, production approval or an external ceremony. Keep changes local unless separately authorized.
