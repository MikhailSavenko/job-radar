class SourceBlockedError(Exception):
    def __init__(self, message: str, code_response: int) -> None:
        super().__init__(message)
        self.code_response = code_response

    def __str__(self) -> str:
        return f"[Status: {self.code_response}] {super().__str__()}"
