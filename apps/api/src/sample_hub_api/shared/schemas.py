"""Base of the Pydantic models that the API returns."""

from pydantic import BaseModel, ConfigDict


class ResponseModel(BaseModel):
    """Marks fields with a default as required in OpenAPI, because a response always has them.

    Without it such a field is optional in the generated web types.
    """

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)
