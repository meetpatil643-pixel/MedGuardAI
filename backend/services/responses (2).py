"""One response envelope for every endpoint."""
from fastapi.responses import JSONResponse


def ok(data, status: int = 200) -> JSONResponse:
    return JSONResponse({"success": True, "data": data, "error": None}, status_code=status)


def fail(status: int, code: str, message: str, details=None) -> JSONResponse:
    error = {"code": code, "message": message, "details": details or []}
    return JSONResponse({"success": False, "data": None, "error": error}, status_code=status)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details
