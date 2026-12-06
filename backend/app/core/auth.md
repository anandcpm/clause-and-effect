# Enterprise SSO — placeholder

Today `deps.current_persona()` trusts an `X-Persona` header (simulated identity).
Production path: OIDC/SAML via Okta or Entra ID → verified JWT → map group claims to
departments/clearance → build the same `Persona` object. Only `current_persona()` changes;
the policy and retrieval code stay the same.
