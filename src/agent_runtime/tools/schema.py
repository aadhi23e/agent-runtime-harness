"""JSON Schema validation for registered tools and tool arguments."""

from collections.abc import Mapping
from typing import Any

from jsonschema.exceptions import SchemaError
from jsonschema.validators import validator_for

from agent_runtime.models.contracts import ToolDefinition
from agent_runtime.tools.errors import (
    ToolArgumentValidationError,
    ToolSchemaError,
)


class ToolArgumentValidator:
    """Validate tool parameter schemas and invocation arguments."""

    @staticmethod
    def _build_validator(definition: ToolDefinition) -> Any:
        """Build a JSON Schema validator for a tool definition."""

        schema = dict(definition.parameters_schema)
        validator_class = validator_for(schema)

        try:
            validator_class.check_schema(schema)
        except SchemaError as exc:
            raise ToolSchemaError(
                f"Tool '{definition.name}' has an invalid parameter schema: {exc}"
            ) from exc

        return validator_class(schema)

    def validate_schema(self, definition: ToolDefinition) -> None:
        """Raise ToolSchemaError if the tool's parameter schema is invalid."""

        self._build_validator(definition)

    def validate_arguments(
        self,
        definition: ToolDefinition,
        arguments: Mapping[str, object],
    ) -> dict[str, object]:
        """Validate arguments and return a plain dictionary."""

        if not isinstance(arguments, Mapping):
            raise TypeError("Tool arguments must be a mapping.")

        validator = self._build_validator(definition)
        normalized_arguments = dict(arguments)

        errors = sorted(
            validator.iter_errors(normalized_arguments),
            key=lambda error: (error.json_path, error.message),
        )

        if errors:
            details = "; ".join(
                f"{error.json_path}: {error.message}" for error in errors
            )
            raise ToolArgumentValidationError(
                f"Invalid arguments for tool '{definition.name}': {details}"
            )

        return normalized_arguments
