"""CORS middleware — re-export de fastapi.middleware.cors pour cohérence de l'arborescence."""
from fastapi.middleware.cors import CORSMiddleware

__all__ = ["CORSMiddleware"]
