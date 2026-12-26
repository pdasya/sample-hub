"""Responses about quantities."""

from sample_hub_api.shared.schemas import ResponseModel


class QuantitySummary(ResponseModel):
    """`code` names the quantity in requests, `name` is its English name for people.

    `units` are the symbols that the API accepts for it, and `default_unit` is the one to show
    unless a person chose another. A plain number, such as a composition x, has the code `number`
    and the unit `1`, which is not shown.
    """

    code: str
    name: str
    units: list[str]
    default_unit: str
