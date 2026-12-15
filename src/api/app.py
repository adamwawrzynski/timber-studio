import httpx
from fastapi import FastAPI

from src.agent.questions import QuestionBroker
from src.api.assembly_routes import make_assembly_router
from src.api.geometry_routes import make_geometry_router
from src.api.manager import RunManager
from src.api.parts_routes import make_parts_router
from src.api.preferences_routes import make_preferences_router
from src.api.question_routes import make_question_router
from src.api.references_routes import make_references_router
from src.api.requirements_routes import make_requirements_router
from src.api.revisions_routes import make_revisions_router
from src.api.routes import router
from src.api.runs import AgentRunner, Settings
from src.api.settings_routes import make_settings_router
from src.api.verification_routes import make_verification_router
from src.geometry.kernel import GeometryKernel
from src.references.guard import Resolver, system_resolver
from src.store.sqlite import Store


def create_app(
    *,
    db_path: str = ":memory:",
    settings: Settings | None = None,
    runner: AgentRunner | None = None,
    cancel_grace_s: float = 5.0,
    kernel: GeometryKernel | None = None,
    store: Store | None = None,
    reference_resolver: Resolver | None = None,
    reference_transport: httpx.AsyncBaseTransport | None = None,
    questions: QuestionBroker | None = None,
) -> FastAPI:
    app = FastAPI(title="Timber Studio")
    app.state.settings = settings or Settings()
    app.state.store = store or Store(db_path)
    app.state.manager = RunManager(
        app.state.store, app.state.settings, runner, cancel_grace_s
    )
    app.state.manager.recover_interrupted()
    app.include_router(router, prefix="/api")
    app.include_router(make_geometry_router(app.state.store, kernel), prefix="/api")
    app.include_router(make_assembly_router(app.state.store, kernel), prefix="/api")
    app.include_router(make_verification_router(app.state.store), prefix="/api")
    app.include_router(make_requirements_router(app.state.store), prefix="/api")
    app.include_router(make_preferences_router(app.state.store), prefix="/api")
    app.include_router(make_settings_router(), prefix="/api")
    app.include_router(
        make_references_router(
            app.state.store,
            resolver=reference_resolver or system_resolver,
            transport=reference_transport,
        ),
        prefix="/api",
    )
    app.include_router(make_revisions_router(app.state.store), prefix="/api")
    app.include_router(make_parts_router(app.state.store), prefix="/api")
    if questions is not None:
        app.include_router(
            make_question_router(app.state.store, questions), prefix="/api"
        )
    return app
