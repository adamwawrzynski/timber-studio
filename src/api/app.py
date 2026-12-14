from fastapi import FastAPI

from src.api.manager import RunManager
from src.api.routes import router
from src.api.runs import AgentRunner, Settings
from src.store.sqlite import Store


def create_app(
    *,
    db_path: str = ":memory:",
    settings: Settings | None = None,
    runner: AgentRunner | None = None,
    cancel_grace_s: float = 5.0,
) -> FastAPI:
    app = FastAPI(title="Timber Studio")
    app.state.settings = settings or Settings()
    app.state.store = Store(db_path)
    app.state.manager = RunManager(
        app.state.store, app.state.settings, runner, cancel_grace_s
    )
    app.state.manager.recover_interrupted()
    app.include_router(router, prefix="/api")
    return app
