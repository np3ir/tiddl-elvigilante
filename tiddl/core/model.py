from pydantic import BaseModel, ConfigDict


class TidalModel(BaseModel):
    """Base for models validated from TIDAL payloads and files tiddl wrote.

    Pydantic v1 coerced numbers into ``str`` fields; v2 rejects them. TIDAL is
    not consistent about sending ids as strings, so keep the v1 leniency here
    instead of failing a whole download over one field's JSON type.
    """

    model_config = ConfigDict(coerce_numbers_to_str=True)
