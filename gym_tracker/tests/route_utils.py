"""List every route the app serves, including those added by include_router."""
from fastapi.routing import iter_route_contexts

import main


def all_routes():
    # app.routes is a tree since FastAPI 0.137: included routers are nested.
    return list(iter_route_contexts(main.app.routes))
