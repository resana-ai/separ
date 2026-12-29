# Issue BE-03: Hardcoded Secrets & Incomplete OIDC Token Signature Verification

**Category:** Security & Identity  
**Severity:** **Critical**  
**Affected Component:** `apps/api/src/api/auth.py`  
**Handbook Reference:** §6.5, §17; Specification §4, §9  

---

## 1. Problem Description

Inspection of `apps/api/src/api/auth.py` reveals critical security vulnerabilities and non-compliant authentication implementations:

1. **Hardcoded Secret Key (Lines 15–16):**
   ```python
   SECRET_KEY = "super-secret-key-for-separ-admin"
   ALGORITHM = "HS256"
   ```
   A static, hardcoded symmetric key is committed directly into the source code for admin authentication.

2. **Mock OIDC Token Verification (Lines 42–48):**
   ```python
   async def verify_oidc_token(credentials: HTTPAuthorizationCredentials = Security(security)):
       if credentials:
           _ = credentials.credentials
           # Mock token verification for resana-backend OIDC
           return {"user_id": "mock_user_123", "scopes": ["separ.read", "separ.write"]}

       raise HTTPException(status_code=401, detail="Missing token")
   ```
   Any non-empty bearer token provided by a client is accepted without verifying the cryptographic signature, expiration time, issuer, or audience against the Resana Core OIDC provider.

3. **Deprecated Datetime Calls (Line 23):**
   ```python
   expire = datetime.utcnow() + timedelta(minutes=120)
   ```
   `datetime.utcnow()` is deprecated in Python 3.12+ (naive datetime without timezone information) and raises warnings or bugs.

## 2. Impact on Production

- **Authentication Bypass:** Any arbitrary string sent in the `Authorization: Bearer <string>` header allows an unauthenticated client to masquerade as `mock_user_123` and access private user cases, documents, and consultations.
- **Credential Leakage:** Hardcoded secrets committed to source control violate security and supply-chain policies (§17) and will trigger secret scanning failures in CI.

## 3. Remediation Strategy

1. **Implement Real OIDC Token Verification with JWKS:**
   Validate incoming JWTs against `settings.oidc_jwks_url` using `jwt.PyJWKClient` as detailed in Handbook §6.5:
   ```python
   @cache
   def _jwks() -> jwt.PyJWKClient:
       return jwt.PyJWKClient(str(get_settings().oidc_jwks_url), cache_keys=True, lifespan=300)


   async def current_principal(creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> Principal:
       if creds is None:
           raise Problem(401, "unauthenticated", "Authentication required")
       try:
           key = await anyio.to_thread.run_sync(_jwks().get_signing_key_from_jwt, creds.credentials)
           claims = jwt.decode(
               creds.credentials,
               key.key,
               algorithms=["RS256", "ES256"],
               audience=settings.oidc_audience,
               issuer=str(settings.oidc_issuer).rstrip("/"),
           )
       except jwt.PyJWTError as exc:
           raise Problem(401, "invalid-token", "Invalid or expired token") from exc
       return Principal(sub=claims["sub"], scopes=frozenset(claims.get("scope", "").split()))
   ```
2. **Remove Hardcoded Symmetric Secrets:**
   Remove `SECRET_KEY = "super-secret-key-..."`. Administrative operations must authenticate through Core OIDC with MFA and designated roles (`resana.role: ops`).
3. **Use Aware UTC Datetimes:**
   Replace `datetime.utcnow()` with `datetime.now(timezone.utc)`.
