"""Exceptions raised by the model factory."""


class ModelFactoryError(Exception):
    """Base class for all model-factory errors."""


class RegistryError(ModelFactoryError):
    """The model registry (models.yaml) is invalid or inconsistent."""


class UnknownModelError(ModelFactoryError, KeyError):
    """An alias or model id was requested that the registry does not define."""


class ModelKindError(ModelFactoryError, TypeError):
    """A chat model was requested for an embeddings entry, or vice versa."""


class ForbiddenOverrideError(ModelFactoryError, ValueError):
    """A caller tried to override a parameter that is not on the allow-list.

    Connection settings (base_url, api_key, headers, model name) can never be
    overridden at call time. This prevents request redirection when overrides
    originate from user- or LLM-controlled input.
    """
