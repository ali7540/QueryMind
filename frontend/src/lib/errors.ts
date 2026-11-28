export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly details: Record<string, unknown>;

  constructor(
    code: string,
    message: string,
    status: number,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export const ERROR_MESSAGES: Record<string, string> = {
  VALIDATION_ERROR: "Please check your input and try again.",
  UNAUTHENTICATED: "Invalid credentials or expired session. Please sign in again.",
  FORBIDDEN: "You do not have permission to perform this action.",
  NOT_FOUND: "The requested item was not found.",
  CONFLICT: "An account with this email already exists.",
  FILE_TOO_LARGE: "The uploaded file exceeds the 10 MB limit.",
  SQL_REJECTED: "The generated SQL did not pass safety checks.",
  QUERY_FAILED: "The query could not be executed against the database.",
  QUERY_TIMEOUT: "The query took too long and was stopped.",
  CANNOT_ANSWER: "This question cannot be answered from the selected data source.",
  RATE_LIMITED: "Too many requests. Please wait a moment and try again.",
  LLM_UNAVAILABLE: "The AI service is temporarily unavailable.",
  INTERNAL_ERROR: "Something went wrong on the server. Please try again.",
};

export function getErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return ERROR_MESSAGES[err.code] ?? err.message;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return "An unexpected error occurred.";
}
