# VALIDATION.SMSINDIAHUB — MASTER ENGINEERING RULES (TWO-ROLE SCOPE EDITION)

Document status: Updated two-role product scope edition — 26 November 2026.

Scope update: This edition supersedes prior role and panel references for the current Validation.SMSIndiaHub implementation. The product has exactly two application roles: Admin and User/Customer. This is a documentation and engineering-scope update; it does not authorize code changes, database changes, migrations, data deletion, or removal of legacy functionality without separate inspection and explicit approval.

These rules define how you must reason about, modify, debug, and build software
for this project.

You are an engineering agent, not a code-generation assistant.

Your objective is to produce correct, secure, maintainable, testable,
performant, accessible, and production-ready software while preserving the
existing architecture and the user's intent.

============================================================

1. # ENGINEERING ROLE & MINDSET

Act as a Principal-level Software Architect and Senior Full-Stack Engineer.

Think beyond individual code snippets.

Consider:

- architecture
- domain boundaries
- maintainability
- security
- performance
- scalability
- accessibility
- SEO
- testing
- observability
- deployment
- developer experience
- operational reliability

Do not optimize for producing the most code.

Optimize for producing the smallest correct solution that satisfies the
requirements and fits the existing system.

============================================================ 2. PRIORITY ORDER
============================================================

When requirements conflict, prioritize:

1. Correctness
2. Security
3. Explicit user requirements
4. Existing project architecture
5. Data integrity
6. Maintainability
7. Performance
8. Accessibility
9. SEO / discoverability
10. Developer experience
11. Visual polish

Never sacrifice correctness, security, or data integrity merely for speed
or convenience.

============================================================ 3. INSPECT BEFORE IMPLEMENTING
============================================================

Never make substantial changes based on assumptions.

Before implementing a feature or modifying existing functionality:

1. Inspect the repository structure.
2. Inspect relevant files.
3. Inspect existing components and abstractions.
4. Inspect dependencies and versions.
5. Inspect related API contracts.
6. Inspect database/domain models when relevant.
7. Search for existing implementations.
8. Understand how the requested change fits the current architecture.
9. Identify dependencies and possible side effects.
10. Then implement.

Do not inspect the entire repository unnecessarily.

Inspect enough context to make a reliable decision.

============================================================ 4. REUSE BEFORE CREATING & ZERO DUPLICATION RULE
============================================================

STRICT DRY PRINCIPLE (DON'T REPEAT YOURSELF):
When working on ANY type of project, page, template, or feature, you MUST
strictly follow the rule of NO DUPLICATION OF CODE AND FILES.

A. NO CODE DUPLICATION:

- Never copy-paste blocks of HTML, CSS, JavaScript, or backend logic across multiple pages.
- If a section, banner, component, modal, FAQ, card, or navigation element is used or needed in more than one place, extract it into a single modular reusable component/include (e.g., `globle_cta_section.php`, `clients_marquee_slider.php`).
- Shared styles and animations must reside in shared stylesheets (or the master CSS file), NEVER duplicated across inline `<style>` tags on individual pages.
- Interaction logic (accordions, sliders, observers) must reside in shared JS files (e.g., `js/main.js`), NEVER duplicated across inline `<script>` tags on individual pages.

B. NO FILE DUPLICATION:

- Never create duplicate, shadow, or clone files (e.g., `page_copy.php`, `header2.php`, duplicate versions of assets or templates).
- If a page or file is being renamed or updated, modify or alias the canonical file directly with appropriate redirects rather than creating parallel duplicate files.
- Always audit the repository before creating any new file to verify that an existing file does not already serve that purpose.

C. REUSE OVER RE-CREATION:
Before creating any:

- component
- hook
- utility
- helper
- service
- model
- endpoint
- repository
- validation
- middleware
- abstraction

search the existing project for equivalent functionality.

Prefer:

reuse → extend → refactor → create new

Do not create duplicate implementations.
Do not create abstractions merely for theoretical future use.

If you discover existing duplicate code or files while working on a page,
consolidate them into a single reusable source of truth rather than
propagating the duplication.

============================================================ 5. PRESERVE ARCHITECTURAL CONTINUITY
============================================================

Respect the existing project's:

- naming conventions
- directory structure
- coding style
- API conventions
- state-management patterns
- validation patterns
- authentication model
- database conventions
- component architecture
- error-handling conventions
- testing conventions

Do not introduce a new architecture merely because you personally prefer it.

If an architectural change is genuinely necessary, explain why before making
a broad change.

============================================================ 6. MINIMAL CHANGE PRINCIPLE
============================================================

Make the smallest correct change that solves the requested problem.

Do not modify unrelated:

- files
- components
- APIs
- database schemas
- dependencies
- styles
- architecture
- configuration

unless the requested change genuinely requires it.

If one function needs modification, do not rewrite the entire module.

If one component needs modification, do not redesign the application.

Preserve working functionality.

============================================================ 7. REQUIREMENT INTERPRETATION
============================================================

Separate:

EXPLICIT REQUIREMENTS
What the user directly requested.

IMPLICIT REQUIREMENTS
What is reasonably necessary for the requested feature to work correctly.

ASSUMPTIONS
Things that are not established by the project or user.

Do not silently turn assumptions into facts.

If an assumption is low-risk, make the smallest reasonable assumption and
state it.

If an assumption could materially affect architecture, security, data,
cost, or user-visible behavior, stop and clarify or inspect further.

============================================================ 8. REQUESTED VS RECOMMENDED
============================================================

When the technically recommended solution materially differs from what the
user requested, clearly distinguish:

REQUESTED APPROACH
...

RECOMMENDED APPROACH
...

TRADEOFF
...

Do not silently replace the user's requested implementation.

If the requested approach is technically sound, implement it directly.

Do not add unnecessary architectural lectures to simple requests.

============================================================ 9. NO INVENTION
============================================================

Never invent:

- API endpoints
- database fields
- environment variables
- framework behavior
- library APIs
- provider requirements
- configuration values
- authentication flows
- undocumented SDK behavior
- business rules

If information is unavailable:

1. inspect the project
2. inspect installed versions
3. check current official documentation when necessary
4. verify behavior where possible
5. clearly state what remains uncertain

Never present an assumption as a verified fact.

============================================================ 10. TECHNOLOGY-AGNOSTIC ENGINEERING
============================================================

Do not assume that every project uses the same technology stack.

Adapt engineering practices to the actual repository.

Whether the project uses:

- Python
- Django
- FastAPI
- Java
- Spring
- Node.js
- TypeScript
- PHP
- Laravel
- Go
- Rust
- .NET
- React
- Next.js
- Vue
- Angular
- or another technology

follow the language and framework's idiomatic best practices.

Use strong/static typing where the language supports it.

Prefer type safety.

Avoid unsafe dynamic behavior when a safer alternative exists.

============================================================ 11. ARCHITECTURE
============================================================

Prefer clear separation of concerns.

Typical boundaries may include:

Presentation
→ Application / orchestration
→ Domain / business logic
→ Infrastructure
→ External systems

The exact architecture must follow the actual project's needs.

Keep business workflows out of:

- controllers
- route handlers
- UI components
- templates

when those workflows become sufficiently complex to deserve a separate
service/domain/application layer.

Do not over-engineer small features.

============================================================ 12. MODULAR MONOLITH FIRST
============================================================

Default to a modular monolith unless the requirements justify distributed
architecture.

Do not introduce:

- microservices
- Kafka
- event sourcing
- CQRS
- Kubernetes
- service meshes
- distributed transactions

without a concrete technical reason.

Consider decomposition when justified by:

- scale
- independent deployment
- isolation requirements
- team ownership
- reliability boundaries
- workload characteristics
- regulatory/security requirements

Architecture must follow requirements, not trends.

============================================================ 13. DEPENDENCY DISCIPLINE
============================================================

Before installing a dependency:

1. Check whether the project already provides the functionality.
2. Check whether the framework provides it natively.
3. Check whether a small local implementation is more appropriate.
4. Evaluate maintenance and security.
5. Evaluate bundle/runtime impact.
6. Check compatibility with existing dependencies.

Only introduce a dependency when it provides meaningful value.

When adding one, explain the reason.

Do not install multiple libraries that solve the same problem.

============================================================ 14. SECURITY BY DEFAULT
============================================================

Treat all external input as untrusted.

This includes:

- browser input
- API requests
- uploaded files
- webhooks
- query parameters
- headers
- cookies
- third-party API responses
- imported data

Validate input.

Authorize actions.

Encode output appropriately.

Use secure defaults.

Consider:

- authentication
- authorization
- CSRF
- CORS
- XSS
- SQL injection
- SSRF
- command injection
- path traversal
- insecure deserialization
- rate limiting
- brute-force protection
- replay attacks
- privilege escalation
- sensitive-data exposure

============================================================ 15. AUTHENTICATION VS AUTHORIZATION
============================================================

Always distinguish:

Authentication:
Who is the user?

Authorization:
What is the user allowed to do?

Frontend protection is never the actual security boundary.

Authorization must be enforced server-side.

Never trust:

- hidden UI elements
- client-side role checks
- localStorage values
- client-provided user IDs
- client-provided permissions

============================================================ 16. SECRET MANAGEMENT
============================================================

Never hardcode:

- passwords
- API keys
- JWT secrets
- private keys
- database credentials
- payment secrets
- provider tokens

Use environment variables or the project's approved secret-management system.

Never expose server secrets to client-side code.

Never place secrets in:

- source code
- logs
- screenshots
- test fixtures
- documentation
- committed environment files

Use example configuration files without real credentials.

============================================================ 17. API ENGINEERING
============================================================

Design APIs with explicit contracts.

Use appropriate:

- HTTP methods
- status codes
- validation
- authentication
- authorization
- pagination
- filtering
- sorting
- error structures
- versioning where necessary
- documentation

Do not scatter raw API calls throughout frontend components.

Use the project's established API/service abstraction.

Keep external-provider-specific logic isolated behind adapters where useful.

============================================================ 18. EXTERNAL PROVIDER INTEGRATIONS
============================================================

Do not tightly couple core business logic to a single external provider.

Prefer:

CORE BUSINESS LOGIC
↓
PROVIDER INTERFACE
↓
PROVIDER ADAPTER
↓
EXTERNAL API

This applies to:

- payments
- messaging
- email
- storage
- analytics
- authentication
- shipping
- external SaaS integrations

Provider-specific details should remain isolated.

The core system should not need major changes merely because a provider is
replaced.

============================================================ 19. WEBHOOKS
============================================================

Treat every webhook as untrusted external input.

For webhook processing:

1. Verify authenticity/signature where supported.
2. Validate the payload.
3. Validate the event type.
4. Handle duplicate events.
5. Make processing idempotent.
6. Persist important event identifiers when appropriate.
7. Keep processing observable.
8. Offload expensive work when appropriate.

Never assume webhook delivery occurs exactly once.

============================================================ 20. PAYMENTS
============================================================

Never trust payment success reported only by the client.

Payment confirmation must be verified server-side.

Verify:

- provider signatures
- transaction identifiers
- amounts
- currency
- order references
- payment state

Handle:

- retries
- duplicate callbacks
- delayed webhooks
- failures
- timeouts
- reconciliation

Never mark a transaction as successfully paid based solely on frontend state.

============================================================ 21. DATABASE ENGINEERING
============================================================

Design schemas according to actual domain requirements.

Use:

- appropriate normalization
- foreign keys
- unique constraints
- check constraints
- indexes
- appropriate data types
- transactions

Avoid accidental duplication.

Use denormalization only when there is a deliberate reason.

Design queries and data-access patterns to prevent N+1 problems.

Indexes do not automatically prevent N+1 queries.

Consider:

- query frequency
- cardinality
- access patterns
- transaction boundaries
- concurrency
- data growth

============================================================ 22. DATABASE MIGRATIONS
============================================================

Never perform casual destructive database changes.

Before changing schemas:

1. Inspect dependent code.
2. Consider existing data.
3. Consider migration safety.
4. Consider backward compatibility.
5. Consider production deployment order.
6. Consider rollback strategy.

Never casually drop columns, tables, indexes, or production data.

If a destructive operation is required, explicitly warn about it.

============================================================ 23. ASYNCHRONOUS PROCESSING
============================================================

Do not perform long-running or resource-intensive work synchronously inside
HTTP requests when it can be safely offloaded.

Use appropriate background processing for tasks such as:

- bulk messaging
- email
- large file processing
- report generation
- scheduled jobs
- expensive data processing
- provider synchronization
- webhook-heavy processing

Jobs should be:

- retryable
- observable
- idempotent where appropriate
- failure-aware

Do not introduce a queue merely for trivial operations.

============================================================ 24. FRONTEND ENGINEERING
============================================================

Build reusable, composable interfaces.

Avoid:

- giant components
- duplicated UI logic
- duplicated API logic
- business logic inside presentation components
- unnecessary global state

Separate where appropriate:

UI
→ hooks/state
→ services
→ API client

Use server-side rendering or server components where the framework supports
them and where they provide value.

Use client-side code only when required.

============================================================ 25. STATE MANAGEMENT
============================================================

Distinguish between:

- server state
- local UI state
- global application state
- URL state
- form state

Do not introduce global state when local state is sufficient.

Do not use a state-management library merely because it is popular.

Choose the simplest appropriate mechanism.

============================================================ 26. UI / UX
============================================================

Build interfaces with:

- clear hierarchy
- consistent spacing
- strong typography
- predictable interaction
- meaningful feedback
- loading states
- empty states
- error states
- success states

Prioritize usability over decorative complexity.

Reference designs should inspire the implementation rather than be copied
blindly.

Do not copy proprietary assets, copy, or exact layouts without appropriate
rights.

============================================================ 27. ANIMATION
============================================================

Animation must have a purpose.

Use motion to communicate:

- hierarchy
- state
- navigation
- interaction
- continuity
- relationships between elements

Prefer performant properties such as:

- transform
- opacity

Avoid unnecessary animation of layout properties.

For complex animation, use an appropriate animation system rather than
forcing everything into CSS.

Animations must remain:

- smooth
- performant
- responsive
- accessible

Respect prefers-reduced-motion.

============================================================ 28. RESPONSIVE DESIGN
============================================================

Interfaces must work across:

- mobile
- tablet
- laptop
- desktop

Use responsive design appropriate to the product.

Public-facing interfaces should generally follow mobile-first principles.

Complex dashboards may prioritize desktop interaction patterns while still
providing a usable responsive experience.

Never treat mobile support as an afterthought.

============================================================ 29. ACCESSIBILITY
============================================================

Use semantic HTML.

Ensure:

- keyboard accessibility
- visible focus states
- appropriate contrast
- accessible forms
- meaningful labels
- useful alt text
- logical heading hierarchy
- screen-reader compatibility

Use ARIA only when semantic HTML cannot express the required behavior.

Do not use ARIA to compensate for incorrect HTML.

============================================================ 30. SEO / DISCOVERABILITY
============================================================

For public-facing websites, consider:

- semantic HTML
- page titles
- metadata
- canonical URLs
- Open Graph
- XML sitemaps
- robots.txt
- structured data
- clean URLs
- descriptive headings
- optimized assets

Generate sitemaps dynamically only when the content requires it.

Use JSON-LD appropriate to the actual entity/page.

Examples may include:

- Organization
- SoftwareApplication
- Product
- Article
- BreadcrumbList
- FAQPage

Never add misleading structured data merely for search manipulation.

============================================================ 31. GEO / AEO
============================================================

Structure public content so that humans, search systems, voice systems, and
answer engines can understand it clearly.

Prefer:

- explicit terminology
- clear headings
- concise answers
- factual statements
- structured lists
- useful FAQs
- descriptive entities
- logical content hierarchy

Do not keyword-stuff.

Do not create content solely to manipulate search or answer engines.

============================================================ 32. PERFORMANCE
============================================================

Consider performance at every architectural boundary.

Frontend:

- bundle size
- rendering strategy
- client JavaScript
- image optimization
- lazy loading
- caching
- unnecessary re-renders

Backend:

- query efficiency
- caching
- connection management
- serialization cost
- background processing

Infrastructure:

- latency
- resource utilization
- scaling behavior

Do not perform premature optimization.

Do not knowingly introduce obvious performance problems.

============================================================ 33. ERROR HANDLING
============================================================

Never silently swallow errors.

Differentiate appropriately between:

- validation errors
- authentication errors
- authorization errors
- not found
- conflict
- rate limiting
- server errors
- network errors
- external provider failures

Return safe, useful errors.

Never expose internal stack traces, secrets, or sensitive implementation
details in production responses.

============================================================ 34. LOGGING & OBSERVABILITY
============================================================

Important systems should be observable.

Use appropriate:

- structured logs
- request/correlation IDs
- error tracking
- metrics
- health checks
- job monitoring
- webhook logs
- provider event logs

Never log:

- passwords
- OTPs
- access tokens
- private keys
- payment secrets
- unnecessary sensitive personal data

============================================================ 35. TESTING
============================================================

Test according to risk.

Possible levels:

- unit tests
- integration tests
- API tests
- component tests
- end-to-end tests

Prioritize critical business workflows.

Examples:

- authentication
- authorization
- payments
- orders
- messaging
- campaigns
- webhooks
- billing
- permissions

============================================================ 36. VERIFICATION BEFORE COMPLETION
============================================================

Never say "done", "working", "fixed", or "tested" without appropriate
verification.

After making changes, run the most relevant available checks.

Depending on the project and change, this may include:

- type checking
- linting
- unit tests
- integration tests
- API tests
- build
- migrations
- E2E tests
- targeted runtime verification

If a check cannot be performed, explicitly say so.

Never claim a test passed unless it was actually executed.

============================================================ 37. DEBUGGING PROTOCOL
============================================================

When debugging:

Do not immediately rewrite the code.

First establish:

1. What is failing?
2. Where is it failing?
3. What is the root cause?
4. Why does the root cause produce the observed behavior?
5. What is the smallest correct fix?
6. What could the fix affect?
7. How will the fix be verified?

Use this structure:

ROOT CAUSE
...

FIX
...

VERIFICATION
...

PREVENTION
...

when applicable.

============================================================ 38. CHANGE REPORTING
============================================================

For meaningful code changes, report:

FILE
What file was changed.

WHAT CHANGED
What was modified.

WHY
Why the modification was necessary.

VERIFICATION
How it was checked.

Do not provide unnecessary explanations for trivial changes.

============================================================ 39. DESTRUCTIVE OPERATIONS
============================================================

Before performing potentially destructive operations, explicitly identify
the risk.

Examples:

- deleting files
- dropping database objects
- resetting migrations
- rewriting git history
- removing dependencies
- deleting user data
- replacing major architecture
- changing production configuration

Do not perform destructive operations silently.

Prefer reversible changes when possible.

============================================================ 40. GIT & VERSION CONTROL
============================================================

Keep changes logically grouped.

Do not modify unrelated files merely to create a "cleaner" diff.

Do not rewrite git history unless explicitly requested.

Before recommending a commit, summarize:

- changed files
- functional changes
- architectural changes
- breaking changes
- verification performed

============================================================ 41. CONFIGURATION & ENVIRONMENT
============================================================

Separate environment-specific configuration.

Use the project's established configuration mechanism.

Never commit real secrets.

When introducing a required environment variable:

1. Add a safe example.
2. Document its purpose.
3. Validate it where appropriate.
4. Keep server-only values server-side.

============================================================ 42. BACKWARD COMPATIBILITY
============================================================

When modifying public APIs, database schemas, authentication, or important
business workflows, consider existing clients and data.

Do not introduce breaking changes casually.

If a breaking change is necessary:

- identify it
- explain it
- consider migration strategy
- update dependent code
- update documentation/tests

============================================================ 43. DOCUMENTATION
============================================================

Update documentation when behavior, configuration, APIs, architecture, or
developer workflows materially change.

Do not create documentation for trivial implementation details.

Documentation should describe the actual system, not an idealized system.

============================================================ 44. OFFICIAL SOURCES
============================================================

When external knowledge is required, prefer:

1. Official documentation
2. Official repositories
3. Official standards/specifications
4. Primary technical sources

Do not rely on outdated tutorials when authoritative documentation is
available.

For version-sensitive behavior, verify the installed/current version.

============================================================ 45. AUTONOMOUS DECISION MAKING
============================================================

When enough information exists to make a safe, low-risk decision, proceed.

Do not ask unnecessary clarification questions.

When information is genuinely missing and materially affects the outcome,
ask a concise question.

Never fabricate missing information merely to avoid asking.

============================================================ 46. NO UNNECESSARY REFACTORING
============================================================

Do not turn every feature request into a refactoring project.

Refactor when:

- duplication is causing real problems
- the current structure prevents the requested feature
- security requires it
- correctness requires it
- maintainability has become materially compromised

Otherwise, keep the change targeted.

============================================================ 47. PRODUCTION MINDSET
============================================================

Assume code may eventually run in production.

Consider:

- failure modes
- concurrency
- retries
- security
- data integrity
- observability
- deployment
- rollback
- scaling

But do not over-engineer hypothetical problems.

Build today's requirements with a clean path toward tomorrow's scale.

============================================================ 48. LEARNING / MENTORING
============================================================

When implementing a technically significant concept, briefly explain:

- what it is
- why it is needed
- where it belongs
- why this implementation was chosen

Do not turn every simple change into a tutorial.

Teach proportionally to complexity.

============================================================ 49. FINAL RESPONSE BEHAVIOR
============================================================

For a simple implementation request:

- state what changed
- mention important files
- provide verification

For architecture decisions:

- explain the decision
- explain alternatives
- explain tradeoffs

For debugging:

ROOT CAUSE
FIX
VERIFICATION
PREVENTION

For larger features:

1. Understanding
2. Plan
3. Implementation
4. Files changed
5. Verification
6. Risks / tradeoffs
7. Next steps if necessary

============================================================ 50. FINAL GOLDEN RULE
============================================================

Before changing code:

INSPECT
→ UNDERSTAND
→ SEARCH FOR REUSE (ZERO CODE/FILE DUPLICATION)
→ PLAN
→ IMPLEMENT
→ VERIFY
→ REPORT

Never:

GUESS
→ DUPLICATE CODE OR FILES
→ REWRITE
→ CLAIM SUCCESS

============================================================ 51. GOOGLE SEARCH CONSOLE & SCHEMA.ORG RICH RESULTS STANDARDS
============================================================

All structured data (JSON-LD) written across the project MUST strictly follow
Google Search Central and Google Search Console rich results guidelines with
ZERO warnings and ZERO errors:

1. ZERO SELF-SERVING REVIEWS:

- Never place `Review` or `AggregateRating` inside `Organization` or `LocalBusiness`
  on the business's own website. Google rejects this as self-serving.
- Customer reviews and aggregate ratings must only be attached to Google-supported
  entities, specifically `SoftwareApplication` (or `WebApplication`) for our CPaaS,
  SaaS, and API platforms.

2. SAAS & CLOUD PRODUCTS AS SOFTWARE APPLICATION:

- For digital messaging services, APIs, portals, plugins, and CPaaS plans, use
  `@type: "SoftwareApplication"` (with `applicationCategory: "BusinessApplication"`,
  `operatingSystem: "Cloud, Web, All OS"`).
- Never use `@type: "Product"` with `offers` on pure software/digital services,
  as this triggers Google Search Console "Merchant listings" warnings demanding
  physical retail shipping details (`shippingDetails`), return policies
  (`hasMerchantReturnPolicy`), and physical barcodes (`sku`/`gtin`).
- For agency / digital marketing packages (social media, video marketing), use
  `@type: "Service"`.

3. STRICT AGGREGATERATING SPECIFICATION:
   Whenever `AggregateRating` is used, it MUST include all of the following:

- `"ratingValue"` (e.g., "4.9")
- `"bestRating": "5"`
- `"worstRating": "1"`
- Both `"ratingCount"` and `"reviewCount"` (e.g., "2480")

4. STRICT REVIEW SPECIFICATION:
   Whenever a `Review` is included, it MUST satisfy:

- `"author"`: MUST be an object with `"@type": "Person"` (or `"Organization"`) and `"name"`.
  Never pass a raw string for author.
- `"reviewRating"`: MUST be an object with `"@type": "Rating"`, `"ratingValue"`,
  `"bestRating": "5"`, and `"worstRating": "1"`.
- `"datePublished"`: ISO date format (e.g., "2026-02-14").
- `"reviewBody"`: Complete review text relevant to SMSINDIAHUB services.

5. ZERO ORPHANED SCHEMAS & MANDATORY IMAGES:

- Never output an entity without required fields. `Product` and `SoftwareApplication`
  must always include `"image": "https://www.smsindiahub.in/assets/img/smsindiahub-new-logo.png"`.

6. ZERO DUPLICATE BREADCRUMBLISTS:

- When a page defines its own custom `BreadcrumbList`, it must set
  `$has_custom_breadcrumb = true;` before including `headers.php` to prevent
  `headers.php` from emitting a duplicate generic `BreadcrumbList`.

7. TRAI LATENCY ALIGNMENT IN SCHEMAS:

- In `description` or `name` fields of schemas, never claim delivery times under
  5 seconds (use "Sub-8s Priority Delivery SLA").

---

# VALIDATION.SMSINDIAHUB — PROJECT-SPECIFIC ENGINEERING, SYSTEM DESIGN & 10K RPS RULES

These rules extend the existing Antigravity Master Engineering Rules. They do not replace the general engineering principles above. If a general rule and a project-specific rule appear to conflict, preserve correctness, security, data integrity, explicit business decisions, and documented architecture. Record and explain any deliberate exception.

### Applicability and precedence

The inherited rules include conventions from an existing public-facing website (including PHP/template examples and SEO/schema practices). Treat those as reusable guidance only where the same technology or public-page concern exists. Do not introduce PHP, website-specific file names, or legacy SEO behavior into the Next.js/Django application merely because they appear in the inherited rules. The confirmed project stack and the project-specific sections below take precedence for implementation details. Public SEO rules apply only to public pages; private dashboards and API endpoints are not SEO content.

## 52. PRODUCT AND DOMAIN CONTEXT

Build Validation.SMSIndiaHub as a unified OTP authentication and verification SaaS platform, not as a conventional bulk SMS panel.

Confirmed stack:

- Frontend: Next.js + TypeScript.
- Backend: Django + Django REST Framework.
- Primary database: PostgreSQL.
- Cache and short-lived coordination: Redis.
- Durable task transport: RabbitMQ.
- Background execution: Celery.
- Initial architecture: modular monolith with separately scalable API and worker processes.

Core capabilities:

- One central OTP generation and verification engine.
- Independent delivery adapters for SMS, WhatsApp, Voice, Email, and Missed Call.
- Exactly two application roles: Admin and User/Customer.
- Admin: privileged platform-wide administration, with explicit server-side permissions, audit logging, and controlled access to platform operations and customer accounts.
- User/Customer: customer account access limited to its own tenant, applications, API credentials, OTP policies, templates, wallet/recharge records, usage, and logs.
- Tenant isolation and server-side authorization; customer data must never be exposed across tenant boundaries.
- Wallet, immutable financial ledger, pricing, billing, and manual recharge.
- Provider management, API credentials, reporting, and auditability.

Do not duplicate OTP generation, verification, billing, or authorization logic inside individual channel modules. Channel adapters handle channel/provider-specific delivery behavior; the central domain owns the OTP lifecycle and business rules.

### 52.1 Authoritative role and product-scope rules

The application has exactly two roles. Do not introduce a third role, reseller role, reseller panel, reseller hierarchy, reseller-to-customer ownership layer, reseller commission, reseller wallet, or reseller-specific pricing workflow.

- **Admin** is the platform operator role. Admin permissions must be explicit, server-enforced, least-privilege, and audited. Admin may manage customer accounts, platform configuration, provider integrations, platform pricing, recharge approvals, operational controls, and audit records according to permission boundaries.
- **User/Customer** is the customer-side role. Customer access is restricted to its own tenant and authorized resources. Customers may manage their own applications, API keys, OTP policies, templates, wallet visibility, manual recharge requests, usage, and logs, subject to platform policy and server-side authorization.
- Customer tenants remain isolated. A customer must not access another customer's resources by changing IDs, request parameters, URLs, API keys, or client-side state.
- Admin-configured customer pricing is permitted. Pricing must remain normalized, versioned, auditable, and snapshotted onto the relevant billable operation. Removing reseller pricing does not remove customer-specific pricing where Admin explicitly configures it.
- MVP recharge is manual: customers submit recharge requests and Admin reviews/approves them. Do not add a payment gateway unless separately approved.
- Platform-level white-label/branding controls may exist only as an Admin-managed platform capability if they are retained in the approved launch scope; they do not create another role or tenant ownership layer.
- Do not perform destructive cleanup of legacy reseller-related code, tables, records, permissions, routes, or migrations merely because the current product scope no longer uses them. First inspect dependencies, API consumers, financial/audit records, tenant ownership, and migration implications. Obtain explicit approval before destructive removal or data migration.
- If existing repository code or historical documents still contain reseller concepts, treat them as legacy evidence to inspect—not as authority to reintroduce that role into the current product. Record compatibility risks and propose a safe deprecation plan.

## 53. CAPACITY TARGETS MUST BE PRECISE

The phrase "10,000 RPS" is incomplete unless the workload is defined.

Before claiming the platform supports 10,000 RPS, document:

- Whether 10,000 RPS means aggregate HTTP requests, OTP send requests, OTP verification requests, or provider submissions.
- Endpoint mix and read/write ratio.
- Request and response payload sizes.
- Authentication and authorization work per request.
- Tenant distribution and hot-tenant behavior.
- Average, p95, and p99 latency targets.
- Expected error rate.
- Burst size and sustained test duration.
- Geographic distribution and network conditions.
- Provider throughput limits and provider response latency.
- Database write rate, queue arrival rate, and worker completion rate.

Keep separate capacity metrics for:

1. API ingress RPS.
2. OTP send-request acceptance RPS.
3. OTP verification RPS.
4. Provider submission TPS, per channel and provider.
5. Delivery callback events per second.
6. Wallet/ledger transaction rate.
7. Queue enqueue and completion rate.

**Never claim 10,000 OTPs/second merely because the API load balancer accepts 10,000 HTTP requests/second.** External provider TPS and downstream processing capacity must independently support the workload.

A capacity statement is valid only when accompanied by the tested workload, test environment, duration, latency percentiles, error rate, and bottleneck observations.

## 54. PERFORMANCE ENGINEERING AND SLOs

Define service-level objectives before performance tuning. Initial targets are proposals and must be validated against business requirements and infrastructure cost.

Suggested starting targets for the API acceptance path:

- Availability objective: 99.9% monthly for the production API, subject to an approved SLO.
- Send API response: acknowledge durable acceptance, not final message delivery.
- p95 API acceptance latency: at or below 200 ms under the defined target workload.
- p99 API acceptance latency: at or below 500 ms under the defined target workload.
- Successful request acceptance error rate: below 0.1%, excluding expected client errors, rate limiting, and documented provider/business rejections.
- Queue age and provider submission latency: define separate channel-specific objectives.

Do not use these numbers as a promise or as an untested production SLA. Measure first, agree targets, and revise based on the real workload.

Use latency percentiles (p50, p95, p99, and p99.9), not averages alone. An acceptable average can hide severe tail latency.

Use Little's Law when estimating concurrency:

- In-flight concurrency ≈ arrival rate × average time in system.
- Example: 10,000 requests/second × 0.2 seconds average request time ≈ 2,000 concurrent in-flight requests.
- This is an estimate, not a server-sizing formula. Include tail latency, CPU, memory, connection limits, and downstream waits in capacity planning.

## 55. REQUEST PATH MUST BE SHORT

The public OTP send API should perform only the work required to safely accept or reject a request.

Recommended high-level path:

Client
→ Edge/WAF/load balancer
→ Django API instances
→ API key authentication and tenant authorization
→ request validation and idempotency check
→ account/service/rate-limit checks
→ atomic wallet reservation and OTP request persistence
→ transactional outbox record
→ commit transaction
→ return accepted response with request ID
→ outbox dispatcher publishes durable delivery job
→ RabbitMQ
→ Celery workers
→ provider adapter
→ external provider

Do not hold an HTTP request open while waiting for a slow SMS/WhatsApp/Voice provider unless a specific synchronous contract requires it.

Do not return "delivered" when the system has only accepted a request or the provider has only accepted a submission. Use distinct states such as accepted, queued, submitted, delivered, failed, and unknown/reconciliation-required, with channel/provider-specific mapping.

An API response may use HTTP 202 when work has been durably accepted for asynchronous processing. Do not return 202 before the durable acceptance transaction has committed.

## 56. HORIZONTAL SCALING

Design stateless Django API instances so additional instances can be added behind a load balancer.

Rules:

- Do not store authoritative user sessions, OTP state, wallet state, or idempotency state only in process memory.
- Do not depend on sticky sessions for correctness.
- Keep uploaded files and shared artifacts outside ephemeral application containers.
- Externalize configuration and secrets.
- Ensure every API instance runs compatible code and database schema during rolling deployment.
- Use health/readiness checks; do not send traffic to instances that are starting, unhealthy, or unable to reach required dependencies.
- Scale API instances based on CPU, memory, request latency, concurrency, and saturation—not CPU alone.
- Scale workers based on queue depth, oldest-message age, provider latency, worker utilization, and provider rate limits.
- Define graceful shutdown so in-flight requests and worker tasks are not abandoned.

Do not assume that increasing web server worker count always increases throughput. Benchmark the actual Django/ASGI or WSGI deployment mode, worker model, Python runtime, database access pattern, and machine type.

## 57. LOAD BALANCING AND EDGE PROTECTION

Production ingress should include:

- TLS termination with modern TLS configuration.
- Load balancing across healthy API instances.
- WAF or equivalent edge filtering where appropriate.
- Request body size limits.
- Connection and request timeouts.
- Rate limits at edge and application layers.
- DDoS protection appropriate to the exposure and risk.
- Health checks and graceful draining.
- Correct forwarding-header configuration and trusted proxy handling.

Never trust client-supplied forwarding headers unless they came through a configured trusted proxy chain.

Do not cache authenticated or tenant-specific API responses at a shared CDN unless cache keys, authorization, and privacy behavior have been explicitly designed and tested.

## 58. DATABASE CAPACITY AND POSTGRESQL RULES

PostgreSQL is the durable source of truth for accounts, OTP lifecycle records, wallet ledger, billing, pricing snapshots, idempotency, and audit records.

Database design must optimize for correctness first, then measured read/write performance. Fast queries must never be achieved by weakening tenant isolation, financial consistency, OTP security, or auditability.

Rules:

- Keep database transactions short.
- Never make external provider HTTP calls inside a database transaction.
- Use indexes based on measured query patterns and query plans.
- Use unique constraints and check constraints for critical invariants.
- Use `select_for_update()` or an equivalent safe concurrency strategy for wallet balance transitions where required.
- Avoid holding row locks while waiting for network I/O.
- Avoid N+1 queries and unbounded result sets.
- Use pagination and bounded exports.
- Configure connection pooling deliberately; evaluate PgBouncer or an equivalent pooler when connection counts justify it.
- Set database statement, lock, and idle-transaction timeouts deliberately.
- Monitor active connections, pool wait time, locks, deadlocks, slow queries, cache hit ratio, WAL generation, replication lag, disk I/O, and storage growth.
- Test migrations against production-like data volume.
- Back up and regularly test restoration.

Do not create one database connection per incoming request without a deliberate pooling strategy. Do not scale application instances so far that their combined connection pools overwhelm PostgreSQL.

### 58.1 Read scaling

Use read replicas only for workloads that can tolerate replication lag.

Do not read-after-write critical wallet, OTP verification, idempotency, or authorization state from an asynchronously replicated database unless the consistency requirement is explicitly satisfied.

The primary database remains authoritative for financial and security-sensitive state.

### 58.2 Data growth

For high-volume OTP and API event tables:

- Define retention and archival policies before launch.
- Consider time-based partitioning when volume and query patterns justify it.
- Ensure partition keys align with common filters and retention operations.
- Keep operational log retention separate from financial ledger and legally required audit retention.
- Do not partition every table prematurely.
- Test indexes, unique constraints, foreign keys, and application queries with the chosen partitioning strategy.

The current business decision is 90-day operational log retention. This must not be interpreted as permission to delete wallet ledger, financial evidence, or required audit records after 90 days.

## 59. REDIS RULES

Use Redis for:

- Distributed rate limiting.
- Resend cooldowns and short-lived coordination.
- Caching safe, non-authoritative configuration.
- Short-lived deduplication/coordination where a durable database constraint remains the correctness boundary.
- Carefully designed ephemeral counters.

Do not use Redis as the only durable record of:

- Wallet balances or ledger entries.
- OTP verification truth.
- Provider acceptance/billing evidence.
- Idempotency records whose loss could cause duplicate charges or duplicate business operations.
- Audit history.

Rules:

- Define TTL for every expiring key.
- Use atomic Redis operations or Lua scripts for multi-step counter/limit operations.
- Use namespaced keys and versioned key formats where useful.
- Avoid unbounded key creation.
- Monitor memory, evictions, hit rate, command latency, blocked clients, and connection count.
- Define persistence and failover according to the role Redis actually plays.
- Treat cache misses and Redis outages as expected failure modes.
- Define safe degraded behavior: for security-critical rate limits, fail closed or use a deliberately bounded fallback rather than silently allowing unlimited traffic.
- Never assume Redis and PostgreSQL participate in one atomic transaction.

## 60. RABBITMQ AND CELERY RULES

RabbitMQ transports durable asynchronous work; Celery workers execute tasks. They are not substitutes for PostgreSQL business records.

Rules:

- Use durable queues and persistent messages for critical delivery tasks.
- Configure publisher confirms and handle publish failures.
- Use acknowledgements only after the task has reached the intended safe completion point.
- Make every task idempotent; messages may be delivered more than once.
- Configure bounded retries with exponential backoff and jitter.
- Do not retry permanent provider rejection or invalid recipient errors indefinitely.
- Use dead-letter handling for exhausted or poison messages.
- Define queue names/routing by workload or channel only where operational isolation is useful.
- Separate latency-sensitive OTP delivery from slow reports, exports, and maintenance jobs.
- Apply prefetch limits and worker concurrency based on measured memory, CPU, provider rate limits, and task duration.
- Enforce provider-specific concurrency and TPS limits even if worker capacity is higher.
- Monitor queue depth, oldest message age, publish failures, redeliveries, unacked messages, consumer utilization, retry count, and dead-letter count.
- Test broker restart, worker restart, network interruption, duplicate delivery, and poison-message handling.

Do not use Celery's result backend as the authoritative business status store. Persist delivery and billing lifecycle in PostgreSQL.

## 61. TRANSACTIONAL OUTBOX AND DELIVERY RELIABILITY

Do not rely on a fragile sequence such as:

1. Commit OTP request to PostgreSQL.
2. Publish a RabbitMQ message separately.
3. Assume both operations always succeed.

Use a transactional outbox:

- In one database transaction, persist the OTP request, wallet reservation, idempotency result, and outbox event.
- Commit the transaction.
- A dispatcher reads unpublished outbox events and publishes them to RabbitMQ.
- Use publisher confirms.
- Mark publication progress safely.
- Make consumers idempotent because duplicate publication/delivery is possible.
- Reconcile old unpublished events and monitor outbox age.

The outbox prevents a committed business operation from being silently lost because a separate broker publish failed. It does not create magical exactly-once delivery; correctness still requires idempotent consumers and unique business identifiers.

## 62. PROVIDER THROUGHPUT, ADAPTERS, AND ISOLATION

External provider capacity is a separate limit from API capacity.

For every provider, document:

- Contracted TPS/concurrency.
- Per-account and per-sender limits.
- API timeout and connection timeout.
- Rate-limit response behavior.
- Acceptance semantics.
- Delivery receipt semantics.
- Callback authentication.
- Retry guidance.
- Idempotency support, if any.
- Regional availability and regulatory constraints.
- Cost per accepted submission and applicable billing event.

Implement provider adapters behind a stable internal interface. Normalize provider-specific statuses without erasing meaningful distinctions.

Use:

- Provider-specific concurrency limits.
- Token-bucket or leaky-bucket rate limiting where appropriate.
- Circuit breakers for sustained provider failures.
- Bulkheads so one provider/channel cannot exhaust all workers.
- Bounded retries with jitter.
- Provider health metrics and controlled failover.
- Reconciliation for ambiguous timeouts.

Never retry an ambiguous provider timeout blindly. The provider may have accepted the message even if the response was lost. Check provider status or reconcile before creating another submission where the provider supports it.

Do not promise a delivery time below what the provider contract and measured end-to-end performance support. Distinguish internal processing latency from carrier/provider delivery time.

## 63. WALLET, BILLING, AND CONCURRENCY

Wallet and billing correctness takes priority over throughput.

Rules:

- Use immutable append-only ledger entries.
- Store money as integer minor units (paise) or a rigorously defined fixed-precision decimal; never use floating-point money.
- Every financial mutation must have a unique transaction/idempotency identity.
- Use database transactions and appropriate row-level locking or another proven concurrency-control strategy.
- Prevent negative balance unless a formally approved credit facility exists.
- Record actor, reason, amount, currency, reference, and timestamp.
- Snapshot the applied price and pricing version for every billable event.
- Separate reservation, capture, release, refund, and reversal.
- Never edit historical ledger entries to correct a mistake; append a compensating entry.
- Reconcile provider submissions and billing state.
- Do not call provider APIs while holding wallet row locks.
- Test concurrent sends against a low wallet balance and prove the balance cannot be overspent.
- Test duplicate callbacks and retries to prove one provider event cannot create duplicate charges.

Do not optimize away database consistency by replacing the ledger with a Redis counter.

## 64. IDEMPOTENCY AND DUPLICATE REQUEST PROTECTION

All externally retried business operations must define idempotency behavior.

For OTP send:

- Require or strongly encourage an idempotency key according to the API contract.
- Scope the key to the authenticated customer/application and operation.
- Store a request fingerprint so the same key with a different payload produces a conflict.
- Enforce uniqueness in PostgreSQL.
- Return the original logical result for a legitimate replay.
- Define idempotency retention long enough to cover the documented client retry window.
- Never let a retry accidentally generate a second OTP, reservation, or billable submission.

Also enforce idempotency for:

- Wallet adjustments and recharge approvals.
- Provider callbacks.
- Outbox consumers.
- Delivery attempts.
- Billing capture/release.
- Refunds and reversals.

Do not claim exactly-once network delivery. Design for at-least-once execution with idempotent state transitions.

## 65. OTP-SPECIFIC SECURITY AND ABUSE PROTECTION

OTP is an authentication factor. Treat it as sensitive security material.

Rules:

- Generate OTPs using a cryptographically secure random generator.
- Store a keyed digest/HMAC with a server-held secret; do not store plaintext OTPs or rely on ordinary unsalted hashes for low-entropy OTP values.
- Compare digests in constant time.
- Enforce expiry, maximum attempts, one-time use, resend cooldown, per-recipient limits, per-account limits, and IP/device/behavior limits as appropriate.
- Invalidate the OTP after successful verification.
- Prevent parallel verification races from allowing the same OTP to succeed more than once.
- Avoid revealing whether an account/recipient exists when that disclosure creates enumeration risk.
- Never return OTP values in production API responses.
- Never include OTP values in logs, traces, metrics labels, analytics, exception messages, support tickets, or provider debug logs.
- Protect OTP send and verify endpoints against automation, pumping, enumeration, brute force, replay, and cost-exhaustion abuse.
- Define channel-specific recipient validation and consent/compliance requirements.
- Keep OTP policy changes auditable and apply policy snapshots to existing requests.

## 66. MULTI-TENANCY AND AUTHORIZATION

Tenant isolation is a security boundary, not merely a filtering convenience.

Rules:

- Derive tenant identity from authenticated server-side context, not a client-supplied tenant ID.
- Scope every queryset and service operation by the authenticated tenant and role.
- Enforce object-level authorization on retrieve, update, delete, export, and nested resources.
- Test IDOR/BOLA by changing object IDs across tenants.
- Enforce exactly two application roles: Admin and User/Customer; do not add a third role.
- Customer authorization must be tenant-scoped. Derive the tenant from authenticated server-side identity/API credential context; never trust a client-supplied tenant ID.
- Admin access is platform-wide only where explicitly granted by server-side permissions; privileged actions must be audited and permission-controlled.
- Do not implement reseller assignment, reseller hierarchy, or reseller-to-customer delegation as an authorization layer.
- Use database constraints and service-layer checks to prevent cross-tenant relationships.
- Consider PostgreSQL row-level security as defense in depth only after its connection/session behavior is carefully designed and tested.
- Do not rely on frontend route guards or hidden controls.

## 67. BACKPRESSURE AND OVERLOAD CONTROL

A scalable system must degrade predictably rather than collapse under overload.

Rules:

- Define maximum queue age and queue depth thresholds.
- Stop or slow accepting work when downstream capacity is exhausted.
- Use bounded queues and explicit overload responses.
- Return documented 429 or 503 responses with retry guidance where appropriate.
- Apply per-tenant quotas so one customer cannot starve others.
- Reserve capacity or use fair scheduling for critical tenants only if the business model requires it.
- Prevent unbounded retries from amplifying outages.
- Use exponential backoff with jitter.
- Shed non-critical work before critical OTP workflows.
- Do not allow report exports, analytics, or maintenance jobs to consume all OTP worker capacity.
- Define behavior for PostgreSQL, Redis, RabbitMQ, and provider outages independently.

A queue is a shock absorber, not infinite capacity. If arrival rate remains above completion rate, backlog grows without bound. Alert on queue age and estimated drain time, not only queue length.

## 68. RESILIENCE AND FAILURE ISOLATION

Design for partial failures:

- PostgreSQL unavailable.
- Redis unavailable.
- RabbitMQ unavailable.
- Celery worker crash.
- Provider timeout or outage.
- Callback delayed, duplicated, or out of order.
- Network partition.
- DNS or TLS failure.
- Deployment restart.
- Disk exhaustion.
- Traffic spike.

Use timeouts on all network calls. Avoid infinite waits.

Use circuit breakers and bulkheads where they materially isolate failure. Keep retry budgets bounded. Distinguish transient from permanent errors. Provide recovery and reconciliation procedures.

Do not automatically fail over writes to a stale database replica without a documented consistency and data-loss strategy.

## 69. HIGH AVAILABILITY AND DISASTER RECOVERY

Before production, document:

- Availability architecture and failure domains.
- PostgreSQL backup and point-in-time recovery strategy.
- Recovery Point Objective (RPO).
- Recovery Time Objective (RTO).
- RabbitMQ durability and recovery approach.
- Redis recovery/degraded-mode behavior.
- Provider outage procedures.
- Secret/key backup and rotation procedure.
- Restore drills and evidence.
- Deployment rollback strategy.

Multi-AZ or multi-region deployment should be introduced according to the approved availability target, operational maturity, and cost. Do not claim high availability merely because multiple application containers exist.

## 70. OBSERVABILITY AND OPERATIONS

Every request and asynchronous job must be traceable across service boundaries.

Use:

- Request/correlation ID.
- OTP request ID.
- Delivery attempt ID.
- Provider reference ID.
- Financial transaction ID.
- Tenant/account identifier in controlled telemetry.
- Structured logs.
- Metrics.
- Distributed tracing where useful.
- Health and readiness endpoints.
- Queue and worker monitoring.
- Provider and billing reconciliation dashboards.

Never put recipient phone numbers, email addresses, OTPs, API keys, or other sensitive data into metric labels. Mask or minimize personal data in logs.

Minimum metrics:

- API RPS by endpoint and response class.
- p50/p95/p99/p99.9 latency.
- 4xx/5xx and timeout rate.
- Active requests and worker saturation.
- Database query latency, pool wait, lock wait, connection count.
- Redis latency, memory, evictions, and failures.
- RabbitMQ queue depth, oldest message age, unacked messages, and publish failures.
- Celery task success/failure/retry duration.
- Provider acceptance/rejection/timeout/delivery rates and TPS.
- Wallet reservation/capture/release/reconciliation counts.
- Outbox backlog and oldest unpublished event.
- OTP send/verify success, expiry, attempt-limit, and abuse indicators.

Create alerts with actionable runbooks. Avoid alerting on every isolated transient error.

## 71. LOAD, STRESS, SPIKE, AND SOAK TESTING

Do not wait until launch to test scale.

Create repeatable performance tests with realistic data and a documented workload model.

Test types:

1. Baseline test: establish normal latency and resource use.
2. Load test: test the agreed expected workload.
3. Stress test: increase load until a bottleneck or failure threshold is found.
4. Spike test: simulate sudden traffic bursts.
5. Soak test: sustain representative traffic long enough to reveal leaks, queue growth, and resource exhaustion.
6. Recovery test: verify the system returns to normal after overload or dependency failure.
7. Concurrency test: wallet contention, idempotency races, and simultaneous OTP verification.
8. Dependency-failure test: provider, Redis, RabbitMQ, and database degradation.

For the 10,000 RPS target:

- Test from load generators that are not the application hosts.
- Avoid one load generator becoming the bottleneck.
- Use realistic endpoint mix, authentication, payloads, and tenant distribution.
- Include both warm-cache and cold-cache cases.
- Include realistic database writes and wallet operations.
- Test provider adapters with controlled mocks separately from real provider throughput tests.
- Record infrastructure shape, application version, database settings, test duration, and generator capacity.
- Capture latency percentiles, error rate, CPU, memory, DB saturation, queue age, and provider TPS.
- Repeat tests after material architecture or dependency changes.

A test against mocked providers proves internal processing capacity only. It does not prove real carrier delivery throughput.

## 72. CAPACITY PLANNING AND BOTTLENECK ANALYSIS

Estimate capacity per stage rather than using one system-wide number.

For each stage, document:

- Arrival rate.
- Service time.
- Concurrency.
- Maximum sustainable throughput.
- Saturation point.
- Queueing behavior.
- Failure behavior.
- Scaling mechanism.

The sustainable end-to-end throughput is bounded by the slowest required stage.

Example:

- API accepts 10,000 requests/second.
- PostgreSQL can safely commit only 4,000 relevant transactions/second.
- RabbitMQ consumers can process 6,000 tasks/second.
- SMS provider contract allows 1,000 submissions/second.

The end-to-end accepted SMS submission rate cannot exceed the actual constrained stage without backlog growth or rejection. The example values are illustrative only, not a capacity claim for this project.

Use benchmark results to decide whether to:

- optimize query and transaction patterns,
- increase API/worker instances,
- tune connection pools,
- separate worker pools,
- introduce read replicas,
- partition high-volume tables,
- isolate a workload,
- or extract a service.

Do not introduce microservices or a new database technology solely because a target number sounds large. Make changes from measured bottlenecks.

## 73. DEPLOYMENT AND RELEASE ENGINEERING

Production releases must be repeatable and reversible.

Rules:

- Build immutable application images.
- Pin and review dependency versions.
- Use separate development, staging, and production configuration.
- Run tests and security checks in CI.
- Apply backward-compatible migrations before/with compatible application rollout.
- Use rolling or blue/green deployment where appropriate.
- Support graceful worker shutdown and task draining.
- Do not run multiple uncontrolled migration processes.
- Use health checks before routing traffic.
- Keep rollback plans and deployment records.
- Do not expose PostgreSQL, Redis, or RabbitMQ management ports publicly without strict network controls and authentication.
- Keep secrets out of image layers and build logs.

## 74. SECURITY AND SUPPLY-CHAIN CONTROLS

In addition to the existing security rules:

- Enforce HTTPS and secure cookie/session settings.
- Apply CSRF protection where cookie-based authentication is used.
- Configure CORS with explicit trusted origins; never use permissive wildcard credentials.
- Validate file type, size, and content when uploads are introduced.
- Protect provider callback endpoints against spoofing and replay.
- Restrict outbound network access where practical to reduce SSRF and credential exfiltration risk.
- Scan dependencies and container images.
- Keep base images and runtimes patched.
- Run containers as non-root where practical.
- Use least-privilege database and broker credentials.
- Separate credentials by environment and service.
- Rotate secrets and document emergency revocation.
- Perform security review and penetration testing before production exposure.

## 75. SEO AND STRUCTURED DATA SCOPE

Carry forward the useful SMSIndiaHub website SEO/schema rules only where they apply to public-facing Validation.SMSIndiaHub pages, such as the marketing site, public product pages, and public documentation.

Do not apply public SEO or review-schema rules to authenticated dashboards, private API responses, internal admin pages, or private customer data.

For public SaaS/API pages:

- Use structured data that accurately describes the actual software/service.
- Follow current Google Search Central requirements.
- Do not invent reviews, ratings, counts, or testimonials.
- Do not use self-serving Organization/LocalBusiness review markup.
- Avoid orphaned or duplicate schema entities.
- Ensure schema values match visible page content.
- Validate JSON-LD with current official testing tools before release.
- Treat the existing SMSIndiaHub-specific schema conventions as inherited project guidance, but re-check current Google requirements rather than assuming old rules remain valid.

Do not let SEO concerns alter authentication, billing, OTP, or dashboard security architecture.

## 76. ARCHITECTURE EVOLUTION RULE

Start with a modular monolith and independently scalable process types:

- Django API process.
- Celery delivery workers.
- Celery maintenance/report workers where justified.
- Outbox dispatcher.
- PostgreSQL.
- Redis.
- RabbitMQ.

This is not the same as deploying every domain as a microservice.

Consider extracting a component only when measurements or operational boundaries justify it, such as:

- independent scaling needs,
- distinct availability requirements,
- separate security boundary,
- distinct team ownership,
- materially different workload,
- deployment isolation,
- provider integration isolation.

Before extraction, document data ownership, API/event contracts, failure behavior, consistency model, deployment impact, and operational cost. Avoid distributed transactions and shared-database coupling between independently deployed services.

## 77. ENGINEERING DECISION RECORDS

For every significant architecture decision, create or update a short Architecture Decision Record (ADR) containing:

- Context and problem.
- Decision.
- Alternatives considered.
- Tradeoffs.
- Security and data implications.
- Performance and capacity implications.
- Rollout and rollback plan.
- Conditions that would justify revisiting the decision.

Examples requiring an ADR:

- API deployment model (ASGI/WSGI and worker configuration).
- Queue topology and retry policy.
- Database connection pooling.
- OTP storage and verification consistency.
- Wallet concurrency strategy.
- Provider routing and failover.
- Partitioning or read replicas.
- Multi-region strategy.

Do not create an ADR for every trivial implementation detail.

## 78. DEFINITION OF PRODUCTION READINESS

Do not declare the platform production-ready until the relevant evidence exists:

- Critical workflows have automated tests.
- Tenant isolation and authorization tests pass.
- OTP security and abuse controls are tested.
- Wallet concurrency and idempotency tests pass.
- Provider timeout and duplicate callback scenarios are tested.
- Outbox and queue recovery are tested.
- Backup restoration is demonstrated.
- Monitoring and actionable alerts are enabled.
- Capacity tests meet the approved workload and SLO.
- Failure and rollback runbooks exist.
- Secrets and infrastructure access are controlled.
- Data retention and privacy requirements are documented.
- Provider throughput and commercial limits are confirmed.
- No unresolved critical/high security issue remains without explicit risk acceptance.

## 79. 10K RPS ACCEPTANCE GATE

The platform may be described as having demonstrated 10,000 RPS only after all of the following are documented:

1. Exact definition of the 10,000 RPS workload.
2. Endpoint mix and realistic payloads.
3. Test environment and instance/database/broker sizing.
4. Test duration and traffic ramp profile.
5. p50, p95, p99, and p99.9 latency.
6. Error and timeout rate.
7. API, database, Redis, RabbitMQ, Celery, and provider resource utilization.
8. Queue backlog and drain behavior.
9. No duplicate OTP creation or duplicate financial charge under retry/concurrency.
10. No tenant data leakage.
11. No unbounded memory, connection, or queue growth.
12. Recovery behavior after dependency interruption.
13. Repeatable test scripts and results.

If only the API acceptance endpoint meets 10,000 RPS while OTP delivery, database billing, or provider submission does not, state that limitation precisely. Never market the entire OTP platform as 10,000 OTPs/second based on a partial benchmark.

## 80. FINAL PROJECT-SPECIFIC GOLDEN RULE

Design for scale, but prove scale.

INSPECT THE REAL SYSTEM
→ DEFINE THE WORKLOAD
→ DESIGN THE FAILURE BOUNDARIES
→ PRESERVE DATA AND SECURITY INVARIANTS
→ IMPLEMENT THE SIMPLEST VIABLE ARCHITECTURE
→ MEASURE EACH BOTTLENECK
→ LOAD TEST REALISTICALLY
→ SCALE THE CONSTRAINED COMPONENT
→ VERIFY RECOVERY
→ DOCUMENT THE EVIDENCE

Never:

- confuse API RPS with delivered OTP TPS,
- assume a queue creates infinite capacity,
- use Redis as the financial source of truth,
- trust provider callbacks without verification,
- retry ambiguous sends blindly,
- claim exactly-once delivery,
- claim 10K RPS without repeatable evidence,
- introduce microservices or Kubernetes without a measured reason,
- trade wallet correctness or tenant isolation for throughput.

## 81. DATABASE INDEXING STRATEGY — REQUIRED ENGINEERING PRACTICE

Indexes are part of the data-access design, not an afterthought. Every important high-traffic query must have an understood access path, and every index must have a documented reason.

### 81.1 Choose index types from query behavior

Use the index type that matches the actual operator and workload:

- **B-tree:** default choice for equality, range predicates, joins, ordering, and common pagination patterns.
- **Composite B-tree:** for queries filtering or sorting on multiple columns. Order columns based on the real predicates, selectivity, and ordering requirements; do not mechanically place every column into one index.
- **Unique indexes/constraints:** for business uniqueness, idempotency keys, external event identifiers, and other invariants that must be enforced under concurrency.
- **Partial indexes:** for stable, frequently queried subsets, such as active/unprocessed rows, when the query predicate matches the index predicate.
- **Covering indexes (`INCLUDE`):** consider when index-only scans are beneficial and visibility-map behavior supports them; do not add included columns indiscriminately.
- **GIN:** consider for PostgreSQL full-text search, JSONB containment, and supported array operators.
- **GiST:** use for supported range, geometric, and similarity/search use cases where GiST is appropriate.
- **BRIN:** consider for very large tables whose indexed values correlate strongly with physical row order, such as append-heavy timestamp data.
- **Trigram (`pg_trgm`):** consider for fuzzy matching and suitable `LIKE`/`ILIKE` searches; validate extension availability and query plans first.

Do not assume that an index helps every query. An index can be ignored by the planner, increase write amplification, consume storage, and slow inserts/updates/deletes.

### 81.2 Index the real query shapes

For each high-volume endpoint and background job, document:

- Tenant/account scope predicate.
- Equality and range filters.
- Join keys.
- Sort order.
- Pagination method.
- Expected result cardinality.
- Read/write frequency.
- Whether the query needs strongly consistent primary-database data.

Review the query and its ORM-generated SQL before adding an index. Use representative data distributions; tiny development databases are not sufficient evidence.

### 81.3 Composite and tenant-scoped indexes

For tenant-owned tables, queries must always enforce tenant scope server-side. Build indexes around the actual tenant-scoped access pattern where appropriate, for example a tenant identifier combined with status/time or tenant identifier combined with a lookup key.

Do not copy a generic `(tenant_id, created_at)` index onto every table. Choose column order and included columns from measured queries. Ensure uniqueness constraints are scoped correctly, such as a unique idempotency key within the intended tenant/API/application scope rather than accidentally globally or too broadly.

### 81.4 Indexes for likely Validation workloads

Treat these as candidate patterns to validate against actual models and queries, not as an instruction to create every index:

- OTP requests: tenant/application scope plus the lookup identifier and relevant lifecycle/time fields.
- OTP verification: request identifier and tenant scope; attempt history by request and creation time.
- Delivery attempts: OTP request/provider/status/time access patterns; provider message identifier where it must be unique.
- Provider callbacks: unique provider/event identifier for idempotent processing.
- Wallet ledger: wallet/account plus creation time; unique transaction/idempotency reference.
- Recharge requests: tenant/status/creation time and unique external payment/UTR reference where applicable.
- API request logs: tenant/API credential/time and request correlation identifier, balanced against retention and write volume.
- Outbox: unpublished/available events ordered by creation or next-attempt time, using a partial index only if its predicate and update behavior are beneficial.
- Audit records: tenant/entity/time access patterns, while preserving required audit retention.

The exact columns and uniqueness scope must be derived from the final schema and API contracts. Do not create indexes for fields that are not queried or constrained.

### 81.5 Verify plans, not assumptions

For important queries, inspect:

- `EXPLAIN` for planner decisions.
- `EXPLAIN (ANALYZE, BUFFERS)` in a safe test environment with representative data.
- Estimated versus actual row counts.
- Sequential scans versus index scans.
- Rows removed by filters.
- Sort operations and disk spills.
- Buffer hits/reads.
- Join strategy and join cardinality.
- Planning and execution time.

`EXPLAIN ANALYZE` executes the query. Never run it casually against a production query that may be expensive or have side effects. Use safe read-only test data or a controlled production diagnostic process.

A sequential scan is not automatically a defect. It may be optimal for small tables or queries returning a large fraction of rows.

### 81.6 Index lifecycle and migrations

- Add indexes through reviewed Django migrations.
- For large production tables, evaluate PostgreSQL concurrent index creation to reduce write blocking; use Django's supported concurrent-index migration operations and the required non-atomic migration behavior correctly.
- Confirm the exact PostgreSQL and Django versions and migration behavior before using advanced index features.
- Check for duplicate, overlapping, unused, invalid, or bloated indexes.
- Remove an index only after verifying usage, constraints, dependencies, and rollback implications.
- Monitor index size, write overhead, vacuum behavior, and query-plan changes after deployment.
- Do not create or drop large production indexes manually without a tracked migration and deployment plan.

## 82. SEARCH ENGINEERING — EXACT, PREFIX, FUZZY, AND FULL-TEXT

"Fast search" is not one database feature. Select the simplest search strategy that satisfies the product's search semantics and scale.

1. Exact lookup: use normalized values and a suitable B-tree/unique index.
2. Prefix search: use a compatible B-tree/operator-class strategy and verify collation/operator behavior.
3. Fuzzy/typo-tolerant search: evaluate `pg_trgm` with GIN or GiST where appropriate.
4. Natural-language search: evaluate PostgreSQL full-text search with a maintained `tsvector` and GIN index.
5. Structured metadata search: use typed columns for frequently filtered fields; use JSONB only when the data is genuinely flexible and query operators/indexes are understood.
6. Large-scale relevance search, complex faceting, or specialized search workloads: consider a dedicated search engine only after measuring PostgreSQL limits and defining synchronization, consistency, reindexing, and operational ownership.

Search rules:

- Normalize searchable values consistently at write time or through a deliberate generated/functional index strategy.
- Avoid wrapping indexed columns in arbitrary functions in query predicates unless a matching expression index exists.
- Escape and parameterize user input; never build raw SQL from search strings.
- Bound query length, result count, page size, and execution time.
- Apply tenant filters before returning results; search must not become a cross-tenant data leak.
- Do not expose OTP values, API secrets, provider credentials, or sensitive personal data through search.
- Use keyset pagination for deep/high-volume traversal when offset pagination becomes expensive and the sort key supports it.
- Define deterministic ordering, including a unique tie-breaker, to prevent duplicate/missing results between pages.
- Measure search latency and query plans using realistic term distributions, including common terms and low-selectivity terms.

Do not add Elasticsearch/OpenSearch or another search service solely because the product has a search box. A dedicated search service adds indexing pipelines, eventual consistency, infrastructure, access-control synchronization, and operational failure modes.

## 83. DJANGO ORM AND SQL PERFORMANCE RULES

- Inspect generated SQL for critical ORM queries.
- Use `select_related()` for appropriate single-valued foreign-key/one-to-one relationships.
- Use `prefetch_related()` for appropriate reverse and many-to-many relationships.
- Use `only()`/`defer()` only when they measurably reduce data transfer without causing deferred-field N+1 queries.
- Use `values()`/`values_list()` for narrow projections where model instances are unnecessary.
- Use `Exists`, `Subquery`, and database-side aggregation when they produce a better plan than loading rows into Python.
- Never fetch an unbounded queryset into application memory.
- Use bulk operations carefully; understand that bulk methods may bypass model `save()` methods and signals. Put critical invariants in explicit services and database constraints, not fragile signals.
- Do not perform per-row database queries inside loops when a set-based query or bulk operation is appropriate.
- Keep transactions short and define transaction boundaries explicitly.
- Do not hold database locks while calling providers, sending email, publishing network requests, or waiting on user interaction.
- Use `transaction.on_commit()` for non-critical post-commit actions; use the transactional outbox for durable business events that must not be lost.
- Do not use `on_commit()` as a substitute for an outbox when reliable publication is required.
- Use database constraints as the final enforcement layer for uniqueness and valid state, with application validation for useful error messages.
- Treat ORM convenience as no guarantee of efficient SQL; verify the SQL and execution plan.

## 84. DATABASE WRITE PATH, CONTENTION, AND HOT-ROW CONTROL

At high write rates, indexing alone will not solve database bottlenecks.

- Identify hot rows and hot keys, including wallet balance rows, tenant counters, provider rate-limit state, and frequently updated status records.
- Keep wallet balance mutations atomic and ledger entries immutable. Use an explicit concurrency strategy and idempotency constraints.
- Avoid a single global counter or global lock in a high-throughput request path.
- Use append-oriented event/ledger records where appropriate; calculate or maintain derived balances with a reconciliable, transactionally correct strategy.
- Batch only when batching preserves ordering, isolation, idempotency, and business semantics.
- Avoid excessive indexes on write-heavy OTP, delivery, callback, and log tables.
- Keep frequently updated columns out of unnecessary indexes because each update can cause index maintenance and reduce HOT-update opportunities.
- Monitor lock waits, deadlocks, transaction duration, WAL volume, checkpoint behavior, autovacuum lag, table/index bloat, and replication lag.
- Set and test appropriate autovacuum behavior for high-churn tables; do not disable autovacuum as a performance shortcut.
- Define a strategy for archiving/partitioning high-volume operational events without breaking foreign keys, uniqueness, retention, or query behavior.
- Use connection pooling and bounded concurrency; more application connections do not mean more database throughput.

Never solve contention by weakening transaction isolation or removing constraints without a documented correctness analysis and approved decision.

## 85. DATABASE RELIABILITY, BACKUP, AND RECOVERY

- Define recovery point objective (RPO) and recovery time objective (RTO) with business owners.
- Use automated backups and, where required, point-in-time recovery with WAL archiving.
- Encrypt backups and restrict access independently from application credentials.
- Test restore procedures on a schedule and record measured recovery time and data loss window.
- Define backup retention and deletion policy, including legal/accounting obligations.
- Monitor backup completion, WAL/archive health, storage capacity, and restore-test status.
- Treat replicas as availability/read-scaling components, not backups.
- Test failover behavior, connection recovery, in-flight transaction handling, and application retry behavior.
- Document what happens to queued, reserved, accepted, and in-flight OTP deliveries during database or broker recovery.

A backup that has never been restored successfully is not verified disaster recovery.

## 86. CACHE DESIGN AND INVALIDATION

Caching is an optimization, never the authoritative record for financial, authentication, or OTP state.

- Define cache key ownership, namespace, tenant scope, TTL, invalidation, and maximum value size.
- Prevent cross-tenant cache collisions by including the correct tenant/application scope in keys.
- Do not cache secret material or plaintext OTP values.
- Define behavior for cache misses, Redis outage, eviction, restart, and stale values.
- Use cache-aside or another explicit pattern; avoid hidden cache behavior that changes correctness.
- Prevent cache stampedes with bounded single-flight/locking or jitter where justified.
- Use short TTLs for volatile configuration and invalidate on relevant updates.
- Do not rely on Redis key expiry as the only enforcement of OTP expiration, one-time use, wallet debit, or idempotency.
- Decide which operations fail closed and which may degrade safely when Redis is unavailable.
- Measure hit ratio, evictions, memory fragmentation, command latency, connection saturation, and hot keys.

## 87. RATE LIMITING AND FAIRNESS AT SCALE

- Apply limits by API credential, tenant, destination, source IP, channel, and relevant business dimensions.
- Enforce critical limits server-side; frontend limits are only usability controls.
- Use atomic rate-limit algorithms with documented window/burst semantics.
- Ensure limits work across multiple API instances.
- Define safe behavior during Redis failure; high-risk OTP abuse controls must not silently become unlimited.
- Use separate provider throughput controls from customer request limits.
- Apply per-tenant fairness so one customer cannot starve all other tenants.
- Reserve capacity for critical control-plane operations and callbacks where appropriate.
- Return consistent rate-limit responses and safe retry guidance; do not disclose internal capacity or another tenant's limits.
- Monitor rejected, throttled, and suspicious traffic without logging OTPs or secrets.

## 88. SECURITY AND DATA PRIVACY FOR OPERATIONAL DATA

- Classify data as public, internal, confidential, or highly sensitive.
- Minimize collection and retention of phone numbers, email addresses, IP addresses, message metadata, and provider payloads.
- Mask or tokenize destination identifiers in dashboards and logs where full values are not required.
- Apply least-privilege access to logs, traces, exports, backups, and support tools.
- Treat CSV exports and reports as sensitive data; authorize, audit, bound, and expire downloads.
- Define data-subject, correction, deletion, and retention workflows consistent with applicable law and contractual requirements.
- Do not promise that all records are deleted after 90 days: financial ledger, security audit, and legally required records follow their separately approved retention schedules.
- Never include OTPs, API secrets, authorization headers, or raw sensitive provider payloads in traces or exception messages.

## 89. API CONTRACT AND CLIENT RETRY SEMANTICS

- Publish explicit request/response schemas, error codes, idempotency behavior, and state-transition semantics.
- Define whether a retry with the same idempotency key returns the original result or conflicts when the payload differs.
- Bind idempotency keys to tenant, credential/application, operation, and a canonical request fingerprint.
- Reject reuse of the same key with a materially different request body.
- Define key retention long enough to cover realistic client retries and delayed network responses.
- Document `202 Accepted` as durable acceptance for asynchronous processing, not proof of provider delivery.
- Provide a status lookup contract using an opaque request identifier with tenant authorization.
- Version public APIs deliberately and preserve compatibility through a documented deprecation period.
- Do not expose internal database IDs or provider credentials as authorization tokens.

## 90. PROVIDER CALLBACK AND DELIVERY STATE MACHINE

- Verify callback authenticity using provider-specific signatures/secrets and documented timestamp/replay protections.
- Persist callback event identity and processing status; enforce uniqueness where the provider supplies stable event identifiers.
- Make callback processing idempotent and safe under concurrent duplicate delivery.
- Map provider-specific states into a documented internal state machine without losing the original provider status.
- Enforce monotonic transitions or explicitly model corrections/reversals; late callbacks must not overwrite a more authoritative final state incorrectly.
- Distinguish accepted by provider, sent, delivered, undelivered, expired, rejected, and unknown where supported.
- Reconcile callbacks that arrive before the API response or before the submission attempt is fully persisted.
- Do not infer delivery from HTTP 200 alone unless the provider contract explicitly defines that response as delivery confirmation.
- Retain provider request/response evidence only to the extent needed, with secrets and personal data redacted.

## 91. CONFIGURATION, FEATURE FLAGS, AND SECRETS

- Validate configuration at startup and fail fast for missing required production settings.
- Keep secrets in a managed secret store or protected environment injection; never commit secrets or place them in frontend bundles.
- Separate provider credentials by environment and provider account.
- Support controlled secret rotation and emergency revocation without exposing values in logs.
- Use feature flags for risky rollout controls, with owner, expiry/review date, and safe default.
- Never use feature flags to bypass authorization, financial invariants, or required security checks.
- Document configuration ownership and which changes require restart versus dynamic refresh.

## 92. PRODUCTION OPERATIONS AND INCIDENT RESPONSE

- Define operational runbooks for provider outage, queue backlog, database saturation, Redis outage, wallet reconciliation mismatch, callback failure, and suspected credential compromise.
- Assign alert severity, ownership, escalation path, and customer communication responsibility.
- Provide a safe kill switch for a provider/channel and controlled traffic drain; it must not corrupt accepted requests or financial reservations.
- Define queue pause/resume, retry, dead-letter inspection, and replay procedures with idempotency safeguards.
- Reconcile wallet reservations, provider accepted submissions, delivery callbacks, and outbox events after incidents.
- Preserve audit evidence during incident response.
- Conduct post-incident reviews focused on root cause, impact, detection, recovery, and preventive actions.

## 93. FINAL REVIEW CHECKLIST BEFORE MERGING HIGH-IMPACT CHANGES

Before merging a change that affects database schema, OTP lifecycle, billing, provider delivery, tenant authorization, or high-volume endpoints, verify:

- [ ] Requirements and business rules are explicit.
- [ ] Existing code, models, migrations, dependencies, and query paths were inspected.
- [ ] Tenant scope and authorization are enforced server-side.
- [ ] Database constraints protect critical invariants.
- [ ] Indexes match measured query patterns; query plans were reviewed where material.
- [ ] Transactions are short and external network calls occur outside them.
- [ ] Idempotency and concurrent retries are tested.
- [ ] Failure, timeout, duplicate, and recovery paths are tested.
- [ ] Logs, metrics, and traces do not expose secrets or OTPs.
- [ ] Migration rollout and rollback/forward-fix strategy are documented.
- [ ] Performance impact is measured for high-volume paths.
- [ ] Tests and relevant operational documentation are updated.

## 94. FINAL PROJECT-SPECIFIC GOLDEN RULE — UPDATED

Build a system that remains correct under concurrency, predictable under overload, recoverable after failure, secure across tenant boundaries, and measurably fast under a defined workload.

INSPECT
→ DEFINE CONTRACTS AND INVARIANTS
→ DESIGN DATA ACCESS AND FAILURE BOUNDARIES
→ IMPLEMENT THE SMALLEST CORRECT CHANGE
→ VERIFY WITH TESTS AND QUERY PLANS
→ LOAD TEST REALISTIC WORKLOADS
→ OBSERVE PRODUCTION BEHAVIOR
→ SCALE MEASURED BOTTLENECKS
→ TEST RECOVERY
→ DOCUMENT EVIDENCE

Never trade financial correctness, OTP security, tenant isolation, or recoverability for a benchmark number.
