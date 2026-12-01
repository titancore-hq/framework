# Foundation instructions

Follow the repository's canonical [`AGENTS.md`](../../../AGENTS.md) and the
runtime package guidance in [`src/titanspan/AGENTS.md`](../AGENTS.md).

Foundation resolves the application root, composes providers and application
repositories, and owns the application lifecycle. The separate HTTP kernel
owns the FastAPI host. Pass
`dishka.Provider` objects directly to Dishka. Do not add a second dependency
registry, implicit global application, feature registration, or filesystem
path validation.

Keep startup and shutdown explicit. Let FastAPI and Starlette own HTTP and
ASGI behavior. Test public behavior with real FastAPI requests and Dishka
providers, including service resolution and resource cleanup. Run focused
tests, then the applicable repository quality targets.
