from aiogram import Router

from . import common, membership, media, setup, show, points


def build_router() -> Router:
    router = Router()
    router.include_router(membership.router)
    router.include_router(setup.router)
    router.include_router(media.router)
    router.include_router(show.router)
    router.include_router(points.router)
    router.include_router(common.router)
    return router
