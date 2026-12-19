# Terminology

- **Client** - Agent harness or human-operated tool that originates an action request without elevated credentials.
- **Decision core** - Isolated component that evaluates requests and emits decisions without network, file, or process calls.
- **Executor** - Privileged component that executes exactly an allowed request and writes its audit record.
- **Issuer** - Signer of short-lived tickets and approvals; its public keys configure the executor.
- **Request** - One JSON Lines object describing an action or a stop.
- **Decision** - The core's `allow`, `deny`, or `defer` verdict and its machine-readable rule name.
- **Audit record** - Append-only record joining a request, its decision, execution details, and the preceding record's digest.
- **Ticket** - Signed, scoped, time-bounded grant for a run.
- **Approval** - Signed authorization covering a particular command digest until a specified time.
- **Command digest** - Hash of the command class, argument vector, and target.
- **Trace context** - W3C trace and span identifiers shared across protocol messages and downstream operations.
- **Specification version** - `MAJOR.MINOR` protocol version carried by every message; minor versions add compatible optional fields or rule names.
- **Defer** - A verdict meaning that the request cannot proceed now and what prerequisite is missing.
- **Stop** - A terminal request after which the decision core issues no further allow verdicts.
