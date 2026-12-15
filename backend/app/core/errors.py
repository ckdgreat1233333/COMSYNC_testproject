"""Typed exceptions. Each carries a SAFE message for the client.

`detail` is for server-side logs only and must never be sent to the client.
"""


class QueryPilotError(Exception):
    code = "internal_error"
    status_code = 500
    user_message = "Something went wrong. Please try again."

    def __init__(self, detail: str | None = None, user_message: str | None = None):
        self.detail = detail or self.user_message
        if user_message:
            self.user_message = user_message
        super().__init__(self.detail)


class InvalidInputError(QueryPilotError):
    code = "invalid_input"
    status_code = 400
    user_message = "Your question could not be processed. Please rephrase it."


class LLMError(QueryPilotError):
    code = "llm_unavailable"
    status_code = 502
    user_message = "The AI service is unavailable right now. Please try again shortly."


class LLMOutputError(QueryPilotError):
    code = "llm_bad_output"
    status_code = 502
    user_message = "I couldn't turn that into a valid query. Try rephrasing your question."


class SQLValidationError(QueryPilotError):
    code = "sql_rejected"
    status_code = 422
    user_message = "The generated query was rejected by the safety checks."


class DatabaseUnavailableError(QueryPilotError):
    code = "db_unavailable"
    status_code = 503
    user_message = "The database is unavailable right now. Please try again shortly."


class QueryTimeoutError(QueryPilotError):
    code = "query_timeout"
    status_code = 504
    user_message = "The query took too long and was stopped. Try a simpler question."


class QueryExecutionError(QueryPilotError):
    code = "query_failed"
    status_code = 500
    user_message = "The query could not be executed."