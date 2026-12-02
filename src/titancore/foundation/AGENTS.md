# Foundation instructions

Follow the repository's canonical [`AGENTS.md`](../../../AGENTS.md) and the
runtime package guidance in [`src/titancore/AGENTS.md`](../AGENTS.md).

Foundation resolves the application root, exposes provider registration, and
owns the application lifecycle. The separate HTTP kernel owns the FastAPI
host and supplies the bootstrap sequence. The kernel registers core HTTP
request adapters. Applications explicitly register other feature providers. Do not add a second dependency
registry, implicit global application, feature registration, or filesystem
path validation.

Keep startup and shutdown explicit. Let FastAPI and Starlette own HTTP and
ASGI behavior. Test public behavior with real FastAPI requests and container
providers, including service resolution and resource cleanup. Run focused
tests, then the applicable repository quality targets.

Keep the public dependency boundary in `titancore.container`; do not expose
native resolver classes from Foundation. The application accepts only
`base_path`, while the skeleton creates the HTTP kernel and supplies its
bootstrap sequence. API routes come from `routes/api.py`; console routes are
outside the HTTP kernel.

Use plain service annotations with `@inject` in endpoint examples. Delegate
service resolution to the existing HTTP integration and data schema decisions
to Pydantic. Preserve native HTTP context parameters and explicit annotation
metadata. Controller examples name `(ControllerClass, "action")` in API routes
and use constructor injection for their application services.
