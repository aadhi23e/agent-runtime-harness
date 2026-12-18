# Workflows

The Workflow component provides a structured way to execute multi-step processes
inside Agent Runtime & Harness SDK.

It is intended for tasks that benefit from explicit sequencing, shared state,
step-level results, and observable execution.

## Responsibilities

- Define workflows as ordered steps.
- Execute steps through a workflow executor.
- Share workflow state through a workflow context.
- Collect step results and workflow outputs.
- Track workflow status and execution duration.
- Support step-level failure handling.
- Apply workflow and step timeouts.
- Emit lifecycle events through the observability integration.

## Execution model

A workflow consists of a sequence of steps. The workflow executor runs those
steps in order and makes the workflow context available to each step.

A step can read values produced by earlier steps and write values for
subsequent steps.

The executor collects the result of each step and exposes the final workflow
result, including its status, outputs, step results, and duration.

## Failure handling

Workflow execution supports configurable behavior when a step fails.

Depending on the workflow configuration, execution can stop after a failure
or continue with subsequent steps.

Workflow-level and step-level timeouts are handled by the executor and
reflected in the resulting execution state and observability events.

Cancellation is propagated rather than silently converted into a successful
workflow result.

## Observability

Workflow execution integrates with the SDK EventRecorder interface.

Lifecycle events cover:

- Workflow started.
- Workflow step started.
- Workflow step completed.
- Workflow step failed.
- Workflow completed.
- Workflow failed.

Event recording is best-effort. Recorder failures do not replace the
workflow's execution result.

## Agent Runtime integration

Workflows can coordinate existing SDK components, including Agent Runtime
and Multi-Agent Orchestration.

For example, a workflow can execute a research task and pass its output
into a subsequent review task.

See:

- [Research pipeline example](../../examples/workflows/research_pipeline.py)
- [Agent workflow example](../../examples/workflows/agent_workflow.py)

## Scope and limitations

Workflows provide sequential orchestration. They are not a distributed
workflow engine.

They do not currently imply durable workflow resumption, distributed
scheduling, or parallel step execution.
