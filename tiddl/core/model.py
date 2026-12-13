from pydantic import BaseModel, ConfigDict


class TidalModel(BaseModel):
    """Base for models validated from TIDAL payloads and from tiddl's own files.

    Pydantic v1 coerced numbers into ``str`` fields; v2 rejects them. TIDAL is
    not consistent about sending ids as strings, and a hand-edited
    ``config.toml`` may hold an unquoted number in a string setting, so keep
    the v1 leniency here instead of failing over one value's type.
    """

    model_config = ConfigDict(coerce_numbers_to_str=True)
